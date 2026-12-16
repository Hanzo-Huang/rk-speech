"""Build model images and select the GitHub Actions matrix."""
import argparse
import ctypes
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
from collections import defaultdict
from importlib import import_module
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

from .registry import engine_factory, engine_profile, packaged_model, read_json, variants


def matrix(model: str, include_private: bool, publish: bool):
    groups = defaultdict(list)
    refs = set()
    selected = []
    for entry, voice_tags in variants():
        engine = entry["engine"]
        version = entry["rknn_version"]
        identity = entry["id"]
        private = entry["private"]
        slug = identity.lower().replace("_", "-")
        package, tag, alias = f"{engine}-{slug}", "rk3576", ""
        if voice_tags:
            package, tag = engine, f"rk3576-{slug}"
            if entry.get("default_for_locale"):
                alias = "rk3576-" + entry["language"].lower().replace("_", "-")
        for value in filter(None, (tag, alias)):
            ref = f"{package}:{value}"
            if ref in refs:
                raise ValueError(f"Duplicate image reference: {ref}")
            refs.add(ref)

        if model:
            if model not in {identity, f"{engine}/{identity}"}:
                continue
        elif entry.get("manual_only") or (private and not include_private):
            continue

        selected.append(f"{engine}/{identity}")
        publishable = entry.get("publish", True) and (not private or include_private)
        if publish and not publishable:
            continue
        groups[(engine, version, private, publishable)].append({
            "id": identity, "package": package, "tag": tag, "alias": alias,
        })

    if model and len(selected) > 1:
        raise ValueError(f"Ambiguous model ID {model!r}. Select one of: {', '.join(selected)}")
    if not selected:
        raise ValueError(f"Unknown model ID: {model}" if model else "No eligible models to build")
    if not groups:
        raise ValueError("No selected model is eligible for publication")
    return [
        {"engine": engine, "rknn_version": version, "private": private,
         "publishable": publishable, "voices": voices}
        for (engine, version, private, publishable), voices in sorted(groups.items())
    ]


def safe_path(name: str) -> Path:
    path = Path(name)
    if not path.parts or path.is_absolute() or ".." in path.parts:
        raise ValueError(f"Invalid relative artifact path: {name!r}")
    return path


def download(base: str, name: str, directory: Path, token: str, checksum: str):
    if not re.fullmatch("[a-f0-9]{64}", checksum):
        raise ValueError(f"Missing or invalid SHA-256 for {name}")
    target = directory / safe_path(name)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".part")
    url = f"{base}/{quote(name)}"
    request = Request(url)
    if token:
        request.add_unredirected_header("Authorization", f"Bearer {token}")
    for attempt in range(3):
        try:
            print(f"Downloading {url}", flush=True)
            with urlopen(request, timeout=120) as response, temporary.open("wb") as output:
                shutil.copyfileobj(response, output)
            if temporary.stat().st_size == 0:
                raise ValueError(f"Empty download: {url}")
            with temporary.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != checksum:
                    raise ValueError(f"SHA-256 mismatch: {url}")
            if target.suffix == ".json":
                read_json(temporary)
            temporary.replace(target)
            return target
        except (OSError, ValueError):
            temporary.unlink(missing_ok=True)
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def fetch_bundle(entry: dict, directory: Path, token: str):
    bundle = entry["bundle"]
    root = directory / "bundle"
    manifest_name = bundle["manifest"]
    manifest = read_json(download(entry["url"], manifest_name, root, token, bundle["manifest_sha256"]))
    if any(manifest.get(key) != value for key, value in bundle.get("identity", {}).items()):
        raise ValueError("Unexpected bundle manifest identity")
    files = manifest["files"]
    checksums = {row["path"]: row["sha256"] for row in files}
    if len(checksums) != len(files) or not set(entry["files"]) <= checksums.keys():
        raise ValueError("Bundle manifest has duplicate files or is missing required artifacts")
    for row in files:
        path = download(entry["url"], row["path"], root, token, row["sha256"])
        if row.get("size") is not None and path.stat().st_size != row["size"]:
            raise ValueError(f"Bundle file size mismatch: {path}")
    checksums[manifest_name] = bundle["manifest_sha256"]
    entry["sha256"] = {f"bundle/{name}": value for name, value in checksums.items()}
    entry["files"] = sorted([*entry["sha256"], *bundle.get("generated_files", [])])


def fetch(engine: str, model: str, version: str, output: Path):
    entry = next((row for row, _ in variants() if row["engine"] == engine and row["id"] == model), None)
    if entry is None:
        raise ValueError(f"Unknown model {model!r} for engine {engine!r}")
    if entry["rknn_version"] != version:
        raise ValueError(f"{model} requires RKNN {entry['rknn_version']}")
    token = ""
    if entry["private"]:
        secret = Path("/run/secrets/hf_token")
        if not secret.is_file() or not (token := secret.read_text().strip()):
            raise ValueError("Provide the Hugging Face read token with --secret id=hf_token,env=HF_TOKEN")

    directory = output / model
    directory.mkdir(parents=True, exist_ok=True)
    if entry.get("bundle"):
        fetch_bundle(entry, directory, token)
    else:
        for name, digest in entry["sha256"].items():
            download(entry["url"], name, directory, token, digest)

    family, profile = engine_profile(engine)
    if prepare := profile.get("prepare"):
        subprocess.run([sys.executable, "-m", "pip", "install", "--no-cache-dir",
                        *profile["build_requirements"]], check=True)
        subprocess.run([sys.executable, "-m", f"rk_speech.families.{family.name}.{prepare}",
                        str(directory)], check=True)
    (output / "model.json").write_text(json.dumps(entry), encoding="utf-8")


def runtime(engine: str, output: Path):
    family, profile = engine_profile(engine)
    package = Path(__file__).parent
    output.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(family / profile.get("requirements", "requirements.txt"), output / "requirements.txt")
    (output / "apt-packages").write_text("\n".join(profile.get("apt", [])), encoding="utf-8")

    app = output / "app" / "rk_speech"
    app.mkdir(parents=True)
    for path in package.glob("*.py"):
        shutil.copyfile(path, app / path.name)
    shutil.copytree(package / "web", app / "web")
    app_families = app / "families"
    app_families.mkdir()
    shutil.copyfile(family.parent / "__init__.py", app_families / "__init__.py")
    shutil.copytree(family, app_families / family.name,
                    ignore=shutil.ignore_patterns("variants", "conversion", "__pycache__"))


def check(engine: str, model: str, root: Path):
    from .app import WEB, app

    entry = packaged_model(root)
    assert entry["id"] == model and entry["engine"] == engine
    assert {path.name for path in root.iterdir() if path.is_dir()} == {model}
    paths = [root / model / name for name in entry["files"]]
    assert all(path.stat().st_size > 0 for path in paths)
    graphs = [path for path in paths if path.suffix == ".rknn"]
    assert graphs, f"{engine} has no NPU graph"
    for graph in graphs:
        with graph.open("rb") as stream:
            assert stream.read(4) == b"RKNN", f"Invalid RKNN header in {graph}"
    ctypes.CDLL("librknnrt.so")
    import_module("rknnlite.api")
    engine_factory(engine)
    api = app.openapi()["paths"]
    if entry.get("task") == "stt":
        assert (WEB / "transcribe.html").is_file()
        assert "multipart/form-data" in api["/v1/audio/transcriptions"]["post"]["requestBody"]["content"]
    else:
        assert (WEB / "index.html").is_file()
        assert "audio/wav" in api["/v1/audio/speech"]["post"]["responses"]["200"]["content"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("list", help="List engine and model IDs")
    choose = commands.add_parser("matrix", help="Select CI build groups")
    choose.add_argument("--model", default="")
    choose.add_argument("--include-private", action="store_true")
    choose.add_argument("--publish", action="store_true")

    model = commands.add_parser("fetch", help="Download one verified runtime bundle")
    model.add_argument("--engine", required=True)
    model.add_argument("--model", required=True)
    model.add_argument("--rknn-version", required=True)
    model.add_argument("--output", type=Path, required=True)

    app = commands.add_parser("runtime", help="Stage the selected family's application and dependencies")
    app.add_argument("--engine", required=True)
    app.add_argument("--output", type=Path, required=True)

    smoke = commands.add_parser("check", help="Check a packaged image without initializing the NPU")
    smoke.add_argument("--engine", required=True)
    smoke.add_argument("--model", required=True)
    smoke.add_argument("--root", type=Path, default=Path("/app/models"))

    args = parser.parse_args()
    try:
        if args.command == "list":
            for entry, _ in variants():
                print(f'{entry["engine"]}/{entry["id"]}')
        elif args.command == "matrix":
            print(json.dumps(matrix(args.model, args.include_private, args.publish), separators=(",", ":")))
        elif args.command == "fetch":
            fetch(args.engine, args.model, args.rknn_version, args.output)
        elif args.command == "runtime":
            runtime(args.engine, args.output)
        elif args.command == "check":
            check(args.engine, args.model, args.root)
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
