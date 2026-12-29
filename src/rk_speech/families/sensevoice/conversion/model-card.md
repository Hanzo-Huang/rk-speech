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

SenseVoiceSmall is by FunAudioLLM / FunASR, Alibaba Group. The encoder is converted from the [lovemefan SenseVoice ONNX export](https://huggingface.co/lovemefan/SenseVoice-onnx/tree/8a5ee5b014950890a07246bc590a4f77b3ef67a4). The packaged `am.mvn`, `embedding.npy`, and BPE tokenizer also match files at that pinned revision. The separate [csukuangfj sherpa-onnx export](https://huggingface.co/csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17/tree/2365baeacb507f821a0c8120fcee3d484dba7a07) was inspected for provenance; it does not contain those three files.

The [FunASR Model Open Source License v1.1](https://github.com/QwenAudio/SenseVoice/blob/995f3f014d60436dd3f0272b1cad4daa6a46d35c/MODEL_LICENSE.md) and its SenseVoiceSmall clarification apply to the converted model weights. The clarification permits commercial use and distribution of converted weights when the source and authors are credited and the SenseVoiceSmall name is retained. It recommends including the clarification with redistributed weights. The pinned `lovemefan` README declares MIT, but that revision has no license file and its linked source repository has no root license or pinned source commit. The tokenizer, `am.mvn`, and `embedding.npy` therefore remain uncleared for redistribution; the model image is not release eligible until those terms are confirmed.

The original FunASR model license text is included in each runtime directory. The official clarification is linked above. Its separate-files caveat still applies to the tokenizer and auxiliary assets.
