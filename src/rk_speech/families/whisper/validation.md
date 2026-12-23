# RK3588 validation

Whisper Base, `rk3588/base/multilingual`, revision `50d4e60419fcfbb512445b7023404e077b1951ea`.

- Package: `rk_speech.verify --soc rk3588 --engine whisper --model base` passed in an offline container with the staged runtime and files.
- Hardware: RK3588 devkit, RKNN runtime and compiler 2.3.2. Startup, web root, health, models and transcription API passed. The upstream Model Zoo English and Mandarin WAVs produced meaningful transcripts. A 21 second WAV returned 422 against the 20 second limit. Encoder and decoder ran on the NPU; feature extraction and decoding logic ran on CPU.
- Registry: inventory and SHA-256 verified at the revision above.

Hardware checks used the existing RK3588 container with candidate files mounted. The shipped image was then tested as described below.

## Published image

[Release workflow](https://github.com/Hanzo-Huang/rk-speech/actions/runs/51270077590) published `whisper-base:rk3588`.
Anonymous pull and offline package, startup, web and API checks passed on RK3588.
English and Mandarin produced meaningful transcripts. The 20 second boundary
passed and 21 seconds returned HTTP 422. Invalid model, language and WAV
requests also returned 422. No application or model files were mounted.

Manifest SHA-256 is `89b96ae9d95f2750ab6df39d570d61b5e44c89376910345587e02a76d86dd39d`.
