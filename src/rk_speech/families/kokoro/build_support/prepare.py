"""Extract the pinned Kokoro prefix intermediates needed by the native tail."""
import hashlib
import sys
from pathlib import Path

import onnx

SOURCE_SHA = "301fc9d3fa7db258028ce895230b6f1782662bd0bdc8bd7dcdf5a9808bcf193c"
OUT_SHA = "35abb09525507b22ad789f1ab24067a26a074271ea37d90a537f9a15e4e682c3"


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def prepare(directory: Path):
    source = directory / "bundle" / "generator-dynamic-hardened.onnx"
    target = directory / "kokoro-prefix-ort.onnx"
    if sha(source) != SOURCE_SHA:
        raise SystemExit("unexpected Kokoro generator source SHA256")
    styles = [f"/inner/resblocks.{block}/adain{half}.{stage}/fc/Gemm_output_0"
              for block in (3, 4, 5) for stage in range(3) for half in (1, 2)]
    onnx.utils.extract_model(str(source), str(target), ["x", "s", "har"],
                             ["/inner/Add_3_output_0", *styles], check_model=True)
    onnx.checker.check_model(onnx.load(str(target), load_external_data=False))
    if sha(target) != OUT_SHA:
        raise SystemExit("extracted Kokoro prefix SHA256 mismatch")


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
