"""
Text-to-Speech using Kokoro (neural, multilingual) — primary per project doc.

Windows setup note:
  Kokoro needs espeak-ng for phonemes. Easiest install in the conda env:
      conda install -c conda-forge espeak-ng
  (or download espeak-ng MSI from its GitHub releases).

If Kokoro/espeak give trouble, set TTS_BACKEND="edge" and `pip install edge-tts`
for a zero-setup fallback (Microsoft neural voices, Hindi/Gujarati supported).
"""

import os
from functools import lru_cache

from app.config import settings  # noqa: F401  (side effect: loads .env into os.environ)

TTS_BACKEND = os.getenv("TTS_BACKEND", "kokoro")   # "kokoro" | "edge"

# Kokoro writes WAV; edge-tts produces MP3. Callers use this to label the audio
# they stream to the browser so it picks the right MIME type.
AUDIO_FORMAT = "mp3" if TTS_BACKEND == "edge" else "wav"

# Kokoro Hindi voices: hf_alpha, hf_beta (female), hm_omega, hm_psi (male)
KOKORO_VOICE = os.getenv("KOKORO_VOICE", "hf_alpha")
KOKORO_LANG = os.getenv("KOKORO_LANG", "h")        # 'h' = Hindi, 'a' = US English


@lru_cache(maxsize=1)
def _kokoro_pipeline():
    from kokoro import KPipeline
    return KPipeline(lang_code=KOKORO_LANG)


def _speak_kokoro(text: str, out_path: str) -> str:
    import numpy as np
    import soundfile as sf

    pipeline = _kokoro_pipeline()
    chunks = []
    for _, _, audio in pipeline(text, voice=KOKORO_VOICE):
        chunks.append(audio)
    if not chunks:
        raise RuntimeError("Kokoro produced no audio")
    audio = np.concatenate(chunks)
    sf.write(out_path, audio, 24000)
    return out_path


def _speak_edge(text: str, out_path: str) -> str:
    import asyncio
    import edge_tts

    # hi-IN-SwaraNeural (female), hi-IN-MadhurNeural (male), gu-IN-DhwaniNeural
    voice = os.getenv("EDGE_VOICE", "hi-IN-SwaraNeural")

    async def _run():
        communicate = edge_tts.Communicate(text, voice)
        await communicate.save(out_path)

    asyncio.run(_run())
    return out_path


def speak(text: str, out_path: str = "response.wav") -> str:
    """Synthesize `text` to an audio file, return the path."""
    if TTS_BACKEND == "edge":
        return _speak_edge(text, out_path)
    return _speak_kokoro(text, out_path)
