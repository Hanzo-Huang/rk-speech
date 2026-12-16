"""Kokoro Heart synthesis with a fixed-window BERT encoder on RK3576 NPU."""
import json
import subprocess
from pathlib import Path

import numpy as np
import onnxruntime

from ...common import InvalidSpeechInput, pcm_wav
from ...rknn import open_graph

WINDOW = 512
BERT_OUTPUT = "/encoder/bert_encoder/Add_output_0"
ATTENTION_BIAS = "kokoro_attention_bias"


class KokoroVoice:
    """Kokoro Heart with masked fixed-window BERT inference on the RK3576 NPU."""

    sample_rate = 24000
    max_tokens = 510

    def __init__(self, directory: Path):
        directory = Path(directory)
        tokenizer = json.loads((directory / "tokenizer.json").read_text(encoding="utf-8"))
        self.vocab = tokenizer["model"]["vocab"]
        settings_path = directory / "kokoro.json"
        settings = json.loads(settings_path.read_text(encoding="utf-8")) if settings_path.is_file() else {}
        self.language = settings.get("language", "en-us")
        self.voice_id = settings.get("voice", "af_heart")
        if self.language not in {"en-us", "zh"}:
            raise RuntimeError(f"Unsupported Kokoro language: {self.language}")
        self.voice = np.fromfile(directory / "voices" / f"{self.voice_id}.bin", dtype=np.float32)
        if self.voice.size % 256:
            raise RuntimeError("Kokoro Heart voice data has an invalid size")
        self.voice = self.voice.reshape(-1, 1, 256)
        if self.voice.shape[0] < self.max_tokens:
            raise RuntimeError("Kokoro Heart voice data lacks required style vectors")

        self._g2p = None
        if self.language == "zh":
            from misaki import zh
            # The pinned 1.0 ONNX tokenizer uses IPA character IDs. Misaki's
            # newer 1.1 frontend emits Bopomofo symbols absent from that vocab.
            self._g2p = zh.ZHG2P()

        self.encoder = open_graph(directory / "kokoro-bert-512.rknn")
        try:
            options = onnxruntime.SessionOptions()
            options.intra_op_num_threads = 2
            options.inter_op_num_threads = 1
            self.session = onnxruntime.InferenceSession(
                str(directory / "kokoro-cpu.onnx"),
                options,
                providers=["CPUExecutionProvider"],
            )
            self.inputs = {item.name for item in self.session.get_inputs()}
            expected = {"input_ids", "style", "speed", BERT_OUTPUT}
            if self.inputs != expected:
                raise RuntimeError(f"Unexpected Kokoro CPU graph inputs: {sorted(self.inputs)}")
        except Exception:
            self.encoder.release()
            raise

    def close(self):
        self.encoder.release()
        self.session = None

    def tokens(self, text: str) -> list[int]:
        if not any(char.isalnum() for char in text):
            raise InvalidSpeechInput("Enter pronounceable text.")
        try:
            if self.language == "en-us":
                phonemes = subprocess.run(
                    ["espeak-ng", "-q", "--ipa", "-v", "en-us", "--stdin"],
                    input=text, text=True, capture_output=True, check=True, timeout=15,
                ).stdout
            else:
                result = self._g2p(text)
                phonemes = result[0] if isinstance(result, tuple) else result
        except (OSError, subprocess.SubprocessError) as error:
            raise RuntimeError("eSpeak NG phonemization failed") from error
        # The tokenizer's normalizer removes characters outside its IPA alphabet.
        ids = [self.vocab[char] for char in phonemes if char in self.vocab and char != "$" ]
        if not ids:
            raise InvalidSpeechInput("Enter pronounceable text for the selected Kokoro language.")
        if len(ids) > self.max_tokens:
            raise InvalidSpeechInput("This text is too long for Kokoro.")
        return ids

    def wav(self, text: str, speed: float) -> bytes:
        ids = self.tokens(text)
        # Voice files contain rows for lengths 1..510 (row 0 is the 1-token style).
        style = self.voice[len(ids) - 1]
        actual_ids = [0, *ids, 0]
        padded_ids = np.zeros((1, WINDOW), dtype=np.int32)
        padded_ids[0, : len(actual_ids)] = actual_ids
        attention_bias = np.full((1, 1, 1, WINDOW), -10000.0, dtype=np.float32)
        attention_bias[..., : len(actual_ids)] = 0.0
        encoded = self.encoder.inference(
            inputs=[padded_ids, attention_bias], data_format="nchw"
        )
        if not encoded or encoded[0].shape != (1, WINDOW, 512):
            shape = None if not encoded else tuple(encoded[0].shape)
            raise RuntimeError(f"Kokoro BERT returned an invalid tensor shape: {shape}")
        hidden = np.ascontiguousarray(encoded[0][:, : len(actual_ids), :], dtype=np.float32)
        inputs = {
            "input_ids": np.asarray([actual_ids], dtype=np.int64),
            "style": np.ascontiguousarray(style, dtype=np.float32),
            "speed": np.asarray([speed], dtype=np.float32),
            BERT_OUTPUT: hidden,
        }
        audio = self.session.run(None, inputs)[0]
        if audio.ndim != 2 or audio.shape[0] != 1 or audio.shape[1] == 0:
            raise RuntimeError("Kokoro returned an invalid waveform shape")
        samples = np.asarray(audio[0], dtype=np.float32)
        if not np.isfinite(samples).all() or not np.any(np.abs(samples) > 1e-7):
            raise RuntimeError("Kokoro returned invalid or silent audio")
        return pcm_wav(samples, self.sample_rate)


open_model = KokoroVoice
