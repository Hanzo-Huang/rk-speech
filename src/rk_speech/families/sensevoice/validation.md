# RK3588 validation

SenseVoice Small, `rk3588/small/multilingual`, revision `9c0ef5251aaa8f28c0d845131403776d42375b43`.

- Package: `rk_speech.verify --soc rk3588 --engine sensevoice --model small` passed in an offline container with the staged runtime and files.
- Hardware: RK3588 devkit, RKNN runtime and compiler 2.3.2. Startup, web root, health, models and transcription API passed. The upstream Model Zoo English and Mandarin WAVs produced meaningful transcripts. A 21 second WAV returned 422 against the 20 second limit. The encoder ran on the NPU; feature extraction and CTC decoding ran on CPU.
- Registry: inventory and SHA-256 verified at the revision above. The [official SenseVoiceSmall license clarification](https://github.com/QwenAudio/SenseVoice/blob/995f3f014d60436dd3f0272b1cad4daa6a46d35c/MODEL_LICENSE.md) permits commercial use and distribution of converted weights when the source and authors are credited and the SenseVoiceSmall name is retained. The ONNX model export and the `am.mvn`, `embedding.npy`, and BPE tokenizer match the pinned [lovemefan repository](https://huggingface.co/lovemefan/SenseVoice-onnx/tree/8a5ee5b014950890a07246bc590a4f77b3ef67a4). Its README declares MIT, but this pinned revision has no license file and its linked GitHub source has no root license or pinned commit. Those three auxiliary files remain uncleared for redistribution; the image has not been published.

Hardware checks used the existing RK3588 container with candidate files mounted. A freshly built image still needs anonymous-pull and board inference checks.
