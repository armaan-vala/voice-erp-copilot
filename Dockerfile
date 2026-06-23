# syntax=docker/dockerfile:1

# ─────────────────────────────────────────────────────────────
# Stage 1 — build the React voice UI into static assets
# ─────────────────────────────────────────────────────────────
FROM node:20-alpine AS web
WORKDIR /web
COPY frontend-react/package*.json ./
RUN npm ci
COPY frontend-react/ ./
RUN npm run build                      # -> /web/dist

# ─────────────────────────────────────────────────────────────
# Stage 2 — Python runtime (API + served SPA, text + voice-ready)
# Core deps only by default; heavy STT/TTS deps are opt-in.
# ─────────────────────────────────────────────────────────────
FROM python:3.11-slim AS runtime
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    API_HOST=0.0.0.0 \
    STT_MODEL=small \
    TTS_BACKEND=edge
WORKDIR /app

# ffmpeg = decode the browser's webm/opus audio for Whisper
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Core Python deps (API + NL->SQL + text)
COPY requirements.txt .
RUN pip install -r requirements.txt

# Voice deps — lean path: faster-whisper (STT, ctranslate2, no torch) +
# edge-tts (TTS over Microsoft neural voices, no torch). Kept OUT of the image:
# torch-heavy Kokoro and the unused chromadb / sentence-transformers (long-term
# memory not yet wired) and sounddevice (local CLI only). Note: edge-tts needs
# internet at runtime; for fully-offline TTS set TTS_BACKEND=kokoro + add its deps.
RUN pip install "faster-whisper>=1.0" "edge-tts>=6.1"

# Pre-download the Whisper model so the first voice request is fast (and offline-capable)
RUN python -c "from faster_whisper import WhisperModel; WhisperModel('small', device='cpu', compute_type='int8')"

# Application source + the CSV "true data source"
COPY app/ ./app/
COPY scripts/ ./scripts/
COPY data/ ./data/
COPY generate_dataset.py DATA_DICTIONARY.md ./

# Built frontend from stage 1
COPY --from=web /web/dist ./frontend-react/dist

# Build the SQLite database from CSVs at image-build time (no API key needed)
RUN python scripts/load_data.py

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
