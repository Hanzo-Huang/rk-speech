"""Audio uploads and model dispatch for transcription images."""
import asyncio
import logging

from fastapi import APIRouter, HTTPException, Request
from starlette.datastructures import UploadFile

from .engines.common import InvalidSpeechInput

router = APIRouter()
LOG = logging.getLogger(__name__)

UPLOAD_SCHEMA = {
    "requestBody": {
        "required": True,
        "content": {
            "multipart/form-data": {
                "schema": {
                    "type": "object",
                    "required": ["file", "model"],
                    "properties": {
                        "file": {"type": "string", "format": "binary"},
                        "model": {"type": "string"},
                        "language": {"type": "string"},
                    },
                }
            }
        },
    }
}


class UploadTooLarge(HTTPException):
    def __init__(self):
        super().__init__(413, "The audio upload exceeds this model's size limit.")


@router.post("/v1/audio/transcriptions", openapi_extra=UPLOAD_SCHEMA)
async def transcribe(request: Request):
    state = request.app.state
    entry = state.entry
    if entry.get("task", "tts") != "stt":
        raise HTTPException(404, "This image serves text-to-speech.")
    if request.headers.get("content-type", "").split(";", 1)[0] != "multipart/form-data":
        raise HTTPException(415, "Upload a WAV using multipart/form-data.")

    limit = entry["max_seconds"] * 48000 * 4 + 64 * 1024
    received = 0

    async def receive():
        nonlocal received
        message = await request.receive()
        received += len(message.get("body", b""))
        if received > limit:
            raise UploadTooLarge()
        return message

    # Check the total before parsing so a rejected request cannot fill the spool.
    body = bytearray()
    while True:
        message = await receive()
        if message["type"] != "http.request":
            raise HTTPException(400, "The upload was interrupted.")
        body.extend(message.get("body", b""))
        if not message.get("more_body", False):
            break

    async def buffered_body():
        return {"type": "http.request", "body": bytes(body), "more_body": False}

    async with Request(request.scope, buffered_body).form(max_files=1, max_fields=2, max_part_size=1024) as form:
        if form.get("model") != entry["model"]:
            raise HTTPException(422, f'Use model "{entry["model"]}".')
        language = form.get("language") or None
        if language is not None and language not in entry["languages"]:
            raise HTTPException(422, "Unsupported transcription language.")
        file = form.get("file")
        if not isinstance(file, UploadFile):
            raise HTTPException(422, "A WAV file is required.")
        data = await file.read()

    from .engines.audio import read_audio

    def infer():
        return state.voice.transcribe(read_audio(data, entry["max_seconds"]), language)

    try:
        text = await asyncio.get_running_loop().run_in_executor(state.worker, infer)
    except InvalidSpeechInput as error:
        raise HTTPException(422, str(error)) from error
    except Exception as error:
        LOG.exception("Transcription failed for %s", entry["model"])
        raise HTTPException(500, "Transcription failed. Check the container logs.") from error
    return {"text": text}
