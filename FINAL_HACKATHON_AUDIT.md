# ROADMIND AI — Final Hackathon Readiness Audit

**Project:** NH-753B (GJ/MH Border–Sagbara–Dediapada–Netrang), Gujarat  
**Corridor:** Design Chainage `116+670` to `172+900` (`56.230 km`; Schedule A existing length: `56.355 km`)  
**Audit Date:** 2026-12-14  

---

## 1. Verified Features
- **Command Center**: Displays NH-753B project metadata, provenance-badged KPIs (`SOURCE CONTEXT`, `EXTRACTED`, `CALCULATED`, `SIMULATED DEMO`), missing-source alert for `Netrang Road Furniture Drawing.pdf`, 5-step Guided Demonstration Mode, corridor chainage coverage chart, findings severity distribution, and simulated AI-MC progress chart.
- **Highway Digital Twin**: Interactive schematic linear corridor (`116+670` to `172+900`), zoom/pan, chainage search, TCS type filter, all **126** extracted TCS intervals (`0` overlaps, `0` gaps, total length `56,230.0 m`), 23 engineering assets, and segment detail inspector with source page links. Explicitly labelled as a schematic linear corridor (no fabricated GPS coordinates).
- **AI Engineering Copilot**: Retrieval-grounded Q&A with chainage detection, clickable document/page citations, confidence & uncertainty statements, Google Gemini (`google-genai`) structured output when `GEMINI_API_KEY` is configured, and a transparent deterministic retrieval fallback when no key is set.
- **Multimodal Document Intelligence**: Category filtering, full-text/filename search, file upload (`.pdf`, `.xlsx`, `.xls`, `.pptx`, `.png`, `.jpg`, `.jpeg`, `.csv`), source re-ingestion, and multi-tab Document Viewer (Extracted Text, Rendered Page Image, Extracted Tables, Native PDF).
- **Cross-Document Engineering Audit**: `AUD-001` through `AUD-006` with Source A/B evidence excerpts, page numbers, status workflow (`Open`, `Under review`, `Verified`, `Rejected`, `Resolved`), review comments, and CSV export.
- **Construction Monitoring & AI-MC**: Clearly labelled `SIMULATED DEMO DATA` telemetry, configurable illustrative thresholds, manual entry, CSV upload, automated inspection alert generation, and AI/OpenCV site photo inspection with explicit non-certification disclaimer.
- **Predictive Risk**: Deterministic, explainable risk prioritization across pavement investigation, data completeness, construction quality, environmental review, and standards compliance.
- **Cost & Quantity Assurance**: Excel BOQ extraction (`Cost Estimate - Road works (R4) (15.09.2026).xlsx`), worksheet selector, and cell-level formula error register.
- **Environmental Intelligence**: 33 obligations extracted from DPR/schedules (Shoolpaneshwar Wildlife Sanctuary, forest areas, EMP, rainwater harvesting) with manual obligation creation and compliance evidence submission.
- **Compliance, Reports & Audit Trail**: ReportLab PDF and CSV report export + persistent `audit_logs` table.

---

## 2. Issues Discovered (Read-Only Audit)
1. **Document Count Discrepancy (14 vs 11)**: Running `pytest` wrote `test_cost.xlsx`, `test_cost_1.xlsx`, and `test_cost_2.xlsx` into the live `data/roadmind.db` and `data/uploads/` because `tests/test_api.py` did not isolate `DATA_DIR` and `DATABASE_URL`.
2. **TCS Interval Count Discrepancy (135 vs 126)**:
   - `TCS Schedule NH-753B (02-09-2026).pdf` pages 2–5 are headerless continuation tables; `pdfplumber` treated the first data row on each continuation page (Sr. No. `28`, `59`, `90`, `121`) as column headers, dropping **4** intervals (`122` instead of `126`).
   - `Schedule B (NH-753B).pdf` also had **13** summary/slip-road rows parsed into `chainage_segments`, including **3** duplicates and **14** overlaps (`122 + 13 = 135`).
3. **Engineering Audit Evidence & Classification**:
   - `_find_evidence_in_docs` matched Table-of-Contents dot-leader lines (`......`) on early pages for `AUD-001` and `AUD-002` instead of body text.
   - Investigation candidates (`AUD-001`, `AUD-002`, `AUD-003`, `AUD-005`) were auto-promoted to `Verified discrepancy` instead of remaining `Needs engineering review`.
4. **Cost Assurance False Positives (2,668 vs 1,289)**:
   - `_parse_boq_and_cost_findings` assumed the last three numeric cells in any spreadsheet row were `Quantity`, `Rate`, and `Amount`. On summary sheets (`Normative`, `RECAP (HAM)`), those columns represent multi-year/subhead totals, generating **1,382** false-positive `Arithmetic Mismatch` findings alongside **1,289** genuine `#REF!` `Formula Error` findings.

---

## 3. Fixes Applied
1. **Isolated Test Environment** ([tests/test_api.py](file:///c:/MY%20PROGRAMMING/roadmind-ai/tests/test_api.py)): Configured `DATA_DIR`, `NHAI_SOURCE_DIR`, and `DATABASE_URL` to use an isolated `tempfile.mkdtemp` directory so `pytest` never pollutes `data/roadmind.db`. Removed the 3 test files and rebuilt `data/roadmind.db` cleanly (**11** NHAI source documents, **622** pages).
2. **Exact 126-Interval TCS Parsing** ([ingestion.py](file:///c:/MY%20PROGRAMMING/roadmind-ai/backend/app/services/ingestion.py)):
   - Updated `_extract_pdf` to detect chainage patterns in the first row of continuation tables and preserve all data rows.
   - Updated `_parse_tcs_from_tables_and_text` to treat `TCS`-category documents as canonical when present.
   - Result: **126** consecutive TCS intervals (`116+670` to `172+900`), `56,230.0 m` total length, **0 overlaps**, **0 gaps**.
3. **Body-Text Evidence & Honest Classification** ([audit.py](file:///c:/MY%20PROGRAMMING/roadmind-ai/backend/app/services/audit.py)):
   - Updated `_find_evidence_in_docs` to skip TOC dot-leader excerpts when body-text matches exist.
   - Preserved `Needs engineering review` for investigation candidates (`AUD-001`, `AUD-002`, `AUD-003`, `AUD-005`) and `Verified discrepancy` for deterministic discrepancies (`AUD-004`, `AUD-006`).
4. **Column-Header-Aware BOQ Arithmetic Check** ([ingestion.py](file:///c:/MY%20PROGRAMMING/roadmind-ai/backend/app/services/ingestion.py)):
   - Restricted `Quantity x Rate != Amount` checks to sheets with explicit `Qty`/`Quantity`, `Rate`, and `Amount` headers, eliminating all false-positive mismatches while preserving all **1,289** real `#REF!` Excel formula error findings.

---

## 4. Tests Executed & Results
- **Backend (`.\.venv\Scripts\python.exe -m pytest tests/ -v`)**: **5 passed, 0 failed** (`4.31s`).
- **Frontend (`npm run build` in `frontend/`)**: `tsc && vite build` passed with **0 errors**.
- **Database Integrity Check**: Verified **11** documents, **622** pages, **126** TCS intervals (`116+670`–`172+900`, `56,230.0 m`, `0` gaps, `0` overlaps), **1,289** cost formula errors, **33** environmental obligations, **6** audit findings.
- **Docker CLI**: `Docker version 29.8.0` available (`Dockerfile` verified and ready for build).

---

## 5. Remaining Limitations
- `Netrang Road Furniture Drawing.pdf` is absent from `data/nhai-source/` and is transparently reported as `missing`.
- No `GEMINI_API_KEY` is configured in `.env`; AI Copilot and site photo inspection operate in deterministic retrieval and OpenCV fallback modes until a key is provided.
- Construction AI-MC telemetry uses `SIMULATED DEMO DATA` and illustrative thresholds, not live NHAI machine telemetry.
- Highway Digital Twin uses a schematic linear corridor (no fabricated GPS coordinates).

---

## 6. Startup & Deployment Instructions
### Local Single-Service Startup
```powershell
.\.venv\Scripts\uvicorn.exe backend.app.main:app --host 127.0.0.1 --port 8000
```
Open `http://127.0.0.1:8000`.

### Docker Deployment
```bash
docker build -t roadmind-ai .
docker run -d -p 8000:8000 -v $(pwd)/data:/app/data -e GEMINI_API_KEY=your_key roadmind-ai
```

---

## 7. Five-Minute Judge Demonstration Sequence
1. **0:00–1:00 — Command Center**: Show NH-753B (`56.230 km`, `116+670`–`172+900`), `126 / 126` TCS intervals, `11` indexed NHAI documents, provenance badges, and honest missing-source banner for `Netrang Road Furniture Drawing.pdf`.
2. **1:00–2:00 — Highway Digital Twin**: Zoom the schematic corridor, search `120+620`, inspect a TCS interval, and click `View Source` to open the original TCS PDF page.
3. **2:00–3:00 — Engineering Audit**: Open `AUD-001` (Trial Pit Chainages) and `AUD-004` (Schedule A `56.355 km` vs Design `56.230 km`), update status, and post an engineer review note.
4. **3:00–4:00 — AI Engineering Copilot**: Ask `"What TCS applies to chainage 120+620?"` or `"What environmental considerations are mentioned for Shoolpaneshwar?"` and click a citation to jump to the exact document page.
5. **4:00–5:00 — Cost Assurance & AI-MC**: Show the `1,289` `#REF!` Excel formula errors with exact worksheet/cell references in Cost Assurance, then submit a simulated AI-MC reading in Construction Monitoring to trigger an automated inspection alert and export a PDF report.
