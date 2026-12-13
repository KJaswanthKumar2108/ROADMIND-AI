# ROADMIND AI — Render Free Single-Service Deployment Guide

## Architecture Overview
- **Single Web Service (`roadmind-ai`)**: Runs inside one Docker container on Render's **Free** plan (`512 MB` RAM, no persistent disk).
- **Same-Origin Serving**: FastAPI (`backend.app.main:app`) serves the compiled React + Vite SPA (`/` and `/assets/*`) and all `/api/*` endpoints on `0.0.0.0:$PORT` (default `10000`).
- **Immutable Baseline Database & Previews**: `seed-data/roadmind.db` is packaged read-only at `/app/seed-data/roadmind.db` (containing all **15** NHAI documents, **774** pages, **126** TCS intervals, **1,289** cost formula errors, **33** environmental obligations, and **6** audit findings), alongside compact rendered drawing previews in `/app/seed-data/page_images/` (including `Netrang Road Furniture Drawing.pdf` and `NH 753B - Plan & Profile.pdf`).
- **Runtime Working Database**: At startup, if `/tmp/roadmind-runtime/roadmind.db` does not exist, it is initialized via SQLite's `backup()` API from `/app/seed-data/roadmind.db` and verified with `PRAGMA integrity_check;`.

## Render Free Limitations & Public Security
- Render Free uses **ephemeral container storage** (`/tmp/roadmind-runtime`).
- Changes, uploaded documents, audit comments, and generated reports persist during the active container session, **but are lost on service spin-down, restart, or redeploy**, at which point the original NHAI baseline dataset is restored from `/app/seed-data/roadmind.db`.
- Administrative export endpoints (`/api/admin/backup-db`, `/api/admin/export-uploads`) return `403 Forbidden` when `FREE_TIER_DEMO_MODE=true` so anonymous public visitors cannot download the database or runtime uploads.

## Render Dashboard Setup
1. Push this repository to GitHub (`main` branch).
2. In Render Dashboard, click **New + → Blueprint** (to use `render.yaml`) or **New + → Web Service** connected to `KJaswanthKumar2108/ROADMIND-AI`.
3. Confirm settings:
   - **Runtime:** Docker
   - **Plan:** Free
   - **Health Check Path:** `/health`
4. Optionally add `GEMINI_API_KEY` in **Environment Variables** (if omitted, the deterministic retrieval & OpenCV fallbacks remain active).
5. Deploy and verify `https://<your-service>.onrender.com/health` and `https://<your-service>.onrender.com/`.
