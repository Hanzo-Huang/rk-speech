# SenseVoice conversion

Use RKNN Toolkit2 2.3.2 on Linux. The converter accepts the reviewed
fixed-shape ONNX file and checks its SHA-256 before building.

The tested input is `sensevoice-scaled.onnx` in
`Seeed-Dev:~/hanzos_workspace/rk-speech/`. Its SHA-256 is
`ebfdbe9622fc5707821792cce39251e210bbf45c7482f3151765ae2da33df9`.
Keep the ONNX outside Git. With that staged input, run the following from a
fresh output directory on the conversion host, using the toolkit environment.

```bash
python /path/to/sensevoice.py \
  ~/hanzos_workspace/rk-speech/sensevoice-scaled.onnx \
  sense-voice-encoder.rk3588.fp16-scaled.rknn --soc rk3588
```

Use `--soc rk3576` and the corresponding filename for RK3576.

## Source and graph changes

The upstream export is [sense-voice-encoder.onnx](https://huggingface.co/lovemefan/SenseVoice-onnx/resolve/8a5ee5b014950890a07246bc590a4f77b3ef67a4/sense-voice-encoder.onnx)
at revision `8a5ee5b014950890a07246bc590a4f77b3ef67a4`, with SHA-256
`b1145eb7e9d2dbb9005fc99ed0313efebfadffea4aee1f4fa68b69a359126227`.
The [SenseVoice Small checkpoint](https://huggingface.co/FunAudioLLM/SenseVoiceSmall/tree/a55fe714873a85f65ef41d6d89072995b95d13b0)
is subject to the FunASR Model Open Source License.

Comparison with the staged input shows that the speech input has shape
`[1, 344, 560]`, and `speech_lengths` is a constant `[344]`. In encoder
48, the final feed-forward weight and bias are divided by eight. A division
by eight is inserted before the corresponding normalization and residual
addition. The graph nodes and initializers can be reconstructed from the
pinned upstream export with these changes. The original shape annotations
have not been reproduced byte-for-byte, so use the staged file with the
digest above for the tested conversion.
