# ROADMIND AI — Render Free Single-Service Dockerfile
FROM node:22-slim AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./backend/
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist
COPY seed-data/ /app/seed-data/

RUN useradd --create-home --shell /bin/bash appuser \
    && chmod 444 /app/seed-data/roadmind.db \
    && chmod -R a+rX /app/seed-data/page_images \
    && mkdir -p /tmp/roadmind-runtime/uploads /tmp/roadmind-runtime/reports /tmp/roadmind-runtime/page_images \
    && chown -R appuser:appuser /app /tmp/roadmind-runtime

USER appuser

ENV PORT=10000 \
    DATA_DIR=/tmp/roadmind-runtime \
    NHAI_SOURCE_DIR=/tmp/roadmind-runtime/nhai-source \
    DATABASE_URL=sqlite:////tmp/roadmind-runtime/roadmind.db \
    SEED_DATABASE_PATH=/app/seed-data/roadmind.db \
    FREE_TIER_DEMO_MODE=true \
    PYTHONUNBUFFERED=1

EXPOSE 10000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s \
  CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"10000\")}/health')"

CMD ["sh", "-c", "exec uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-10000} --workers 1"]
