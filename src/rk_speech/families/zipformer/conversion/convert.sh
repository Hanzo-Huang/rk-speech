#!/usr/bin/env bash
# Run in a fresh output directory on Seeed-Dev.
set -euo pipefail
if [[ $# != 4 || $1 != --soc || ( $2 != rk3576 && $2 != rk3588 ) ]]; then
    printf 'Usage: %s --soc {rk3576|rk3588} /path/to/toolkit-python /path/to/rknn_model_zoo\n' "$0" >&2
    exit 2
fi
soc=$2
python=$3
zoo=$4
revision=837db8e992815ff8647eadb709f07067f4bc3a71
if [[ $(git -C "$zoo" rev-parse HEAD) != "$revision" ]]; then
    printf 'Use rknn_model_zoo revision %s.\n' "$revision" >&2
    exit 2
fi
"$python" -c 'from importlib.metadata import version; assert version("rknn-toolkit2") == "2.3.2"'
curl --fail --location --retry 3 -o encoder-epoch-99-avg-1.onnx https://ftrg.zbox.filez.com/v2/delivery/data/95f00b0fc900458ba134f8b180b3f7a1/examples/zipformer/encoder-epoch-99-avg-1.onnx
printf '%s  %s\n' 7b39a66367161202a1f19142e656cdece37843dc1e108fc0b08c4f50b63acb09 encoder-epoch-99-avg-1.onnx | sha256sum --check
"$python" "$zoo/examples/zipformer/python/convert.py" encoder-epoch-99-avg-1.onnx "$soc" fp encoder.rknn
curl --fail --location --retry 3 -o decoder-epoch-99-avg-1.onnx https://ftrg.zbox.filez.com/v2/delivery/data/95f00b0fc900458ba134f8b180b3f7a1/examples/zipformer/decoder-epoch-99-avg-1.onnx
printf '%s  %s\n' 4ad42af0618b5b4813bb04928db40d1165ab1e95543be2b5bc0d75f521e64088 decoder-epoch-99-avg-1.onnx | sha256sum --check
"$python" "$zoo/examples/zipformer/python/convert.py" decoder-epoch-99-avg-1.onnx "$soc" fp decoder.rknn
curl --fail --location --retry 3 -o joiner-epoch-99-avg-1.onnx https://ftrg.zbox.filez.com/v2/delivery/data/95f00b0fc900458ba134f8b180b3f7a1/examples/zipformer/joiner-epoch-99-avg-1.onnx
printf '%s  %s\n' 0919a46eecec8c03290ea3193ebcab127f93bab85784c7cbeb020fda000218ce joiner-epoch-99-avg-1.onnx | sha256sum --check
"$python" "$zoo/examples/zipformer/python/convert.py" joiner-epoch-99-avg-1.onnx "$soc" fp joiner.rknn
cp "$zoo/examples/zipformer/model/"vocab.txt .
sha256sum *.rknn
