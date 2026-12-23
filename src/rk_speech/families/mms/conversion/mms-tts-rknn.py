#!/usr/bin/env python3
"""Compile a pinned MMS split ONNX graph for a Rockchip SoC with Toolkit 2.3.2."""

import argparse
import hashlib
from importlib.metadata import version
from pathlib import Path

from rknn.api import RKNN


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--graph", choices=("encoder", "decoder"), required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--soc", choices=("rk3576", "rk3588"), required=True)
    args = parser.parse_args()
    if version("rknn-toolkit2") != "2.3.2" or sha256(args.source) != args.sha256:
        raise SystemExit("Unexpected Toolkit version or source graph SHA-256")
    model = RKNN(verbose=False)
    try:
        if model.config(target_platform=args.soc) != 0:
            raise RuntimeError("Could not configure RKNN")
        options = {}
        if args.graph == "decoder":
            options = {
                "inputs": ["attn", "output_padding_mask", "prior_means", "prior_log_variances", "780"],
                "input_size_list": [[1, 1, 400, 200], [1, 1, 400], [1, 200, 192],
                                    [1, 200, 192], [1, 192, 400]],
            }
        if model.load_onnx(model=str(args.source), **options) != 0:
            raise RuntimeError("Could not load MMS graph")
        if model.build(do_quantization=False) != 0 or model.export_rknn(str(args.output)) != 0:
            raise RuntimeError("Could not compile MMS graph")
    finally:
        model.release()


if __name__ == "__main__":
    main()
