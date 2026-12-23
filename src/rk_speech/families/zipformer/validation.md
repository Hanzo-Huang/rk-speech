# RK3588 validation

Zipformer bilingual, `rk3588/bilingual/en-zh`, revision `8702d5d5bd3197d10881af2a97a585893f805ed0`.

- Package: `rk_speech.verify --soc rk3588 --engine zipformer --model bilingual` passed in an offline container with the staged runtime and files.
- Hardware: RK3588 devkit, RKNN runtime and compiler 2.3.2. Startup, web root, health, models and transcription API passed. The upstream Model Zoo English and Mandarin WAVs produced meaningful transcripts. A 61 second WAV returned 422 against the 60 second limit. Encoder, decoder and joiner ran on the NPU; feature extraction and transducer logic ran on CPU.
- Registry: inventory and SHA-256 verified at the revision above.

Hardware checks used the existing RK3588 container with candidate files mounted. The shipped image was then tested as described below.

## Published image

[Release workflow](https://github.com/Hanzo-Huang/rk-speech/actions/runs/51270077590) published `zipformer-bilingual:rk3588`.
Anonymous pull and offline package, startup, web and API checks passed on RK3588.
English and Mandarin produced meaningful transcripts. The 60 second boundary
passed and 61 seconds returned HTTP 422. Invalid model, language and WAV
requests also returned 422. No application or model files were mounted.

Manifest SHA-256 is `92d13163cbae8f538817fd45834f29ccf6f090738afd7d6f026a5d73736f74f2`.
