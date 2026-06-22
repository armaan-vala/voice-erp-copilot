# Vyapaar Co-Pilot — React Frontend

Agentic, streaming voice UI for the ERP co-pilot (Vite + React).
Features: live token-by-token answers (ChatGPT-style), visible agent workflow
(transcript → intent → SQL → answer), smart mic (auto-stop on silence), barge-in,
and a **voice reply toggle** (text-only by default, 🔊 on-demand).

## Prerequisites
- **Node.js 18+** (React needs Node, separate from Python/conda).
  Check: `node -v`. If missing, install from https://nodejs.org (LTS).
- The **backend running** (FastAPI) — see below.

## Run (needs 2 things running)

**Terminal 1 — backend (your conda env):**
```bash
conda activate erp
uvicorn app.main:app --reload
```

**Terminal 2 — frontend:**
```bash
cd frontend-react
npm install        # first time only
npm run dev
```
Then open the URL Vite prints (usually http://localhost:5173).

> The frontend talks to the backend over WebSocket at `ws://<host>:8000/ws/voice`.
> If your backend runs elsewhere, edit `src/config.js`.

## Using it
- **Type** a question and hit Enter, or click **🎙️** to talk.
- With mic on: just **speak, then pause** — it auto-detects you stopped and processes.
- **🔊 Voice toggle** (top-right): off = text only; on = also speaks the reply.
- **Barge-in:** while it's speaking, start talking — the voice stops.

## Tuning the mic (if needed)
`src/config.js`:
- `SPEECH_THRESH` (0.025) — raise if it triggers on noise, lower if it misses soft speech.
- `SILENCE_MS` (1300) — how long a pause ends your turn.

## Notes
- Mic works on `localhost` over http (browsers allow it). For a LAN IP you'd need https.
- The old single-file `frontend/index.html` is superseded by this React app.
