# Speech API

Run the examples on the board, or replace `localhost` with its IP address.

**Generate a WAV with Piper Amy** on port 8080.

```sh
curl --fail-with-body http://localhost:8080/v1/audio/speech \
  -H 'Content-Type: application/json' \
  -d '{"model":"piper","voice":"en_US-amy-medium","input":"Hello from Rockchip."}' \
  --output speech.wav
```

Use `GET /v1/audio/voices` on a TTS container to find its model name, case-sensitive voice ID, sample rate, and text limit. WAV is the default response. The API accepts `speed` from `0.5` to `2.0`. Model-specific duration limits still apply.

Multispeaker Piper bundles also return a `speakers` list. Set `speaker_id` to one of its IDs in the speech request, or select a speaker in the browser.

**Transcribe a WAV with Whisper Base** on port 8081.

```sh
curl --fail-with-body http://localhost:8081/v1/audio/transcriptions \
  -F file=@speech.wav -F model=whisper-base -F language=en
```

The response has a `text` field. Upload a mono or stereo 16-bit PCM WAV sampled at 8–48 kHz. Whisper defaults to `en` and also accepts `zh`. Zipformer accepts both languages in the same audio. SenseVoice defaults to automatic detection and accepts language hints `en` and `zh`.

Every image provides `GET /healthz`, `GET /v1/models`, and `GET /openapi.json` on the same port as the web interface.
