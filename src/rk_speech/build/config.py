"""Read family and variant definitions for Docker and CI."""
import re
import tomllib
from pathlib import Path
from urllib.parse import quote

FAMILIES = Path(__file__).parents[1] / "families"
DEFAULT_RKNN_VERSION = "2.3.2"
PLATFORMS = ("rk3576", "rk3588")


def read_toml(path: Path):
    try:
        with path.open("rb") as stream:
            return tomllib.load(stream)
    except tomllib.TOMLDecodeError as error:
        raise ValueError(f"{path}: {error}") from error


def families():
    for path in sorted(FAMILIES.glob("*/family.toml")):
        spec = read_toml(path)
        engine = spec.get("engine", path.parent.name)
        yield path.parent, spec, {engine: spec.get("runtime", {}), **spec.get("profiles", {})}


def engine_profile(engine: str):
    matches = [(folder, profiles[engine])
               for folder, _, profiles in families() if engine in profiles]
    if len(matches) != 1:
        raise ValueError(f"Expected one runtime profile for engine {engine!r}")
    return matches[0]


def variants(platform: str = "rk3576"):
    engines = set()
    for family, spec, profiles in families():
        if duplicates := engines.intersection(profiles):
            raise ValueError(f"Duplicate engine profiles in {family}: {', '.join(sorted(duplicates))}")
        engines.update(profiles)
        for path in sorted((family / "variants").glob("*.toml")):
            config = read_toml(path)
            targets = config.pop("targets", {})
            if platform != "rk3576":
                if platform not in targets:
                    continue
                target = targets[platform]
                if not ("artifacts" in target or "bundle" in target):
                    raise ValueError(f"{path} must specify artifacts or a bundle for {platform}")
                config.pop("bundle", None)
                config.pop("artifacts", None)
                config.update(target)
            yield variant(path, spec, profiles, config, platform), spec.get("voice_tags", False)


def select_variant(selector: str, platform: str = "rk3576") -> dict:
    matches = [
        entry for entry, _ in variants(platform)
        if selector in (entry["id"], f'{entry["engine"]}/{entry["id"]}')
    ]
    if not matches:
        raise ValueError(f"Model {selector!r} is unavailable for {platform}. Run list --soc {platform}.")
    if len(matches) > 1:
        choices = ", ".join(f'{entry["engine"]}/{entry["id"]}' for entry in matches)
        raise ValueError(f"Ambiguous model {selector!r}. Choose one of {choices}.")
    return matches[0]


def variant(path: Path, spec: dict, profiles: dict, config: dict, platform: str):
    entry = {**spec.get("defaults", {}), **config}
    identity = path.stem
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", identity):
        raise ValueError(f"Invalid model ID: {path}")
    engine = entry.pop("engine", spec.get("engine", path.parent.parent.name))
    if engine not in profiles:
        raise ValueError(f"{path} selects unknown family engine {engine!r}")

    task = entry.get("task", "tts")
    if task not in {"tts", "stt"}:
        raise ValueError(f"{path} has unsupported task {task!r}")
    required = {"path", "name"}
    required.update(("languages", "max_seconds") if task == "stt"
                    else ("language", "language_name", "max_input_length"))
    if missing := required - entry.keys():
        raise ValueError(f"{path} is missing settings: {', '.join(sorted(missing))}")

    prefix = entry.pop("path")
    revision = entry.pop("revision", spec.get("revision", ""))
    if not re.fullmatch("[a-f0-9]{40}", revision):
        raise ValueError(f"{path} must pin a Hugging Face model repository revision")
    artifacts = entry.pop("artifacts", {})
    bundle = entry.get("bundle")
    if bundle and artifacts:
        raise ValueError(f"{path} must use either artifact hashes or a pinned bundle")
    files = bundle["required_files"] if bundle else list(artifacts)
    if not any(name.endswith(".rknn") for name in files):
        raise ValueError(f"{path} must list an RKNN graph")
    hashes = [bundle["manifest_sha256"]] if bundle else artifacts.values()
    if not all(re.fullmatch("[a-f0-9]{64}", digest) for digest in hashes):
        raise ValueError(f"{path} must pin a SHA-256 for each artifact or bundle manifest")

    return {
        **entry,
        "id": identity,
        "engine": engine,
        "platform": platform,
        "private": entry.get("private", spec.get("private", False)),
        "rknn_version": entry.get("rknn_version", spec.get("rknn_version", DEFAULT_RKNN_VERSION)),
        "url": f'https://huggingface.co/{spec["model_repo"]}/resolve/{revision}/{quote(prefix)}',
        "files": files,
        "sha256": artifacts,
    }
