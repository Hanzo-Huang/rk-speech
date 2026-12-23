# SenseVoice-RKNN2 for Rockchip RK3576 and RK3588

Runtime bundles for RK Speech, an offline ARM64 Docker service with a browser interface and REST API. The bundles use Rockchip RKNN Runtime 2.3.2.

## Available variants

| Model | Build selector | Tested languages | SoC | Files |
| --- | --- | --- | --- | --- |
| SenseVoice Small | `sensevoice/small` | en, zh | RK3576 | [Runtime directory](./tree/main/rk3576/small/multilingual) |
| SenseVoice Small | `sensevoice/small` | en, zh | RK3588 | [Runtime directory](./tree/main/rk3588/small/multilingual) |

## Run on Rockchip

Use the RK Speech Docker build with the engine and model ID shown above. The build downloads the files from this repository and checks their SHA-256 hashes. Use the board's RKNPU devices and Rockchip driver to run the image. [RK Speech build and hardware guide](https://github.com/Hanzo-Huang/rk-speech#build-and-publish)

## Attribution and licenses

SenseVoice-Small is by FunAudioLLM (Alibaba / ModelScope). These files are modified conversions of [SenseVoice-Small](https://huggingface.co/FunAudioLLM/SenseVoiceSmall/tree/a55fe714873a85f65ef41d6d89072995b95d13b0), using the [lovemefan ONNX export](https://huggingface.co/lovemefan/SenseVoice-onnx/tree/8a5ee5b014950890a07246bc590a4f77b3ef67a4) and sherpa-onnx assets by csukuangfj. The [FunASR Model Open Source License](https://github.com/modelscope/FunASR/blob/main/MODEL_LICENSE) applies and requires source and author attribution.

License texts are included in each runtime directory.
