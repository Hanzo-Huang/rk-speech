"""Load the packaged engine without importing dependencies for other engines."""


def open_voice(engine, directory):
    if engine == "piper":
        from .piper import RknnPiperVoice

        return RknnPiperVoice.open(directory)
    if engine == "mms-tts":
        from .mms import MmsEnglishVoice, MmsTTSVoice

        if (directory / "vocab.json").is_file() and (directory / "runtime.json").is_file():
            return MmsTTSVoice.open(directory)
        return MmsEnglishVoice.open(directory)
    if engine == "whisper":
        from .whisper import WhisperBase

        return WhisperBase(directory)
    if engine == "zipformer":
        from .zipformer import Zipformer

        return Zipformer(directory)
    if engine == "matcha":
        from .matcha import MatchaVoice

        return MatchaVoice(directory)

    if engine == "sensevoice":
        from .sensevoice import SenseVoice

        return SenseVoice(directory)
    if engine in {"kokoro", "kokoro-zh"}:
        from .kokoro import KokoroVoice

        return KokoroVoice(directory)
    if engine == "kokoro-convonly":
        from .kokoro_convonly import KokoroConvOnlyVoice

        return KokoroConvOnlyVoice(directory)

    raise ValueError(f"Unsupported speech engine: {engine}")
