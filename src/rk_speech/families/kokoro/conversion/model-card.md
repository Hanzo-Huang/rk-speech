---
pipeline_tag: text-to-speech
tags:
- rockchip
- rk3576
- rk3588
- rknn
- rk-speech
language:
- en
- zh
---

# Kokoro-RKNN2 for Rockchip RK3576 and RK3588

Runtime bundles for RK Speech, an offline ARM64 Docker service with a browser interface and REST API. The bundles use Rockchip RKNN Runtime 2.3.2. Some variants also include CPU ONNX stages.

## Available variants

| Model | Build selector | Tested languages | Files |
| --- | --- | --- | --- |
| Kokoro Heart Fast (experimental) | `kokoro-convonly/heart-fast` | English (US) | [Runtime directory](./tree/main/rk3576/en-us/heart-fast/v1.0) |
| Kokoro Heart | `kokoro/heart` | English (US) | [Runtime directory](./tree/main/rk3576/en-us/heart/v1.0) |
| Xiaobei | `kokoro-zh/xiaobei` | Mandarin Chinese | [Runtime directory](./tree/main/rk3576/zh-cn/xiaobei/v1.0) |

## RK3588 variants

| Model | Build selector | Tested language | Files |
| --- | --- | --- | --- |
| Kokoro Heart | `kokoro/heart` | English (US) | [Runtime directory](./tree/main/rk3588/en-us/heart/v1.0) |
| Xiaobei | `kokoro-zh/xiaobei` | Mandarin Chinese | [Runtime directory](./tree/main/rk3588/zh-cn/xiaobei/v1.0) |
| Kokoro Heart Fast (experimental) | `kokoro-convonly/heart-fast` | English (US) | [Runtime directory](./tree/main/rk3588/en-us/heart-fast/v1.0) |

Each variant passed offline package and API smoke checks on the reComputer RK3588. The runtime directories include attribution and conversion details.

Heart Fast is experimental and accepts only its measured duration profiles. Xiaobei is published for RK3588 as `kokoro-zh-xiaobei:rk3588` under the upstream Apache 2.0 license. RK3576 Xiaobei remains build-only with manual selection; `publish = true` makes a model eligible for publication but does not publish every SoC target.

## Published RK3588 image

The [release workflow](https://github.com/Hanzo-Huang/rk-speech/actions/runs/52440587098) published `ghcr.io/hanzo-huang/rk-speech/kokoro-zh-xiaobei:rk3588`, digest `sha256:f0ee9292cdda0a471f193696c932dac3985df5115490fbeca49aecad4a6fd575`. An anonymous pull, package checks and real Mandarin speech test passed on `recomputer-rk3588-devkit`.

## Run on RK3576

Use the RK Speech Docker build with the engine and model ID shown above. The build downloads the files from this repository and checks their SHA-256 hashes. Use the board's RKNPU devices and Rockchip driver to run the image. [RK Speech build and hardware guide](https://github.com/Hanzo-Huang/rk-speech#build-and-publish)

## Source and terms

Each runtime directory contains its upstream attribution or model card. Check those files for the model and voice redistribution terms.

## Attribution and licenses

Kokoro-82M is by hexgrad and is distributed under Apache 2.0. The converted Heart and Xiaobei bundles use the ONNX Community export. The RK3576 graphs are modified exports. The Xiaobei bundle includes the original Apache license, tokenizer and `zf_xiaobei` voice style from the pinned ONNX Community export. See the per-voice notices and [upstream model](https://huggingface.co/hexgrad/Kokoro-82M).

License texts are included in this repository.
