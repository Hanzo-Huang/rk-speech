#!/usr/bin/env bash
# Run on Seeed-Dev from a task-specific directory under ~/hanzos_workspace.
set -euo pipefail

if [[ $# != 2 && $# != 3 ]]; then
    printf 'Usage: %s /path/to/rknn-toolkit2-python /path/to/rknn_model_zoo [rk3576|rk3588]\n' "$0" >&2
    exit 2
fi
python=$1
zoo=$2
soc=${3:-rk3576}
case "$soc" in
    rk3576|rk3588) ;;
    *) printf 'Unsupported target: %s\n' "$soc" >&2; exit 2 ;;
esac
revision=837db8e992815ff8647eadb709f07067f4bc3a71
converter="$zoo/examples/mms_tts/python/convert.py"
source_url=https://ftrg.zbox.filez.com/v2/delivery/data/95f00b0fc900458ba134f8b180b3f7a1/examples/mms_tts

if [[ $(git -C "$zoo" rev-parse HEAD) != "$revision" ]]; then
    printf 'Use rknn_model_zoo revision %s for the matching split graphs.\n' "$revision" >&2
    exit 2
fi
"$python" -c 'from importlib.metadata import version; assert version("rknn-toolkit2") == "2.3.2"'

for graph in encoder decoder; do
    file="mms_tts_eng_${graph}_200.onnx"
    if [[ ! -s "$file" ]]; then
        curl -fSL --retry 2 --connect-timeout 15 --max-time 300 "$source_url/$file" -o "$file.part"
        mv "$file.part" "$file"
    fi
done
sha256sum --check <<'HASHES'
eab0eec4f7884b12857156d377a45012d0a7dec44c58fd4bfea539c3486911c8  mms_tts_eng_encoder_200.onnx
324f0bf91f14c255061a6a7505f3bef13bbaa9a8a19ecb57ff0030d63707e5c7  mms_tts_eng_decoder_200.onnx
HASHES
for graph in encoder decoder; do
    "$python" "$converter" "mms_tts_eng_${graph}_200.onnx" "$soc" fp "$graph.rknn"
done
sha256sum encoder.rknn decoder.rknn
