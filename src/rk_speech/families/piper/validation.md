# Piper RK3576 validation

The [Piper model repository](https://huggingface.co/HanzoHuang/Piper-RKNN2) contains the 34 RK3576 bundles from the original [Piper bucket](https://huggingface.co/buckets/HanzoHuang/piper-voices-rknn-bucket). These cover English, Spanish, French and Mandarin. The upstream Piper collection has additional languages and voices that were not present as RK3576 bundles in that bucket.

Amy and Huayan passed earlier board tests. The other 32 bundles passed an offline inference smoke test on the reComputer RK3576 devkit with Piper 1.3.0 and RKNN 2.3.2. The CPU ran the ONNX encoder with two threads and the NPU ran the decoder.

The test generated mono PCM16 WAVs from a native-language sentence for each bundle and checked duration and signal level. All nine multispeaker bundles also passed with speaker ID 1. Other speaker IDs are available from the upstream configuration and have not been individually tested. The smoke test did not include a full listening evaluation or a repeated performance benchmark.

The 32 additional variants use `manual_only = true`. Select an ID from `PYTHONPATH=src python3 -m rk_speech.build list` for a local build or an explicit GitHub Actions build. Cori, Kristin, LJ Speech and MLS have clear public-domain or CC BY source notices and were trained from scratch. Other additional variants use `publish = false` pending review of their terms. Retain the model cards and attribution when releasing an image. The Jenny voice requires attribution as described in its [license](https://huggingface.co/HanzoHuang/Piper-RKNN2/blob/main/en/en_GB/jenny_dioco/medium/LICENSE).
