#!/usr/bin/env bash
# Run from a fresh model workspace on Seeed-Dev.
set -euo pipefail

if [[ $# != 2 ]]; then
    printf 'Usage: %s /path/to/toolkit-python /path/to/rknn_model_zoo\n' "$0" >&2
    exit 2
fi
family=whisper
python=$1
zoo=$2
revision=837db8e992815ff8647eadb709f07067f4bc3a71
if [[ $(git -C "$zoo" rev-parse HEAD) != "$revision" ]]; then
    printf 'Use rknn_model_zoo revision %s.\n' "$revision" >&2
    exit 2
fi
"$python" -c 'from importlib.metadata import version; assert version("rknn-toolkit2") == "2.3.2"'
source="$zoo/examples/$family"
bash "$source/model/download_model.sh"
for graph in encoder decoder; do
    "$python" "$source/python/convert.py" "whisper_${graph}_base_20s.onnx" rk3576 fp "$graph.rknn"
done
cp "$source/model/"{mel_80_filters.txt,vocab_zh.txt} .
sha256sum *.rknn
