# Working on RK Speech

RK Speech builds one offline Linux ARM64 image per variant and target SoC for Rockchip RK3576 and RK3588. Each image includes the selected runtime files, a browser interface, and a REST API. Read [README.md](README.md) for the board commands and browse [model families](src/rk_speech/families/) for the current coverage.

## Work locations

- Use `Seeed-Dev:~/hanzos_workspace` for model conversion and any GPU work. Match the entry’s RKNN Toolkit version. Existing RK3576 graphs use 2.3.2.
- Use `seeed-ubuntu:~/workspace` for Linux image builds or native C++ compilation. Do model or native compilation on Linux.
- Run inference, quality, and performance tests on the matching board. The NPU appeared as `card2` and `renderD130` on `recomputer-rk3576-devkit.local` and `card1` and `renderD129` on `recomputer-rk3588-devkit.local`. Check device paths and available storage before testing.
- All model compilation and hardware inference tests must be performed by a GPT-6 Luna agent. The coordinator guides and reviews the work. Coordinate board use so benchmark runs do not compete for the NPU.

## Add a model, language, or size

1. Check the upstream checkpoint, license, supported languages, voices or sizes, and tokenizer requirements. Pin the source revision. Inventory the upstream variants and the variants already converted before choosing what to add. Cover non-English variants when the family supports them. Report the exact coverage and any unconverted variants.
2. Reuse the family backend if the model contract matches. Put reproducible conversion code in that family's `conversion/` folder. Keep artifacts, generated WAVs, checkpoints, and tokens out of Git.
3. Stage a self-contained runtime directory. Include the RKNN graphs, any CPU ONNX graphs, voice data, tokenizer files, configuration, license or attribution, and test details. Use a separate directory per locale, voice, size or graph version.
4. Keep one repository under Hugging Face **Models** per family, with a root `README.md` model card and one directory per tested variant. The [Piper repository](https://huggingface.co/HanzoHuang/Piper-RKNN2) uses `language/locale/voice/quality`. Other families group variants by locale, size or voice under `rk3576/` or `rk3588/` for the matching SoC.
5. Review the staged file list, then upload with `hf upload OWNER/MODEL STAGED_DIRECTORY PREFIX --type model`. Update the family model card to list the tested variant. Verify the published inventory and SHA-256 hashes from the exact model repository revision. Keep restricted and private sources private and use BuildKit’s `hf_token` secret for access.
6. Copy a nearby file in the family's `variants/` folder. Name it `<model-id>.toml`. Set the model name, tested languages, path inside the model repository, pinned commit revision, and an `[artifacts]` table of filenames to SHA-256 hashes. The variant's `revision` overrides the shared revision in `family.toml`. Use `publish = false` while redistribution terms or release readiness are unresolved and `manual_only = true` for builds selected by exact ID.
7. Build and test the image. Verify startup, the web root, the relevant API, and real speech output offline on the selected SoC. Check at least one real input per listed language and the documented limits. For speed claims, record warmup count, measured runs, input or output duration, end-to-end wall time, CPU threads, and which stages ran on the NPU. Update the README and report the exact model repository path, test coverage, and image tag.

Use `python -m rk_speech.verify --soc SOC --engine ENGINE --model MODEL_ID` inside the image for the same package checks as GitHub Actions. Record the package, hardware, and registry checks separately. Commit variants and advertise languages after they pass inference checks on the matching board. Use `[targets.rk3588]` for the RK3588 revision and `[targets.rk3588.artifacts]` for its complete file list. The top-level files remain the RK3576 defaults. Keep candidates in conversion staging while testing them.

## Add a family

Use the [MMS folder](src/rk_speech/families/mms/) as an example. Create a family with `__init__.py`, `backend.py`, `requirements.txt`, `family.toml`, and `variants/`. The folder name is the engine ID unless `family.toml` sets `engine`. Set `model_repo` and `revision` for the Hugging Face model repository and put shared API settings such as task and input limits under `[defaults]`.

Export `open_model(directory)` from the backend. It receives the packaged model directory and returns an object with `close()` and either `wav()` or `transcribe()`. Keep graph and tokenizer configuration in the Hugging Face bundle alongside the graphs. Add a profile under `[profiles]` when a variant uses different dependencies or inference code. Kokoro's profiles show both cases.

Keep conversion code in `conversion/` and build-time bundle preparation in `build_support/`. The Docker runtime gets the selected backend, shared app code, one generated `backend.json`, and one bundle with its generated `model.json`.

Run `PYTHONPATH=src python3 -m rk_speech.build list` to check that the new family and variants are discovered.


## Docker commands and service repairs

- Show complete copyable run commands for each supported board. The final argument is the image reference. Never insert `docker pull` into a `docker run` command. Explain that GitHub Packages' pull command is a separate shell command.
- Inspect existing containers and occupied host ports before starting or repairing a service. Preserve unrelated applications. On the RK3576 used here, `smshub` occupies port 8080, so use port 8081 for the user's speech service when it is free.
- When correcting a mistaken container, confirm its image and command first and replace only that container. Verify the replacement's health, browser interface, and real inference through the published host port. Leave the requested service running.
- For remaining RK3588 support, use GPT-6 Luna with high reasoning effort for conversion and hardware tests. Coordinate exclusive board access. Preserve current RK3576 support and release restrictions, and publish each RK3588 variant only after its own checks pass.
