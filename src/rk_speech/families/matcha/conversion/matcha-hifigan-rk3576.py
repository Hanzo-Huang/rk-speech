"""Convert HiFi-GAN v3 to the fixed-window RK3576 vocoder for Matcha."""
import hashlib
from pathlib import Path
import sys

import onnx
from rknn.api import RKNN

HIFIGAN_SHA256 = "75acd8ff2291683c2febd72c54016841107e2e8bb794d838f083744d2bb38fe1"

source, target = map(Path, sys.argv[1:])
with source.open("rb") as stream:
    if hashlib.file_digest(stream, "sha256").hexdigest() != HIFIGAN_SHA256:
        raise ValueError("Unexpected HiFi-GAN v3 checkpoint")
graph = onnx.load(source).graph
model = RKNN()
try:
    model.config(target_platform="rk3576")
    if model.load_onnx(model=str(source), inputs=[graph.input[0].name],
                       input_size_list=[[1, 80, 256]]) != 0:
        raise RuntimeError("Could not load the HiFi-GAN ONNX graph")
    if model.build(do_quantization=False) != 0:
        raise RuntimeError("Could not build the HiFi-GAN RKNN graph")
    if model.export_rknn(str(target)) != 0:
        raise RuntimeError("Could not export the HiFi-GAN RKNN graph")
finally:
    model.release()
