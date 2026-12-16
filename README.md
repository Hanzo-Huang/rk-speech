# RK Speech

Offline text-to-speech and speech recognition for Rockchip RK3576. Start a Docker container, then generate speech or transcribe a WAV in your browser or through the REST API. Each ARM64 image bundles one model, its runtime, and the web interface. Inference uses the NPU and works offline after the image is pulled.

[Quick start](#quick-start) · [Models](#models) · [API](#api) · [Build and publish](#build-and-publish)

## Quick start

Use an RK3576 board with 64-bit Linux, a working Rockchip NPU driver, and Docker.

> **Pre-release.** The GHCR commands below use the planned `hanzo-huang/rk-speech` namespace. For the first release, use the image reference printed by GitHub Actions after publication. You can also [build Piper locally](#build-locally) today.

Run Piper Amy on a Seeed reComputer RK3576 devkit.

```sh
sudo docker run -d --name rk-tts --restart unless-stopped --privileged \
  --device /dev/dri/card2 --device /dev/dri/renderD130:/dev/dri/renderD129 \
  -v /proc/device-tree/compatible:/proc/device-tree/compatible:ro \
  -p 8080:8080 ghcr.io/hanzo-huang/rk-speech/piper:rk3576-en-us
```

Open `http://<board-ip>:8080`, enter some text, and play or download the generated WAV. For speech recognition, use `ghcr.io/hanzo-huang/rk-speech/whisper-base:rk3576`, change the container name to `rk-stt`, and map `8081:8080` to run both services on one board. Open `http://<board-ip>:8081` and upload a WAV.

The service has no authentication. Use a trusted LAN or bind the published port to localhost with `-p 127.0.0.1:8080:8080`.

<details>
<summary>NPU device setup and startup troubleshooting</summary>

The command uses the device paths observed on the test devkit. On another board, find the NPU card and render node.

```sh
for device in /sys/class/drm/card[0-9]* /sys/class/drm/renderD*; do
  case "$(readlink "$device/device/driver")" in
    */RKNPU) printf '/dev/dri/%s\n' "${device##*/}" ;;
  esac
done
```

Substitute the host paths in the two `--device` arguments. Keep `/dev/dri/renderD129` as the container-side render path. The tested setup used `--privileged` and the read-only device-tree mount for RKNN initialization.

Run `curl -fsS http://localhost:8080/healthz` on the board to check readiness. If the container exits during startup, use `sudo docker logs rk-tts` to see the error.

</details>

## Models

Add the image suffix to `ghcr.io/<owner>/<repository>/` after publication. **Public source** describes where Actions downloads the weights. **Build only** means the workflow skips publication for that model.

| Image suffix | Language or voice | NPU stage | Release setting |
| --- | --- | --- | --- |
| `piper:rk3576-en-us` | US English · Amy | Decoder | Public source |
| `piper:rk3576-zh-cn` | Mandarin · Huayan | Decoder | Public source |
| `kokoro-heart:rk3576` | US English · Heart | ALBERT text encoder | Public source |
| `kokoro-zh-xiaobei:rk3576` | Mandarin · Xiaobei | ALBERT text encoder | Build only · public source |
| `kokoro-convonly-heart-fast:rk3576` | US English · Heart | Final waveform convolutions | Build only · public source · experimental |
| `matcha-ljspeech:rk3576` | US English · LJSpeech | HiFi-GAN vocoder | Public source |
| `mms-tts-eng:rk3576` | English | Encoder and decoder | Build only · public source |
| `mms-tts-spa:rk3576` | Spanish | Decoder | Build only · public source · experimental |
| `mms-tts-fra:rk3576` | French | Decoder | Build only · public source · experimental |
| `mms-tts-nan:rk3576` | Min Nan, romanized | Decoder | Build only · public source · experimental |
| `whisper-base:rk3576` | English or Mandarin · up to 20 s | Encoder and decoder | Public source |
| `zipformer-bilingual:rk3576` | English and Mandarin · up to 60 s | Encoder, decoder and joiner | Public source |
| `sensevoice-small:rk3576` | English or Mandarin · up to 20 s | Encoder | Build only · public source |

Piper’s short tags select the default voice for a locale. To pin a specific voice, use its full tag, such as `piper:rk3576-en-us-amy-medium`. Piper images share runtime layers, so Docker can reuse them when you pull another voice.

The [model family folders](src/rk_speech/families/) contain one TOML file per tested variant. All 34 bundles in the [Piper model repository](https://huggingface.co/HanzoHuang/Piper-RKNN2) passed offline speech smoke tests. Select additional variants by model ID in a local or manual CI build. Some variants remain build-only pending license review. See [Piper validation](src/rk_speech/families/piper/validation.md).

<details>
<summary>What we tested on RK3576</summary>

Offline inference checks used a Seeed reComputer RK3576 devkit with RKNN runtime 2.3.2. The assembled Xiaobei image generated a Mandarin WAV through the offline API. The test ran from the exported image filesystem in RAM because the board’s disk was full. SenseVoice board tests covered English and Mandarin. Piper, Matcha and Kokoro use CPU ONNX Runtime for some stages.

MMS Spanish uses a CPU ONNX encoder and an RKNN decoder. Short and longer Spanish prompts generated intelligible speech in offline API tests on the devkit. French and Min Nan hybrid bundles passed startup, web, voice listing and speech smoke checks on the board. Their native-speaker listening quality remains unverified. Min Nan requires romanized text with tone marks. [MMS validation](src/rk_speech/families/mms/validation.md)

Kokoro Heart Fast moved the final waveform convolutions to the NPU. On the same two English prompts, its median generation times were **5.72 s for 4.0 s of audio** and **7.41 s for 5.2 s of audio**. Kokoro Heart took 11.40 s and 15.79 s for those prompts, generating 4.0 s and 5.6 s of audio. Each median uses three runs after warmup. Heart Fast’s CPU prefix uses six ONNX Runtime threads. The original Heart CPU session uses two. Whisper recovered the words in all six Heart Fast benchmark clips. Very short prompts can return HTTP 422 when they fall below the supported duration profile. [RKVoice Stream ConvOnly backend](https://github.com/suharvest/rkvoice-stream/blob/2a30410f73aa7faf53e70abdc9f36624d19c18fe/docs/kokoro-convonly.md)

</details>

## API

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

## Build and publish

### Build locally

On a Linux ARM64 Docker builder, run this from the repository root.

```sh
docker buildx build --platform linux/arm64 --load \
  --build-arg SPEECH_ENGINE=piper --build-arg MODEL_ID=en_US-amy-medium \
  -t rk-speech/piper:rk3576-en-us .
```

Use the Quick start command with `rk-speech/piper:rk3576-en-us` as the image. To list the build arguments for other models, run `PYTHONPATH=src python3 -m rk_speech.build list` with Python 3.11 or later. Each line is `SPEECH_ENGINE/MODEL_ID`. For private sources, export a Hugging Face read token as `HF_TOKEN` and add `--secret id=hf_token,env=HF_TOKEN` to the build. The token is used during the build only.

### Publish with GitHub Actions

1. On the default branch, open **Actions → Build RK Speech images → Run workflow**. Enter a model ID such as `en_US-amy-medium` or use `piper/en_US-amy-medium` to select it by engine. Leave the input blank for a batch.
2. To include private-source models in a batch or in a release, add the `HF_TOKEN` repository secret and enable **Include private**. Only select models whose weights you can redistribute in a container.
3. Enable **Publish** to push eligible images to GHCR. Set the packages intended for anonymous pulls to public in GitHub Packages. The job summary prints a Docker command for each published image.
4. Verify an anonymous pull and run the printed command on an RK3576 before announcing the release.

Pull requests and pushes to `main` build public-source variants selected for batch CI. Variants marked `manual_only` require an explicit ID. The workflow checks the bundled RKNN graphs, runtime imports, API schema, and shared layers within each build group. [Build workflow](.github/workflows/build.yml)

### Model sources and conversion

Each family has a repository under Hugging Face **Models** with a README and folders for its variants. Docker downloads the selected folder’s files from a pinned model repository revision and checks their SHA-256 hashes. Each repository includes upstream license notices.

| Family | Hugging Face model repository |
| --- | --- |
| Piper | [Piper-RKNN2](https://huggingface.co/HanzoHuang/Piper-RKNN2) |
| MMS-TTS | [MMS-TTS-RKNN2](https://huggingface.co/HanzoHuang/MMS-TTS-RKNN2) |
| Whisper | [Whisper-RKNN2](https://huggingface.co/HanzoHuang/Whisper-RKNN2) |
| Zipformer | [Zipformer-RKNN2](https://huggingface.co/HanzoHuang/Zipformer-RKNN2) |
| Matcha | [Matcha-TTS-RKNN2](https://huggingface.co/HanzoHuang/Matcha-TTS-RKNN2) |
| SenseVoice | [SenseVoice-RKNN2](https://huggingface.co/HanzoHuang/SenseVoice-RKNN2) |
| Kokoro and Heart Fast | [Kokoro-RKNN2](https://huggingface.co/HanzoHuang/Kokoro-RKNN2) |

The MMS-TTS repository contains English, Spanish, French and Min Nan bundles. Failed French and Spanish all-RKNN conversions are preserved in its archive and excluded from builds. [Upstream MMS](https://huggingface.co/facebook/mms-tts) lists over 1,100 languages, each with a separate checkpoint. This project covers only the four listed above. MMS remains subject to CC BY-NC 4.0 noncommercial terms.

Piper bundles each selected voice’s model card. Amy references the Mimic 3 dataset, and Huayan lists its dataset license as unknown. MMS-TTS uses CC BY-NC 4.0 weights. Review the terms of each model and voice before releasing an image. [Piper source and license](https://github.com/OHF-Voice/piper1-gpl/tree/v1.3.0) · [MMS-TTS model card](https://huggingface.co/facebook/mms-tts) · [SenseVoice model terms](https://huggingface.co/FunAudioLLM/SenseVoiceSmall)

### Project layout

Each family has one place for its runtime and its configuration. Piper is a small example.

```text
src/rk_speech/
├── app.py, transcriptions.py, web/     Shared API and browser interface
├── build/                             Docker and CI tooling
└── families/piper/
    ├── backend.py                     Inference code shared by Piper voices
    ├── requirements.txt               Piper dependencies
    ├── family.toml                     Model repository and shared settings
    └── variants/
        ├── en_US-amy-medium.toml       Hugging Face path, language, file hashes
        └── zh_CN-huayan-medium.toml
```

To add a voice, language, or size, copy a nearby file in the family's `variants/` folder. The filename gives the model ID. Set the Hugging Face revision and path, language details, and artifact hashes. [Piper Amy example](src/rk_speech/families/piper/variants/en_US-amy-medium.toml)

Docker includes the selected backend and one model bundle. Model-specific graph settings and tokenizer data travel with the weights on Hugging Face. See [AGENTS.md](AGENTS.md) for adding a family and validating a model on the board.
