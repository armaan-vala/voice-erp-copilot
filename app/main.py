"""FastAPI entrypoint for the ERP Co-Pilot.

Run:  uvicorn app.main:app --reload
Docs: http://127.0.0.1:8000/docs
"""

import base64
import json
import os
import tempfile

from fastapi import FastAPI, File, Form, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.config import settings, BASE_DIR
from app.database import run_query
from app.query_engine import ask, ask_stream

app = FastAPI(title="ERP Business Co-Pilot", version="0.3.0")

# Built React SPA (run `npm run build` in frontend-react/ to (re)generate dist).
DIST = BASE_DIR / "frontend-react" / "dist"
FRONTEND = DIST / "index.html"

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve the React build's hashed JS/CSS at /assets (API routes stay above this).
if (DIST / "assets").exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")


class AskRequest(BaseModel):
    question: str
    session_id: str = "default"


@app.get("/")
def home():
    """Serve the React voice co-pilot SPA (built into frontend-react/dist)."""
    if FRONTEND.exists():
        return FileResponse(FRONTEND)
    return HTMLResponse(
        "<h2>Frontend not built</h2><p>Run <code>npm install &amp;&amp; npm run build</code> "
        "inside <code>frontend-react/</code>, then reload.</p>",
        status_code=503,
    )


@app.get("/health")
def health():
    try:
        n = run_query("SELECT COUNT(*) AS c FROM sales")[0]["c"]
        return {"status": "ok", "sales_rows": n, "model": settings.groq_model}
    except Exception as e:  # noqa: BLE001
        return {"status": "db_error", "detail": str(e)}


@app.post("/ask")
def ask_endpoint(req: AskRequest):
    """Natural-language business question -> SQL -> Hinglish answer (text)."""
    return ask(req.question, session_id=req.session_id)


@app.post("/voice")
async def voice_endpoint(
    audio: UploadFile = File(...),
    session_id: str = Form("default"),
    speak_reply: bool = Form(False),
):
    """
    Voice question: audio upload -> Whisper STT -> query engine -> answer.
    If speak_reply=true, also returns a synthesized audio file path.
    (Voice deps: pip install -r requirements-voice.txt)
    """
    from app.stt import transcribe  # lazy import so core API runs without voice deps

    suffix = os.path.splitext(audio.filename or "audio.wav")[1] or ".wav"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(await audio.read())
        tmp_path = tmp.name

    try:
        stt = transcribe(tmp_path)
    finally:
        os.unlink(tmp_path)

    result = ask(stt["text"], session_id=session_id)
    result["transcript"] = stt["text"]
    result["detected_language"] = stt["language"]

    if speak_reply:
        from app.tts import speak
        out = speak(result["answer"], out_path=tempfile.mktemp(suffix=".wav"))
        result["audio_path"] = out

    return result


@app.get("/audio")
def get_audio(path: str):
    """Serve a generated TTS audio file."""
    return FileResponse(path, media_type="audio/wav")


# ---------------------------------------------------------------------------
# WebSocket: live agentic voice/text loop (powers the streaming frontend)
# ---------------------------------------------------------------------------
async def _stream_pipeline(ws: WebSocket, question: str, session_id: str, speak: bool):
    """Run ask_stream() and push every step event to the client, then TTS audio."""
    final = None
    for ev in ask_stream(question, session_id):   # each next() blocks on its step, then we send
        if ev["type"] == "done":
            final = ev["result"]
            await ws.send_json({"type": "done", "intent": final.get("intent"),
                                "row_count": final.get("row_count", 0)})
        else:
            await ws.send_json(ev)

    if speak and final and final.get("answer"):
        try:
            from app.tts import speak as tts_speak, AUDIO_FORMAT
            out = tts_speak(final["answer"], out_path=tempfile.mktemp(suffix="." + AUDIO_FORMAT))
            with open(out, "rb") as f:
                audio = f.read()
            os.unlink(out)
            await ws.send_json({"type": "audio", "format": AUDIO_FORMAT,
                                "b64": base64.b64encode(audio).decode()})
        except Exception as e:  # noqa: BLE001
            await ws.send_json({"type": "tts_error", "message": str(e)})

    await ws.send_json({"type": "end"})


@app.websocket("/ws/voice")
async def ws_voice(ws: WebSocket):
    """
    Protocol (client -> server):
      - JSON {"mode":"text","question":"...","session_id":"web"}   -> typed question
      - JSON {"mode":"voice","session_id":"web"} THEN one binary msg (audio bytes)
    Server -> client: a stream of JSON events:
      {"type":"transcript"|"step"|"intent"|"sql"|"answer"|"done"|"audio"|"end"|"error", ...}
    """
    await ws.accept()
    try:
        while True:
            msg = await ws.receive()
            if msg.get("type") == "websocket.disconnect":
                break
            text = msg.get("text")
            if not text:
                continue
            ctrl = json.loads(text)
            session_id = ctrl.get("session_id", "web")
            mode = ctrl.get("mode", "text")

            speak = bool(ctrl.get("speak", False))      # voice reply only when asked

            try:
                await _handle_turn(ws, ctrl, mode, session_id, speak)
            except Exception as e:  # noqa: BLE001  (never let one bad turn kill the socket)
                await ws.send_json({"type": "error", "message": f"server error: {e}"})
                await ws.send_json({"type": "end"})
    except WebSocketDisconnect:
        pass


async def _handle_turn(ws, ctrl, mode, session_id, speak):
    if mode == "text":
        q = (ctrl.get("question") or "").strip()
        if q:
            await _stream_pipeline(ws, q, session_id, speak=speak)
        else:
            await ws.send_json({"type": "error", "message": "empty question"})
            await ws.send_json({"type": "end"})

    elif mode == "voice":
        audio_msg = await ws.receive()          # next frame = binary audio
        audio = audio_msg.get("bytes")
        if not audio:
            await ws.send_json({"type": "error", "message": "no audio received"})
            await ws.send_json({"type": "end"})
            return
        await ws.send_json({"type": "step", "label": "Sun raha hoon (audio process)..."})
        from app.stt import transcribe
        with tempfile.NamedTemporaryFile(delete=False, suffix=".webm") as tmp:
            tmp.write(audio)
            path = tmp.name
        try:
            stt = transcribe(path)
        finally:
            os.unlink(path)
        await ws.send_json({"type": "transcript", "text": stt["text"],
                            "language": stt.get("language")})
        if stt["text"].strip():
            # voice input usually wants a voice reply unless client says otherwise
            await _stream_pipeline(ws, stt["text"], session_id, speak=ctrl.get("speak", True))
        else:
            await ws.send_json({"type": "step", "label": "Kuch sunai nahi diya, dobara boliye."})
            await ws.send_json({"type": "end"})
