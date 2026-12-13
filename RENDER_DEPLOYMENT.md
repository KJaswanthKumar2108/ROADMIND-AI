# ROADMIND AI — Render Free Single-Service Deployment Guide

## Architecture Overview
- **Single Web Service (`roadmind-ai`)**: Runs inside one Docker container on Render's **Free** plan (`512 MB` RAM, no persistent disk).
- **Same-Origin Serving**: FastAPI (`backend.app.main:app`) serves the compiled React + Vite SPA (`/` and `/assets/*`) and all `/api/*` endpoints on `0.0.0.0:$PORT` (default `10000`).
- **Immutable Baseline Database**: `seed-data/roadmind.db` is packaged read-only at `/app/seed-data/roadmind.db` (containing all 11 NHAI documents, 622 pages, 126 TCS intervals, 1,289 cost formula errors, 47 environmental obligations, and 6 audit findings).
- **Runtime Working Database**: At startup, if `/tmp/roadmind-runtime/roadmind.db` does not exist, it is initialized via SQLite's `backup()` API from `/app/seed-data/roadmind.db` and verified with `PRAGMA integrity_check;`.

## Render Free Limitations (Important)
- Render Free uses **ephemeral container storage** (`/tmp/roadmind-runtime`).
- Changes, uploaded documents, audit comments, and generated reports persist during the active container session, **but are lost on service spin-down, restart, or redeploy**, at which point the original NHAI baseline dataset is restored from `/app/seed-data/roadmind.db`.
- Use `GET /api/admin/backup-db` (and `GET /api/admin/export-uploads`) to download a consistent SQLite backup or uploaded files before spin-down.

## Render Dashboard Setup
1. Push this repository to GitHub (`main` branch).
2. In Render Dashboard, click **New + → Blueprint** (to use `render.yaml`) or **New + → Web Service** connected to `KJaswanthKumar2108/ROADMIND-AI`.
3. Confirm settings:
   - **Runtime:** Docker
   - **Plan:** Free
   - **Health Check Path:** `/health`
4. Optionally add `GEMINI_API_KEY` in **Environment Variables** (if omitted, the deterministic retrieval & OpenCV fallbacks remain active).
5. Deploy and verify `https://<your-service>.onrender.com/health` and `https://<your-service>.onrender.com/`.
