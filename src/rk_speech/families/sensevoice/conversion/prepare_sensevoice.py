#!/usr/bin/env python3
"""Rewrite the pinned upstream SenseVoice encoder for RKNN conversion."""
import argparse
from pathlib import Path

import numpy as np
import onnx
from onnx import helper, numpy_helper

from sensevoice_graph import (
    GRAPH_SHA256, PREPARED_SHAPES_SHA256, SOURCE_SHA256,
    graph_sha256, sha256_file, shape_sha256,
)


def prepare(model):
    graph = model.graph
    inputs = {value.name: value for value in graph.input}
    dim = inputs["speech"].type.tensor_type.shape.dim[1]
    dim.ClearField("dim_param")
    dim.dim_value = 344
    del graph.input[1]  # speech_lengths becomes a constant below.
    graph.initializer.append(numpy_helper.from_array(np.array([344], dtype=np.int64), "speech_lengths"))

    initializers = {value.name: value for value in graph.initializer}
    for name in ("model.encoders.48.feed_forward.w_2.bias", "onnx::MatMul_11042"):
        value = initializers[name]
        array = numpy_helper.to_array(value)
        value.raw_data = (array / np.float32(8)).astype("<f4", copy=False).tobytes()
    graph.initializer.append(numpy_helper.from_array(np.array(8, dtype=np.float32), "/encoders.48/scale_K"))

    nodes = {node.name: node for node in graph.node}
    nodes["/encoders.48/Add_1"].input[1] = "/encoders.48/norm2/Cast_scaled"
    norm = nodes["/encoders.48/norm2/LayerNormalization"]
    norm.input[0] = "/encoders.48/norm2/Cast_scaled"
    index = next(i for i, node in enumerate(graph.node) if node.name == norm.name)
    graph.node.insert(index, helper.make_node(
        "Div", ["/encoders.48/norm2/Cast_output_0", "/encoders.48/scale_K"],
        ["/encoders.48/norm2/Cast_scaled"], name="/encoders.48/norm2/ScaleDiv"))
    inferred = onnx.shape_inference.infer_shapes(model, strict_mode=True)
    # Keep the exported output contract; inference specializes its time axis.
    inferred.graph.output[0].CopyFrom(model.graph.output[0])
    return inferred


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_onnx", type=Path)
    parser.add_argument("output_onnx", type=Path)
    args = parser.parse_args()
    if not args.source_onnx.is_file() or sha256_file(args.source_onnx) != SOURCE_SHA256:
        parser.error("Expected the pinned upstream SenseVoice ONNX")
    if args.output_onnx.exists():
        parser.error("Output already exists")
    if onnx.__version__ != "1.18.0":
        parser.error("Use ONNX 1.18.0 for the reviewed shape annotations")
    model = prepare(onnx.load(args.source_onnx, load_external_data=False))
    onnx.checker.check_model(model)
    if graph_sha256(model) != GRAPH_SHA256:
        raise RuntimeError("Prepared graph differs from the tested graph")
    if shape_sha256(model) != PREPARED_SHAPES_SHA256:
        raise RuntimeError("Prepared shape annotations differ from the reviewed annotations")
    onnx.save(model, args.output_onnx)
    print("File SHA-256:", sha256_file(args.output_onnx))


if __name__ == "__main__":
    main()
