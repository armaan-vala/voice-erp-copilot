"""
TTS smoke test — text se Hindi audio banata hai aur play karta hai.
Usage:  python scripts/test_tts.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.tts import speak  # noqa: E402

TEXT = (
    "Namaste! Main aapka business co-pilot hoon. "
    "Aaj ki top customer Bombay Electric Co hai, "
    "aur June ki total sales ek crore sattar lakh rupaye rahi."
)

if __name__ == "__main__":
    out = speak(TEXT, "tts_test.mp3")
    print("Audio saved:", out)
    try:
        os.startfile(out)   # Windows default player me khulega
        print("Playing... (agar awaaz aaye to TTS working hai)")
    except Exception as e:  # noqa: BLE001
        print("Play nahi hua, par file bani hai. Manually kholo:", out, "|", e)
