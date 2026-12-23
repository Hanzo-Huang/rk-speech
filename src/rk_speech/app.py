"""Local speech UI and REST API for Rockchip NPUs."""
import asyncio
import logging
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from .metadata import open_voice, packaged_model
from .common import InvalidSpeechInput
from .transcriptions import router as transcription_router

WEB = Path(__file__).with_name("web")
LOG = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    directory = Path(os.environ.get("MODEL_DIR", "/app/models"))
    entry = packaged_model(directory)

    # Keep initialization, calls, and release on the same native runtime thread.
    loop = asyncio.get_running_loop()
    with ThreadPoolExecutor(max_workers=1, thread_name_prefix="rknn") as worker:
        voice = await loop.run_in_executor(worker, open_voice, entry["engine"], directory / entry["id"])
        try:
            app.state.entry = entry
            app.state.voice = voice
            app.state.worker = worker
            yield
        finally:
            await loop.run_in_executor(worker, voice.close)


app = FastAPI(
    title="RK Speech", summary="Local speech inference on Rockchip NPUs",
    version="0.1.0", lifespan=lifespan, docs_url=None, redoc_url=None,
)
app.mount("/assets", StaticFiles(directory=WEB), name="assets")
app.include_router(transcription_router)


class SpeechRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model: Annotated[str, StringConstraints(min_length=1, max_length=128)] = "piper"
    input: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    voice: Annotated[str, StringConstraints(min_length=1, max_length=128)]
    speed: float = Field(default=1.0, ge=0.5, le=2.0)
    speaker_id: int | None = Field(default=None, ge=0)
    response_format: Literal["wav"] = "wav"


@app.get("/", include_in_schema=False)
def index():
    page = "transcribe.html" if app.state.entry.get("task") == "stt" else "index.html"
    return FileResponse(WEB / page)


@app.get("/healthz")
def health():
    return {"status": "ok", "platform": app.state.entry.get("platform", "rk3576")}


@app.get("/v1/models")
def models():
    entry = app.state.entry
    model = {"id": entry.get("model", entry["engine"]), "object": "model", "task": entry.get("task", "tts")}
    if model["task"] == "stt":
        model.update(
            languages=entry["languages"], max_seconds=entry["max_seconds"],
            language_selection=entry.get("language_selection", True),
        )
    return {"object": "list", "data": [model]}


@app.get("/v1/audio/voices")
def voices():
    entry = app.state.entry
    if entry.get("task") == "stt":
        raise HTTPException(404, "This image serves transcription.")
    voice = {key: entry[key] for key in ("id", "name", "language", "language_name", "url")}
    voice |= {"sample_rate": app.state.voice.sample_rate, "max_input_length": entry["max_input_length"]}
    if speakers := getattr(app.state.voice, "speakers", None):
        voice["speakers"] = speakers
    return {"model": entry["engine"], "processor": entry.get("processor", "NPU"), "voices": [voice]}


@app.post(
    "/v1/audio/speech",
    response_class=Response,
    responses={200: {"content": {"audio/wav": {"schema": {"type": "string", "format": "binary"}}}},
               404: {"description": "Voice unavailable"},
               500: {"description": "Inference failed"}},
)
async def speech(body: SpeechRequest):
    entry = app.state.entry
    if entry.get("task") == "stt":
        raise HTTPException(404, "This image serves transcription.")
    if body.model != entry["engine"]:
        raise HTTPException(422, "Model unavailable. See GET /v1/models.")
    if body.voice != entry["id"]:
        raise HTTPException(404, "Voice unavailable. See GET /v1/audio/voices.")

    if len(body.input) > entry["max_input_length"]:
        raise HTTPException(422, f'This model accepts up to {entry["max_input_length"]} characters.')

    if body.speaker_id is not None:
        speakers = getattr(app.state.voice, "speakers", None) or []
        if not any(speaker["id"] == body.speaker_id for speaker in speakers):
            raise HTTPException(422, "Speaker unavailable. See GET /v1/audio/voices.")

    try:
        loop = asyncio.get_running_loop()
        args = (body.input, body.speed)
        if body.speaker_id is not None:
            args += (body.speaker_id,)
        wav = await loop.run_in_executor(app.state.worker, app.state.voice.wav, *args)
    except InvalidSpeechInput as error:
        raise HTTPException(422, str(error)) from error
    except Exception as error:
        LOG.exception("Speech inference failed for %s/%s", body.model, body.voice)
        raise HTTPException(500, "Speech generation failed. Check the container logs.") from error
    return Response(wav, media_type="audio/wav", headers={"Cache-Control": "no-store"})
