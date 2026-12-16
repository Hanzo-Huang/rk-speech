"""Shared TTS backend errors and WAV serialization."""
import io
import wave

import numpy as np


class InvalidSpeechInput(ValueError):
    """The selected model cannot synthesize the supplied text or settings."""


def pcm_wav(samples: np.ndarray, sample_rate: int) -> bytes:
    output = io.BytesIO()
    with wave.open(output, "wb") as stream:
        stream.setparams((1, 2, sample_rate, 0, "NONE", "not compressed"))
        stream.writeframes(np.clip(samples * 32767, -32767, 32767).astype("<i2").tobytes())
    return output.getvalue()
