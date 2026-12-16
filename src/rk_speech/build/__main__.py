"""Build model images and select the GitHub Actions matrix."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

from ..metadata import read_json
from .config import engine_profile, variants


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
    for attempt in range(6):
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
            if attempt == 5:
                raise
            time.sleep(min(2 ** attempt, 15))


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
    bundled_files = {f"bundle/{name}" for name in checksums}
    bundled_files.add(f"bundle/{manifest_name}")
    entry["files"] = sorted(bundled_files.union(bundle.get("generated_files", [])))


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
    fields = (
        "id", "engine", "task", "model", "name", "url", "language", "language_name",
        "languages", "language_selection", "max_input_length", "max_seconds", "processor", "files",
    )
    metadata = {key: entry[key] for key in fields if key in entry}
    if entry.get("bundle"):
        metadata["bundle"] = {"manifest_sha256": entry["bundle"]["manifest_sha256"]}
    (output / "model.json").write_text(json.dumps(metadata), encoding="utf-8")


def runtime(engine: str, output: Path):
    family, profile = engine_profile(engine)
    package = Path(__file__).parents[1]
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
    backend = profile.get("backend", "backend")
    if not backend.isidentifier():
        raise ValueError(f"Invalid backend module: {backend!r}")
    target = app_families / family.name
    target.mkdir()
    shutil.copyfile(family / "__init__.py", target / "__init__.py")
    if (family / backend).is_dir():
        shutil.copytree(family / backend, target / backend, ignore=shutil.ignore_patterns("__pycache__", ".DS_Store"))
    else:
        shutil.copyfile(family / f"{backend}.py", target / f"{backend}.py")
    selection = {"engine": engine, "module": f"{family.name}.{backend}"}
    (app / "backend.json").write_text(json.dumps(selection), encoding="utf-8")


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
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
