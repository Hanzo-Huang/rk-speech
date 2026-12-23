# RK3588 validation

Zipformer bilingual, `rk3588/bilingual/en-zh`, revision `8702d5d5bd3197d10881af2a97a585893f805ed0`.

- Package: `rk_speech.verify --soc rk3588 --engine zipformer --model bilingual` passed in an offline container with the staged runtime and files.
- Hardware: RK3588 devkit, RKNN runtime and compiler 2.3.2. Startup, web root, health, models and transcription API passed. The upstream Model Zoo English and Mandarin WAVs produced meaningful transcripts. A 61 second WAV returned 422 against the 60 second limit. Encoder, decoder and joiner ran on the NPU; feature extraction and transducer logic ran on CPU.
- Registry: inventory and SHA-256 verified at the revision above.

Hardware checks used the existing RK3588 container with candidate files mounted. A freshly built image still needs its registry check.
