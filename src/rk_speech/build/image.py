"""Build and verify one Linux ARM64 image with Docker."""
import os
import subprocess

from .config import select_variant


def build_image(selector: str, tag: str | None, builder: str | None,
                fresh_model: bool, source_url: str | None, platform: str = "rk3576") -> None:
    model = select_variant(selector, platform)
    engine, identity = model["engine"], model["id"]
    slug = identity.lower().replace("_", "-")
    default_tag = slug if platform == "rk3576" else f"{platform}-{slug}"
    tag = tag or f"rk-speech/{engine}:{default_tag}"

    command = ["docker", "buildx", "build", "--platform", "linux/arm64", "--load", "--tag", tag]
    for name, value in (
        ("SPEECH_ENGINE", engine), ("MODEL_ID", identity), ("RKNN_VERSION", model["rknn_version"]),
        ("ROCKCHIP_SOC", platform),
    ):
        command += ["--build-arg", f"{name}={value}"]
    if model["private"]:
        if not os.environ.get("HF_TOKEN", "").strip():
            raise ValueError(f"{engine}/{identity} requires a Hugging Face read token in HF_TOKEN.")
        command += ["--secret", "id=hf_token,env=HF_TOKEN"]
    if builder:
        command += ["--builder", builder]
    if fresh_model:
        command += ["--no-cache-filter", "models"]
    if source_url:
        command += ["--label", f"org.opencontainers.image.source={source_url}"]

    print(f"Building {engine}/{identity} as {tag}", flush=True)
    subprocess.run([*command, "."], check=True)
    subprocess.run([
        "docker", "run", "--rm", "--platform", "linux/arm64", "--network", "none",
        "--entrypoint", "python", tag, "-m", "rk_speech.verify",
        "--engine", engine, "--model", identity, "--soc", platform,
    ], check=True)
    print(f"Verified image {tag}", flush=True)
