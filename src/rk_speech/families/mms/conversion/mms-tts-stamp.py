#!/usr/bin/env python3
"""Stamp provenance into an already compiled local MMS-TTS runtime bundle."""

import argparse
import hashlib
import json
from pathlib import Path

ZOO_REVISION = "837db8e992815ff8647eadb709f07067f4bc3a71"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("runtime", type=Path)
    parser.add_argument("language")
    parser.add_argument("language_name")
    parser.add_argument("source_revision")
    args = parser.parse_args()
    source = args.source.resolve()
    runtime = args.runtime.resolve()
    for name in ("model.safetensors", "config.json", "vocab.json"):
        if not (source / name).is_file():
            raise SystemExit(f"Missing source file: {name}")
    for name in ("encoder.rknn", "decoder.rknn", "vocab.json", "config.json"):
        if not (runtime / name).is_file():
            raise SystemExit(f"Missing compiled runtime file: {name}")
    metadata = json.loads((runtime / "runtime.json").read_text(encoding="utf-8"))
    metadata.update(
        language=args.language,
        language_name=args.language_name,
        source_model=f"facebook/mms-tts-{args.language}",
        source_revision=args.source_revision,
        source_checkpoint_sha256=sha256(source / "model.safetensors"),
        rknn_model_zoo_revision=ZOO_REVISION,
        rknn_toolkit2_version="2.3.2",
        conversion_dtype="fp",
        onnx_opset=17,
        license="cc-by-nc-4.0",
    )
    (runtime / "runtime.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    readme = (
        f"# MMS-TTS {args.language_name} for RK3576\n\n"
        f"Source: [facebook/mms-tts-{args.language}@{args.source_revision}](https://huggingface.co/facebook/mms-tts-{args.language}/tree/{args.source_revision})\n\n"
        "License: CC BY-NC 4.0 (non-commercial use only). Converted using the pinned Rockchip model zoo "
        f"({ZOO_REVISION}) and RKNN Toolkit2 2.3.2; FP32, ONNX opset 17.\n\n"
        "The package contains split 200-token encoder and 400-frame decoder RKNN graphs, the checkpoint's "
        "character vocabulary and runtime metadata. Decoder Gaussian noise is an explicit input for offline inference.\n"
    )
    (runtime / "README.md").write_text(readme, encoding="utf-8")
    for name in ("encoder.rknn", "decoder.rknn", "vocab.json", "runtime.json", "config.json", "README.md"):
        path = runtime / name
        print(f"{sha256(path)}  {path}  {path.stat().st_size}")


if __name__ == "__main__":
    main()
