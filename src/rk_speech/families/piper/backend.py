"""Piper encoder on the CPU and fixed-window decoder on the Rockchip NPU."""
import io
import json
import wave
from pathlib import Path

import numpy as np
import onnxruntime
from piper import PiperConfig, PiperVoice, SynthesisConfig
from rknnlite.api import RKNNLite

from ...common import InvalidSpeechInput


class RknnPiperVoice(PiperVoice):
    @property
    def sample_rate(self) -> int:
        return self.config.sample_rate

    @property
    def speakers(self) -> list[dict]:
        if self.config.num_speakers <= 1:
            return []
        names = {index: name for name, index in (self.config.speaker_id_map or {}).items()}
        return [{"id": index, "name": names.get(index, str(index))}
                for index in range(self.config.num_speakers)]

    @classmethod
    def open(cls, directory: Path):
        decoders = list(directory.glob("decoder_rk*.rknn"))
        if len(decoders) != 1:
            raise ValueError(f"Expected one Piper RKNN decoder in {directory}, found {len(decoders)}")
        config = PiperConfig.from_dict(json.loads((directory / "config.json").read_text()))
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = 2
        encoder = onnxruntime.InferenceSession(
            str(directory / "encoder.onnx"), options, providers=["CPUExecutionProvider"]
        )

        decoder = RKNNLite()
        try:
            if (code := decoder.load_rknn(str(decoders[0]))) != 0:
                raise RuntimeError(f"Cannot load RKNN model {directory.name} (error {code})")
            if (code := decoder.init_runtime(core_mask=RKNNLite.NPU_CORE_AUTO)) != 0:
                raise RuntimeError(f"Cannot initialize RKNN for {directory.name} (error {code})")
            dims = decoder.rknn_runtime.get_tensor_attr(0).dims
            if len(dims) < 3 or dims[2] < 1:
                raise RuntimeError(f"Unexpected RKNN decoder input dimensions: {list(dims)}")

            voice = cls(session=encoder, config=config)
            voice.decoder = decoder
            voice.chunk_size = int(dims[2])
            return voice
        except Exception:
            decoder.release()
            raise

    def close(self) -> None:
        self.decoder.release()

    def phoneme_ids_to_audio(
        self, phoneme_ids: list[int], syn_config: SynthesisConfig | None = None
    ) -> np.ndarray:
        options = syn_config if syn_config is not None else SynthesisConfig()
        scales = np.array(
            [
                self.config.noise_scale if options.noise_scale is None else options.noise_scale,
                self.config.length_scale if options.length_scale is None else options.length_scale,
                self.config.noise_w_scale if options.noise_w_scale is None else options.noise_w_scale,
            ],
            dtype=np.float32,
        )
        inputs = {
            "input": np.array([phoneme_ids], dtype=np.int64),
            "input_lengths": np.array([len(phoneme_ids)], dtype=np.int64),
            "scales": scales,
        }
        if self.config.num_speakers > 1:
            inputs["sid"] = np.array([options.speaker_id or 0], dtype=np.int64)

        latent, mask, *speaker = self.session.run(None, inputs)
        if self.config.num_speakers <= 1:
            speaker = []
        chunks = []
        for start in range(0, latent.shape[-1], self.chunk_size):
            stop = start + self.chunk_size
            latent_chunk = latent[..., start:stop]
            mask_chunk = mask[..., start:stop]
            frame_count = latent_chunk.shape[-1]
            padding = self.chunk_size - frame_count
            if padding:
                pad_width = ((0, 0), (0, 0), (0, padding))
                latent_chunk = np.pad(latent_chunk, pad_width)
                mask_chunk = np.pad(mask_chunk, pad_width)

            tensors = [np.ascontiguousarray(tensor, dtype=np.float32)
                       for tensor in (latent_chunk, mask_chunk, *speaker)]
            outputs = self.decoder.inference(inputs=tensors, data_format="nchw")
            if not outputs or outputs[0].size == 0:
                raise RuntimeError("The RKNN decoder returned no audio")
            samples = outputs[0].reshape(-1)
            chunks.append(samples[: samples.size * frame_count // self.chunk_size])

        if not chunks:
            raise InvalidSpeechInput("Enter text with pronounceable characters for this voice.")
        return np.concatenate(chunks).astype(np.float32, copy=False)

    def wav(self, text: str, speed: float, speaker_id: int | None = None) -> bytes:
        output = io.BytesIO()
        options = SynthesisConfig(speaker_id=speaker_id, length_scale=self.config.length_scale / speed)
        with wave.open(output, "wb") as stream:
            stream.setparams((1, 2, self.config.sample_rate, 0, "NONE", "not compressed"))
            self.synthesize_wav(text, stream, syn_config=options, set_wav_format=False)
        if output.tell() <= 44:
            raise InvalidSpeechInput("Enter text with pronounceable characters for this voice.")
        return output.getvalue()


open_model = RknnPiperVoice.open
