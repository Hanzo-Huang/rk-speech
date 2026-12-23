# Zipformer-RKNN2 for Rockchip RK3576 and RK3588

Runtime bundles for RK Speech, an offline ARM64 Docker service with a browser interface and REST API. The bundles use Rockchip RKNN Runtime 2.3.2.

## Available variants

| Model | Build selector | Tested languages | SoC | Files |
| --- | --- | --- | --- | --- |
| Zipformer English and Chinese | `zipformer/bilingual` | en, zh | RK3576 | [Runtime directory](./tree/main/rk3576/bilingual/en-zh) |
| Zipformer English and Chinese | `zipformer/bilingual` | en, zh | RK3588 | [Runtime directory](./tree/main/rk3588/bilingual/en-zh) |

## Run on Rockchip

Use the RK Speech Docker build with the engine and model ID shown above. The build downloads the files from this repository and checks their SHA-256 hashes. Use the board's RKNPU devices and Rockchip driver to run the image. [RK Speech build and hardware guide](https://github.com/Hanzo-Huang/rk-speech#build-and-publish)

## Attribution and licenses

The bilingual Zipformer checkpoint is from [k2-fsa](https://huggingface.co/csukuangfj/k2fsa-zipformer-bilingual-zh-en-t/tree/e2382758de9a0219b4efe682b95af30b399db3b8), under Apache 2.0. The graphs are modified exports using [Rockchip Model Zoo](https://github.com/airockchip/rknn_model_zoo/tree/837db8e992815ff8647eadb709f07067f4bc3a71).

License texts are included in each runtime directory.
