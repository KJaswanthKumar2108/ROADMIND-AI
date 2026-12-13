"""Database initialization and idempotent NH-753B project seeding."""

from sqlalchemy.orm import Session

from backend.app.database import Base, engine
from backend.app.models import Project
from backend.app.services.audit import run_engineering_audit
from backend.app.services.construction import seed_simulated_demo_telemetry
from backend.app.services.environment import extract_environmental_obligations
from backend.app.services.ingestion import scan_and_ingest_nhai_sources
from backend.app.services.risk import compute_project_risks


def initialize_database_and_seed(db: Session) -> Project:
    Base.metadata.create_all(bind=engine)

    project = db.query(Project).filter(Project.code == "NH-753B-GUJ").first()
    if not project:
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
