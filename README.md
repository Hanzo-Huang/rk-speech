# RK Speech

Run text-to-speech or speech recognition offline on a Rockchip RK3576. Each Linux ARM64 Docker image bundles one model, a browser interface, and a REST API.

[Model coverage](docs/models.md) · [API examples](docs/api.md) · [Editing and releasing](docs/development.md)

## Run from GitHub Container Registry

Run Piper Amy on the Seeed reComputer RK3576 devkit. Docker pulls the image on first run. Package visibility controls whether users need to sign in.

```sh
sudo docker run -d --name rk-tts --restart unless-stopped --privileged \
  --device /dev/dri/card2 --device /dev/dri/renderD130:/dev/dri/renderD129 \
  -v /proc/device-tree/compatible:/proc/device-tree/compatible:ro \
  -p 8080:8080 ghcr.io/hanzo-huang/rk-speech/piper:rk3576-en-us
```

Open `http://<board-ip>:8080` to generate a WAV. Check readiness with `curl -fsS http://localhost:8080/healthz` on the board. The service has no authentication. Use a trusted network or bind the published port to localhost with `-p 127.0.0.1:8080:8080`.

For speech recognition, use `ghcr.io/hanzo-huang/rk-speech/whisper-base:rk3576` with `--name rk-stt` and `-p 8081:8080`.

## Build from source

Use a Linux ARM64 machine with Docker Buildx. If you build on another machine, transfer the image to the RK3576 with `docker save` and `docker load`.

From the checkout, build the default English voice. The build downloads public, pinned model files from Hugging Face.

```sh
docker buildx build --platform linux/arm64 --load -t rk-speech/piper:amy .
```

Use `rk-speech/piper:amy` as the image in the run command above.

## Build another model

Use Python 3.11 or later. The image command resolves the model's backend and RKNN version, builds it, and checks the installed files and API schema in an offline container.

```sh
PYTHONPATH=src python3 -m rk_speech.build list
PYTHONPATH=src python3 -m rk_speech.build image whisper/base --tag rk-speech/whisper:base
```

Run Whisper with the same Docker device arguments. Use `--name rk-stt`, `-p 8081:8080`, and `rk-speech/whisper:base`, then open `http://<board-ip>:8081` to transcribe a WAV.

## Build and publish

Use the [GitHub Actions instructions](docs/development.md#github-actions) to build a model remotely or publish eligible images to GHCR.

## Troubleshooting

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
