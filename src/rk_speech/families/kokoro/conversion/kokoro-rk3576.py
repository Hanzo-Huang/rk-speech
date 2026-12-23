"""Split Kokoro around its fixed-window BERT encoder and compile the BERT island."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import onnx
import numpy as np
import onnxruntime
from onnx import TensorProto, helper
from onnx.onnx_ml_pb2 import ModelProto
from rknn.api import RKNN

SOURCE_SHA256 = "8fbea51ea711f2af382e88c833d9e288c6dc82ce5e98421ea61c058ce21a34cb"
SEQUENCE_LENGTH = 512
BERT_OUTPUT = "/encoder/bert_encoder/Add_output_0"
ATTENTION_BIAS = "kokoro_attention_bias"


def phonemize(text: str) -> str:
    executable = shutil.which("espeak-ng") or shutil.which("espeak")
    if executable is None:
        raise RuntimeError("eSpeak NG or eSpeak is required for mask-parity examples")
    return subprocess.run(
        [executable, "-q", "--ipa", "-v", "en-us", "--stdin"],
        input=text, text=True, capture_output=True, check=True, timeout=15,
    ).stdout


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def set_shape(value, dimensions: list[int | str | None]) -> None:
    shape = value.type.tensor_type.shape
    del shape.dim[:]
    for dimension in dimensions:
        dim = shape.dim.add()
        if isinstance(dimension, int):
            dim.dim_value = dimension
        elif dimension:
            dim.dim_param = dimension


def make_masked_source(source: Path, target: Path) -> None:
    model = onnx.load(source)
    inputs = {value.name: value for value in model.graph.input}
    token_ids = inputs["input_ids"]
    token_ids.type.tensor_type.elem_type = TensorProto.INT32
    set_shape(token_ids, [1, SEQUENCE_LENGTH])
    model.graph.input.append(
        helper.make_tensor_value_info(
            ATTENTION_BIAS, TensorProto.FLOAT, [1, 1, 1, SEQUENCE_LENGTH]
        )
    )

    original_nodes = list(model.graph.node)
    softmaxes = [
        node for node in original_nodes
        if node.op_type == "Softmax" and node.name.startswith("/encoder/bert/encoder/")
    ]
    if len(softmaxes) != 12:
        raise RuntimeError(f"Expected 12 Kokoro BERT attention Softmax nodes; found {len(softmaxes)}")

    softmax_ids = {id(node) for node in softmaxes}
    replacement_nodes = []
    for node in original_nodes:
        if id(node) in softmax_ids:
            masked_scores = f"{node.input[0]}_with_padding_bias"
            replacement_nodes.append(
                helper.make_node(
                    "Add", [node.input[0], ATTENTION_BIAS], [masked_scores],
                    name=f"{node.name}_add_padding_bias",
                )
            )
            node.input[0] = masked_scores
        replacement_nodes.append(node)
    del model.graph.node[:]
    model.graph.node.extend(replacement_nodes)
    onnx.checker.check_model(model)
    onnx.save(model, target)


def extract_cpu_remainder(source: Path, target: Path) -> None:
    model = onnx.load(source)
    producer = {
        output: index
        for index, node in enumerate(model.graph.node)
        for output in node.output
    }
    needed_nodes = set()
    needed_tensors = {value.name for value in model.graph.output}
    pending = list(needed_tensors)
    reached_bert_boundary = False
    while pending:
        tensor = pending.pop()
        if tensor == BERT_OUTPUT:
            reached_bert_boundary = True
            continue
        index = producer.get(tensor)
        if index is None or index in needed_nodes:
            continue
        needed_nodes.add(index)
        node = model.graph.node[index]
        pending.extend(name for name in node.input if name in producer)
        pending.extend(name for name in node.input if name == BERT_OUTPUT)
    if not reached_bert_boundary:
        raise RuntimeError("The CPU waveform graph does not consume the expected BERT boundary")

    removed_outputs = {
        output for index, node in enumerate(model.graph.node)
        if index not in needed_nodes for output in node.output
    }
    remaining_nodes = [
        node for index, node in enumerate(model.graph.node) if index in needed_nodes
    ]
    del model.graph.node[:]
    model.graph.node.extend(remaining_nodes)

    model.graph.input.append(
        helper.make_tensor_value_info(
            BERT_OUTPUT, TensorProto.FLOAT, [1, "sequence_length", 512]
        )
    )
    live = {value.name for value in model.graph.input}
    live.update(value.name for value in model.graph.output)
    live.update(value for node in model.graph.node for value in node.output)
    live.update(value for node in model.graph.node for value in node.input)
    live.update(value.name for value in model.graph.initializer)
    kept_value_info = [
        value for value in model.graph.value_info
        if value.name in live and value.name not in removed_outputs
    ]
    del model.graph.value_info[:]
    model.graph.value_info.extend(kept_value_info)

    used_initializers = {value for node in model.graph.node for value in node.input}
    kept_initializers = [
        value for value in model.graph.initializer if value.name in used_initializers
    ]
    del model.graph.initializer[:]
    model.graph.initializer.extend(kept_initializers)
    onnx.checker.check_model(model)
    onnx.save(model, target)


def verify_attention_mask(source: Path, masked_model: Path, assets: Path) -> None:
    tokenizer = json.loads((assets / "tokenizer.json").read_text())
    vocab = tokenizer["model"]["vocab"]
    sample_texts = [
        "Hello, how are you?",
        "This is a longer sentence for testing padded Kokoro attention on every one of its twelve shared BERT layers.",
    ]
    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = 4
    options.inter_op_num_threads = 1
    padded = onnxruntime.InferenceSession(str(masked_model), options, providers=["CPUExecutionProvider"])

    # Compare only the BERT output, so the reference stays small and tests the exact CPU/NPU boundary.
    with tempfile.TemporaryDirectory(prefix="kokoro-bert-reference-") as directory:
        reference_path = Path(directory) / "reference-bert.onnx"
        onnx.utils.extract_model(
            str(source), str(reference_path), ["input_ids"], [BERT_OUTPUT]
        )
        reference = onnxruntime.InferenceSession(
            str(reference_path), options, providers=["CPUExecutionProvider"]
        )
        for text in sample_texts:
            phones = phonemize(text)
            ids = [0, *(vocab[char] for char in phones if char in vocab), 0]
            if len(ids) > SEQUENCE_LENGTH:
                raise ValueError(f"Sample has {len(ids)} phonemes, exceeds the 512-token window")

            original = reference.run(None, {"input_ids": np.asarray([ids], dtype=np.int64)})[0]
            print(f"ORT reference output shape={original.shape}")
            padded_ids = np.zeros((1, SEQUENCE_LENGTH), dtype=np.int32)
            padded_ids[0, : len(ids)] = ids
            bias = np.full((1, 1, 1, SEQUENCE_LENGTH), -10000.0, dtype=np.float32)
            bias[..., : len(ids)] = 0.0
            candidate = padded.run(
                None, {"input_ids": padded_ids, ATTENTION_BIAS: bias}
            )[0][:, : len(ids), :]
            print(f"masked output shape={candidate.shape}")
            max_error = float(np.max(np.abs(original - candidate)))
            mean_error = float(np.mean(np.abs(original - candidate)))
            print(f"mask parity tokens={len(ids)} max_abs={max_error:.8g} mean_abs={mean_error:.8g}")
            if not np.allclose(original, candidate, atol=2e-4, rtol=2e-4):
                raise RuntimeError(f"Masked BERT output differs from dynamic reference for {text!r}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("assets", type=Path, help="Contains tokenizer.json for phoneme IDs")
    parser.add_argument("output", type=Path)
    parser.add_argument("--soc", choices=("rk3576", "rk3588"), default="rk3576")
    args = parser.parse_args()
    if sha256(args.source) != SOURCE_SHA256:
        raise ValueError(f"Unexpected source ONNX SHA-256: {sha256(args.source)}")
    args.output.mkdir(parents=True, exist_ok=True)

    rknn_path = args.output / "kokoro-bert-512.rknn"
    npu_path = args.output / "kokoro-bert-512.onnx"
    cpu_path = args.output / "kokoro-cpu.onnx"
    extract_cpu_remainder(args.source, cpu_path)
    with tempfile.TemporaryDirectory(prefix="kokoro-npu-") as directory:
        masked_path = Path(directory) / "kokoro-bert-padded.onnx"
        make_masked_source(args.source, masked_path)
        onnx.utils.extract_model(
            str(masked_path), str(npu_path), ["input_ids", ATTENTION_BIAS], [BERT_OUTPUT]
        )
        graph = onnx.load(npu_path)
        graph.graph.input[0].type.tensor_type.elem_type = TensorProto.INT32
        set_shape(graph.graph.input[0], [1, SEQUENCE_LENGTH])
        set_shape(graph.graph.input[1], [1, 1, 1, SEQUENCE_LENGTH])
        graph = onnx.shape_inference.infer_shapes(graph)
        set_shape(graph.graph.output[0], [1, SEQUENCE_LENGTH, 512])
        # No BERT op uses an opset-20 schema change; Toolkit 2.3.2 caps ONNX at 19.
        for opset in graph.opset_import:
            if opset.domain == "":
                if opset.version != 20:
                    raise RuntimeError(f"Expected BERT opset 20, got {opset.version}")
                opset.version = 19
        onnx.checker.check_model(graph)
        onnx.save(graph, npu_path)
        print(
            "NPU boundary:",
            [(value.name, [d.dim_value or d.dim_param or "?" for d in value.type.tensor_type.shape.dim])
             for value in graph.graph.input],
            "->",
            [(value.name, [d.dim_value or d.dim_param or "?" for d in value.type.tensor_type.shape.dim])
             for value in graph.graph.output],
        )
        verify_attention_mask(args.source, npu_path, args.assets)

        # Toolkit 2.3.2 still reads the removed protobuf descriptor ``label``.
        if not hasattr(ModelProto.DESCRIPTOR.fields[0], "label"):
            helper.strip_doc_string = lambda proto: proto
        converter = RKNN(verbose=False)
        try:
            config = {"target_platform": args.soc}
            if args.soc == "rk3576":
                config["quantized_dtype"] = "w16a16i"
            if converter.config(**config) != 0:
                raise RuntimeError("RKNN config failed")
            if converter.load_onnx(
                model=str(npu_path),
                inputs=["input_ids", ATTENTION_BIAS],
                input_size_list=[[1, SEQUENCE_LENGTH], [1, 1, 1, SEQUENCE_LENGTH]],
            ) != 0:
                raise RuntimeError("RKNN could not load the fixed-window Kokoro BERT graph")
            if converter.build(do_quantization=False) != 0:
                raise RuntimeError("RKNN failed to compile the Kokoro BERT graph")
            if converter.export_rknn(str(rknn_path)) != 0:
                raise RuntimeError("RKNN failed to export the Kokoro BERT graph")
        finally:
            converter.release()
    print(f"Exported {rknn_path} and {cpu_path}")


if __name__ == "__main__":
    main()
