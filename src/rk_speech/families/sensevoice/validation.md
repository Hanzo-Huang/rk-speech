# RK3588 validation

SenseVoice Small, `rk3588/small/multilingual`, revision `9c0ef5251aaa8f28c0d845131403776d42375b43`.

- Package: `rk_speech.verify --soc rk3588 --engine sensevoice --model small` passed in an offline container with the staged runtime and files.
- Hardware: RK3588 devkit, RKNN runtime and compiler 2.3.2. Startup, web root, health, models and transcription API passed. The upstream Model Zoo English and Mandarin WAVs produced meaningful transcripts. A 21 second WAV returned 422 against the 20 second limit. The encoder ran on the NPU; feature extraction and CTC decoding ran on CPU.
- Registry: inventory and SHA-256 verified at the revision above. Image publication remains disabled under the FunASR model license.

Hardware checks used the existing RK3588 container with candidate files mounted. A freshly built image still needs its registry check.
