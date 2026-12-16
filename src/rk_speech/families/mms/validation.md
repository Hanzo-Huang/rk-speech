# MMS-TTS RK3576 validation

The private [MMS-TTS model repository](https://huggingface.co/HanzoHuang/MMS-TTS-RKNN2) contains tested English, Spanish, French and Min Nan bundles. MMS trains a separate checkpoint per language. The [upstream collection](https://huggingface.co/facebook/mms-tts) has over 1,100 languages.

English passed the earlier all-RKNN test. Spanish uses a CPU ONNX encoder and an RKNN decoder. Its short and longer prompts passed offline speech tests.

French and Min Nan passed offline startup, web root, voice listing and speech API smoke checks on the reComputer RK3576. Both use the CPU ONNX encoder with two threads and the NPU decoder. The tests generated non-silent 16 kHz mono PCM WAVs from these inputs

- French `Bonjour, ceci est un essai de synthèse vocale en français.`
- Min Nan `Lí hó, góa sī Tâi-oân lâng.`

Min Nan uses the checkpoint's Latin orthography with tone marks. Han characters are unsupported. These smoke checks did not include native-speaker listening review or repeated performance benchmarks.

The failed all-RKNN French and Spanish exports remain in the model repository's private archive. The hybrid variants use separate paths. All MMS images are build-only because the upstream weights use CC BY-NC 4.0.
