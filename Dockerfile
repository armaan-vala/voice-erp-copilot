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
    API_HOST=0.0.0.0
WORKDIR /app

# Python deps
COPY requirements.txt .
RUN pip install -r requirements.txt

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
