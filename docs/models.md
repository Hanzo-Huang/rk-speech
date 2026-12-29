# Models and validation

Add a published image suffix to `ghcr.io/<owner>/<repository>/`. **Public source** describes where Actions downloads the weights. **Build only** means no public GHCR tag exists. `publish = true` makes a variant eligible for publication; it does not release every SoC target automatically.

| Image suffix | Language or voice | NPU stage | Release setting |
| --- | --- | --- | --- |
| `piper:rk3588-en-us` | US English · Amy | Decoder | Public source |
| `piper:rk3588-zh-cn` | Mandarin · Huayan | Decoder | Public source |
| `piper:rk3576-en-us` | US English · Amy | Decoder | Public source |
| `piper:rk3576-zh-cn` | Mandarin · Huayan | Decoder | Public source |
| `kokoro-heart:rk3588` | US English · Heart | ALBERT text encoder | Published · public source |
| `kokoro-zh-xiaobei:rk3588` | Mandarin · Xiaobei | ALBERT text encoder | Published · Apache-2.0 |
| `kokoro-convonly-heart-fast:rk3588` | US English · Heart | Final waveform convolutions | Build only · experimental |
| `matcha-ljspeech:rk3588` | US English · LJSpeech | HiFi-GAN vocoder | Published · public source |
| `mms-tts-eng:rk3588` | English | Encoder and decoder | Build only · noncommercial |
| `mms-tts-spa:rk3588` | Spanish | Decoder | Build only · experimental |
| `mms-tts-fra:rk3588` | French | Decoder | Build only · experimental |
| `mms-tts-nan:rk3588` | Min Nan, romanized | Decoder | Build only · experimental |
| `whisper-base:rk3588` | English or Mandarin · up to 20 s | Encoder and decoder | Published · public source |
| `zipformer-bilingual:rk3588` | English and Mandarin · up to 60 s | Encoder, decoder and joiner | Published · public source |
| `sensevoice-small:rk3588` | English or Mandarin · up to 20 s | Encoder | Build only · public source |
| `kokoro-heart:rk3576` | US English · Heart | ALBERT text encoder | Public source |
| — (not published) | Mandarin · Xiaobei | ALBERT text encoder | Build only · manual selection |
| `kokoro-convonly-heart-fast:rk3576` | US English · Heart | Final waveform convolutions | Build only · public source · experimental |
| `matcha-ljspeech:rk3576` | US English · LJSpeech | HiFi-GAN vocoder | Public source |
| `mms-tts-eng:rk3576` | English | Encoder and decoder | Build only · public source |
| `mms-tts-spa:rk3576` | Spanish | Decoder | Build only · public source · experimental |
| `mms-tts-fra:rk3576` | French | Decoder | Build only · public source · experimental |
| `mms-tts-nan:rk3576` | Min Nan, romanized | Decoder | Build only · public source · experimental |
| `whisper-base:rk3576` | English or Mandarin · up to 20 s | Encoder and decoder | Public source |
| `zipformer-bilingual:rk3576` | English and Mandarin · up to 60 s | Encoder, decoder and joiner | Public source |
| `sensevoice-small:rk3576` | English or Mandarin · up to 20 s | Encoder | Build only · public source |

Piper’s short tags select the default voice for a locale. To pin a specific voice, use its full tag, such as `piper:rk3576-en-us-amy-medium`. Piper images share runtime layers, so Docker can reuse them when you pull another voice.

The [model family folders](../src/rk_speech/families/) contain one TOML file per tested variant. All 34 bundles in the [Piper model repository](https://huggingface.co/HanzoHuang/Piper-RKNN2) passed offline speech smoke tests. Select additional variants by model ID in a local or manual CI build. Some variants remain build-only pending license review. See [Piper validation](../src/rk_speech/families/piper/validation.md).

<details>
<summary>What we tested on RK3576</summary>

Offline inference checks used a Seeed reComputer RK3576 devkit with RKNN runtime 2.3.2. The assembled Xiaobei image generated a Mandarin WAV through the offline API. The test ran from the exported image filesystem in RAM because the board’s disk was full. SenseVoice board tests covered English and Mandarin. Piper, Matcha and Kokoro use CPU ONNX Runtime for some stages.

MMS Spanish uses a CPU ONNX encoder and an RKNN decoder. Short and longer Spanish prompts generated intelligible speech in offline API tests on the devkit. French and Min Nan hybrid bundles passed startup, web, voice listing and speech smoke checks on the board. Their native-speaker listening quality remains unverified. Min Nan requires romanized text with tone marks. [MMS validation](../src/rk_speech/families/mms/validation.md)

Kokoro Heart Fast moved the final waveform convolutions to the NPU. On the same two English prompts, its median generation times were **5.72 s for 4.0 s of audio** and **7.41 s for 5.2 s of audio**. Kokoro Heart took 11.40 s and 15.79 s for those prompts, generating 4.0 s and 5.6 s of audio. Each median uses three runs after warmup. Heart Fast’s CPU prefix uses six ONNX Runtime threads. The original Heart CPU session uses two. Whisper recovered the words in all six Heart Fast benchmark clips. Very short prompts can return HTTP 422 when they fall below the supported duration profile. [RKVoice Stream ConvOnly backend](https://github.com/suharvest/rkvoice-stream/blob/2a30410f73aa7faf53e70abdc9f36624d19c18fe/docs/kokoro-convonly.md)

</details>

## Model sources

Each family has a repository under Hugging Face **Models** with a README and folders for its variants. Docker downloads the selected folder’s files from a pinned model repository revision and checks their SHA-256 hashes. Each repository includes upstream license notices.

| Family | Hugging Face model repository |
| --- | --- |
| Piper | [Piper-RKNN2](https://huggingface.co/HanzoHuang/Piper-RKNN2) |
| MMS-TTS | [MMS-TTS-RKNN2](https://huggingface.co/HanzoHuang/MMS-TTS-RKNN2) |
| Whisper | [Whisper-RKNN2](https://huggingface.co/HanzoHuang/Whisper-RKNN2) |
| Zipformer | [Zipformer-RKNN2](https://huggingface.co/HanzoHuang/Zipformer-RKNN2) |
| Matcha | [Matcha-TTS-RKNN2](https://huggingface.co/HanzoHuang/Matcha-TTS-RKNN2) |
| SenseVoice | [SenseVoice-RKNN2](https://huggingface.co/HanzoHuang/SenseVoice-RKNN2) |
| Kokoro and Heart Fast | [Kokoro-RKNN2](https://huggingface.co/HanzoHuang/Kokoro-RKNN2) |

The MMS-TTS repository contains English, Spanish, French and Min Nan bundles. Failed French and Spanish all-RKNN conversions are preserved in its archive and excluded from builds. [Upstream MMS](https://huggingface.co/facebook/mms-tts) lists over 1,100 languages, each with a separate checkpoint. This project covers only the four listed above. MMS remains subject to CC BY-NC 4.0 noncommercial terms.

Piper bundles each selected voice’s model card. Amy references the Mimic 3 dataset, and Huayan lists its dataset license as unknown. MMS-TTS uses CC BY-NC 4.0 weights. The official [SenseVoiceSmall license clarification](https://github.com/QwenAudio/SenseVoice/blob/995f3f014d60436dd3f0272b1cad4daa6a46d35c/MODEL_LICENSE.md) permits commercial use and distribution of converted model weights with source and author attribution and the SenseVoiceSmall name retained. The SenseVoice tokenizer and auxiliary assets match a pinned repository whose MIT metadata has no accompanying license file; their redistribution terms remain unresolved. [Piper source and license](https://github.com/OHF-Voice/piper1-gpl/tree/v1.3.0) · [MMS-TTS model card](https://huggingface.co/facebook/mms-tts) · [SenseVoiceSmall model card](https://huggingface.co/FunAudioLLM/SenseVoiceSmall)

Registry checks on 2026-12-23 confirmed anonymous pulls and hardware inference for RK3576 Piper Amy, Piper Huayan, Whisper Base, Matcha LJSpeech and Zipformer bilingual. Kokoro Heart also passed a fresh anonymous pull, offline package checks, startup, web and API checks, and English speech generation on RK3576. Its 320-character boundary generated speech and its 321-character input was rejected against the documented 320-character limit.

Kokoro Heart tested manifest SHA-256 is `245e679a17ee95f247e887c562e24e39badef81dcef33f09400c939ae11aff50`. Its smoke test generated non-silent 24 kHz mono PCM16 speech. This checks operation and audio format without a full listening evaluation or performance benchmark.

## RK3588 validation

The 13 RK3588 variants in the table above, including Piper Amy and Huayan, passed offline package and inference checks with staged runtime files on the reComputer RK3588. TTS tests generated non-silent WAVs and checked input limits. STT tests transcribed English and Mandarin and checked duration limits. Published image checks are recorded separately in each family's validation notes. MMS-TTS remains subject to CC BY-NC 4.0 terms.
