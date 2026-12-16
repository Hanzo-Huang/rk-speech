"""Greedy decoding for the Rockchip Whisper Base 20-second export."""
import base64
from contextlib import ExitStack
from pathlib import Path

import numpy as np

from ...audio import SAMPLE_RATE
from ...rknn import open_graph

LANGUAGE_TOKEN = {"en": 50259, "zh": 50260}
EOT = 50257
TOKEN_WINDOW = 12
FFT_SIZE = 400
HOP = 160
FRAMES = 2000


class WhisperBase:
    def __init__(self, directory: Path):
        self.filters = np.loadtxt(directory / "mel_80_filters.txt", dtype=np.float32).reshape(80, 201)
        self.window = np.hanning(FFT_SIZE + 1)[:-1].astype(np.float32)
        self.vocab = {}
        for line in (directory / "vocab_zh.txt").read_text().splitlines():
            token, _, value = line.partition(" ")
            if int(token) < EOT:
                self.vocab[int(token)] = b" " if value == "=" else base64.b64decode(value + "===")
        with ExitStack() as stack:
            self.encoder = open_graph(directory / "encoder.rknn")
            stack.callback(self.encoder.release)
            self.decoder = open_graph(directory / "decoder.rknn")
            stack.callback(self.decoder.release)
            self.resources = stack.pop_all()

    def close(self):
        self.resources.close()

    def mel(self, audio: np.ndarray) -> np.ndarray:
        centered = np.pad(audio, FFT_SIZE // 2, mode="reflect")
        frames = np.lib.stride_tricks.sliding_window_view(centered, FFT_SIZE)[::HOP][:-1]
        power = (np.abs(np.fft.rfft(frames * self.window, axis=-1)) ** 2).astype(np.float32)
        log = np.log10(np.maximum(self.filters @ power.T, 1e-10))
        normalized = (np.maximum(log, log.max() - 8) + 4) / 4
        result = np.zeros((1, 80, FRAMES), dtype=np.float32)
        result[0, :, :normalized.shape[1]] = normalized
        return result

    def transcribe(self, audio: np.ndarray, language: str | None) -> str:
        if len(audio) < SAMPLE_RATE // 10 or np.max(np.abs(audio)) < 1e-4:
            return ""
        encoded = self.encoder.inference(inputs=[self.mel(audio)])
        if not encoded:
            raise RuntimeError("Whisper encoder returned no output")
        prompt = [50258, LANGUAGE_TOKEN[language or "en"], 50359, 50363]
        generated = []
        for _ in range(128):
            # The reference fills unused prefix positions with copies of the prompt.
            history = generated[-(TOKEN_WINDOW - len(prompt)):]
            prefix = (prompt * 3)[:TOKEN_WINDOW - len(history)]
            tokens = np.array([prefix + history], dtype=np.int64)
            decoded = self.decoder.inference(inputs=[tokens, encoded[0]])
            if not decoded:
                raise RuntimeError("Whisper decoder returned no output")
            token = int(np.argmax(decoded[0].reshape(-1, decoded[0].shape[-1])[-1, : EOT + 1]))
            if token == EOT:
                break
            generated.append(token)
        return b"".join(self.vocab.get(token, b"") for token in generated).decode("utf-8", errors="replace").strip()


open_model = WhisperBase
