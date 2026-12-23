# MMS-TTS RK3576 validation

The public [MMS-TTS model repository](https://huggingface.co/HanzoHuang/MMS-TTS-RKNN2) contains tested English, Spanish, French and Min Nan bundles. MMS trains a separate checkpoint per language. The [upstream collection](https://huggingface.co/facebook/mms-tts) has over 1,100 languages.

English passed the earlier all-RKNN test. Spanish uses a CPU ONNX encoder and an RKNN decoder. Its short and longer prompts passed offline speech tests.

French and Min Nan passed offline startup, web root, voice listing and speech API smoke checks on the reComputer RK3576. Both use the CPU ONNX encoder with two threads and the NPU decoder. The tests generated non-silent 16 kHz mono PCM WAVs from these inputs

- French `Bonjour, ceci est un essai de synthèse vocale en français.`
- Min Nan `Lí hó, góa sī Tâi-oân lâng.`

Min Nan uses the checkpoint's Latin orthography with tone marks. Han characters are unsupported. These smoke checks did not include native-speaker listening review or repeated performance benchmarks.

The failed all-RKNN French and Spanish exports remain in the model repository's archive. The hybrid variants use separate paths. All MMS images are build-only because the upstream weights use CC BY-NC 4.0.

## RK3588 validation

[MMS-TTS-RKNN2 at a0f2924](https://huggingface.co/HanzoHuang/MMS-TTS-RKNN2/tree/a0f29242bb224239cf94441c480134c329aa2ad4)
contains the following tested bundles. English uses RKNN for both stages.
Spanish, French and Min Nan use a CPU ONNX encoder and an RKNN decoder.

| Variant | Language | Runtime directory | WAV duration |
| --- | --- | --- | --- |
| `eng` | English | [rk3588/eng/default](https://huggingface.co/HanzoHuang/MMS-TTS-RKNN2/tree/a0f29242bb224239cf94441c480134c329aa2ad4/rk3588/eng/default) | 1.392 s |
| `spa` | Spanish | [rk3588/spa/hybrid-v1](https://huggingface.co/HanzoHuang/MMS-TTS-RKNN2/tree/a0f29242bb224239cf94441c480134c329aa2ad4/rk3588/spa/hybrid-v1) | 5.056 s |
| `fra` | French | [rk3588/fra/hybrid-v1](https://huggingface.co/HanzoHuang/MMS-TTS-RKNN2/tree/a0f29242bb224239cf94441c480134c329aa2ad4/rk3588/fra/hybrid-v1) | 4.352 s |
| `nan` | Min Nan | [rk3588/nan/hybrid-v1](https://huggingface.co/HanzoHuang/MMS-TTS-RKNN2/tree/a0f29242bb224239cf94441c480134c329aa2ad4/rk3588/nan/hybrid-v1) | 2.288 s |

- Package: `rk_speech.verify --soc rk3588 --engine mms-tts` passed for each
  staged package with its model ID.
- Hardware: offline containers passed startup, web root, voice listing and
  speech API checks on the reComputer RK3588. Each generated non-silent 16 kHz
  mono PCM. Inputs over 99 characters and speeds below 0.5 returned 422.
- Registry: the published model inventory and every SHA-256 were verified at
  the revision above.
  MMS remains build only under CC BY-NC 4.0. No GHCR image was published.

Prompts: English `The quick brown fox jumps over the lazy dog.`; Spanish
`Hola, bienvenidos al sistema de síntesis de voz sin conexión.`; French
`Bonjour, bienvenue dans le système de synthèse vocale hors ligne.`; Min Nan
`Lí hó, huan-gêng lâi iōng lí-gí hap-seng ê im-li̍k.`

Min Nan accepts the checkpoint's Latin orthography and tone marks; Han
characters are unsupported. Native speaker quality remains unverified for
Spanish, French and Min Nan. Only these four of the
[1,107 upstream languages](https://huggingface.co/facebook/mms-tts) are
converted for RK3588. No performance benchmark was run.
