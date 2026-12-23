# Editing and releasing RK Speech

| Change | File or directory |
| --- | --- |
| Model name, language, input limits, and artifact hashes | `src/rk_speech/families/<family>/variants/<model-id>.toml` |
| Hugging Face repository, shared revision, and model defaults | `src/rk_speech/families/<family>/family.toml` |
| Inference or model dependencies | The family's `backend.py` and `requirements.txt` |
| Reproduce a model conversion | The family's `conversion/` directory |
| HTTP API or browser UI | `src/rk_speech/app.py`, `transcriptions.py`, and `web/` |
| Build or package verification | `Dockerfile`, `src/rk_speech/build/`, and `verify.py` |

## Edit a variant

Copy a nearby TOML file in a family's `variants/` directory. Its filename becomes the model ID. For example, the file below supplies Piper Amy's display name, language, Hugging Face directory, and file hashes. The family TOML supplies the repository and revision unless the variant overrides the revision. [Piper Amy configuration](../src/rk_speech/families/piper/variants/en_US-amy-medium.toml)

Once the tested bundle is uploaded, update the path and hashes. Use `manual_only = true` for variants you want to build by explicit selection and `publish = false` when an image is ineligible for release. See the conversion and board-test requirements in [AGENTS.md](../AGENTS.md).

```sh
PYTHONPATH=src python3 -m rk_speech.build list
PYTHONPATH=src python3 -m rk_speech.build image piper/en_US-amy-medium
```

## Follow a build

The build defaults to RK3576. The `--soc` option selects a different Rockchip target for the `list` and `image` commands. A variant can declare `[targets.rk3588]` with its SoC-specific bundle settings. For a bundle with individual files, `[targets.rk3588.artifacts]` replaces the complete artifact map. Add the target after its graphs pass inference on that SoC.

1. `build/config.py` resolves the family and variant TOML. `build/image.py` translates the chosen model into Docker arguments for local builds and CI.
2. In Docker, `build/runtime.py` stages the app and backend. `build/artifacts.py` fetches the pinned model files, verifies their SHA-256 checksums, and writes the packaged model metadata.
3. The final image copies in the runtime and model files. The image command runs `rk_speech.verify` with networking disabled to check the package without an NPU. Run the image on the board for inference validation.

## GitHub Actions

Pushes to `main` and pull requests build the default public variants for both RK3576 and RK3588. To build one model, open **Actions → Build RK Speech images → Run workflow**, select the SoC, and enter a selector such as `mms-tts/fra`. Leaving the selector blank builds a batch for the selected SoC. The current model repositories support anonymous downloads.

Enable **Publish** on the default branch to push release-eligible images to GHCR. The job summary prints the resulting image tags. Package visibility is managed in GitHub Packages. Check that the intended audience can pull the image and run it on the board before announcing a release.

For a future private model source, set `HF_TOKEN` in the build environment or configure it as a GitHub repository secret. The image command passes the token only as a BuildKit secret. Enable **Include private** for a manual workflow batch that includes private variants.
