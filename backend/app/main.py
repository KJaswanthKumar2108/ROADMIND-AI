"""FastAPI application and REST API endpoints for ROADMIND AI."""

import json
import logging
import os
import sqlite3
import tempfile
import zipfile
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import BackgroundTasks, Depends, FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.config import BASE_DIR, settings
from backend.app.database import SessionLocal, get_db
from backend.app.models import (
    AuditLog,
    BOQItem,
    ChainageSegment,
    ConstructionRecord,
    CostFinding,
    Document,
    DocumentPage,
    DocumentTable,
    EngineeringAsset,
    EngineeringFinding,
    EnvironmentalEvidence,
    EnvironmentalObligation,
    FindingComment,
    FindingEvidence,
    GeneratedReport,
    InspectionRecord,
    Project,
    RiskAssessment,
    SourceResourceStatus,
)
from backend.app.schemas import (
    ConstructionRecordCreate,
    CopilotChatRequest,
    CopilotChatResponse,
    EnvironmentalEvidenceCreate,
    EnvironmentalObligationCreate,
    FindingCommentCreate,
    FindingUpdateRequest,
    ProjectOut,
    ReportGenerateRequest,
)
from backend.app.services.ai_service import analyze_construction_image, answer_copilot_query, get_ai_status
from backend.app.services.audit import run_engineering_audit
from backend.app.services.audit_log import record_audit_log
from backend.app.services.bootstrap import initialize_database_and_seed
from backend.app.services.chainage import parse_chainage_to_meters
from backend.app.services.construction import create_construction_record_with_check, ingest_construction_csv
from backend.app.services.environment import extract_environmental_obligations
from backend.app.services.ingestion import ingest_single_file, sanitize_filename, scan_and_ingest_nhai_sources
from backend.app.services.reports import generate_report_file
from backend.app.services.risk import compute_project_risks

logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))
logger = logging.getLogger("roadmind")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db = SessionLocal()
    try:
        initialize_database_and_seed(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="ROADMIND AI API",
    version=settings.app_version,
    description="Chainage-aware highway engineering intelligence platform for NH-753B.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _get_active_project(db: Session) -> Project:
    proj = db.query(Project).filter(Project.code == "NH-753B-GUJ").first()
    if not proj:
        proj = initialize_database_and_seed(db)
    return proj


@app.get("/health")
def liveness_health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        raise HTTPException(status_code=503, detail="Database unavailable")
    return {
        "status": "ok",
        "mode": "free_tier_demo" if settings.is_free_tier_demo else "standard",
    }


@app.get("/api/health")
def health_check(db: Session = Depends(get_db)):
    proj = _get_active_project(db)
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
        "project_code": proj.code,
        "free_tier_demo": settings.is_free_tier_demo,
        "ai_status": get_ai_status(),
    }


@app.get("/api/project", response_model=ProjectOut)
def get_project(db: Session = Depends(get_db)):
    return _get_active_project(db)


@app.get("/api/dashboard")
def get_dashboard(db: Session = Depends(get_db)):
    proj = _get_active_project(db)
    sources = db.query(SourceResourceStatus).filter(SourceResourceStatus.project_id == proj.id).all()
    docs = db.query(Document).filter(Document.project_id == proj.id).all()
    segments = db.query(ChainageSegment).filter(ChainageSegment.project_id == proj.id).order_by(ChainageSegment.sequence_no).all()
    assets = db.query(EngineeringAsset).filter(EngineeringAsset.project_id == proj.id).all()
    findings = db.query(EngineeringFinding).filter(EngineeringFinding.project_id == proj.id).all()
    cons_records = db.query(ConstructionRecord).filter(ConstructionRecord.project_id == proj.id).all()
    inspections = db.query(InspectionRecord).filter(InspectionRecord.project_id == proj.id).all()
    cost_findings = db.query(CostFinding).filter(CostFinding.project_id == proj.id).all()
    env_obs = db.query(EnvironmentalObligation).filter(EnvironmentalObligation.project_id == proj.id).all()

    sev_counts = {"Critical": 0, "High": 0, "Medium": 0, "Low": 0, "Informational": 0}
    cat_counts: dict[str, int] = {}
    for f in findings:
        sev_counts[f.severity] = sev_counts.get(f.severity, 0) + 1
        cat_counts[f.category] = cat_counts.get(f.category, 0) + 1

    doc_cats: dict[str, int] = {}
    for d in docs:
        doc_cats[d.category] = doc_cats.get(d.category, 0) + 1

    # Chainage coverage chart in 5 km buckets
    coverage = []
    start_km = 116
    end_km = 173
    for km in range(start_km, end_km, 5):
        b_start = km * 1000.0
        b_end = (km + 5) * 1000.0
        seg_cnt = sum(1 for s in segments if s.start_chainage_m < b_end and s.end_chainage_m > b_start)
        asset_cnt = sum(1 for a in assets if a.chainage_m is not None and b_start <= a.chainage_m < b_end)
        rec_cnt = sum(1 for r in cons_records if b_start <= r.chainage_m < b_end)
        coverage.append(
            {
                "bucket": f"{km}-{km+5} km",
                "tcs_segments": seg_cnt,
                "assets": asset_cnt,
                "telemetry_points": rec_cnt,
            }
        )

    progress_series = [
        {
            "chainage": r.chainage,
            "layer": r.layer_name,
            "compaction_pct": r.compaction_pct,
            "grading_mm": r.surface_grading_mm,
            "daily_progress_m": r.daily_progress_m or 0,
            "data_label": r.data_label,
        }
        for r in cons_records
    ]

    return {
        "project": ProjectOut.model_validate(proj),
        "free_tier_demo": settings.is_free_tier_demo,
        "ai_status": get_ai_status(),
        "source_resources": [
            {
                "id": s.id,
                "expected_name": s.expected_name,
                "resource_type": s.resource_type,
                "status": s.status,
                "resolved_path": s.resolved_path,
                "extracted_file_count": s.extracted_file_count,
                "error_message": s.error_message,
                "checked_at": s.checked_at,
            }
            for s in sources
        ],
        "metrics": {
            "design_length_km": {"value": proj.design_length_km, "provenance": "source_context"},
            "schedule_a_length_km": {"value": proj.schedule_a_existing_length_km, "provenance": "source_context"},
            "tcs_intervals_extracted": {"value": len(segments), "expected": proj.expected_tcs_intervals, "provenance": "extracted" if segments else "unavailable"},
            "documents_indexed": {"value": len(docs), "provenance": "extracted"},
            "engineering_assets": {"value": len(assets), "provenance": "extracted"},
            "pending_findings": {"value": sum(1 for f in findings if f.status in ("Open", "Under review")), "total": len(findings), "provenance": "calculated"},
            "construction_records": {"value": len(cons_records), "provenance": "simulated_demo"},
            "open_inspection_alerts": {"value": sum(1 for i in inspections if i.status == "Open"), "provenance": "simulated_demo"},
            "cost_findings": {"value": len(cost_findings), "provenance": "extracted" if cost_findings else "unavailable"},
            "environmental_items": {"value": len(env_obs), "provenance": "extracted" if env_obs else "unavailable"},
        },
        "findings_by_severity": sev_counts,
        "findings_by_category": cat_counts,
        "documents_by_category": doc_cats,
        "chainage_coverage": coverage,
        "construction_progress_series": progress_series,
        "recent_findings": [
            {
                "id": f.id,
                "finding_code": f.finding_code,
                "title": f.title,
                "severity": f.severity,
                "status": f.status,
                "classification": f.classification,
                "relevant_chainage": f.relevant_chainage,
                "detected_at": f.detected_at,
            }
            for f in findings[:5]
        ],
        "critical_findings": [
            {
                "id": f.id,
                "finding_code": f.finding_code,
                "title": f.title,
                "severity": f.severity,
                "status": f.status,
                "relevant_chainage": f.relevant_chainage,
            }
            for f in findings
            if f.severity in ("Critical", "High")
        ],
    }


@app.get("/api/documents")
def list_documents(
    category: Optional[str] = None,
    q: Optional[str] = None,
    db: Session = Depends(get_db),
):
    proj = _get_active_project(db)
    query = db.query(Document).filter(Document.project_id == proj.id)
    if category and category != "All":
        query = query.filter(Document.category == category)
    docs = query.order_by(Document.created_at.desc()).all()

    if q and q.strip():
        needle = q.strip().lower()
        filtered = []
        for d in docs:
            if needle in d.filename.lower() or needle in d.category.lower():
                filtered.append(d)
                continue
            page_hit = (
                db.query(DocumentPage)
                .filter(DocumentPage.document_id == d.id, DocumentPage.extracted_text.ilike(f"%{needle}%"))
                .first()
            )
            if page_hit:
                filtered.append(d)
        docs = filtered

    return {"documents": [
        {
            "id": d.id,
            "filename": d.filename,
            "original_path": d.original_path,
            "file_type": d.file_type,
            "category": d.category,
            "file_size_bytes": d.file_size_bytes,
            "page_count": d.page_count,
            "processing_status": d.processing_status,
            "extraction_error": d.extraction_error,
            "is_uploaded": d.is_uploaded,
            "created_at": d.created_at,
        }
        for d in docs
    ]}


@app.post("/api/documents/upload")
async def upload_document(
    file: UploadFile = File(...),
    category: Optional[str] = Form(default=None),
    db: Session = Depends(get_db),
):
    proj = _get_active_project(db)
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required.")

    safe_name = sanitize_filename(file.filename)
    ext = Path(safe_name).suffix.lower()
    allowed = {".pdf", ".xlsx", ".xls", ".pptx", ".png", ".jpg", ".jpeg", ".csv"}
    if ext not in allowed:
        raise HTTPException(status_code=400, detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(allowed))}")

    content = await file.read()
    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.max_upload_size_mb} MB limit.")

    dest = settings.uploads_path / safe_name
    counter = 1
    while dest.exists():
        stem = Path(safe_name).stem
        dest = settings.uploads_path / f"{stem}_{counter}{ext}"
        counter += 1

    dest.write_bytes(content)
    doc = ingest_single_file(db, proj.id, dest, category_override=category, is_uploaded=True)
    run_engineering_audit(db, proj)
    extract_environmental_obligations(db, proj)
    db.commit()

    return {
        "id": doc.id,
        "filename": doc.filename,
        "category": doc.category,
        "page_count": doc.page_count,
        "processing_status": doc.processing_status,
        "extraction_error": doc.extraction_error,
    }


@app.post("/api/documents/ingest")
def trigger_ingestion(db: Session = Depends(get_db)):
    proj = _get_active_project(db)
    summary = scan_and_ingest_nhai_sources(db, proj.id)
    run_engineering_audit(db, proj)
    extract_environmental_obligations(db, proj)
    compute_project_risks(db, proj, refresh=True)
    return {"status": "completed", "summary": summary}


@app.get("/api/documents/{doc_id}")
def get_document_detail(doc_id: int, db: Session = Depends(get_db)):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    pages = db.query(DocumentPage).filter(DocumentPage.document_id == doc.id).order_by(DocumentPage.page_number).all()
    tables = db.query(DocumentTable).filter(DocumentTable.document_id == doc.id).all()

    return {
        "id": doc.id,
        "filename": doc.filename,
        "original_path": doc.original_path,
        "file_type": doc.file_type,
        "category": doc.category,
        "file_size_bytes": doc.file_size_bytes,
        "page_count": doc.page_count,
        "processing_status": doc.processing_status,
        "extraction_error": doc.extraction_error,
        "is_uploaded": doc.is_uploaded,
        "created_at": doc.created_at,
        "pages_preview": [
            {
                "page_number": p.page_number,
                "page_label": p.page_label,
                "extracted_text": p.extracted_text,
                "ocr_used": p.ocr_used,
                "image_url": f"/api/documents/{doc.id}/pages/{p.page_number}/image" if p.image_path else None,
            }
            for p in pages[:100]
        ],
        "tables": [
            {
                "id": t.id,
                "page_number": t.page_number,
                "sheet_name": t.sheet_name,
                "headers": json.loads(t.headers_json),
                "rows": json.loads(t.rows_json),
                "row_count": t.row_count,
            }
            for t in tables[:40]
        ],
    }


@app.get("/api/documents/{doc_id}/pages/{page_num}")
def get_document_page(doc_id: int, page_num: int, db: Session = Depends(get_db)):
    page = (
        db.query(DocumentPage)
        .filter(DocumentPage.document_id == doc_id, DocumentPage.page_number == page_num)
        .first()
    )
    if not page:
        raise HTTPException(status_code=404, detail="Document page not found.")
    return {
        "page_number": page.page_number,
        "page_label": page.page_label,
        "extracted_text": page.extracted_text,
        "ocr_used": page.ocr_used,
        "image_url": f"/api/documents/{doc_id}/pages/{page_num}/image" if page.image_path else None,
    }


@app.get("/api/documents/{doc_id}/pages/{page_num}/image")
def get_document_page_image(doc_id: int, page_num: int, db: Session = Depends(get_db)):
    page = (
        db.query(DocumentPage)
        .filter(DocumentPage.document_id == doc_id, DocumentPage.page_number == page_num)
        .first()
    )
    if not page or not page.image_path:
        raise HTTPException(status_code=404, detail="Page image not available.")

    img_name = Path(page.image_path).name
    candidates = [
        Path(page.image_path),
        settings.page_images_path / f"doc_{doc_id}" / img_name,
        BASE_DIR / "seed-data" / "page_images" / f"doc_{doc_id}" / img_name,
        Path("/app/seed-data/page_images") / f"doc_{doc_id}" / img_name,
    ]
    resolved = next((p for p in candidates if p.exists() and p.is_file()), None)
    if not resolved:
        raise HTTPException(status_code=404, detail="Page image not available.")
    return FileResponse(str(resolved))


@app.get("/api/documents/{doc_id}/file")
def get_document_file(doc_id: int, db: Session = Depends(get_db)):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc or not Path(doc.original_path).exists():
        raise HTTPException(status_code=404, detail="Original document file not found.")
    return FileResponse(doc.original_path, filename=doc.filename)


@app.post("/api/copilot/chat", response_model=CopilotChatResponse)
def copilot_chat(req: CopilotChatRequest, db: Session = Depends(get_db)):
    proj = _get_active_project(db)
    res = answer_copilot_query(db, proj.id, req.query, req.history, chainage_filter=req.chainage_filter)
    return CopilotChatResponse(**res)


@app.get("/api/chainages")
def list_chainages(
    q: Optional[str] = None,
    tcs_type: Optional[str] = None,
    db: Session = Depends(get_db),
):
    proj = _get_active_project(db)
    query = db.query(ChainageSegment).filter(ChainageSegment.project_id == proj.id)
    if tcs_type and tcs_type != "All":
        query = query.filter(ChainageSegment.tcs_id == tcs_type)
    segments = query.order_by(ChainageSegment.sequence_no).all()

    if q and q.strip():
        ch_m = parse_chainage_to_meters(q.strip())
        if ch_m is not None:
            segments = [s for s in segments if s.start_chainage_m <= ch_m <= s.end_chainage_m]
        else:
            needle = q.strip().lower()
            segments = [
                s for s in segments
                if needle in s.tcs_id.lower() or needle in s.start_chainage.lower() or needle in (s.carriageway_config or "").lower()
            ]

    assets = db.query(EngineeringAsset).filter(EngineeringAsset.project_id == proj.id).all()
    tcs_types = sorted({s.tcs_id for s in db.query(ChainageSegment).filter(ChainageSegment.project_id == proj.id).all()})

    return {
        "corridor": {
            "start_chainage": proj.start_chainage,
            "end_chainage": proj.end_chainage,
            "start_chainage_m": proj.start_chainage_m,
            "end_chainage_m": proj.end_chainage_m,
            "design_length_km": proj.design_length_km,
            "expected_tcs_intervals": proj.expected_tcs_intervals,
            "gis_mode": "schematic_linear_corridor",
            "gis_note": "Schematic linear corridor visualization (official GIS coordinates not present in ingested dataset).",
        },
        "tcs_types": tcs_types,
        "segments": [
            {
                "id": s.id,
                "sequence_no": s.sequence_no,
                "start_chainage": s.start_chainage,
                "end_chainage": s.end_chainage,
                "start_chainage_m": s.start_chainage_m,
                "end_chainage_m": s.end_chainage_m,
                "length_m": s.length_m,
                "tcs_id": s.tcs_id,
                "carriageway_config": s.carriageway_config,
                "median_info": s.median_info,
                "shoulder_info": s.shoulder_info,
                "service_road_info": s.service_road_info,
                "remarks": s.remarks,
                "source_document_id": s.source_document_id,
                "source_filename": s.source_filename,
                "source_page": s.source_page,
                "data_provenance": s.data_provenance,
            }
            for s in segments
        ],
        "assets": [
            {
                "id": a.id,
                "asset_type": a.asset_type,
                "asset_name": a.asset_name,
                "chainage": a.chainage,
                "chainage_m": a.chainage_m,
                "source_filename": a.source_filename,
                "source_page": a.source_page,
            }
            for a in assets
        ],
    }


@app.get("/api/chainages/{seg_id}")
def get_chainage_detail(seg_id: int, db: Session = Depends(get_db)):
    seg = db.query(ChainageSegment).filter(ChainageSegment.id == seg_id).first()
    if not seg:
        raise HTTPException(status_code=404, detail="Chainage segment not found.")
    assets = (
        db.query(EngineeringAsset)
        .filter(
            EngineeringAsset.project_id == seg.project_id,
            EngineeringAsset.chainage_m >= seg.start_chainage_m,
            EngineeringAsset.chainage_m <= seg.end_chainage_m,
        )
        .all()
    )
    inspections = (
        db.query(InspectionRecord)
        .filter(InspectionRecord.project_id == seg.project_id)
        .all()
    )
    findings = db.query(EngineeringFinding).filter(EngineeringFinding.project_id == seg.project_id).all()
    return {
        "segment": seg,
        "assets": assets,
        "inspections": [i for i in inspections if (parse_chainage_to_meters(i.chainage) or 0) >= seg.start_chainage_m and (parse_chainage_to_meters(i.chainage) or 0) <= seg.end_chainage_m],
        "related_findings": [f for f in findings if f.relevant_chainage and (seg.start_chainage in f.relevant_chainage or seg.end_chainage in f.relevant_chainage)],
    }


@app.get("/api/findings")
def list_findings(
    severity: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    chainage: Optional[str] = None,
    db: Session = Depends(get_db),
):
    proj = _get_active_project(db)
    q = db.query(EngineeringFinding).filter(EngineeringFinding.project_id == proj.id)
    if severity and severity != "All":
        q = q.filter(EngineeringFinding.severity == severity)
    if category and category != "All":
        q = q.filter(EngineeringFinding.category == category)
    if status and status != "All":
        q = q.filter(EngineeringFinding.status == status)
    if chainage and chainage.strip():
        q = q.filter(EngineeringFinding.relevant_chainage.ilike(f"%{chainage.strip()}%"))
    findings = q.order_by(EngineeringFinding.id).all()
    return {"findings": findings}


@app.get("/api/findings/{finding_id}")
def get_finding_detail(finding_id: int, db: Session = Depends(get_db)):
    f = db.query(EngineeringFinding).filter(EngineeringFinding.id == finding_id).first()
    if not f:
        raise HTTPException(status_code=404, detail="Finding not found.")
    comments = db.query(FindingComment).filter(FindingComment.finding_id == f.id).order_by(FindingComment.created_at.desc()).all()
    evidences = db.query(FindingEvidence).filter(FindingEvidence.finding_id == f.id).all()
    return {"finding": f, "comments": comments, "evidence": evidences}


@app.patch("/api/findings/{finding_id}")
def update_finding(finding_id: int, req: FindingUpdateRequest, db: Session = Depends(get_db)):
    f = db.query(EngineeringFinding).filter(EngineeringFinding.id == finding_id).first()
    if not f:
        raise HTTPException(status_code=404, detail="Finding not found.")
    valid_statuses = {"Open", "Under review", "Verified", "Rejected", "Resolved"}
    if req.status:
        if req.status not in valid_statuses:
            raise HTTPException(status_code=400, detail=f"Invalid status. Must be one of {sorted(valid_statuses)}")
        old = f.status
        f.status = req.status
        record_audit_log(
            db=db,
            project_id=f.project_id,
            action="FINDING_STATUS_UPDATED",
            entity_type="engineering_finding",
            entity_id=f.finding_code,
            details=f"Finding {f.finding_code} status changed from '{old}' to '{req.status}'.",
        )
    if req.severity:
        f.severity = req.severity
    db.commit()
    db.refresh(f)
    return f


@app.post("/api/findings/{finding_id}/comments")
def add_finding_comment(finding_id: int, req: FindingCommentCreate, db: Session = Depends(get_db)):
    f = db.query(EngineeringFinding).filter(EngineeringFinding.id == finding_id).first()
    if not f:
        raise HTTPException(status_code=404, detail="Finding not found.")
    c = FindingComment(finding_id=f.id, author=req.author, comment_text=req.comment_text)
    db.add(c)
    record_audit_log(
        db=db,
        project_id=f.project_id,
        action="FINDING_COMMENT_ADDED",
        entity_type="engineering_finding",
        entity_id=f.finding_code,
        actor=req.author,
        details=f"Comment added on {f.finding_code}: {req.comment_text[:120]}",
    )
    db.commit()
    db.refresh(c)
    return c


@app.get("/api/construction/records")
def list_construction_records(db: Session = Depends(get_db)):
    proj = _get_active_project(db)
    records = db.query(ConstructionRecord).filter(ConstructionRecord.project_id == proj.id).order_by(ConstructionRecord.recorded_at.desc()).all()
    inspections = db.query(InspectionRecord).filter(InspectionRecord.project_id == proj.id).order_by(InspectionRecord.created_at.desc()).all()
    return {"records": records, "inspections": inspections}


@app.post("/api/construction/records")
def create_construction_record(req: ConstructionRecordCreate, db: Session = Depends(get_db)):
    proj = _get_active_project(db)
    try:
        rec, insp = create_construction_record_with_check(db, proj.id, req.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"record": rec, "inspection_generated": insp}


@app.post("/api/construction/upload-csv")
async def upload_construction_csv(file: UploadFile = File(...), db: Session = Depends(get_db)):
    proj = _get_active_project(db)
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Please upload a .csv file.")
    content = await file.read()
    res = ingest_construction_csv(db, proj.id, content)
    return {"status": "ingested", **res}


@app.post("/api/construction/analyze-image")
async def analyze_site_image(
    file: UploadFile = File(...),
    chainage: Optional[str] = Form(default=None),
    db: Session = Depends(get_db),
):
    proj = _get_active_project(db)
    if not file.filename:
        raise HTTPException(status_code=400, detail="Image filename is required.")
    ext = Path(file.filename).suffix.lower()
    if ext not in {".png", ".jpg", ".jpeg", ".webp"}:
        raise HTTPException(status_code=400, detail="Only PNG, JPG, JPEG, or WEBP images are supported.")

    safe_name = sanitize_filename(file.filename)
    dest = settings.uploads_path / f"site_{safe_name}"
    dest.write_bytes(await file.read())

    try:
        analysis = analyze_construction_image(dest, chainage=chainage)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Image analysis failed: {exc}")

    record_audit_log(
        db=db,
        project_id=proj.id,
        action="SITE_IMAGE_ANALYZED",
        entity_type="construction_image",
        entity_id=safe_name,
        details=f"Analyzed {safe_name} (chainage={chainage or 'N/A'}) via {analysis['provider']}",
    )
    db.commit()
    return analysis


@app.patch("/api/construction/inspections/{insp_id}")
def update_inspection(insp_id: int, status: str = Query(...), db: Session = Depends(get_db)):
    insp = db.query(InspectionRecord).filter(InspectionRecord.id == insp_id).first()
    if not insp:
        raise HTTPException(status_code=404, detail="Inspection record not found.")
    insp.status = status
    record_audit_log(
        db=db,
        project_id=insp.project_id,
        action="INSPECTION_STATUS_UPDATED",
        entity_type="inspection_record",
        entity_id=str(insp.id),
        details=f"Inspection {insp.id} at Ch. {insp.chainage} marked '{status}'.",
    )
    db.commit()
    db.refresh(insp)
    return insp


@app.get("/api/risks")
def list_risks(db: Session = Depends(get_db)):
    proj = _get_active_project(db)
    risks = compute_project_risks(db, proj, refresh=False)
    return {
        "risks": [
            {
                "id": r.id,
                "risk_category": r.risk_category,
                "chainage": r.chainage,
                "risk_score": r.risk_score,
                "risk_level": r.risk_level,
                "contributing_factors": json.loads(r.contributing_factors_json),
                "supporting_evidence": r.supporting_evidence,
                "data_limitations": r.data_limitations,
                "recommended_investigation": r.recommended_investigation,
                "status": r.status,
            }
            for r in risks
        ]
    }


@app.post("/api/risks/analyze")
def rerun_risk_analysis(db: Session = Depends(get_db)):
    proj = _get_active_project(db)
    risks = compute_project_risks(db, proj, refresh=True)
    return {"status": "recomputed", "count": len(risks)}


@app.get("/api/cost/items")
def list_cost_items(worksheet: Optional[str] = None, db: Session = Depends(get_db)):
    proj = _get_active_project(db)
    q = db.query(BOQItem).filter(BOQItem.project_id == proj.id)
    if worksheet and worksheet != "All":
        q = q.filter(BOQItem.worksheet_name == worksheet)
    items = q.limit(500).all()
    sheets = sorted({i.worksheet_name for i in db.query(BOQItem).filter(BOQItem.project_id == proj.id).all()})
    return {"worksheets": sheets, "items": items}


@app.get("/api/cost/findings")
def list_cost_findings(db: Session = Depends(get_db)):
    proj = _get_active_project(db)
    findings = db.query(CostFinding).filter(CostFinding.project_id == proj.id).all()
    return {"findings": findings}


@app.post("/api/environmental/obligations")
def create_environmental_obligation(req: EnvironmentalObligationCreate, db: Session = Depends(get_db)):
    proj = _get_active_project(db)
    eo = EnvironmentalObligation(
        project_id=proj.id,
        category=req.category,
        obligation=req.obligation,
        source_filename=req.source_filename,
        source_page=req.source_page,
        relevant_chainage=req.relevant_chainage,
        responsible_party=req.responsible_party,
        evidence_excerpt=req.evidence_excerpt,
        status="Needs Verification",
        verification_requirement=req.verification_requirement,
    )
    db.add(eo)
    record_audit_log(
        db=db,
        project_id=proj.id,
        action="ENVIRONMENTAL_OBLIGATION_CREATED",
        entity_type="environmental_obligation",
        details=f"Added environmental obligation in category '{req.category}'.",
    )
    db.commit()
    db.refresh(eo)
    return eo


@app.get("/api/environmental/obligations")
def list_environmental_obligations(db: Session = Depends(get_db)):
    proj = _get_active_project(db)
    obs = db.query(EnvironmentalObligation).filter(EnvironmentalObligation.project_id == proj.id).all()
    out = []
    for o in obs:
        evs = db.query(EnvironmentalEvidence).filter(EnvironmentalEvidence.obligation_id == o.id).all()
        out.append(
            {
                "id": o.id,
                "category": o.category,
                "obligation": o.obligation,
                "source_filename": o.source_filename,
                "source_page": o.source_page,
                "relevant_chainage": o.relevant_chainage,
                "responsible_party": o.responsible_party,
                "evidence_excerpt": o.evidence_excerpt,
                "status": o.status,
                "verification_requirement": o.verification_requirement,
                "evidences": evs,
            }
        )
    return {"obligations": out}


@app.post("/api/environmental/obligations/{ob_id}/evidence")
def add_environmental_evidence(ob_id: int, req: EnvironmentalEvidenceCreate, db: Session = Depends(get_db)):
    eo = db.query(EnvironmentalObligation).filter(EnvironmentalObligation.id == ob_id).first()
    if not eo:
        raise HTTPException(status_code=404, detail="Environmental obligation not found.")
    ev = EnvironmentalEvidence(
        obligation_id=eo.id,
        submitted_by=req.submitted_by,
        evidence_note=req.evidence_note,
        reference_doc=req.reference_doc,
    )
    db.add(ev)
    if req.new_status:
        eo.status = req.new_status
    record_audit_log(
        db=db,
        project_id=eo.project_id,
        action="ENVIRONMENTAL_EVIDENCE_SUBMITTED",
        entity_type="environmental_obligation",
        entity_id=str(eo.id),
        actor=req.submitted_by,
        details=f"Compliance evidence submitted for obligation #{eo.id}.",
    )
    db.commit()
    db.refresh(ev)
    return ev


@app.get("/api/reports")
def list_reports(db: Session = Depends(get_db)):
    proj = _get_active_project(db)
    reps = db.query(GeneratedReport).filter(GeneratedReport.project_id == proj.id).order_by(GeneratedReport.created_at.desc()).all()
    return {"reports": reps}


@app.post("/api/reports/generate")
def generate_report(req: ReportGenerateRequest, db: Session = Depends(get_db)):
    proj = _get_active_project(db)
    rep = generate_report_file(db, proj, req.report_type, fmt=req.format, chainage_filter=req.chainage_filter)
    return {
        "id": rep.id,
        "report_type": rep.report_type,
        "format": rep.format,
        "filename": rep.filename,
        "download_url": f"/api/reports/{rep.id}/download",
        "created_at": rep.created_at,
    }


@app.get("/api/reports/{report_id}/download")
def download_report(report_id: int, db: Session = Depends(get_db)):
    rep = db.query(GeneratedReport).filter(GeneratedReport.id == report_id).first()
    if not rep or not Path(rep.file_path).exists():
        raise HTTPException(status_code=404, detail="Report file not found.")
    return FileResponse(rep.file_path, filename=rep.filename)


@app.get("/api/audit-logs")
def list_audit_logs(limit: int = 100, db: Session = Depends(get_db)):
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(min(limit, 300)).all()
    return {"logs": logs}


@app.get("/api/admin/backup-db")
def export_sqlite_backup(background_tasks: BackgroundTasks):
    """Create and stream a transaction-safe SQLite backup using SQLite's backup API (disabled in public demo mode)."""
    if settings.is_free_tier_demo:
        raise HTTPException(status_code=403, detail="Administrative database export is disabled in public demo mode.")
    db_url = settings.effective_database_url
    if not db_url.startswith("sqlite:///"):
        raise HTTPException(status_code=400, detail="SQLite backup export is only available for SQLite deployments.")

    src_path = Path(db_url.replace("sqlite:///", "", 1))
    if not src_path.exists():
        raise HTTPException(status_code=404, detail="Active database not found.")

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    fd, tmp_name = tempfile.mkstemp(prefix=f"roadmind_backup_{ts}_", suffix=".db")
    os.close(fd)
    tmp_path = Path(tmp_name)
    tmp_path.unlink(missing_ok=True)

    try:
        src_conn = sqlite3.connect(str(src_path))
        dst_conn = sqlite3.connect(str(tmp_path))
        with dst_conn:
            src_conn.backup(dst_conn)
        src_conn.close()
        dst_conn.close()
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail="Failed to create SQLite backup.")

    background_tasks.add_task(tmp_path.unlink, True)
    return FileResponse(
        path=str(tmp_path),
        filename=f"roadmind_backup_{ts}.db",
        media_type="application/octet-stream",
    )


@app.get("/api/admin/export-uploads")
def export_runtime_uploads(background_tasks: BackgroundTasks):
    """Export files from the runtime uploads directory as a ZIP archive (disabled in public demo mode)."""
    if settings.is_free_tier_demo:
        raise HTTPException(status_code=403, detail="Administrative upload export is disabled in public demo mode.")
    uploads_dir = settings.uploads_path
    files = [f for f in uploads_dir.iterdir() if f.is_file()] if uploads_dir.exists() else []
    if not files:
        raise HTTPException(status_code=404, detail="No runtime uploaded files found.")

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    fd, tmp_name = tempfile.mkstemp(prefix=f"roadmind_uploads_{ts}_", suffix=".zip")
    os.close(fd)
    tmp_zip = Path(tmp_name)
    tmp_zip.unlink(missing_ok=True)

    try:
        with zipfile.ZipFile(str(tmp_zip), "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for f in files:
                zf.write(str(f), arcname=f.name)
    except Exception:
        tmp_zip.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail="Failed to archive runtime uploads.")

    background_tasks.add_task(tmp_zip.unlink, True)
    return FileResponse(
        path=str(tmp_zip),
        filename=f"roadmind_uploads_{ts}.zip",
        media_type="application/zip",
    )


# Serve React production build if present
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"
if FRONTEND_DIST.exists() and (FRONTEND_DIST / "index.html").exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found.")
        target = FRONTEND_DIST / full_path
        if target.is_file():
            return FileResponse(str(target))
        return FileResponse(str(FRONTEND_DIST / "index.html"))
