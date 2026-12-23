#!/usr/bin/env python3
"""Export a staged Facebook MMS-TTS VITS checkpoint and compile split RKNN graphs.

Run on Seeed-Dev. This reuses the pinned RKNN model-zoo VITS exporter and converter;
it does not download source weights or modify the checked-in model-zoo checkout.
"""

import argparse
import hashlib
import json
import math
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


ZOO_REVISION = "837db8e992815ff8647eadb709f07067f4bc3a71"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run(command, **kwargs):
    print("+", " ".join(map(str, command)), flush=True)
    subprocess.run(list(map(str, command)), check=True, **kwargs)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Local Hugging Face snapshot directory")
    parser.add_argument("language", help="ISO 639-3 locale code, such as fra or spa")
    parser.add_argument("language_name", help="Human readable language name")
    parser.add_argument("sample_text", help="A short sample in the target language")
    parser.add_argument("destination", type=Path, help="Output runtime directory")
    parser.add_argument("export_python", type=Path, help="Python with Transformers and PyTorch")
    parser.add_argument("toolkit_python", type=Path, help="Python with RKNN Toolkit2 2.3.2")
    parser.add_argument("model_zoo", type=Path, help="Pinned rknn_model_zoo checkout")
    parser.add_argument("--max-length", type=int, default=200)
    parser.add_argument("--soc", choices=("rk3576", "rk3588"), default="rk3576")
    parser.add_argument("--source-revision", required=True, help="Pinned source repository revision")
    parser.add_argument("--export-only", action="store_true", help="Export and validate ONNX contracts without compiling RKNN")
    parser.add_argument(
        "--encoder-backend", choices=("rknn", "onnx-cpu"), default="rknn",
        help="Use the CPU ONNX encoder when RKNN duration predictions fail validation",
    )
    parser.add_argument(
        "--reuse-decoder", type=Path,
        help="Reuse a validated existing decoder.rknn instead of recompiling it",
    )
    args = parser.parse_args()

    source = args.source.expanduser().resolve()
    destination = args.destination.expanduser().resolve()
    zoo = args.model_zoo.expanduser().resolve()
    # Preserve virtual environment symlinks; resolving them selects the base Python.
    export_python = args.export_python.expanduser().absolute()
    toolkit_python = args.toolkit_python.expanduser().absolute()
    if not source.is_dir() or not all((source / f).is_file() for f in ("config.json", "vocab.json", "model.safetensors")):
        raise SystemExit("Source must be a complete local MMS VITS snapshot with config.json, vocab.json, and model.safetensors")
    if args.max_length != 200:
        raise SystemExit("The pinned split decoder converter is fixed to 200 tokens and 400 frames")
    if subprocess.check_output(["git", "-C", str(zoo), "rev-parse", "HEAD"], text=True).strip() != ZOO_REVISION:
        raise SystemExit(f"Use rknn_model_zoo revision {ZOO_REVISION}")
    toolkit_version = subprocess.check_output(
        [str(toolkit_python), "-c", "from importlib.metadata import version; print(version('rknn-toolkit2'))"],
        text=True,
    ).strip()
    if toolkit_version != "2.3.2":
        raise SystemExit(f"Expected rknn-toolkit2 2.3.2, got {toolkit_version}")

    config = json.loads((source / "config.json").read_text(encoding="utf-8"))
    if int(config.get("sampling_rate", 0)) != 16000 or math.prod(config.get("upsample_rates", [])) != 256:
        raise SystemExit("This RKNN MMS runtime contract requires 16 kHz audio and a 256-sample hop")
    vocab = json.loads((source / "vocab.json").read_text(encoding="utf-8"))
    if not isinstance(vocab, dict) or any(len(token) != 1 or not isinstance(index, int) for token, index in vocab.items()):
        raise SystemExit("Expected the MMS character vocab.json mapping one Unicode character per integer token ID")
    if 0 not in vocab.values() or int(config.get("vocab_size", -1)) < max(vocab.values()) + 1:
        raise SystemExit("Checkpoint vocabulary and VITS config disagree")

    export_source = zoo / "examples/mms_tts/python/export_onnx.py"
    converter = zoo / "examples/mms_tts/python/convert.py"
    modified_vits = zoo / "examples/mms_tts/python/modeling_vits_for_export_onnx.py"
    exporter_text = export_source.read_text(encoding="utf-8")
    converter_text = converter.read_text(encoding="utf-8")
    target_override = "        op_target = {'7398-rs':'cpu', '5773-rs':'cpu'}\n        rknn.config(target_platform=platform, op_target=op_target)"
    if target_override not in converter_text:
        raise SystemExit("Pinned model-zoo converter no longer has the expected encoder target override")
    # Toolkit 2.3.2 rejects the example's stale SoC keys for op_target.
    converter_text = converter_text.replace(target_override, "        rknn.config(target_platform=platform)")
    expected_model = 'setup_model("facebook/mms-tts-eng")'
    expected_text = 'text = "some example text in the English language"'
    if expected_model not in exporter_text or expected_text not in exporter_text:
        raise SystemExit("Pinned model-zoo exporter no longer matches the expected MMS export template")
    exporter_text = exporter_text.replace(expected_model, f"setup_model({json.dumps(str(source))})")
    exporter_text = exporter_text.replace(expected_text, f"text = {json.dumps(args.sample_text, ensure_ascii=False)}")
    random_noise = "    randn_like_latents = torch.randn(input_ids.size(0), 2, input_ids.size(1))"
    if random_noise not in exporter_text:
        raise SystemExit("Pinned exporter no longer has the expected fixed duration-noise generation")
    exporter_text = exporter_text.replace(
        random_noise,
        "    torch.manual_seed(42)\n" + random_noise,
    )
    exporter_text = exporter_text.replace(
        "from transformers import VitsModel, AutoTokenizer",
        "from transformers import AutoTokenizer\nfrom transformers.models.vits.modeling_vits import VitsModel",
    )
    exporter_text = exporter_text.replace("opset_version=12)", "opset_version=17, dynamo=False)")
    exporter_text = exporter_text.replace('mms_tts_eng_encoder_{}', f"mms_tts_{args.language}_encoder_{{}}")
    exporter_text = exporter_text.replace('mms_tts_eng_decoder_{}', f"mms_tts_{args.language}_decoder_{{}}")

    with tempfile.TemporaryDirectory(prefix=f"mms-{args.language}-") as temp:
        temp_root = Path(temp)
        export_dir = temp_root / "python"
        model_dir = temp_root / "model"
        export_dir.mkdir()
        model_dir.mkdir()
        exporter = export_dir / "export_onnx.py"
        exporter.write_text(exporter_text, encoding="utf-8")
        local_converter = export_dir / "convert_rk3576.py"
        local_converter.write_text(converter_text, encoding="utf-8")
        patch_decoder = export_dir / "patch_decoder_noise.py"
        patch_decoder.write_text(
            "import onnx, sys\n"
            "from onnx import helper, TensorProto\n"
            "path=sys.argv[1]; model=onnx.load(path)\n"
            "model=onnx.shape_inference.infer_shapes(model)\n"
            "matches=[n for n in model.graph.node if n.op_type in ('RandomNormalLike','RandomNormal')]\n"
            "if len(matches) != 1: raise SystemExit(f'Expected one decoder random node; got {[(n.op_type,list(n.output)) for n in matches]}')\n"
            "node=matches[0]; old=node.output[0]\n"
            "value=next((v for v in [*model.graph.value_info,*model.graph.output] if v.name == old),None)\n"
            "shape=[d.dim_value for d in value.type.tensor_type.shape.dim] if value else []\n"
            "if shape != [1,192,400]: raise SystemExit(f'Expected decoder random shape [1,192,400], got {shape}')\n"
            "model.graph.node.remove(node)\n"
            "for consumer in model.graph.node:\n"
            " for i,name in enumerate(consumer.input):\n"
            "  if name == old: consumer.input[i]='780'\n"
            "if any(i.name == '780' for i in model.graph.input): raise SystemExit('noise input already exists')\n"
            "model.graph.input.append(helper.make_tensor_value_info('780', TensorProto.FLOAT, [1,192,400]))\n"
            "onnx.checker.check_model(model); onnx.save(model,path)\n",
            encoding="utf-8",
        )
        validate_contract = export_dir / "validate_contract.py"
        validate_contract.write_text(
            "import onnx, sys\n"
            "def tensors(path):\n"
            " m=onnx.load(path); result={}\n"
            " for t in m.graph.input:\n"
            "  tt=t.type.tensor_type; shape=[d.dim_value for d in tt.shape.dim]; result[t.name]=(shape,tt.elem_type)\n"
            " return result\n"
            "encoder,decoder=sys.argv[1:3]\n"
            "e=tensors(encoder); d=tensors(decoder)\n"
            "expected_e={'input_ids':([1,200],7),'attention_mask':([1,200],7)}\n"
            "expected_d={'attn':([1,1,400,200],1),'output_padding_mask':([1,1,400],1),'prior_means':([1,200,192],1),'prior_log_variances':([1,200,192],1),'780':([1,192,400],1)}\n"
            "if e != expected_e: raise SystemExit(f'encoder contract mismatch: {e}')\n"
            "if d != expected_d: raise SystemExit(f'decoder contract mismatch: {d}')\n"
            "print(f'encoder contract: {e}')\n"
            "print(f'decoder contract: {d}')\n",
            encoding="utf-8",
        )
        (temp_root / "sitecustomize.py").write_text(
            "import transformers.utils.import_utils as _iu\n"
            "_iu._torchvision_available = False\n",
            encoding="utf-8",
        )
        export_env = os.environ.copy()
        export_env["PYTHONPATH"] = str(temp_root) + os.pathsep + export_env.get("PYTHONPATH", "")

        transformers_dir = Path(subprocess.check_output(
            [str(export_python), "-c", "import transformers, pathlib; print(pathlib.Path(transformers.__file__).parent)"],
            text=True,
            env=export_env,
        ).strip())
        isolated_transformers = temp_root / "transformers"

        def link_or_copy(source_path: str, target_path: str) -> str:
            try:
                os.link(source_path, target_path)
            except OSError:
                shutil.copy2(source_path, target_path)
            return target_path

        shutil.copytree(
            transformers_dir,
            isolated_transformers,
            copy_function=link_or_copy,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        isolated_modeling = isolated_transformers / "models/vits/modeling_vits.py"
        isolated_modeling.unlink()
        shutil.copy2(modified_vits, isolated_modeling)
        run([export_python, exporter, "--max_length", args.max_length], cwd=export_dir, env=export_env)

        destination.mkdir(parents=True, exist_ok=True)
        frame_count = 2 * args.max_length
        hop_length = math.prod(config.get("upsample_rates", [8, 8, 2, 2]))
        metadata = {
            "language": args.language,
            "language_name": args.language_name,
            "token_count": args.max_length,
            "frame_count": frame_count,
            "hop_length": hop_length,
            "sample_rate": int(config.get("sampling_rate", 16000)),
            "blank_id": 0,
            "source_model": f"facebook/mms-tts-{args.language}",
            "source_revision": args.source_revision,
            "source_checkpoint_sha256": sha256(source / "model.safetensors"),
            "rknn_model_zoo_revision": ZOO_REVISION,
            "rknn_toolkit2_version": toolkit_version,
            "onnx_opset": 17,
            "encoder_backend": args.encoder_backend,
            "duration_noise_seed": 42,
            "encoder_onnx_sha256": sha256(model_dir / f"mms_tts_{args.language}_encoder_{args.max_length}.onnx"),
        }
        (destination / "vocab.json").write_text(json.dumps(vocab, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (destination / "runtime.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (destination / "config.json").write_bytes((source / "config.json").read_bytes())

        encoder_onnx = model_dir / f"mms_tts_{args.language}_encoder_{args.max_length}.onnx"
        decoder_onnx = model_dir / f"mms_tts_{args.language}_decoder_{args.max_length}.onnx"
        run([export_python, patch_decoder, decoder_onnx], env=export_env)
        run([export_python, validate_contract, encoder_onnx, decoder_onnx], env=export_env)

        if args.export_only:
            onnx_dir = destination / "onnx"
            onnx_dir.mkdir(parents=True, exist_ok=True)
            for graph, model_path in (("encoder", encoder_onnx), ("decoder", decoder_onnx)):
                output = onnx_dir / f"{graph}.onnx"
                shutil.copy2(model_path, output)
                print(f"{sha256(output)}  {output}  {output.stat().st_size}")
            return

        if args.encoder_backend == "onnx-cpu":
            encoder_onnx = model_dir / f"mms_tts_{args.language}_encoder_{args.max_length}.onnx"
            shutil.copy2(encoder_onnx, destination / "encoder.onnx")
        graphs = ("decoder",) if args.encoder_backend == "onnx-cpu" else ("encoder", "decoder")
        for graph in graphs:
            onnx_path = model_dir / f"mms_tts_{args.language}_{graph}_{args.max_length}.onnx"
            if not onnx_path.is_file():
                raise SystemExit(f"Exporter did not produce {onnx_path}")
            output = destination / f"{graph}.rknn"
            if graph == "decoder" and args.reuse_decoder:
                decoder_source = args.reuse_decoder.expanduser().resolve()
                if not decoder_source.is_file():
                    raise SystemExit(f"Cannot find reusable decoder: {decoder_source}")
                shutil.copy2(decoder_source, output)
            else:
                run([toolkit_python, local_converter, onnx_path, args.soc, "fp", output])

    readme = (
        f"# MMS-TTS {args.language_name} for {args.soc.upper()}\n\n"
        f"Source: [facebook/mms-tts-{args.language}@{args.source_revision}](https://huggingface.co/facebook/mms-tts-{args.language}/tree/{args.source_revision})\n"
        "License: CC BY-NC 4.0 (non-commercial use only). Converted from the staged official Transformers checkpoint using the pinned "
        f"Rockchip model zoo exporter ({ZOO_REVISION}) and RKNN Toolkit2 {toolkit_version}; FP32, ONNX opset 17.\n"
        f"Encoder runtime: {args.encoder_backend} with fixed duration-noise seed 42. The RKNN decoder uses the NPU; the CPU ONNX encoder computes duration, alignment, and acoustic statistics.\n"
    )
    (destination / "README.md").write_text(readme, encoding="utf-8")
    runtime_files = (("encoder.onnx", "decoder.rknn", "vocab.json", "runtime.json", "config.json", "README.md")
                     if args.encoder_backend == "onnx-cpu" else
                     ("encoder.rknn", "decoder.rknn", "vocab.json", "runtime.json", "config.json", "README.md"))
    for name in runtime_files:
        path = destination / name
        print(f"{sha256(path)}  {path}  {path.stat().st_size}")


if __name__ == "__main__":
    main()
