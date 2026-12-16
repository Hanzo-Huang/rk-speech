"""Verify the engine, model files, and API schema of a packaged image."""
import importlib
import ctypes
import json
import os
from pathlib import Path

from rk_speech.app import app

root = Path("/app/models")
catalog = json.loads((root / "catalog.json").read_text())
voice_id = os.environ["VOICE_ID"]
assert len(catalog) == 1 and catalog[0]["id"] == voice_id
engine = os.environ["SPEECH_ENGINE"]
assert catalog[0]["engine"] == engine
graphs = [root / voice_id / name for name in catalog[0]["files"] if name.endswith(".rknn")]
assert graphs, f"{engine} has no NPU graph"
for graph in graphs:
    with graph.open("rb") as stream:
        assert stream.read(4) == b"RKNN", f"Invalid RKNN header in {graph}"
ctypes.CDLL("librknnrt.so")
importlib.import_module("rknnlite.api")
backend = {"mms-tts": "mms", "kokoro-convonly": "kokoro_convonly", "kokoro-zh": "kokoro"}.get(engine, engine)
importlib.import_module(f"rk_speech.engines.{backend}")
assert {path.name for path in root.iterdir() if path.is_dir()} == {voice_id}
for name in catalog[0]["files"]:
    assert (root / voice_id / name).stat().st_size > 0
paths = app.openapi()["paths"]
if catalog[0].get("task") == "stt":
    assert Path("/app/rk_speech/web/transcribe.html").is_file()
    assert "multipart/form-data" in paths["/v1/audio/transcriptions"]["post"]["requestBody"]["content"]
else:
    assert Path("/app/rk_speech/web/index.html").is_file()
    assert "audio/wav" in paths["/v1/audio/speech"]["post"]["responses"]["200"]["content"]
