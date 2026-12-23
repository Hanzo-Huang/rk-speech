# Whisper-RKNN2 for Rockchip RK3576 and RK3588

Runtime bundles for RK Speech, an offline ARM64 Docker service with a browser interface and REST API. The bundles use Rockchip RKNN Runtime 2.3.2.

## Available variants

| Model | Build selector | Tested languages | SoC | Files |
| --- | --- | --- | --- | --- |
| Whisper Base | `whisper/base` | en, zh | RK3576 | [Runtime directory](./tree/main/rk3576/base/multilingual) |
| Whisper Base | `whisper/base` | en, zh | RK3588 | [Runtime directory](./tree/main/rk3588/base/multilingual) |

## Run on Rockchip

Use the RK Speech Docker build with the engine and model ID shown above. The build downloads the files from this repository and checks their SHA-256 hashes. Use the board's RKNPU devices and Rockchip driver to run the image. [RK Speech build and hardware guide](https://github.com/Hanzo-Huang/rk-speech#build-and-publish)

## Attribution and licenses

Whisper Base is by OpenAI under the MIT license. The modified exports use the [Rockchip Model Zoo](https://github.com/airockchip/rknn_model_zoo/tree/837db8e992815ff8647eadb709f07067f4bc3a71) Apache 2.0 export. The original [Whisper project](https://github.com/openai/whisper) and both license notices are included.

License texts are included in each runtime directory.
