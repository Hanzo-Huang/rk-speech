"""SenseVoice Small CTC inference on a Rockchip NPU."""
from pathlib import Path
import re

import kaldi_native_fbank as kaldi
import numpy as np
import sentencepiece as spm

from ...audio import SAMPLE_RATE
from ...rknn import open_graph

FEATURES = 560
FRAMES = 344
LANGUAGE_ROWS = {"auto": 0, "zh": 3, "en": 4, "yue": 7, "ja": 11, "ko": 12}


class SenseVoice:
    """Single-pass, 20-second SenseVoice Small encoder with greedy CTC decode."""

    def __init__(self, directory: Path):
        directory = Path(directory)
        self.cmvn_add, self.cmvn_scale = self._load_cmvn(directory / "am.mvn")
        self.embedding = np.load(directory / "embedding.npy").astype(np.float32)
        self.tokenizer = spm.SentencePieceProcessor(model_file=str(
            directory / "chn_jpn_yue_eng_ko_spectok.bpe.model"))
        encoders = list(directory.glob("sense-voice-encoder.*.fp16-scaled.rknn"))
        if len(encoders) != 1:
            raise ValueError("Expected exactly one SenseVoice encoder graph")
        self.encoder = open_graph(encoders[0])

    def close(self):
        self.encoder.release()

    @staticmethod
    def _load_cmvn(path):
        blocks = [np.fromstring(block, sep=" ", dtype=np.float32)
                  for block in re.findall(r"\[([^\]]*)\]", path.read_text())]
        blocks = [block for block in blocks if block.size == FEATURES]
        if len(blocks) < 2:
            raise ValueError(f"Invalid SenseVoice CMVN file: {path}")
        return blocks[0], blocks[1]

    @staticmethod
    def _fbank(audio):
        opts = kaldi.FbankOptions()
        opts.frame_opts.samp_freq = SAMPLE_RATE
        opts.frame_opts.dither = 0.0
        opts.frame_opts.window_type = "hamming"
        opts.frame_opts.snip_edges = True
        opts.mel_opts.num_bins = 80
        fb = kaldi.OnlineFbank(opts)
        fb.accept_waveform(SAMPLE_RATE, (audio * 32768.0).tolist())
        fb.input_finished()
        return np.stack([fb.get_frame(i) for i in range(fb.num_frames_ready)]).astype(np.float32)

    @staticmethod
    def _lfr(features):
        # LFR(m=7,n=6), with replicated endpoints as in the SenseVoice export.
        total, m, n = features.shape[0], 7, 6
        padded = np.vstack((np.tile(features[0], (3, 1)), features))
        rows = []
        for start in range(0, total, n):
            window = padded[start:start + m]
            if len(window) < m:
                window = np.vstack((window, np.tile(features[-1], (m - len(window), 1))))
            rows.append(window.reshape(-1))
        return np.asarray(rows, dtype=np.float32)

    def transcribe(self, audio: np.ndarray, language: str = "auto") -> str:
        audio = np.asarray(audio, dtype=np.float32).reshape(-1)
        if len(audio) < SAMPLE_RATE // 10 or not np.any(np.abs(audio) >= 1e-4):
            return ""
        if len(audio) > SAMPLE_RATE * 20:
            raise ValueError("SenseVoice accepts audio up to 20 seconds.")
        feats = self._lfr(self._fbank(audio))
        feats = (feats + self.cmvn_add) * self.cmvn_scale
        lang = (language or "auto").lower()
        if lang not in LANGUAGE_ROWS:
            raise ValueError(f"Unsupported SenseVoice language: {language}")
        # Prompt frames: language, event, speech, text normalization with ITN.
        prompt = self.embedding[[LANGUAGE_ROWS[lang], 1, 2, 14]]
        valid = min(FRAMES, len(feats) + len(prompt))
        payload = np.zeros((1, FRAMES, FEATURES), dtype=np.float32)
        n = min(len(feats), FRAMES - len(prompt))
        payload[0, :4] = prompt
        payload[0, 4:4 + n] = feats[:n]
        outputs = self.encoder.inference(inputs=[payload])
        if not outputs:
            raise RuntimeError("SenseVoice encoder returned no output")
        logits = np.asarray(outputs[0]).reshape(-1, outputs[0].shape[-1])[:valid]
        ids = logits.argmax(axis=-1).tolist()
        collapsed, previous = [], -1
        for index, token in enumerate(ids[4:], start=4):
            if token != previous and token != 0:
                collapsed.append(token)
            previous = token
        text = "".join(self.tokenizer.id_to_piece(token) for token in collapsed)
        text = text.replace("▁", " ")
        return re.sub(r"<\|[^|]*\|>", "", text).strip()


open_model = SenseVoice
