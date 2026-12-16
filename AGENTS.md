# Working on RK Speech

RK Speech builds one offline Linux ARM64 image per catalog entry for Rockchip RK3576. Each image includes the selected runtime files, a browser interface, and a REST API. Read [README.md](README.md) for the board commands and [models/catalog.json](models/catalog.json) for the current coverage.

## Work locations

- Use `Seeed-Dev:~/hanzos_workspace` for model conversion and any GPU work. Match the entry’s RKNN Toolkit version. Existing RK3576 graphs use 2.3.2.
- Use `seeed-ubuntu:~/workspace` for Linux image builds or native C++ compilation. Do model or native compilation on Linux.
- Use `recomputer-rk3576-devkit.local` for inference, quality, and performance tests. The NPU appeared as `card2` and `renderD130` on the tested devkit. Check device paths and available storage before testing.
- All model compilation and hardware inference tests must be performed by a GPT-6 Luna agent. The coordinator guides and reviews the work. Coordinate board use so benchmark runs do not compete for the NPU.

## Add a model, language, or size

1. Check the upstream checkpoint, license, supported languages, voices or sizes, and tokenizer requirements. Pin the source revision. Inventory the upstream variants and the variants already converted before choosing what to add. Cover non-English variants when the family supports them. Report the exact coverage and any unconverted variants.
2. Reuse the existing engine if the model contract matches. Put reproducible conversion code in [tools/conversion](tools/conversion/). Keep artifacts, generated WAVs, checkpoints, and tokens out of Git.
3. Stage a self-contained runtime directory. Include the RKNN graphs, any CPU ONNX graphs, voice data, tokenizer files, configuration, license or attribution, and test details. Use a separate directory per locale, voice, size or graph version within the same family bucket.
4. Store runtime artifacts in one Hugging Face bucket per model family. The existing [Piper bucket](https://huggingface.co/buckets/HanzoHuang/piper-voices-rknn-bucket) uses `language/locale/voice/quality`. New family buckets start with `rk3576/` and group variants by locale, size, or voice. Follow the nearby entries in the catalog. Use a new prefix for an incompatible replacement so older catalog URLs still resolve.
5. Upload only the runtime directory. With an authorized Hugging Face identity, use `hf buckets sync STAGED_DIRECTORY hf://buckets/HanzoHuang/FAMILY-rknn-bucket/PREFIX --dry-run`, then run without `--dry-run` after reviewing the file list. Verify the final inventory and SHA-256 hashes from a fresh download using the same build credentials. Keep restricted and private sources private and use BuildKit’s `hf_token` secret for access.
6. Add a catalog entry with a stable ID, the actual task and tested languages, the bucket’s `/resolve/PREFIX` URL, the complete file list, and SHA-256 hashes. The `private` field controls download authentication. Use `publish: false` while redistribution terms or release readiness are unresolved. Use `manual_only: true` for entries that CI should build only by explicit ID.
7. Build and test the image. Verify startup, the web root, the relevant API, and real speech output offline on RK3576. Check at least one real input per listed language and the documented limits. For speed claims, record warmup count, measured runs, input or output duration, end-to-end wall time, CPU threads, and which stages ran on the NPU. Update the README and report the exact bucket path, test coverage, and image tag.

Use `scripts/check_image.py` for the same package checks as GitHub Actions. The clean CI build and any public pull are separate from the hardware test. Record which checks ran and their results before marking a variant ready.

Commit catalog entries and advertise languages after they pass RK3576 inference checks. Keep candidates in conversion staging while testing them.
