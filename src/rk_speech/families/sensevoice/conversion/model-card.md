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

SenseVoiceSmall is by FunAudioLLM / FunASR, Alibaba Group. These files are modified conversions of [SenseVoiceSmall](https://huggingface.co/FunAudioLLM/SenseVoiceSmall/tree/a55fe714873a85f65ef41d6d89072995b95d13b0), using the [lovemefan ONNX export](https://huggingface.co/lovemefan/SenseVoice-onnx/tree/8a5ee5b014950890a07246bc590a4f77b3ef67a4) and sherpa-onnx assets by csukuangfj.

The [FunASR Model Open Source License v1.1](https://github.com/QwenAudio/SenseVoice/blob/995f3f014d60436dd3f0272b1cad4daa6a46d35c/MODEL_LICENSE.md) and its SenseVoiceSmall clarification apply to the converted model weights. The clarification permits commercial use and distribution of converted weights when the source and authors are credited and the SenseVoiceSmall name is retained. It recommends including the clarification with redistributed weights. The encoder export, tokenizer, sherpa-onnx assets, and other bundled files have separate terms and must be reviewed independently.

The original FunASR model license text is included in each runtime directory. The official clarification is linked above.
