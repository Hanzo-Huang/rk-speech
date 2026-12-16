"""Download the selected engine's inference files into an image build."""
import argparse
import hashlib
import json
import shutil
import time
from pathlib import Path
from urllib.request import Request, urlopen


def download(url: str, target: Path, token: str, checksum: str | None = None) -> None:
    temporary = target.with_suffix(target.suffix + ".part")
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
            if checksum:
                with temporary.open("rb") as handle:
                    if hashlib.file_digest(handle, "sha256").hexdigest() != checksum:
                        raise ValueError(f"SHA-256 mismatch: {url}")
            if target.suffix == ".json":
                json.loads(temporary.read_text(encoding="utf-8"))
            temporary.replace(target)
            return
        except (OSError, ValueError):
            temporary.unlink(missing_ok=True)
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--voice", required=True)
    parser.add_argument("--engine", required=True)
    parser.add_argument("--rknn-version", required=True)
    args = parser.parse_args()

    catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
    selected = [entry for entry in catalog if entry["id"] == args.voice and entry["engine"] == args.engine]
    if len(selected) != 1:
        parser.error(f"Expected one catalog entry for {args.engine}/{args.voice}")
    voice = selected[0]
    if not any(name.endswith(".rknn") for name in voice["files"]):
        parser.error(f"{args.engine}/{args.voice} requires an RKNN graph")
    if voice["rknn_version"] != args.rknn_version:
        parser.error(f'{args.engine}/{args.voice} requires RKNN {voice["rknn_version"]}')

    token = ""
    if voice.get("private"):
        secret = Path("/run/secrets/hf_token")
        if not secret.is_file() or not (token := secret.read_text().strip()):
            parser.error("Provide the Hugging Face read token with --secret id=hf_token,env=HF_TOKEN")
        if not voice["url"].startswith("https://huggingface.co/"):
            parser.error("Private artifact URLs must use https://huggingface.co/")

    directory = args.output / voice["id"]
    directory.mkdir(parents=True, exist_ok=True)
    bundle = voice.get("bundle")
    if bundle:
        bundle_root = directory / "bundle"
        bundle_root.mkdir(parents=True, exist_ok=True)
        manifest_name = bundle.get("manifest", "convonly.manifest.json")
        manifest_sha = bundle.get("manifest_sha256")
        manifest_path = bundle_root / manifest_name
        download(f'{voice["url"]}/{manifest_name}', manifest_path, token, manifest_sha)
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("schema") != "kokoro.convonly.bundle.v1" or manifest.get("status") != "CANDIDATE_MANIFEST_ONLY":
            parser.error("Unexpected ConvOnly bundle manifest identity")
        rows = manifest.get("files")
        if not isinstance(rows, list) or not rows:
            parser.error("Invalid ConvOnly bundle manifest: missing files")
        seen = set()
        for row in rows:
            name, checksum = row.get("path"), row.get("sha256")
            if not isinstance(name, str) or not isinstance(checksum, str) or len(checksum) != 64:
                parser.error("Invalid ConvOnly bundle file record")
            relative = Path(name)
            if relative.is_absolute() or ".." in relative.parts or name in seen:
                parser.error(f"Invalid or duplicate bundle path: {name}")
            seen.add(name)
            target = bundle_root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            download(f'{voice["url"]}/{name}', target, token, checksum)
            if row.get("size") is not None and target.stat().st_size != row["size"]:
                parser.error(f"ConvOnly bundle size mismatch: {name}")
        for name in voice.get("files", []):
            if name.removeprefix("bundle/") not in seen and name not in (manifest_name, "kokoro-prefix-ort.onnx"):
                parser.error(f"Required bundle file absent from manifest: {name}")
        # The image checker consumes an expanded file inventory, while source
        # control keeps only the pinned bundle-manifest receipt.
        voice["files"] = sorted({f"bundle/{name}" for name in seen} |
                                 {f"bundle/{manifest_name}", "kokoro-prefix-ort.onnx"})
        voice["sha256"] = {f"bundle/{row['path']}": row["sha256"] for row in rows}
        voice["sha256"][f"bundle/{manifest_name}"] = manifest_sha
        (args.output / "catalog.json").write_text(json.dumps(selected), encoding="utf-8")
        return
    for name in voice["files"]:
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            parser.error(f"Expected a relative model file path: {name}")
        target = directory / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        download(f'{voice["url"]}/{name}', target, token, voice.get("sha256", {}).get(name))
    (args.output / "catalog.json").write_text(json.dumps(selected), encoding="utf-8")


if __name__ == "__main__":
    main()
