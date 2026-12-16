"""Discover model families and select their runtime factories."""
import json
import re
from importlib import import_module
from operator import attrgetter
from pathlib import Path

FAMILIES = Path(__file__).with_name("families")


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def families():
    for path in sorted(FAMILIES.glob("*/family.json")):
        yield path.parent, read_json(path)


def engine_profile(engine: str):
    matches = [(family, spec["engines"][engine])
               for family, spec in families() if engine in spec["engines"]]
    if len(matches) != 1:
        raise ValueError(f"Expected one runtime profile for engine {engine!r}")
    return matches[0]


def engine_factory(engine: str):
    family, profile = engine_profile(engine)
    module, factory = profile["factory"].split(":", 1)
    return attrgetter(factory)(import_module(f".families.{family.name}.{module}", __package__))


def open_voice(engine: str, directory: Path):
    return engine_factory(engine)(directory)


def variants():
    ids = set()
    for family, spec in families():
        for path in sorted((family / "variants").glob("*.json")):
            variant = read_json(path)
            identity = path.stem
            engine = variant.pop("engine", spec["default_engine"])
            if engine not in spec["engines"]:
                raise ValueError(f"{path} selects unknown family engine {engine!r}")
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", identity) or (engine, identity) in ids:
                raise ValueError(f"Invalid or duplicate model ID for {engine}: {path}")
            ids.add((engine, identity))
            prefix = variant.pop("path")
            artifacts = variant.pop("artifacts", None)
            files = list(artifacts) if artifacts is not None else variant.pop("required_files")
            if not any(name.endswith(".rknn") for name in files):
                raise ValueError(f"{path} must list an RKNN graph")
            if artifacts is not None and not all(re.fullmatch("[a-f0-9]{64}", sha) for sha in artifacts.values()):
                raise ValueError(f"{path} must pin a SHA-256 for each artifact")
            if artifacts is None and not variant.get("bundle"):
                raise ValueError(f"{path} must provide artifact hashes or a pinned bundle")
            yield {
                **variant,
                "id": identity,
                "engine": engine,
                "private": variant.get("private", spec.get("private", False)),
                "rknn_version": variant.get("rknn_version", spec["rknn_version"]),
                "url": f'https://huggingface.co/buckets/{spec["bucket"]}/resolve/{prefix}',
                "files": files,
                "sha256": artifacts or {},
            }, spec.get("voice_tags", False)


def packaged_model(directory: Path):
    path = directory / "model.json"
    if path.is_file():
        return read_json(path)
    # Older local runs may mount the generated single-entry catalog from an existing image.
    catalog = read_json(directory / "catalog.json")
    if len(catalog) != 1:
        raise RuntimeError("An RK Speech image must contain exactly one model")
    return catalog[0]
