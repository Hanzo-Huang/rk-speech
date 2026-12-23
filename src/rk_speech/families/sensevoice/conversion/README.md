# SenseVoice conversion

Use RKNN Toolkit2 2.3.2 on Linux. Keep ONNX and RKNN files outside Git.

## Prepare the encoder

Download [sense-voice-encoder.onnx](https://huggingface.co/lovemefan/SenseVoice-onnx/resolve/8a5ee5b014950890a07246bc590a4f77b3ef67a4/sense-voice-encoder.onnx)
at revision `8a5ee5b014950890a07246bc590a4f77b3ef67a4`, SHA-256
`b1145eb7e9d2dbb9005fc99ed0313efebfadffea4aee1f4fa68b69a359126227`.
The [SenseVoice Small checkpoint](https://huggingface.co/FunAudioLLM/SenseVoiceSmall/tree/a55fe714873a85f65ef41d6d89072995b95d13b0)
is subject to the FunASR Model Open Source License.

Use ONNX 1.18.0, NumPy 1.26.4 and protobuf 4.25.4 for preparation:

```bash
python prepare_sensevoice.py source-sense-voice-encoder.onnx prepared.onnx
python sensevoice.py prepared.onnx sense-voice-encoder.rk3588.fp16-scaled.rknn --soc rk3588
```

Use `--soc rk3576` and the corresponding filename for RK3576. The preparation
script checks the upstream hash, fixes the speech input at `[1, 344, 560]`,
folds `speech_lengths` to `[344]`, divides encoder 48's final feed-forward
weight and bias by eight, and inserts a division by eight before normalization
and residual addition. It checks the resulting graph and inferred shapes.

The original tested `sensevoice-scaled.onnx` remains accepted with SHA-256
`ebfdbe962ce2fc5707821792cce39251e210bbf45c7482f3151765ae2da33df9`. The prepared file has different intermediate shape annotations
and therefore different file bytes. Its complete model, excluding
`graph.value_info`, matches the tested model exactly (SHA-256
`8a6e03b5e065d15e6a6da761931622d7cfb45bbd9c3786430132265f63fecab1`). Prepared shape annotations are checked separately
(SHA-256 `810d26698890d613cc1e0139dd633bedb8a9e61bd6e21fc1c9ebfadae836d6fc`); the converter accepts only this combination
or the original tested file. The exported output contract is preserved.

On Seeed-Dev, the prepared file had SHA-256
`14ae45e6d72b4f0c20e6279bf90c720d387aedd2e559ed6c6290e844eece5899`.
Toolkit2 2.3.2 produced an RK3588 graph with SHA-256
`4857d11963587835078309a07a2b96edcb845773b3519184ca2dc19b0bf4fc7e`.
An offline RK3588 smoke check passed startup, web root, health, model listing,
English and Mandarin transcription, and rejection of a 21 second input.
The compiled graph was used only for this check; the published variant retains
its original graph.
