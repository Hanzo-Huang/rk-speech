#!/usr/bin/env bash
# Run from a fresh model workspace on Seeed-Dev.
set -euo pipefail

if [[ $# != 3 || ( $1 != whisper && $1 != zipformer ) ]]; then
    printf 'Usage: %s whisper|zipformer /path/to/toolkit-python /path/to/rknn_model_zoo\n' "$0" >&2
    exit 2
fi
engine=$1
python=$2
zoo=$3
revision=837db8e992815ff8647eadb709f07067f4bc3a71
if [[ $(git -C "$zoo" rev-parse HEAD) != "$revision" ]]; then
    printf 'Use rknn_model_zoo revision %s.\n' "$revision" >&2
    exit 2
fi
"$python" -c 'from importlib.metadata import version; assert version("rknn-toolkit2") == "2.3.2"'
source="$zoo/examples/$engine"
bash "$source/model/download_model.sh"
if [[ "$engine" == whisper ]]; then
    for graph in encoder decoder; do
        "$python" "$source/python/convert.py" "whisper_${graph}_base_20s.onnx" rk3576 fp "$graph.rknn"
    done
    cp "$source/model/"{mel_80_filters.txt,vocab_zh.txt} .
else
    for graph in encoder decoder joiner; do
        "$python" "$source/python/convert.py" "$graph-epoch-99-avg-1.onnx" rk3576 fp "$graph.rknn"
    done
    cp "$source/model/vocab.txt" .
fi
sha256sum *.rknn
