# RK Speech

Run offline TTS and STT on Rockchip RK3576 and RK3588. Each Linux ARM64 Docker image bundles one model, a browser interface, and a REST API.

[Model coverage](docs/models.md) · [API examples](docs/api.md) · [Editing and releasing](docs/development.md)

## Supported models and languages

TTS means text to speech. STT means speech to text. The table lists this project's tested variants and languages. **Published** images are available from GHCR. **Build only** variants require a source build. A dash means the variant has no tested image for that board.

| Model or variant | Task | Tested languages | RK3576 | RK3588 |
| --- | --- | --- | --- | --- |
| Piper · Amy medium | TTS | English (US) | Published | Published |
| Piper · Huayan medium | TTS | Mandarin Chinese | Published | Published |
| Kokoro · Heart | TTS | English (US) | Published | Published |
| Matcha · LJSpeech | TTS | English (US) | Published | Published |
| Whisper · Base | STT | English, Mandarin Chinese · up to 20 s | Published | Published |
| Zipformer · Bilingual | STT | English, Mandarin Chinese · up to 60 s | Published | Published |
| Kokoro · Xiaobei | TTS | Mandarin Chinese | Build only · manual selection | Published |
| Kokoro · Heart Fast | TTS | English (US) | Build only · experimental | Build only · experimental |
| MMS-TTS | TTS | English, Spanish, French, Min Nan (romanized) | Build only¹ | Build only¹ |
| SenseVoice · Small | STT | English, Mandarin Chinese · up to 20 s | Build only | Build only |

¹ MMS Spanish, French and Min Nan are experimental. Their native-speaker listening quality remains unverified.

Use the image suffix below after `ghcr.io/hanzo-huang/rk-speech/` in the matching board's run command.

| Published image tag | RK3576 image suffix | RK3588 image suffix |
| --- | --- | --- |
| Piper Amy | `piper:rk3576-en-us` | `piper:rk3588-en-us` |
| Piper Huayan | `piper:rk3576-zh-cn` | `piper:rk3588-zh-cn` |
| Kokoro Heart | `kokoro-heart:rk3576` | `kokoro-heart:rk3588` |
| Kokoro Xiaobei | — (not published) | `kokoro-zh-xiaobei:rk3588` |
| Matcha LJSpeech | `matcha-ljspeech:rk3576` | `matcha-ljspeech:rk3588` |
| Whisper Base | `whisper-base:rk3576` | `whisper-base:rk3588` |
| Zipformer Bilingual | `zipformer-bilingual:rk3576` | `zipformer-bilingual:rk3588` |

`publish = true` only makes an image eligible for publication. Each SoC tag still needs its own release and test. Only Xiaobei for RK3588 is published; the RK3576 variant remains build-only with manual selection.

Piper also has 32 additional RK3576 voice bundles covering English, Spanish and French. They passed offline speech smoke tests and require explicit model selection for builds. Some have publication disabled pending license review. See [all variants, model sources and validation](docs/models.md) for coverage and terms. The languages above describe this project's tested coverage.

## Run from GitHub Container Registry

Choose the command for your Seeed reComputer devkit. Docker downloads the model and service together on the first run. The examples below use public images. The final line of each run command is the image reference. Docker downloads it automatically. When copying an image from GitHub Packages, copy just the image reference and omit the `docker pull` prefix.

### RK3576 · Text to speech with Piper Amy

```sh
sudo docker run --detach \
  --name rk-tts \
  --restart unless-stopped \
  --privileged \
  --device /dev/dri/card2 \
  --device /dev/dri/renderD130:/dev/dri/renderD129 \
  -v /proc/device-tree/compatible:/proc/device-tree/compatible:ro \
  -p 8080:8080 \
  ghcr.io/hanzo-huang/rk-speech/piper:rk3576-en-us
```

Open `http://<board-ip>:8080` to generate a WAV. Check readiness with `curl -fsS http://localhost:8080/healthz` on the board. The service has no authentication. Use a trusted network or bind the published port to localhost with `-p 127.0.0.1:8080:8080`.

For Mandarin, replace the final tag with `rk3576-zh-cn` to use Huayan.

### RK3576 · TTS with Kokoro Heart

Use port 8081 when another service already uses port 8080.

```sh
sudo docker run --detach \
  --name rk-kokoro \
  --restart unless-stopped \
  --privileged \
  --device /dev/dri/card2 \
  --device /dev/dri/renderD130:/dev/dri/renderD129 \
  -v /proc/device-tree/compatible:/proc/device-tree/compatible:ro \
  -p 8081:8080 \
  ghcr.io/hanzo-huang/rk-speech/kokoro-heart:rk3576
```

Open `http://<board-ip>:8081`. Choose an unused host port and a unique container name when running more than one model.

### RK3576 · Speech recognition with Whisper Base

```sh
sudo docker run --detach \
  --name rk-stt \
  --restart unless-stopped \
  --privileged \
  --device /dev/dri/card2 \
  --device /dev/dri/renderD130:/dev/dri/renderD129 \
  -v /proc/device-tree/compatible:/proc/device-tree/compatible:ro \
  -p 8081:8080 \
  ghcr.io/hanzo-huang/rk-speech/whisper-base:rk3576
```

Open `http://<board-ip>:8081` to transcribe a WAV.

### RK3588 · Text to speech with Piper Amy

```sh
sudo docker run --detach \
  --name rk-tts \
  --restart unless-stopped \
  --privileged \
  --security-opt systempaths=unconfined \
  --device /dev/dri/card1 \
  --device /dev/dri/renderD129 \
  -v /sys/firmware/devicetree/base/compatible:/proc/device-tree/compatible:ro \
  -p 8080:8080 \
  ghcr.io/hanzo-huang/rk-speech/piper:rk3588-en-us
```

Open `http://<board-ip>:8080`. For Mandarin, replace the final tag with `rk3588-zh-cn` to use Huayan. See the supported models table for other RK3588 variants.

The RK3588 Docker configuration needs `systempaths=unconfined` so RKNN can read the board's device tree. These commands grant the container privileged device access. Run images you trust.

## Build from source

Use a Linux ARM64 machine with Docker Buildx. If you build on another machine, transfer the image to your board with `docker save` and `docker load`.

From the checkout, build the default RK3576 English voice. The build downloads public, pinned model files from Hugging Face.

```sh
docker buildx build --platform linux/arm64 --load -t rk-speech/piper:amy .
```

For RK3588, add `--build-arg ROCKCHIP_SOC=rk3588` before the final dot. Use `rk-speech/piper:amy` as the image in the matching board command above.

Build-only variants can be selected explicitly. For example, build MMS French for RK3588 with the command below.

```sh
PYTHONPATH=src python3 -m rk_speech.build image mms-tts/fra --soc rk3588
```

## Build another model

Use Python 3.11 or later. The image command resolves the model's backend and RKNN version, builds it, and checks the installed files and API schema in an offline container.

```sh
PYTHONPATH=src python3 -m rk_speech.build list
PYTHONPATH=src python3 -m rk_speech.build image whisper/base --tag rk-speech/whisper:base
```

Use `rk-speech/whisper:base` as the image in the Whisper run command above.

## Build and publish

Use the [GitHub Actions instructions](docs/development.md#github-actions) to build a model remotely or publish eligible images to GHCR.

## Troubleshooting

- **Docker starts `docker:latest`.** Remove the `docker pull` words from the end of the run command. The image must immediately follow the Docker options. Inspect and remove only the mistaken container before retrying.
- **Image pull denied or tag missing.** Check the [GitHub Packages list](https://github.com/Hanzo-Huang?tab=packages) for the tag and its visibility. You can also build from source.
- **Wrong architecture.** Keep `--platform linux/arm64` on a direct build. Use an ARM64 Linux Docker builder.
- **NPU initialization fails.** Use `sudo docker logs rk-tts` and run the command below to find your board's device paths. Substitute the host paths in the two `--device` arguments. Keep `/dev/dri/renderD129` as the container-side render path.

```sh
for device in /sys/class/drm/card[0-9]* /sys/class/drm/renderD*; do
  case "$(readlink "$device/device/driver")" in
    */RKNPU) printf '/dev/dri/%s\n' "${device##*/}" ;;
  esac
done
```
