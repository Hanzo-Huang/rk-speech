#!/usr/bin/env python3
"""Convert a fixed-shape (1,344,560) SenseVoice encoder ONNX graph."""
import argparse
import hashlib
from importlib.metadata import version
from pathlib import Path

from rknn.api import RKNN
import onnx.helper
from onnx.onnx_ml_pb2 import ModelProto

SOURCE_SHA256 = "ebfdbe962ce2fc5707821792cce39251e210bbf45c7482f3151765ae2da33df9"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("encoder_onnx", type=Path,
                        help="Fixed-shape encoder ONNX, including folded speech_lengths")
    parser.add_argument("output_rknn", type=Path)
    parser.add_argument("--soc", choices=("rk3576", "rk3588"), default="rk3576")
    args = parser.parse_args()
    if version("rknn-toolkit2") != "2.3.2":
        parser.error("Use RKNN Toolkit2 2.3.2")
    if not args.encoder_onnx.is_file():
        parser.error(f"ONNX input does not exist: {args.encoder_onnx}")
    if sha256(args.encoder_onnx) != SOURCE_SHA256:
        parser.error("ONNX input does not match the reviewed SenseVoice source digest")
    rknn = RKNN(verbose=False)
    try:
        # Toolkit 2.3.2 calls ONNX's legacy descriptor.label API. Protobuf 7
        # removed it; stripping optional docstrings is not needed for export.
        if not hasattr(ModelProto.DESCRIPTOR.fields[0], "label"):
            onnx.helper.strip_doc_string = lambda proto: proto
        # Toolkit 2.3.x names its float16 weight/activation mode ``w16a16i``.
        # Older scripts used ``fp16``, which was rejected by Toolkit 2.3.2.
        if rknn.config(target_platform=args.soc, quantized_dtype="w16a16i") != 0:
            raise RuntimeError("RKNN config failed")
        if rknn.load_onnx(model=str(args.encoder_onnx)) != 0:
            raise RuntimeError("RKNN ONNX import failed")
        if rknn.build(do_quantization=False) != 0:
            raise RuntimeError("RKNN fp16 build failed")
        args.output_rknn.parent.mkdir(parents=True, exist_ok=True)
        if rknn.export_rknn(str(args.output_rknn)) != 0:
            raise RuntimeError("RKNN export failed")
    finally:
        rknn.release()


if __name__ == "__main__":
    main()
