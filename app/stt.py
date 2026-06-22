"""
Speech-to-Text using faster-whisper (CPU friendly, multilingual).
Auto-detects Hindi / English / Gujarati / Hinglish.

First run downloads the model. Heavy dep:
    pip install -r requirements-voice.txt

Accuracy levers:
  STT_MODEL env -> "small" (fast, default) | "medium" (much better Hinglish, slower, ~1.5GB)
  An initial_prompt biases Whisper toward our business vocabulary so mixed
  Hindi+English words (profit, brand, sales, Polycab...) are heard correctly.
"""

import os
from functools import lru_cache

from app.config import settings  # noqa: F401  (side effect: loads .env into os.environ)

MODEL_SIZE = os.getenv("STT_MODEL", "small")   # "small" | "medium"

# Domain hint — dramatically improves recognition of business/Hinglish terms.
INITIAL_PROMPT = (
    "Yeh ek business ERP voice assistant hai. Common shabd: sales, profit, revenue, "
    "customer, customers, brand, stock, inventory, purchase, supplier, payment, outstanding, "
    "top, sabse zyada, kitna, bata, dikha. Brands: Polycab, Anchor, Finolex, Havells, KEI. "
    "Example: sabse zyada profit kis brand ne diya, top 5 customers bata, June ki sales kitni thi."
)


@lru_cache(maxsize=1)
def _model():
    from faster_whisper import WhisperModel
    # int8 = fast on CPU. Use device="cuda" if you have an NVIDIA GPU.
    return WhisperModel(MODEL_SIZE, device="cpu", compute_type="int8")


def transcribe(audio_path: str, language: str | None = None) -> dict:
    """
    Transcribe an audio file (wav/mp3/m4a/ogg).
    language=None lets Whisper auto-detect. Pass 'hi'/'en'/'gu' to force.
    Returns {"text": ..., "language": ...}.
    """
    segments, info = _model().transcribe(
        audio_path,
        language=language,
        initial_prompt=INITIAL_PROMPT,
        vad_filter=True,                 # skip silence
        beam_size=5,
        # default temperature fallback [0.0..1.0] kicks in when output looks
        # repetitive/garbled (compression_ratio_threshold) -> kills repeat loops
        condition_on_previous_text=False,
        compression_ratio_threshold=2.4,
        no_speech_threshold=0.6,
    )
    text = " ".join(seg.text.strip() for seg in segments).strip()
    return {"text": text, "language": info.language, "lang_prob": round(info.language_probability, 2)}
