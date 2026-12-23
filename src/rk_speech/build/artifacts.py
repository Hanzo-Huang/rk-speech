"""Download verified model files and prepare the image model directory."""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
from http.client import IncompleteRead
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

from ..metadata import read_json
from .config import engine_profile, select_variant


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
        except (OSError, IncompleteRead, ValueError) as error:
            temporary.unlink(missing_ok=True)
            if attempt == 5 or isinstance(error, HTTPError) and error.code in (401, 403, 404):
                raise ValueError(f"Cannot fetch {url}: {error}") from error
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


def fetch(engine: str, model: str, version: str, output: Path, platform: str = "rk3576"):
    entry = select_variant(f"{engine}/{model}", platform)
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
        "id", "engine", "platform", "task", "model", "name", "url", "language", "language_name",
        "languages", "language_selection", "max_input_length", "max_seconds", "processor", "files",
    )
    metadata = {key: entry[key] for key in fields if key in entry}
    if entry.get("bundle"):
        metadata["bundle"] = {"manifest_sha256": entry["bundle"]["manifest_sha256"]}
    (output / "model.json").write_text(json.dumps(metadata), encoding="utf-8")
