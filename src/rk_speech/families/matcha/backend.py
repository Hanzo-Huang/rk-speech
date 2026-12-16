"""Matcha acoustic inference on the CPU, with an RKNN HiFi-GAN vocoder."""
from pathlib import Path
import subprocess

import numpy as np
import onnxruntime

from ...common import InvalidSpeechInput, pcm_wav
from ...rknn import open_graph

WINDOW = 256
CONTEXT = 32
STRIDE = WINDOW - 2 * CONTEXT
HOP = 256


class MatchaVoice:
    def __init__(self, directory: Path):
        self.vocab = {}
        for line in (directory / "tokens.txt").read_text().splitlines():
            fields = line.rsplit(maxsplit=1)
            if fields:
                self.vocab[fields[0] if len(fields) == 2 else " "] = int(fields[-1])
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = 2
        self.acoustic = onnxruntime.InferenceSession(str(directory / "acoustic.onnx"), options,
                                                    providers=["CPUExecutionProvider"])
        metadata = self.acoustic.get_modelmeta().custom_metadata_map
        self.sample_rate = int(metadata["sample_rate"])
        self.use_boundaries = metadata.get("use_eos_bos", "0") == "1"
        self.pad = int(metadata["pad_id"])
        self.vocoder = open_graph(directory / "vocoder.rknn")

    def close(self):
        self.vocoder.release()

    def tokens(self, text: str) -> np.ndarray:
        if not any(char.isalnum() for char in text):
            raise InvalidSpeechInput("Enter pronounceable English text.")
        phones = subprocess.run(
            ["espeak-ng", "-q", "--ipa", "-v", "en-us", "--stdin"],
            input=text, text=True, capture_output=True, check=True, timeout=10,
        ).stdout
        phonemes = " ".join(phones.split())
        ids = [self.vocab[char] for char in phonemes if char in self.vocab]
        if not ids:
            raise InvalidSpeechInput("Enter pronounceable English text.")
        if self.use_boundaries:
            ids = [self.vocab["^"], *ids, self.vocab["$"]]
        blanked = np.full((1, len(ids) * 2 + 1), self.pad, dtype=np.int64)
        blanked[0, 1::2] = ids
        return blanked

    def wav(self, text: str, speed: float) -> bytes:
        tokens = self.tokens(text)
        names = [item.name for item in self.acoustic.get_inputs()]
        values = [tokens, np.array([tokens.shape[1]], np.int64),
                  np.array([0.667], np.float32), np.array([1 / speed], np.float32)]
        mel = self.acoustic.run(None, dict(zip(names, values, strict=True)))[0]
        if mel.ndim != 3 or mel.shape[1] != 80 or not mel.shape[2] or not np.isfinite(mel).all():
            raise RuntimeError("Matcha returned an invalid mel spectrogram")
        frame_count = mel.shape[2]
        chunks = []
        for start in range(0, frame_count, STRIDE):
            left = max(0, min(start - CONTEXT, frame_count - WINDOW))
            right = min(start + STRIDE, frame_count)
            segment = mel[:, :, left:left + WINDOW]
            segment = np.pad(segment, ((0, 0), (0, 0), (0, WINDOW - segment.shape[2])), mode="edge")
            result = self.vocoder.inference(inputs=[np.ascontiguousarray(segment)], data_format="nchw")
            if not result or result[0].size != WINDOW * HOP:
                raise RuntimeError("HiFi-GAN returned an invalid waveform shape")
            chunks.append(result[0].reshape(-1)[(start - left) * HOP:(right - left) * HOP])
        audio = np.concatenate(chunks)
        if not np.isfinite(audio).all():
            raise RuntimeError("HiFi-GAN returned invalid audio")
        return pcm_wav(audio, self.sample_rate)


open_model = MatchaVoice
