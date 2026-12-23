"""Build and check RK Speech images."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

from .artifacts import fetch
from .config import PLATFORMS, variants
from .image import build_image
from .matrix import matrix
from .runtime import runtime


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    listing = commands.add_parser("list", help="List engine and model IDs")
    choose = commands.add_parser("matrix", help="Select CI build groups")
    choose.add_argument("--model", default="")
    choose.add_argument("--include-private", action="store_true")
    choose.add_argument("--publish", action="store_true")

    image = commands.add_parser("image", help="Build and check an ARM64 Docker image")
    image.add_argument("selector", metavar="ENGINE/MODEL_ID")
    image.add_argument("--tag")
    image.add_argument("--builder")
    image.add_argument("--fresh-model", action="store_true")
    image.add_argument("--source-url")

    model = commands.add_parser("fetch", help="Download one verified runtime bundle")
    model.add_argument("--engine", required=True)
    model.add_argument("--model", required=True)
    model.add_argument("--rknn-version", required=True)
    model.add_argument("--output", type=Path, required=True)

    app = commands.add_parser("runtime", help="Stage the selected family's application and dependencies")
    app.add_argument("--engine", required=True)
    app.add_argument("--output", type=Path, required=True)

    for command in (listing, choose, image, model):
        command.add_argument("--soc", choices=PLATFORMS, default="rk3576",
                             help="Rockchip SoC for the bundled RKNN graphs")
    args = parser.parse_args()
    try:
        if args.command == "list":
            for entry, _ in variants(args.soc):
                print(f'{entry["engine"]}/{entry["id"]}')
        elif args.command == "matrix":
            print(json.dumps(matrix(args.model, args.include_private, args.publish, args.soc), separators=(",", ":")))
        elif args.command == "image":
            build_image(args.selector, args.tag, args.builder, args.fresh_model, args.source_url, args.soc)
        elif args.command == "fetch":
            fetch(args.engine, args.model, args.rknn_version, args.output, args.soc)
        elif args.command == "runtime":
            runtime(args.engine, args.output)
    except ValueError as error:
        parser.error(str(error))
    except subprocess.CalledProcessError as error:
        print(f"{error.cmd[0]} exited with status {error.returncode}. See its output above.", file=sys.stderr)
        return error.returncode
    except FileNotFoundError as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())
