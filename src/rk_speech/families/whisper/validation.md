# RK3588 validation

Whisper Base, `rk3588/base/multilingual`, revision `50d4e60419fcfbb512445b7023404e077b1951ea`.

- Package: `rk_speech.verify --soc rk3588 --engine whisper --model base` passed in an offline container with the staged runtime and files.
- Hardware: RK3588 devkit, RKNN runtime and compiler 2.3.2. Startup, web root, health, models and transcription API passed. The upstream Model Zoo English and Mandarin WAVs produced meaningful transcripts. A 21 second WAV returned 422 against the 20 second limit. Encoder and decoder ran on the NPU; feature extraction and decoding logic ran on CPU.
- Registry: inventory and SHA-256 verified at the revision above.

Hardware checks used the existing RK3588 container with candidate files mounted. A freshly built image still needs its registry check.
