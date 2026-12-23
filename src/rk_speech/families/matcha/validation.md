# Matcha RK3588 validation

[Matcha-TTS-RKNN2 at b89ea37](https://huggingface.co/HanzoHuang/Matcha-TTS-RKNN2/tree/b89ea37a541c3ba22557859e450b94f3b9f3a021/rk3588/en-us/ljspeech)
contains the LJSpeech English bundle. The acoustic ONNX graph runs on CPU and
the HiFi-GAN vocoder runs on the RK3588 NPU with Toolkit2 2.3.2.

## Checks

- Package: `rk_speech.verify --soc rk3588 --engine matcha --model ljspeech`
  passed on the staged package.
- Hardware: an offline container passed startup, web root, voice listing and
  speech API checks on the reComputer RK3588. The prompt
  `The quick brown fox jumps over the lazy dog. Welcome to offline speech synthesis.`
  produced 6.269 s of non-silent 22.05 kHz mono PCM. Inputs over 320 characters
  and speeds below 0.5 returned 422.
- Registry: the published model inventory and every SHA-256 were verified at
  the revision above.
  No GHCR image was published as part of these checks.

Only the [LJSpeech checkpoint](https://huggingface.co/csukuangfj/matcha-icefall-en_US-ljspeech/tree/121fbd19569d54f22612e53d7c90d7ccc8fc4ba8)
is supported. Other Matcha checkpoints require their own conversion and
validation. No listening evaluation or performance benchmark was run.
