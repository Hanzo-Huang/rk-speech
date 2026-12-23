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
curl --fail --location --retry 3 -o whisper_encoder_base_20s.onnx https://ftrg.zbox.filez.com/v2/delivery/data/95f00b0fc900458ba134f8b180b3f7a1/examples/whisper/whisper_encoder_base_20s.onnx
printf '%s  %s\n' bb3b84cae0bbecf22d07f3dc1406390edcb4e2efcaa90db996816538294c3e09 whisper_encoder_base_20s.onnx | sha256sum --check
"$python" "$zoo/examples/whisper/python/convert.py" whisper_encoder_base_20s.onnx "$soc" fp encoder.rknn
curl --fail --location --retry 3 -o whisper_decoder_base_20s.onnx https://ftrg.zbox.filez.com/v2/delivery/data/95f00b0fc900458ba134f8b180b3f7a1/examples/whisper/whisper_decoder_base_20s.onnx
printf '%s  %s\n' c7dae5e7685050babf92babeca09cf25e40fb3b394265c34b501afe2270cfd18 whisper_decoder_base_20s.onnx | sha256sum --check
"$python" "$zoo/examples/whisper/python/convert.py" whisper_decoder_base_20s.onnx "$soc" fp decoder.rknn
cp "$zoo/examples/whisper/model/"{mel_80_filters.txt,vocab_zh.txt} .
sha256sum *.rknn
