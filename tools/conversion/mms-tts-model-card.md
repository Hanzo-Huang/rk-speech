---
license: cc-by-nc-4.0
base_model: facebook/mms-tts-eng
language:
  - en
pipeline_tag: text-to-speech
---

# MMS-TTS English for RK3576

Derived from Meta's [MMS-TTS English checkpoint](https://huggingface.co/facebook/mms-tts-eng) under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/).

This conversion uses the [Rockchip model zoo split ONNX graphs and conversion script](https://github.com/airockchip/rknn_model_zoo/tree/837db8e992815ff8647eadb709f07067f4bc3a71/examples/mms_tts). The graph weights are exported with RKNN Toolkit2 2.3.2 for RK3576 using the floating-point configuration. Both stages run through RKNN. Host code reconstructs alignment and supplies Gaussian decoder noise.

The encoder takes 200 tokens. The decoder accepts 400 acoustic frames and produces 16 kHz mono speech. RK Speech trims the output to the predicted duration.
