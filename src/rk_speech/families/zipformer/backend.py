"""Bilingual RKNN Model Zoo Zipformer transducer and request-local caches."""
from contextlib import ExitStack
from pathlib import Path

import kaldi_native_fbank as kaldi
import numpy as np

from ...audio import SAMPLE_RATE
from ...rknn import open_graph

SEGMENT = 103
SHIFT = 96
DEPTHS = (192, 96, 48, 24, 96)


def initial_state():
    states = [np.zeros((2, 1), np.int64) for _ in DEPTHS]
    states += [np.zeros((2, 1, 256), np.float32) for _ in DEPTHS]
    states += [np.zeros((2, 1, 192, n), np.float32) for n in DEPTHS]
    states += [np.zeros((2, 1, 96, n), np.float32) for n in DEPTHS] * 2
    states += [np.zeros((2, 256, 30, 1), np.float32) for _ in DEPTHS] * 2
    return states


class Zipformer:
    def __init__(self, directory: Path):
        self.vocab = {}
        for line in (directory / "vocab.txt").read_text().splitlines():
            text, token = line.rsplit(maxsplit=1)
            self.vocab[int(token)] = text
        with ExitStack() as stack:
            self.encoder, self.decoder, self.joiner = [
                self._load(stack, directory / f"{name}.rknn")
                for name in ("encoder", "decoder", "joiner")
            ]
            self.resources = stack.pop_all()

    @staticmethod
    def _load(stack, path):
        graph = open_graph(path)
        stack.callback(graph.release)
        return graph

    def close(self):
        self.resources.close()

    @staticmethod
    def features(audio):
        options = kaldi.FbankOptions()
        options.frame_opts.samp_freq = SAMPLE_RATE
        options.frame_opts.dither = 0
        options.frame_opts.snip_edges = False
        options.mel_opts.num_bins = 80
        options.mel_opts.high_freq = -400
        bank = kaldi.OnlineFbank(options)
        bank.accept_waveform(SAMPLE_RATE, audio.tolist())
        bank.input_finished()
        return np.array([bank.get_frame(i) for i in range(bank.num_frames_ready)], np.float32)

    @staticmethod
    def infer(graph, inputs, count=1):
        result = graph.inference(inputs=inputs)
        if not result or len(result) != count:
            raise RuntimeError("Zipformer inference returned incomplete outputs")
        return result

    def transcribe(self, audio, language):
        if len(audio) < SAMPLE_RATE // 10 or np.max(np.abs(audio)) < 1e-4:
            return ""
        features = self.features(audio)
        states = initial_state()
        tokens = [0, 0]
        decoder = self.infer(self.decoder, [np.array([tokens], np.int64)])[0]
        for start in range(0, len(features), SHIFT):
            frames = features[start:start + SEGMENT]
            if len(frames) < SEGMENT:
                frames = np.pad(frames, ((0, SEGMENT - len(frames)), (0, 0)), constant_values=-23.02585)
            encoded, *states = self.infer(self.encoder, [frames[None], *states], 36)
            states = [np.ascontiguousarray(x.transpose(0, 2, 3, 1)) if x.ndim == 4 else x for x in states]
            for frame in encoded[0]:
                scores = self.infer(self.joiner, [frame[None], decoder])[0]
                token = int(np.argmax(scores))
                if token not in (0, 1, 2):
                    tokens.append(token)
                    decoder = self.infer(self.decoder, [np.array([tokens[-2:]], np.int64)])[0]
        return "".join(self.vocab.get(token, "") for token in tokens[2:]).replace("▁", " ").strip()


open_model = Zipformer
