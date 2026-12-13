"""Backend unit and API integration tests for ROADMIND AI (isolated from live roadmind.db)."""

import io
import os
import tempfile
from pathlib import Path

# Isolate test database & storage before importing app
_TEST_TMP = Path(tempfile.mkdtemp(prefix="roadmind_test_"))
os.environ["DATA_DIR"] = str(_TEST_TMP)
os.environ["NHAI_SOURCE_DIR"] = str(_TEST_TMP / "nhai-source")
os.environ["DATABASE_URL"] = f"sqlite:///{(_TEST_TMP / 'test_roadmind.db').as_posix()}"

import openpyxl
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services.chainage import (
    extract_chainages_from_text,
    format_meters_to_chainage,
    parse_chainage_to_meters,
)


def test_chainage_parsing():
    assert parse_chainage_to_meters("116+670") == 116670.0
    assert parse_chainage_to_meters("172+900") == 172900.0
    assert format_meters_to_chainage(120620.0) == "120+620"
    found = extract_chainages_from_text("Trial pits at Ch. 124+000 and 127+000 vs 180+000.")
    assert found == ["124+000", "127+000", "180+000"]


def test_health_and_project():
    with TestClient(app) as c:
        r = c.get("/api/health")
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "ok"
        assert data["project_code"] == "NH-753B-GUJ"

        p = c.get("/api/project")
        assert p.status_code == 200
        proj = p.json()
        assert proj["design_length_km"] == 56.230
        assert proj["start_chainage"] == "116+670"
        assert proj["end_chainage"] == "172+900"


def test_dashboard_and_findings_workflow():
    with TestClient(app) as c:
        d = c.get("/api/dashboard")
        assert d.status_code == 200
        dash = d.json()
        assert "metrics" in dash
        assert "source_resources" in dash

        f = c.get("/api/findings")
        assert f.status_code == 200
        findings = f.json()["findings"]
        assert len(findings) >= 6

        fid = findings[0]["id"]
        upd = c.patch(f"/api/findings/{fid}", json={"status": "Under review"})
        assert upd.status_code == 200
        assert upd.json()["status"] == "Under review"

        cmt = c.post(f"/api/findings/{fid}/comments", json={"author": "QA Tester", "comment_text": "Verified against Schedule A"})
        assert cmt.status_code == 200
        assert cmt.json()["author"] == "QA Tester"


def test_copilot_fallback_and_construction_telemetry():
    with TestClient(app) as c:
        chat = c.post("/api/copilot/chat", json={"query": "What is the total project length at 120+620?"})
        assert chat.status_code == 200
        body = chat.json()
        assert "120+620" in body["detected_chainages"]
        assert "answer" in body

        rec = c.post(
            "/api/construction/records",
            json={
                "chainage": "125+500",
                "equipment_id": "TEST-PAVER-01",
                "layer_name": "DBM",
                "surface_grading_mm": 11.2,
                "compaction_pct": 94.5,
                "temperature_c": 140.0,
                "is_simulated": True,
            },
        )
        assert rec.status_code == 200
        res = rec.json()
        assert res["record"]["deviation_detected"] is True
        assert res["inspection_generated"] is not None


def test_xlsx_upload_cost_error_detection_and_report():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "BOQ_Summary"
    ws.append(["Code", "Description", "Unit", "Quantity", "Rate", "Amount"])
    ws.append(["1.01", "Granular Sub-Base (GSB)", "Cum", 100, 1200, 125000])  # arithmetic mismatch
    ws.append(["1.02", "Wet Mix Macadam (WMM)", "Cum", 50, 1500, "#REF!"])  # formula error
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    with TestClient(app) as c:
        up = c.post("/api/documents/upload", files={"file": ("test_cost.xlsx", buf, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")})
        assert up.status_code == 200
        assert up.json()["processing_status"] == "processed"

        cf = c.get("/api/cost/findings")
        assert cf.status_code == 200
        assert len(cf.json()["findings"]) >= 1

        rep = c.post("/api/reports/generate", json={"report_type": "Executive Project Summary", "format": "pdf"})
        assert rep.status_code == 200
        dl = c.get(rep.json()["download_url"])
        assert dl.status_code == 200
        assert dl.headers["content-type"] == "application/pdf"


def test_health_and_backup_export():
    import sqlite3
    with TestClient(app) as c:
        h = c.get("/health")
        assert h.status_code == 200
        assert h.json()["status"] == "ok"

        b = c.get("/api/admin/backup-db")
        assert b.status_code == 200
        assert "roadmind_backup_" in b.headers.get("content-disposition", "")
        tmp_bk = _TEST_TMP / "downloaded_backup.db"
        tmp_bk.write_bytes(b.content)
        conn = sqlite3.connect(str(tmp_bk))
        assert conn.execute("PRAGMA integrity_check;").fetchone()[0] == "ok"
        conn.close()


def test_public_demo_mode_blocks_admin_exports():
    from backend.app.config import settings
    orig = settings.free_tier_demo_mode
    try:
        settings.free_tier_demo_mode = True
        with TestClient(app) as c:
            assert c.get("/api/admin/backup-db").status_code == 403
            assert c.get("/api/admin/export-uploads").status_code == 403
    finally:
        settings.free_tier_demo_mode = orig


def test_duplicate_ingestion_is_idempotent():
    from backend.app.database import SessionLocal
    from backend.app.models import Document, Project
    from backend.app.services.ingestion import ingest_single_file
    sample_csv = _TEST_TMP / "dup_check.csv"
    sample_csv.write_text("col1,col2\na,b\n", encoding="utf-8")
    db = SessionLocal()
    try:
        proj = db.query(Project).filter(Project.code == "NH-753B-GUJ").first()
        d1 = ingest_single_file(db, proj.id, sample_csv, is_uploaded=True)
        d2 = ingest_single_file(db, proj.id, sample_csv, is_uploaded=True)
        assert d1.id == d2.id
        cnt = db.query(Document).filter(Document.project_id == proj.id, Document.filename == "dup_check.csv").count()
        assert cnt == 1
    finally:
        db.close()
