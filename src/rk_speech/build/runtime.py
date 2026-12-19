"""Stage the shared app and selected backend for Docker."""
import json
import shutil
from pathlib import Path

from .config import engine_profile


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
