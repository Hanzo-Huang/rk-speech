"""Build-only Kokoro Heart path: ORT prefix and native RKNN ConvOnly tail."""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort

from ....common import InvalidSpeechInput
from ....metadata import packaged_model

UPSTREAM = Path(__file__).with_name("kokoro_convonly_upstream")
sys.path.insert(0, str(UPSTREAM))
from rkvoice_stream.backends.tts.kokoro_convonly import (  # noqa: E402
    KokoroConvOnlyBackend, KokoroConvOnlyConfig,
)
from rkvoice_stream.backends.tts.kokoro_convonly_prefix import PrefixBoundary  # noqa: E402


class _OrtPrefix:
    def __init__(self, path: Path):
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 6
        opts.inter_op_num_threads = 1
        self.session = ort.InferenceSession(str(path), opts, providers=["CPUExecutionProvider"])
        self.names = [o.name for o in self.session.get_outputs()]

    def run_prefix(self, tensors):
        started = time.perf_counter()
        outputs = self.session.run(None, {k: np.ascontiguousarray(tensors[k], dtype=np.float32)
                                          for k in ("x", "s", "har")})
        values = dict(zip(self.names, outputs))
        j1 = np.ascontiguousarray(values["/inner/Add_3_output_0"], dtype=np.float32)
        film = []
        for block in (3, 4, 5):
            for stage in range(3):
                for half in (1, 2):
                    key = f"/inner/resblocks.{block}/adain{half}.{stage}/fc/Gemm_output_0"
                    film.append(values[key])
        gamma = np.ascontiguousarray(np.stack([x[:, :128] for x in film], axis=1), dtype=np.float32)
        beta = np.ascontiguousarray(np.stack([x[:, 128:] for x in film], axis=1), dtype=np.float32)
        expected = (1, 128, int(tensors["x"].shape[-1]) * 60 + 1)
        if j1.shape != expected or gamma.shape != (1, 18, 128) or beta.shape != (1, 18, 128):
            raise RuntimeError("ORT Kokoro prefix output ABI mismatch")
        if not all(np.isfinite(x).all() for x in (j1, gamma, beta)):
            raise RuntimeError("ORT Kokoro prefix returned non-finite tensors")
        return PrefixBoundary(j1, gamma, beta, {"ort_prefix_ms": (time.perf_counter()-started)*1000})


class KokoroConvOnlyVoice:
    sample_rate = 24000

    def __init__(self, directory: Path):
        directory = Path(directory)
        bundle = directory / "bundle"
        model = packaged_model(directory.parent)
        cfg = KokoroConvOnlyConfig(model.get("platform", "rk3576"), bundle,
                                   manifest_sha256=model["bundle"]["manifest_sha256"])
        self.backend = KokoroConvOnlyBackend(cfg)
        self.backend.preload()
        self.backend.prefix = _OrtPrefix(directory / "kokoro-prefix-ort.onnx")
        # Keep the measured eSpeak IPA path; avoid pulling Misaki at runtime.
        vocab = self.backend.frontend.vocab
        def factory(route):
            if route != "a":
                raise InvalidSpeechInput("Only English is supported by this voice.")
            def phonemize(text):
                result = subprocess.run(["espeak-ng", "-q", "--ipa", "-v", "en-us", "--stdin"],
                                        input=text, text=True, capture_output=True, check=True, timeout=15).stdout
                return "".join(c for c in result if c in vocab and c != "$")
            return phonemize
        self.backend.frontend.g2p_factory = factory
        # Do not permit an accidental CPU waveform fallback outside measured profiles.
        original = self.backend._render_segment
        def render(prepared, profile, *args, **kwargs):
            if profile.get("fallback"):
                raise InvalidSpeechInput("This text duration is outside the Kokoro NPU profiles.")
            return original(prepared, profile, *args, **kwargs)
        self.backend._render_segment = render
        cfg_json = json.loads((bundle / "frontend" / "config.json").read_text())
        self._vocab = cfg_json["vocab"]

    def wav(self, text: str, speed: float) -> bytes:
        if not any(c.isalnum() for c in text):
            raise InvalidSpeechInput("Enter pronounceable English text.")
        phonemes = subprocess.run(["espeak-ng", "-q", "--ipa", "-v", "en-us", "--stdin"],
                                  input=text, text=True, capture_output=True, check=True, timeout=15).stdout
        if not any(c in self._vocab for c in phonemes):
            raise InvalidSpeechInput("Enter pronounceable English text.")
        prepared, _profile = self.backend._prepare_candidate(text, "en", speed, ())
        if prepared.natural_D < 160:
            raise InvalidSpeechInput("This optimized voice requires at least 160 duration frames of speech.")
        wav, _metadata = self.backend.synthesize(text, speed=speed, language="en", voice="af_heart")
        return wav

    def close(self):
        self.backend.close()


open_model = KokoroConvOnlyVoice
