#!/usr/bin/env python3
"""Stage the pinned upstream Kokoro ConvOnly release and verify every file.

The release contains the compiled FP16 graphs and their conversion receipts.
Run on Seeed-Dev with huggingface_hub installed. The image build extracts its
CPU prefix from the pinned generator using build_support/prepare.py.
"""
import argparse
import hashlib
import json
import shutil
from pathlib import Path

from huggingface_hub import hf_hub_download

REPO = "harvestsu/seeed-local-voice-rk-artifacts"
REVISION = "3f8d58c8446ec4b18891624ad4ae4ce75e0f3d3e"
MANIFESTS = {
    "rk3576": "24244b7054bc3626fc22f4ee9bc013ef63aaa5cf409675cafbc10e1c53957ed9",
    "rk3588": "83733c717e0ce5b76ac1295e4827cf3ad2e111955259e9d670897e100fabeb6e",
}


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            result.update(chunk)
    return result.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--soc", choices=MANIFESTS, required=True)
    parser.add_argument("output", type=Path, help="Empty directory for the verified bundle")
    args = parser.parse_args()
    if args.output.exists() and any(args.output.iterdir()):
        parser.error("output must be empty")
    args.output.mkdir(parents=True, exist_ok=True)
    prefix = f"{args.soc}/kokoro-convonly-v1_0"

    def fetch(name):
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError(f"Invalid bundle path: {name}")
        source = Path(hf_hub_download(REPO, f"{prefix}/{name}", revision=REVISION))
        return source, args.output / relative

    source, target = fetch("convonly.manifest.json")
    if digest(source) != MANIFESTS[args.soc]:
        raise ValueError("Unexpected upstream manifest")
    manifest = json.loads(source.read_text())
    if manifest["platform"] != args.soc or manifest["schema"] != "kokoro.convonly.bundle.v1":
        raise ValueError("Unexpected bundle identity")
    shutil.copyfile(source, target)
    for row in manifest["files"]:
        source, target = fetch(row["path"])
        if source.stat().st_size != row["size"] or digest(source) != row["sha256"]:
            raise ValueError(f"Upstream file mismatch: {row['path']}")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)


if __name__ == "__main__":
    main()
