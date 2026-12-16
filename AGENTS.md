# Working on RK Speech

RK Speech builds one offline Linux ARM64 image per variant for Rockchip RK3576. Each image includes the selected runtime files, a browser interface, and a REST API. Read [README.md](README.md) for the board commands and browse [model families](src/rk_speech/families/) for the current coverage.

## Work locations

- Use `Seeed-Dev:~/hanzos_workspace` for model conversion and any GPU work. Match the entry’s RKNN Toolkit version. Existing RK3576 graphs use 2.3.2.
- Use `seeed-ubuntu:~/workspace` for Linux image builds or native C++ compilation. Do model or native compilation on Linux.
- Use `recomputer-rk3576-devkit.local` for inference, quality, and performance tests. The NPU appeared as `card2` and `renderD130` on the tested devkit. Check device paths and available storage before testing.
- All model compilation and hardware inference tests must be performed by a GPT-6 Luna agent. The coordinator guides and reviews the work. Coordinate board use so benchmark runs do not compete for the NPU.

## Add a model, language, or size

1. Check the upstream checkpoint, license, supported languages, voices or sizes, and tokenizer requirements. Pin the source revision. Inventory the upstream variants and the variants already converted before choosing what to add. Cover non-English variants when the family supports them. Report the exact coverage and any unconverted variants.
2. Reuse the family backend if the model contract matches. Put reproducible conversion code in that family's `conversion/` folder. Keep artifacts, generated WAVs, checkpoints, and tokens out of Git.
3. Stage a self-contained runtime directory. Include the RKNN graphs, any CPU ONNX graphs, voice data, tokenizer files, configuration, license or attribution, and test details. Use a separate directory per locale, voice, size or graph version within the same family bucket.
4. Store runtime artifacts in one Hugging Face bucket per model family. The existing [Piper bucket](https://huggingface.co/buckets/HanzoHuang/piper-voices-rknn-bucket) uses `language/locale/voice/quality`. New family buckets start with `rk3576/` and group variants by locale, size, or voice. Use a new prefix for an incompatible replacement so older build URLs still resolve.
5. Upload only the runtime directory. With an authorized Hugging Face identity, use `hf buckets sync STAGED_DIRECTORY hf://buckets/HanzoHuang/FAMILY-rknn-bucket/PREFIX --dry-run`, then run without `--dry-run` after reviewing the file list. Verify the final inventory and SHA-256 hashes from a fresh download using the same build credentials. Keep restricted and private sources private and use BuildKit’s `hf_token` secret for access.
6. Copy a nearby file in the family's `variants/` folder. Name it `<model-id>.toml`. Set the model name, tested languages, path inside the family's bucket, and an `[artifacts]` table of filenames to SHA-256 hashes. The variant can override shared values from `family.toml`. Use `publish = false` while redistribution terms or release readiness are unresolved and `manual_only = true` for builds selected by exact ID.
7. Build and test the image. Verify startup, the web root, the relevant API, and real speech output offline on RK3576. Check at least one real input per listed language and the documented limits. For speed claims, record warmup count, measured runs, input or output duration, end-to-end wall time, CPU threads, and which stages ran on the NPU. Update the README and report the exact bucket path, test coverage, and image tag.

Use `python -m rk_speech.verify --engine ENGINE --model MODEL_ID` inside the image for the same package checks as GitHub Actions. Record the package, hardware, and registry checks separately. Commit variants and advertise languages after they pass RK3576 inference checks. Keep candidates in conversion staging while testing them.

## Add a family

Use the [MMS folder](src/rk_speech/families/mms/) as an example. Create a family with `__init__.py`, `backend.py`, `requirements.txt`, `family.toml`, and `variants/`. The folder name is the engine ID unless `family.toml` sets `engine`. Set the Hugging Face bucket and put shared API settings such as task and input limits under `[defaults]`.

Export `open_model(directory)` from the backend. It receives the packaged model directory and returns an object with `close()` and either `wav()` or `transcribe()`. Keep graph and tokenizer configuration in the Hugging Face bundle alongside the graphs. Add a profile under `[profiles]` when a variant uses different dependencies or inference code. Kokoro's profiles show both cases.

Keep conversion code in `conversion/` and build-time bundle preparation in `build_support/`. The Docker runtime gets the selected backend, shared app code, one generated `backend.json`, and one bundle with its generated `model.json`.

Run `PYTHONPATH=src python3 -m rk_speech.build list` to check that the new family and variants are discovered.
