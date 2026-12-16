"""MMS-TTS inference for the Rockchip model zoo's split RKNN graphs."""
import json
import unicodedata
from pathlib import Path

import numpy as np
import onnxruntime
from rknnlite.api import RKNNLite

from ...common import InvalidSpeechInput, pcm_wav
from ...rknn import open_graph

TOKEN_COUNT = 200
FRAME_COUNT = 400
HOP_LENGTH = 256
VOCAB = {char: index for index, char in enumerate(
    ["k", "'", "z", "y", "u", "d", "h", "e", "s", "w", "–", "3", "c", "p",
     "-", "1", "j", "m", "i", " ", "f", "l", "o", "0", "b", "r", "a", "4",
     "2", "n", "_", "x", "v", "t", "q", "5", "6", "g"]
)}
# The reference export treats periods and similar punctuation as separators.
IGNORED_PUNCTUATION = ".,!?;:\"()…¡¿"


class _OnnxMmsEncoder:
    """CPU encoder for the MMS duration branch, whose RKNN export is inaccurate."""

    def __init__(self, path: Path):
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        self.session = onnxruntime.InferenceSession(
            str(path), options, providers=["CPUExecutionProvider"]
        )
        inputs = {item.name: item.type for item in self.session.get_inputs()}
        if inputs != {"input_ids": "tensor(int64)", "attention_mask": "tensor(int64)"}:
            raise ValueError(f"Unexpected MMS ONNX encoder inputs: {inputs}")

    def inference(self, inputs, **_kwargs):
        if len(inputs) != 2:
            raise ValueError("The MMS ONNX encoder requires token IDs and an attention mask")
        return self.session.run(None, {"input_ids": inputs[0], "attention_mask": inputs[1]})

    def release(self) -> None:
        self.session = None


def encode_text(
    text: str,
    vocab: dict[str, int] = VOCAB,
    token_count: int = TOKEN_COUNT,
    language_name: str = "English",
) -> tuple[np.ndarray, np.ndarray]:
    text = unicodedata.normalize("NFC", " ".join(text.lower().replace("’", "'").split()))
    if any(char not in vocab and char not in IGNORED_PUNCTUATION for char in text):
        raise InvalidSpeechInput(f"MMS-TTS {language_name} contains unsupported characters in the script.")
    tokens = [vocab[char] for char in text if char in vocab]
    if not tokens or not any(char.isalnum() for char in text):
        raise InvalidSpeechInput(f"Enter pronounceable {language_name} text.")
    if 2 * len(tokens) + 1 > token_count:
        raise InvalidSpeechInput(f"Use a shorter script for MMS-TTS {language_name}.")
    ids = np.zeros((1, token_count), dtype=np.int64)
    ids[0, 1:2 * len(tokens):2] = tokens
    mask = np.zeros_like(ids)
    mask[0, :2 * len(tokens) + 1] = 1
    return ids, mask


class MmsEnglishVoice:
    sample_rate = 16000

    def __init__(self, encoder: RKNNLite, decoder: RKNNLite):
        self.encoder = encoder
        self.decoder = decoder
        self.token_count = TOKEN_COUNT
        self.frame_count = FRAME_COUNT
        self.hop_length = HOP_LENGTH
        self.language_name = "English"
        self.noise = np.random.default_rng(42).standard_normal((1, 192, FRAME_COUNT), dtype=np.float32)

    @classmethod
    def open(cls, directory: Path):
        encoder = open_graph(directory / "encoder.rknn")
        try:
            decoder = open_graph(directory / "decoder.rknn")
        except Exception:
            encoder.release()
            raise
        return cls(encoder, decoder)

    def close(self) -> None:
        try:
            self.decoder.release()
        finally:
            self.encoder.release()

    def wav(self, text: str, speed: float) -> bytes:
        ids, mask = encode_text(text)
        return self._wav_encoded(ids, mask, speed, "English")

    def _wav_encoded(self, ids: np.ndarray, mask: np.ndarray, speed: float, language_name: str) -> bytes:
        encoded = self.encoder.inference(inputs=[ids, mask])
        if not encoded or len(encoded) != 4:
            raise RuntimeError("The MMS encoder returned an unexpected number of outputs")
        log_duration, input_mask, means, log_variances = encoded
        durations = np.ceil(np.exp(log_duration.astype(np.float32)) * input_mask / speed)
        if not np.isfinite(durations).all():
            raise RuntimeError("The MMS encoder returned invalid durations")
        ends = np.cumsum(durations.reshape(self.token_count))
        duration = int(ends[-1])
        if duration > self.frame_count:
            raise InvalidSpeechInput(f"This script exceeds the MMS-TTS {language_name} audio window. Use a shorter script or faster speed.")
        if duration < 1:
            raise InvalidSpeechInput("The model could not derive any speech from this script.")

        frames = np.arange(self.frame_count)
        starts = np.concatenate(([0], ends[:-1]))
        spans = (frames[:, None] >= starts) & (frames[:, None] < ends)
        attention = spans[None, None, :, :].astype(np.float32)
        output_mask = (frames < duration)[None, None, :].astype(np.float32)
        tensors = [np.ascontiguousarray(x, dtype=np.float32)
                   for x in (attention, output_mask, means, log_variances, self.noise)]
        decoded = self.decoder.inference(inputs=tensors, data_format="nchw")
        if not decoded or decoded[0].size < duration * self.hop_length:
            raise RuntimeError("The MMS decoder returned incomplete audio")
        audio = decoded[0].reshape(-1)[:duration * self.hop_length]
        if not np.isfinite(audio).all():
            raise RuntimeError("The MMS decoder returned invalid audio")
        return pcm_wav(audio, self.sample_rate)


class MmsTTSVoice(MmsEnglishVoice):
    """Language-generic MMS runtime; metadata and character IDs are exported with each model."""

    def __init__(self, encoder, decoder: RKNNLite, vocab: dict[str, int], metadata: dict):
        super().__init__(encoder, decoder)
        self.vocab = vocab
        self.token_count = int(metadata["token_count"])
        self.frame_count = int(metadata["frame_count"])
        self.hop_length = int(metadata.get("hop_length", HOP_LENGTH))
        self.language_name = str(metadata["language_name"])
        self.sample_rate = int(metadata.get("sample_rate", self.sample_rate))
        self.noise = np.random.default_rng(42).standard_normal(
            (1, 192, self.frame_count), dtype=np.float32
        )

    @classmethod
    def open(cls, directory: Path):
        vocab_path = directory / "vocab.json"
        metadata_path = directory / "runtime.json"
        vocab = json.loads(vocab_path.read_text(encoding="utf-8"))
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        if not isinstance(vocab, dict) or not vocab or any(
            not isinstance(char, str) or not isinstance(index, int) for char, index in vocab.items()
        ):
            raise ValueError("MMS-TTS vocab.json must map individual characters to integer token IDs")
        if int(metadata.get("blank_id", 0)) != 0:
            raise ValueError("This MMS-TTS graph contract requires blank_id 0")
        if (
            int(metadata.get("token_count", 0)) != TOKEN_COUNT
            or int(metadata.get("frame_count", 0)) != FRAME_COUNT
            or int(metadata.get("hop_length", 0)) != HOP_LENGTH
            or int(metadata.get("sample_rate", 0)) != cls.sample_rate
        ):
            raise ValueError("MMS-TTS metadata does not match the fixed 200-token, 400-frame, 16 kHz graph contract")
        if metadata.get("encoder_backend", "rknn") == "onnx-cpu":
            encoder = _OnnxMmsEncoder(directory / "encoder.onnx")
        elif metadata.get("encoder_backend", "rknn") == "rknn":
            encoder = open_graph(directory / "encoder.rknn")
        else:
            raise ValueError("Unsupported MMS encoder_backend in runtime.json")
        try:
            decoder = open_graph(directory / "decoder.rknn")
        except Exception:
            encoder.release()
            raise
        return cls(encoder, decoder, vocab, metadata)

    def wav(self, text: str, speed: float) -> bytes:
        ids, mask = encode_text(text, self.vocab, self.token_count, self.language_name)
        return self._wav_encoded(ids, mask, speed, self.language_name)


def open_model(directory: Path):
    if (directory / "vocab.json").is_file() and (directory / "runtime.json").is_file():
        return MmsTTSVoice.open(directory)
    return MmsEnglishVoice.open(directory)
