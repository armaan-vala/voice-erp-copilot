"""
Full voice loop: mic se bolo -> Whisper sunega -> DB query -> awaaz me jawab.

Usage:
    python scripts/voice_chat.py            # 6 sec record, ek sawaal
    python scripts/voice_chat.py 8          # 8 sec record

Bolo jaise: "Top 5 customers bata"  /  "June ki sales kitni thi"
"""

import os
import sys
import time
import warnings

# --- clean output: hide harmless library warnings ---
warnings.filterwarnings("ignore")
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np            # noqa: E402
import sounddevice as sd      # noqa: E402
import soundfile as sf        # noqa: E402

SAMPLE_RATE = 16000
SILENCE_THRESHOLD = 0.012     # niche = "kuch suna hi nahi"


def record(seconds: int) -> str | None:
    # countdown so user knows exactly when to speak
    print("\nReady ho jao...")
    for n in (3, 2, 1):
        print(f"  {n}...")
        time.sleep(0.7)
    print("🎤 BOLO ab! (recording", seconds, "sec)")

    audio = sd.rec(int(seconds * SAMPLE_RATE), samplerate=SAMPLE_RATE, channels=1, dtype="float32")
    sd.wait()
    print("✅ Recording done, processing...")

    peak = float(np.abs(audio).max())
    if peak < SILENCE_THRESHOLD:
        print(f"\n⚠️  Awaaz capture nahi hui (peak={peak:.4f}).")
        print("   - Mic on/plugged hai? Windows me sahi input device select hai?")
        print("   - 'BOLO ab!' dikhte hi turant aur thoda zor se bolo.")
        return None

    path = os.path.join(os.path.dirname(__file__), "_last_input.wav")
    sf.write(path, audio, SAMPLE_RATE)
    return path


def main(seconds: int):
    wav = record(seconds)
    if wav is None:
        return

    from app.stt import transcribe       # lazy import (loads model on first use)
    from app.query_engine import ask
    from app.tts import speak

    stt = transcribe(wav)
    print(f"\n📝 Aapne kaha : {stt['text']}   (lang: {stt['language']})")
    if not stt["text"].strip():
        print("Kuch sunai nahi diya. Dobara try karo.")
        return

    res = ask(stt["text"], session_id="voice")
    print(f"🔎 SQL    : {res.get('sql')}")
    print(f"💬 Answer : {res['answer']}")

    out = speak(res["answer"], "answer.mp3")
    try:
        os.startfile(out)
    except Exception:  # noqa: BLE001
        print("Audio file:", out)


if __name__ == "__main__":
    secs = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    main(secs)
