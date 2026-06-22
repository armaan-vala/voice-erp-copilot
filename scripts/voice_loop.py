"""
Continuous voice conversation — ek hi session, lagataar baat-cheet.

- Models sirf EK BAAR load hote hain (har turn fast, dobara reload nahi).
- Conversation memory poore session bhar rehti hai => follow-up chalega:
      "Top customer kaun hai?"  ->  "Usne kitna profit diya?"
- Push-to-talk: [Enter] dabao -> bolo. 'q' + Enter = exit.

Usage:
    python scripts/voice_loop.py            # 6 sec record window
    python scripts/voice_loop.py 8          # 8 sec window
"""

import os
import sys
import warnings

warnings.filterwarnings("ignore")
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np            # noqa: E402
import sounddevice as sd      # noqa: E402
import soundfile as sf        # noqa: E402

SAMPLE_RATE = 16000
SILENCE_THRESHOLD = 0.012
SESSION = "voice_session"


def record(seconds: int) -> str | None:
    print(f"🎤 BOLO ab! ({seconds} sec)")
    audio = sd.rec(int(seconds * SAMPLE_RATE), samplerate=SAMPLE_RATE, channels=1, dtype="float32")
    sd.wait()
    if float(np.abs(audio).max()) < SILENCE_THRESHOLD:
        print("⚠️  Awaaz nahi aayi — mic check karo / thoda zor se bolo.")
        return None
    path = os.path.join(os.path.dirname(__file__), "_last_input.wav")
    sf.write(path, audio, SAMPLE_RATE)
    return path


def main(seconds: int):
    print("⏳ Models load ho rahe hain (ek baar)... pehli baar medium model ~1.5GB download hoga.")
    from app.stt import transcribe, _model
    from app.query_engine import ask
    from app.tts import speak

    _model()  # warm up STT so the first question is also fast
    print("\n✅ Ready! Business co-pilot sun raha hai.\n   [Enter] = bolo  |  'q' = band karo\n")

    while True:
        try:
            cmd = input("> ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            break
        if cmd in ("q", "quit", "exit", "bye"):
            break

        wav = record(seconds)
        if wav is None:
            continue
        try:
            stt = transcribe(wav)
        finally:
            if os.path.exists(wav):
                os.unlink(wav)

        text = stt["text"].strip()
        print(f"📝 Aapne kaha : {text}   (lang: {stt['language']})")
        if not text:
            continue

        res = ask(text, session_id=SESSION)
        print(f"💬 {res['answer']}\n")

        out = speak(res["answer"], "answer.mp3")
        try:
            os.startfile(out)   # background me bajega; aap turant agla sawaal bol sakte ho
        except Exception:        # noqa: BLE001
            print("Audio:", out)

    print("\n👋 Band kar diya. Phir milte hain!")


if __name__ == "__main__":
    secs = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    main(secs)
