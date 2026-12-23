# syntax=docker/dockerfile:1
ARG RKNN_VERSION=2.3.2
ARG SPEECH_ENGINE=piper
FROM --platform=$BUILDPLATFORM python:3.11-slim-bookworm AS configuration
WORKDIR /build
ENV PYTHONDONTWRITEBYTECODE=1
COPY src/rk_speech/ ./rk_speech/
ARG SPEECH_ENGINE
RUN python -m rk_speech.build runtime --engine "$SPEECH_ENGINE" --output /runtime

FROM configuration AS models
ARG RKNN_VERSION
ARG PIPER_VOICE=en_US-amy-medium
ARG MODEL_ID
ARG ROCKCHIP_SOC=rk3576
RUN --mount=type=secret,id=hf_token \
    model="$MODEL_ID"; \
    if [ -z "$model" ] && [ "$SPEECH_ENGINE" = piper ]; then model="$PIPER_VOICE"; fi; \
    if [ -z "$model" ]; then echo "Set MODEL_ID for $SPEECH_ENGINE." >&2; exit 2; fi; \
    python -m rk_speech.build fetch --output /models \
    --engine "$SPEECH_ENGINE" --model "$model" --rknn-version "$RKNN_VERSION" --soc "$ROCKCHIP_SOC"

FROM python:3.11-slim-bookworm AS runtime
ARG TARGETARCH
ARG RKNN_VERSION
LABEL org.opencontainers.image.title="RK Speech"
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY requirements.txt ./requirements/base.txt
COPY --from=configuration /runtime/requirements.txt /runtime/apt-packages ./requirements/
RUN if [ "$TARGETARCH" != arm64 ]; then \
        echo "RK Speech requires --platform linux/arm64." >&2; exit 2; \
    fi \
    && apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl libatomic1 libdrm2 libgomp1 \
    && xargs -r apt-get install -y --no-install-recommends < requirements/apt-packages \
    && rm -rf /var/lib/apt/lists/* \
    && upstream="https://raw.githubusercontent.com/airockchip/rknn-toolkit2/v${RKNN_VERSION}" \
    && wheel="rknn_toolkit_lite2-${RKNN_VERSION}-cp311-cp311-manylinux_2_17_aarch64.manylinux2014_aarch64.whl" \
    && curl --fail --silent --show-error --location --retry 5 --retry-all-errors --connect-timeout 25 \
        "$upstream/rknpu2/runtime/Linux/librknn_api/aarch64/librknnrt.so" -o /usr/lib/librknnrt.so \
    && curl --fail --silent --show-error --location --retry 5 --retry-all-errors --connect-timeout 25 \
        "$upstream/rknn-toolkit-lite2/packages/$wheel" -o "/tmp/$wheel" \
    && python -m pip install -r requirements/base.txt -r requirements/requirements.txt "/tmp/$wheel" \
    && python -m pip check \
    && rm "/tmp/$wheel"
FROM runtime AS app
COPY --from=configuration /runtime/app/ ./
COPY --from=models /models /app/models
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --start-period=45s \
    CMD curl -fsS http://127.0.0.1:8080/healthz || exit 1
CMD ["uvicorn", "rk_speech.app:app", "--host", "0.0.0.0", "--port", "8080", "--limit-concurrency", "16"]
