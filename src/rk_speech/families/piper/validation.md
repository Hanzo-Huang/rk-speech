# Piper RK3576 validation

The [Piper model repository](https://huggingface.co/HanzoHuang/Piper-RKNN2) contains the 34 RK3576 bundles from the original [Piper bucket](https://huggingface.co/buckets/HanzoHuang/piper-voices-rknn-bucket). These cover English, Spanish, French and Mandarin. The upstream Piper collection has additional languages and voices that were not present as RK3576 bundles in that bucket.

Amy and Huayan passed earlier board tests. The other 32 bundles passed an offline inference smoke test on the reComputer RK3576 devkit with Piper 1.3.0 and RKNN 2.3.2. The CPU ran the ONNX encoder with two threads and the NPU ran the decoder.

The test generated mono PCM16 WAVs from a native-language sentence for each bundle and checked duration and signal level. All nine multispeaker bundles also passed with speaker ID 1. Other speaker IDs are available from the upstream configuration and have not been individually tested. The smoke test did not include a full listening evaluation or a repeated performance benchmark.

The 32 additional variants use `manual_only = true`. Select an ID from `PYTHONPATH=src python3 -m rk_speech.build list` for a local build or an explicit GitHub Actions build. Cori, Kristin, LJ Speech and MLS have clear public-domain or CC BY source notices and were trained from scratch. Other additional variants use `publish = false` pending review of their terms. Retain the model cards and attribution when releasing an image. The Jenny voice requires attribution as described in its [license](https://huggingface.co/HanzoHuang/Piper-RKNN2/blob/main/en/en_GB/jenny_dioco/medium/LICENSE).

## RK3588

Amy medium and Huayan medium passed offline package verification, startup, health, browser, models, voices and speech API checks on the reComputer RK3588 devkit with RKNN 2.3.2. Native-language prompts generated non-silent 22050 Hz mono PCM16 WAVs of 2.670 and 2.902 seconds. Both accepted the 2000-character boundary and rejected 2001 characters with HTTP 422. The CPU encoder uses two threads and the NPU runs the decoder. No repeated performance benchmark or full listening evaluation was performed. The remaining 32 Piper variants have only been tested on RK3576. See [model validation](../../../../docs/models.md) for other families.

The board uses card1 and renderD129. Docker requires systempaths=unconfined with the privileged run command and a read-only device-tree compatible mount.

## Published image checks on 2026-12-23

[Release run](https://github.com/Hanzo-Huang/rk-speech/actions/runs/51221609242) published the following RK3588 images after offline package checks. Both shipped images passed offline startup, web, API and native-language speech tests on the RK3588. No application or model directory was mounted for these tests.

| Tag under ghcr.io/hanzo-huang/rk-speech/piper | Manifest SHA-256 |
| --- | --- |
| rk3588-en-us | af623d674219ab6edb7b3f6bc674a3827b06ff51c8d1026b64cfab3d54105625 |
| rk3588-zh-cn | df709dc4f03cc76805aeba3fd431097e75f34a390b9a0a9678017f3a7b188a57 |

Initial direct downloads encountered CDN EOF errors. A later complete fresh anonymous download succeeded directly on the RK3588 into an isolated directory, without a proxy or Docker layer cache. Every config and layer blob passed its manifest SHA-256 and size checks for both tags. Shared layers were downloaded once and verified against both manifests. Earlier archive transfer was used for the first shipped-image inference checks.

Fresh anonymous pulls of the RK3576 Amy and Huayan images also passed offline startup, web and speech checks.

Final shipped-image checks generated a full 96-character English sentence with 155136 frames and a 21-character Mandarin sentence with 90624 frames, both at 22050 Hz with nonzero RMS. Both passed package verification and returned HTTP 200 for health, web, models and voices. Temporary test containers were removed.

The fresh OCI downloads were imported and run by exact manifest digest with networking disabled. Both passed health, browser root, models, voices and speech API checks. English and Mandarin generated 1.602 and 2.647 seconds of mono 22050 Hz WAV audio. RKNN logs confirmed RK3588 and runtime 2.3.2. Temporary test containers were removed.
