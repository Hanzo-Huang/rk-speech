# syntax=docker/dockerfile:1
ARG RKNN_VERSION=2.3.2
ARG SPEECH_ENGINE=piper
FROM --platform=$BUILDPLATFORM python:3.11-slim-bookworm AS models
WORKDIR /build
COPY models/catalog.json scripts/download_models.py ./
COPY tools/conversion/extract_kokoro_prefix.py ./
ARG RKNN_VERSION
ARG SPEECH_ENGINE
ARG PIPER_VOICE=en_US-amy-medium
ARG MODEL_ID
RUN --mount=type=secret,id=hf_token \
    python download_models.py --catalog catalog.json --output /models \
    --engine "$SPEECH_ENGINE" --voice "${MODEL_ID:-$PIPER_VOICE}" --rknn-version "$RKNN_VERSION"
RUN if [ "$SPEECH_ENGINE" = kokoro-convonly ]; then \
    python -m pip install --no-cache-dir onnx==1.18.0 \
    && python extract_kokoro_prefix.py /models/heart-fast/bundle/generator-dynamic-hardened.onnx /models/heart-fast/kokoro-prefix-ort.onnx; \
    fi

FROM python:3.11-slim-bookworm AS runtime
ARG TARGETARCH
ARG RKNN_VERSION
ARG SPEECH_ENGINE
LABEL org.opencontainers.image.title="RK Speech"
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY requirements/base.txt requirements/${SPEECH_ENGINE}.txt ./requirements/
RUN test "$TARGETARCH" = arm64 \
    && apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl libatomic1 libdrm2 libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && upstream="https://raw.githubusercontent.com/airockchip/rknn-toolkit2/v${RKNN_VERSION}" \
    && wheel="rknn_toolkit_lite2-${RKNN_VERSION}-cp311-cp311-manylinux_2_17_aarch64.manylinux2014_aarch64.whl" \
    && curl --fail --silent --show-error --location --retry 5 --retry-all-errors --connect-timeout 25 \
        "$upstream/rknpu2/runtime/Linux/librknn_api/aarch64/librknnrt.so" -o /usr/lib/librknnrt.so \
    && curl --fail --silent --show-error --location --retry 5 --retry-all-errors --connect-timeout 25 \
        "$upstream/rknn-toolkit-lite2/packages/$wheel" -o "/tmp/$wheel" \
    && python -m pip install -r "requirements/$SPEECH_ENGINE.txt" "/tmp/$wheel" \
    && python -m pip check \
    && rm "/tmp/$wheel"
RUN if [ "$SPEECH_ENGINE" = matcha ] || [ "$SPEECH_ENGINE" = kokoro ] || [ "$SPEECH_ENGINE" = kokoro-convonly ]; then \
    apt-get update && apt-get install -y --no-install-recommends espeak-ng \
    && rm -rf /var/lib/apt/lists/*; fi

FROM runtime AS app
COPY rk_speech/ ./rk_speech/
COPY --from=models /models /app/models
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --start-period=45s \
    CMD curl -fsS http://127.0.0.1:8080/healthz || exit 1
CMD ["uvicorn", "rk_speech.app:app", "--host", "0.0.0.0", "--port", "8080", "--limit-concurrency", "16"]
