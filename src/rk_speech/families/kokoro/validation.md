# Kokoro RK3588 validation

Model repository: [Kokoro-RKNN2 at b90c356](https://huggingface.co/HanzoHuang/Kokoro-RKNN2/tree/b90c356334a1c223be79ef419b86bff92dd168b8).
RKNN Toolkit2 2.3.2 was used for the Rockchip graphs. The Heart and Xiaobei
encoder runs on the NPU and the synthesis graph runs on CPU. Heart Fast uses
the pinned upstream ConvOnly release; its frontend runs on CPU and its prefix
and tail use RKNN graphs.

| Variant | Language | Runtime directory | WAV duration |
| --- | --- | --- | --- |
| Heart | English (US) | [rk3588/en-us/heart/v1.0](https://huggingface.co/HanzoHuang/Kokoro-RKNN2/tree/b90c356334a1c223be79ef419b86bff92dd168b8/rk3588/en-us/heart/v1.0) | 5.750 s |
| Xiaobei | Mandarin Chinese | [rk3588/zh-cn/xiaobei/v1.0](https://huggingface.co/HanzoHuang/Kokoro-RKNN2/tree/b90c356334a1c223be79ef419b86bff92dd168b8/rk3588/zh-cn/xiaobei/v1.0) | 6.400 s |
| Heart Fast | English (US) | [rk3588/en-us/heart-fast/v1.0](https://huggingface.co/HanzoHuang/Kokoro-RKNN2/tree/b90c356334a1c223be79ef419b86bff92dd168b8/rk3588/en-us/heart-fast/v1.0) | 8.000 s |

## Checks

- Package: `rk_speech.verify --soc rk3588` passed for each staged package.
- Hardware: offline containers on the reComputer RK3588 passed startup, web
  root, voice listing and speech API checks. The 24 kHz mono PCM outputs were
  non-silent. Inputs over 320 characters and speeds below 0.5 returned 422.
- Registry: the model repository inventory and every SHA-256 were verified at
  the revision above.
  No GHCR image was published as part of these checks.

Prompts: Heart: `The quick brown fox jumps over the lazy dog. Welcome to offline speech synthesis.`;
Xiaobei: `你好，欢迎使用离线语音合成系统。今天天气很好。`; Heart Fast:
`The quick brown fox jumps over the lazy dog. This is an offline speech synthesis demonstration running on the Rockchip processor.`

Heart Fast is experimental and rejects durations outside its measured profiles,
including very short prompts. Xiaobei is published for RK3588 under the upstream
Apache-2.0 license. The RK3576 Xiaobei variant remains build-only until it gets
its own release and image test.
Other voices in the [pinned ONNX export](https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX/tree/1939ad2a8e416c0acfeecc08a694d14ef25f2231)
are not exposed as RK3588 variants. The remaining exported voice files are
`af`, `af_alloy`, `af_aoede`, `af_bella`, `af_jessica`, `af_kore`,
`af_nicole`, `af_nova`, `af_river`, `af_sarah`, `af_sky`, `am_adam`,
`am_echo`, `am_eric`, `am_fenrir`, `am_liam`, `am_michael`, `am_onyx`,
`am_puck`, `am_santa`, `bf_alice`, `bf_emma`, `bf_isabella`, `bf_lily`,
`bm_daniel`, `bm_fable`, `bm_george`, `bm_lewis`, `ef_dora`, `em_alex`,
`em_santa`, `ff_siwis`, `hf_alpha`, `hf_beta`, `hm_omega`, `hm_psi`,
`if_sara`, `im_nicola`, `jf_alpha`, `jf_gongitsune`, `jf_nezumi`,
`jf_tebukuro`, `jm_kumo`, `pf_dora`, `pm_alex`, `pm_santa`,
`zf_xiaoni`, `zf_xiaoxiao`, `zf_xiaoyi`, `zm_yunjian`, `zm_yunxi`,
`zm_yunxia` and `zm_yunyang`. These smoke checks do not establish
native speaker listening quality or benchmark performance.

## Published RK3588 image

[Release workflow](https://github.com/Hanzo-Huang/rk-speech/actions/runs/51270077590)
published `kokoro-heart:rk3588`. An anonymous ARM64 pull and
`rk_speech.verify --soc rk3588` passed. The shipped image passed startup,
web, health, model, voice and speech API checks on the RK3588 through a
loopback port and with networking disabled. No app or model directories
were mounted. An English sentence generated 5.750 seconds of non-silent
mono PCM at 24000 Hz. Inputs of 321 characters and speeds outside 0.5 to 2.0
returned HTTP 422. No performance or listening benchmark was performed.

Manifest SHA-256 is `ddbab34d6dc5390c82a92e7ab144250910d7bb4f1b4407803d54217294650018`.

## Published RK3588 Xiaobei image

[Release workflow](https://github.com/Hanzo-Huang/rk-speech/actions/runs/52440587098)
published `kokoro-zh-xiaobei:rk3588`. An anonymous pull through a fresh empty
Docker config succeeded; its GHCR digest is
`sha256:f0ee9292cdda0a471f193696c932dac3985df5115490fbeca49aecad4a6fd575`.
The fresh image passed `rk_speech.verify --soc rk3588 --engine kokoro-zh
--model xiaobei`, startup, health, web root, OpenAPI, model listing and voice
listing.

The real speech request used `你好，欢迎使用离线语音合成系统。今天天气很好。`
and returned HTTP 200 with a non-silent 6.400-second, 24 kHz, mono, 16-bit PCM
WAV. A 321-character input, speed 0.49 and speed 2.01 each returned HTTP 422.
The test ran on `recomputer-rk3588-devkit` with `/dev/dri/card1` and
`/dev/dri/renderD129`. RKNN reported runtime 2.3.2, driver 0.9.8 and target
RK3588/RKNPU v2. Port 8080 was occupied by the preserved `one-kvm` service, so
the test used port 8081. Only the Xiaobei test container was removed after the
checks. No performance benchmark was run.
