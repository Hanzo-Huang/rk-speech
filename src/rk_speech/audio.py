"""Decode local WAV uploads for the 16 kHz ASR engines."""
import io
import math
import wave

import numpy as np
from scipy.signal import resample_poly

from .common import InvalidSpeechInput

SAMPLE_RATE = 16000


def read_audio(data: bytes, max_seconds: int) -> np.ndarray:
    try:
        with wave.open(io.BytesIO(data), "rb") as source:
            frames, rate = source.getnframes(), source.getframerate()
            channels, width = source.getnchannels(), source.getsampwidth()
            if width != 2 or channels not in (1, 2) or not 8000 <= rate <= 48000:
                raise InvalidSpeechInput("Use a mono or stereo 16-bit PCM WAV at 8–48 kHz.")
            if frames < 1 or frames > rate * max_seconds:
                raise InvalidSpeechInput(f"Upload a WAV between 0 and {max_seconds} seconds.")
            raw = source.readframes(frames)
    except (EOFError, wave.Error) as error:
        raise InvalidSpeechInput("Upload a valid 16-bit PCM WAV file.") from error
    if len(raw) != frames * channels * width:
        raise InvalidSpeechInput("The WAV file is incomplete.")
    audio = np.frombuffer(raw, dtype="<i2").reshape(-1, channels).mean(axis=1, dtype=np.float32)
    audio /= 32768
    if rate == SAMPLE_RATE:
        return audio
    divisor = math.gcd(rate, SAMPLE_RATE)
    return resample_poly(audio, SAMPLE_RATE // divisor, rate // divisor)
