"""Database initialization, runtime baseline copy, and idempotent NH-753B seeding."""

import logging
import sqlite3
from pathlib import Path
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.database import Base, engine
from backend.app.models import Project
from backend.app.services.audit import run_engineering_audit
from backend.app.services.construction import seed_simulated_demo_telemetry
from backend.app.services.environment import extract_environmental_obligations
from backend.app.services.ingestion import scan_and_ingest_nhai_sources
from backend.app.services.risk import compute_project_risks

logger = logging.getLogger(__name__)


def ensure_runtime_database_from_seed() -> None:
    """Copy immutable baseline SQLite DB to runtime path only if runtime DB does not exist."""
    # Ensure runtime directories exist
    _ = settings.data_path
    _ = settings.uploads_path
    _ = settings.reports_path
    _ = settings.page_images_path

    db_url = settings.effective_database_url
    if not db_url.startswith("sqlite:///"):
        return

    target_path = Path(db_url.replace("sqlite:///", "", 1))
    if target_path.exists():
        return

    seed_candidates = []
    if settings.seed_database_path:
        seed_candidates.append(Path(settings.seed_database_path))
    seed_candidates.append(Path("/app/seed-data/roadmind.db"))

    seed_path = next((p for p in seed_candidates if p.exists() and p.is_file()), None)
    if not seed_path:
        return

    target_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_target = target_path.with_suffix(".db.init_tmp")
    try:
        src_conn = sqlite3.connect(str(seed_path))
        dst_conn = sqlite3.connect(str(tmp_target))
        with dst_conn:
            src_conn.backup(dst_conn)
        src_conn.close()
        dst_conn.close()

        chk_conn = sqlite3.connect(str(tmp_target))
        integrity = chk_conn.execute("PRAGMA integrity_check;").fetchone()[0]
        chk_conn.close()
        if integrity != "ok":
            raise RuntimeError(f"Copied runtime database failed integrity_check: {integrity}")

        tmp_target.replace(target_path)
        logger.info("Initialized runtime SQLite database from immutable baseline.")
    except Exception:
        if tmp_target.exists():
            tmp_target.unlink(missing_ok=True)
        raise


def initialize_database_and_seed(db: Session) -> Project:
    ensure_runtime_database_from_seed()
    Base.metadata.create_all(bind=engine)

    project = db.query(Project).filter(Project.code == "NH-753B-GUJ").first()
    if project:
        # Existing database preserved: do not re-run ingestion or overwrite records on startup
        return project

    project = Project(
        code="NH-753B-GUJ",
        name="NH-753B (GJ/MH Border–Sagbara–Dediapada–Netrang)",
        corridor_section="GJ/MH Border–Sagbara–Dediapada–Netrang section of NH-753B",
        highway_number="NH-753B",
        state="Gujarat",
        scope="Upgradation from two lanes to four lanes with paved shoulders",
        start_chainage="116+670",
        end_chainage="172+900",
        start_chainage_m=116670.0,
        end_chainage_m=172900.0,
        design_length_km=56.230,
        schedule_a_existing_length_km=56.355,
        expected_tcs_intervals=126,
        data_provenance="nhai_project_context",
    )
    db.add(project)
    db.commit()
    db.refresh(project)

    scan_and_ingest_nhai_sources(db, project.id)
    run_engineering_audit(db, project)
    seed_simulated_demo_telemetry(db, project)
    extract_environmental_obligations(db, project)
    compute_project_risks(db, project, refresh=False)

    return project
