"""Convert HiFi-GAN v3 to the fixed-window RKNN vocoder for Matcha."""
import argparse
import hashlib
from pathlib import Path

import onnx
from rknn.api import RKNN

HIFIGAN_SHA256 = "75acd8ff2291683c2febd72c54016841107e2e8bb794d838f083744d2bb38fe1"

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("source", type=Path)
parser.add_argument("target", type=Path)
parser.add_argument("--soc", choices=("rk3576", "rk3588"), default="rk3576")
args = parser.parse_args()
source, target = args.source, args.target
with source.open("rb") as stream:
    digest = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(chunk)
    if digest.hexdigest() != HIFIGAN_SHA256:
        raise ValueError("Unexpected HiFi-GAN v3 checkpoint")
graph = onnx.load(source).graph
model = RKNN()
try:
    if model.config(target_platform=args.soc) != 0:
        raise RuntimeError("Could not configure the RKNN target")
    if model.load_onnx(model=str(source), inputs=[graph.input[0].name],
                       input_size_list=[[1, 80, 256]]) != 0:
        raise RuntimeError("Could not load the HiFi-GAN ONNX graph")
    if model.build(do_quantization=False) != 0:
        raise RuntimeError("Could not build the HiFi-GAN RKNN graph")
    if model.export_rknn(str(target)) != 0:
        raise RuntimeError("Could not export the HiFi-GAN RKNN graph")
finally:
    model.release()
