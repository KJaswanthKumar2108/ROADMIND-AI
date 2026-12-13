# ROADMIND AI — The Intelligent Operating System for National Highways

Chainage-aware, cross-document highway engineering assurance platform built for the NHAI Hackathon (NH-753B: GJ/MH Border–Sagbara–Dediapada–Netrang, Design Ch. 116+670 to 172+900, 56.230 km).

## Architecture
- **Backend**: FastAPI + SQLAlchemy + SQLite (WAL) + PyMuPDF + pdfplumber + OpenPyXL + python-pptx + OpenCV + ReportLab + Google Gen AI SDK (`google-genai`).
- **Frontend**: React 18 + TypeScript + Vite + Tailwind CSS + Recharts + Lucide Icons.
- **Deployment**: Single-service FastAPI app serving both `/api/*` and the compiled React SPA (`frontend/dist`).

## Quick Start (Local)

1. **NHAI Source Dataset**:
   All **15** NH-753B source files in `./data/nhai-source/` are pre-indexed into `./seed-data/roadmind.db` (with compact drawing previews in `./seed-data/page_images/`) for Render Free deployment. Raw PDFs >100 MB (`NH 753B - Plan & Profile.pdf` 355.75 MB, `Netrang Road Furniture Drawing.pdf` 280.37 MB) remain local and are excluded from git.

2. **Configure Environment**:
   Copy `.env.example` to `.env` and optionally set `GEMINI_API_KEY` (the app includes a full deterministic retrieval and OpenCV fallback when no key is set).

3. **Backend Setup & Tests**:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   pytest tests/
   ```

4. **Frontend Build**:
   ```bash
   cd frontend
   npm install
   npm run build
   cd ..
   ```

5. **Run Single-Service Application**:
   ```bash
   .venv\Scripts\uvicorn.exe backend.app.main:app --host 127.0.0.1 --port 8000
   ```
   Open `http://127.0.0.1:8000`.

## Docker Deployment
```bash
docker build -t roadmind-ai .
docker run -d -p 8000:8000 -v $(pwd)/data:/app/data -e GEMINI_API_KEY=your_key roadmind-ai
```
