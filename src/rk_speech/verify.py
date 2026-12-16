"""Verify an installed RK Speech image without initializing the NPU."""
import argparse
import ctypes
from importlib import import_module
from pathlib import Path

from .app import WEB, app
from .metadata import engine_factory, packaged_model


def check(engine: str, model: str, root: Path):
    entry = packaged_model(root)
    assert entry["id"] == model and entry["engine"] == engine
    assert {path.name for path in root.iterdir() if path.is_dir()} == {model}
    paths = [root / model / name for name in entry["files"]]
    assert all(path.stat().st_size > 0 for path in paths)
    graphs = [path for path in paths if path.suffix == ".rknn"]
    assert graphs, f"{engine} has no NPU graph"
    for graph in graphs:
        with graph.open("rb") as stream:
            assert stream.read(4) == b"RKNN", f"Invalid RKNN header in {graph}"
    ctypes.CDLL("librknnrt.so")
    import_module("rknnlite.api")
    engine_factory(engine)

    api = app.openapi()["paths"]
    if entry.get("task") == "stt":
        assert (WEB / "transcribe.html").is_file()
        assert "multipart/form-data" in api["/v1/audio/transcriptions"]["post"]["requestBody"]["content"]
    else:
        assert (WEB / "index.html").is_file()
        assert "audio/wav" in api["/v1/audio/speech"]["post"]["responses"]["200"]["content"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--root", type=Path, default=Path("/app/models"))
    args = parser.parse_args()
    check(args.engine, args.model, args.root)


if __name__ == "__main__":
    main()
