# 🎙️ Voice ERP Co-Pilot

> A voice-first, multilingual **business analyst** for a B2B electrical wire & cable
> distributor. Speak or type a question in **Hindi / English / Hinglish** — get an
> accurate, spoken business answer pulled live from the company database.

Instead of clicking through dashboards and spreadsheets, the shop owner just asks:

> _"Sabse zyada profit kis brand ne diya?"_ → **"Polycab ne sabse zyada profit ₹2.05 crore diya."**

The assistant understands the question, writes the SQL itself, runs it against the ERP
data, and replies like a sharp analyst — with conversation memory, so follow-ups like
_"uska phone number?"_ just work.

---

## ✨ Highlights

- 🗣️ **Voice-first** — speak naturally; Whisper transcribes, the answer is spoken back (TTS).
- 🌐 **Multilingual / Hinglish** — Hindi, English and code-mixed queries, answers in Roman Hinglish.
- 🧠 **NL → SQL** — one LLM call decides intent and writes a safe, read-only `SELECT`; a guardrail blocks any mutating SQL, with one self-correcting retry on error.
- 💬 **Conversation memory** — resolves references like _"usne / uska / wahi"_ across turns, **persisted to disk** so context survives a restart.
- 📊 **Business Health mode** — one command returns a full snapshot (MTD sales + growth, profit, top product/customer, outstanding, low stock).
- ⚡ **Live streaming UI** — agent steps + token-by-token answer over WebSocket, with **barge-in** (interrupt the bot while it speaks).
- 🛡️ **Grounded** — out-of-scope questions (weather, jokes) are politely declined, never answered with hallucinated business numbers.

---

## 🧪 Quality

An autonomous end-to-end suite (`scripts/test_suite.py`) asks the app **43 real
shop-owner questions** and checks each answer against ground truth computed directly
from the database — covering counts, rankings, money formatting, time filters,
intent routing, anti-hallucination guardrails, and multi-turn context chains.

| Metric | Result |
| --- | --- |
| End-to-end answer accuracy | **43 / 43 (100%)** on the tracked question set |
| Follow-up context chains | ✅ resolved (incl. across server restart) |
| Guardrails (out-of-scope) | ✅ no hallucinated data |

> Note: the suite is self-graded against a static synthetic dataset, and the LLM is
> non-deterministic — treat 100% as "correct on these 43 cases", not a universal guarantee.
> Voice metrics (WER / MOS) and latency are not yet measured.

---

## 🏗️ Architecture

```
                         ┌──────────────────────── Browser (React + Vite) ────────────────────────┐
   🎤 mic ──► VAD ──► WebSocket ──┐                                          live events:          │
   ⌨️ text ───────────────────────┤                       transcript │ steps │ intent │ tokens │ audio
                                  ▼                                                                 ▲
┌──────────────────────────────── FastAPI backend ───────────────────────────────────────────────┘
│                                                                                                  │
│  /ws/voice  ──►  STT (faster-whisper)  ──►  ┌─────────────── Query Engine ───────────────┐       │
│                                             │  1. PLAN  (1 LLM call)                      │       │
│  session memory (SQLite) ◄──────────────────┤     intent: data | chat | health           │       │
│   recent turns + entities                   │     + writes a single read-only SELECT      │       │
│   ("usne / uska / wahi")                    │  2. GUARD + RUN  (safe-SELECT, 1 retry)     │       │
│                                             │  3. ANSWER  (LLM → Hinglish, money hints)   │       │
│                                             └───────────────────┬─────────────────────────┘      │
│                                                                 ▼                                 │
│                                                       SQLite  erp.db  (7 tables + 4 views)        │
│                                                                 ▼                                 │
│                                              TTS (Kokoro / edge) ──► spoken reply ────────────────┘
└──────────────────────────────────────────────────────────────────────────────────────────────────
                                   LLM layer = Groq (Llama 3.x)
```

**Pipeline in words:** voice/text → STT → *plan* (intent + SQL in one LLM call) →
safe-execute SQL (with self-correction) → *answer* (rows → Hinglish) → TTS → voice out.
Session memory feeds context into every plan so follow-ups resolve correctly.

---

## 🧰 Tech stack

| Layer | Choice |
| --- | --- |
| Frontend | React 18 + Vite, Web Audio VAD (barge-in) |
| Backend | FastAPI + Uvicorn, WebSocket streaming |
| LLM | Groq-hosted Llama 3.x (`GROQ_MODEL`) |
| Database | SQLite (`erp.db`) via SQLAlchemy, with analytics views |
| Speech-to-Text | faster-whisper (multilingual, CPU-friendly) |
| Text-to-Speech | Kokoro (primary) / edge-tts (zero-setup fallback) |
| Memory | SQLite session store (`memory.db`) — persists across restart |
| Config | pydantic-settings + `.env` |

---

## 📁 Project structure

```
voice-erp-copilot/
├─ app/                      # FastAPI application
│  ├─ config.py              # env-driven settings
│  ├─ database.py            # SQLAlchemy engine + run_query()
│  ├─ schema_context.py      # DB schema + rules fed to the LLM (NL→SQL)
│  ├─ llm.py                 # Groq client (retry + streaming)
│  ├─ query_engine.py        # plan → guard → run → answer pipeline
│  ├─ business_health.py     # one-shot business snapshot (deterministic SQL)
│  ├─ memory.py              # persistent session memory (memory.db)
│  ├─ stt.py / tts.py        # Whisper STT / Kokoro|edge TTS (lazy-loaded)
│  └─ main.py                # REST + WebSocket; serves the built React SPA at /
├─ frontend-react/           # React + Vite voice UI (npm run build → dist/)
│  └─ src/                    # App, Composer, Message, Orb, VAD
├─ data/                     # 7 CSVs = the TRUE data source
├─ scripts/
│  ├─ load_data.py           # CSV → erp.db (tables, indexes, views)
│  ├─ ask_cli.py             # quick terminal Q&A tester
│  ├─ test_suite.py          # 43-check end-to-end accuracy harness
│  └─ voice_loop.py          # continuous mic conversation (CLI)
├─ generate_dataset.py       # regenerate the synthetic CSVs (seed=42)
├─ DATA_DICTIONARY.md        # schema + ER + change log
├─ requirements.txt          # core deps
└─ requirements-voice.txt    # heavy STT/TTS deps (optional)
```

---

## 🗃️ Data model

Seven tables (regenerated from CSVs in `data/`) plus convenience views the query
engine leans on:

- **Tables:** `products`, `suppliers`, `customers`, `inventory`, `sales`, `purchases`, `payments`
- **Views:** `v_sales_enriched`, `v_outstanding`, `v_purchases_enriched`, `v_low_stock`

Dataset spans **2024-01-01 → 2026-06-19** (~25k sales rows). Full column-level
documentation is in [`DATA_DICTIONARY.md`](DATA_DICTIONARY.md).

---

## 🚀 Quick start (local)

> Prereqs: Python 3.11 (conda recommended), Node 18+, a free [Groq API key](https://console.groq.com).

```bash
# 1. environment
conda create -n erp python=3.11 -y
conda activate erp
pip install -r requirements.txt           # add -r requirements-voice.txt for voice

# 2. secrets
cp .env.example .env                       # then put your GROQ_API_KEY in .env

# 3. build the database from the CSV source
python scripts/load_data.py

# 4. build the web UI (once, or after frontend changes)
cd frontend-react && npm install && npm run build && cd ..

# 5. run everything (API + web UI on one port)
uvicorn app.main:app --reload
#   web UI  → http://127.0.0.1:8000
#   API docs→ http://127.0.0.1:8000/docs
```

### Try it without the browser

```bash
python scripts/ask_cli.py "Top 5 customers bata"
python scripts/test_suite.py          # run the full accuracy suite
python scripts/voice_loop.py          # continuous mic conversation (needs voice deps)
```

---

## 🐳 Docker

```bash
docker compose up --build
# open http://localhost:8000
```

The image builds the React UI, loads `erp.db` from the CSV source, and serves the app.
Provide your key via an `.env` file or `-e GROQ_API_KEY=...`. (Heavy voice deps are
opt-in — see the `Dockerfile`.)

---

## ⚙️ Configuration

All via `.env` (see `.env.example`):

| Variable | Default | Purpose |
| --- | --- | --- |
| `GROQ_API_KEY` | — | **required** — Groq API key |
| `GROQ_MODEL` | `llama-3.3-70b-versatile` | LLM used for plan + answer |
| `STT_MODEL` | `small` | Whisper size (`small` / `medium`) |
| `TTS_BACKEND` | `kokoro` | `kokoro` or `edge` (zero-setup fallback) |
| `API_HOST` / `API_PORT` | `127.0.0.1` / `8000` | server bind |

---

## 🗺️ Roadmap

- [ ] Measure real eval metrics — intent accuracy, end-to-end latency, STT WER, TTS MOS
- [ ] ChromaDB long-term semantic memory layer
- [ ] Auth + multi-tenant (per-business databases)
- [ ] `EXPLAIN`-validate generated SQL before execution
- [ ] Streaming TTS for lower spoken-reply latency

---

## 📄 License

For demonstration / educational use. Dataset is synthetic (generated, seed=42).
