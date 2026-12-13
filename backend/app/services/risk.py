"""Explainable deterministic predictive risk prioritization engine."""

import json
from sqlalchemy.orm import Session

from backend.app.models import (
    ConstructionRecord,
    Document,
    EngineeringFinding,
    Project,
    RiskAssessment,
)
from backend.app.services.audit_log import record_audit_log


def compute_project_risks(db: Session, project: Project, refresh: bool = False) -> list[RiskAssessment]:
    existing = db.query(RiskAssessment).filter(RiskAssessment.project_id == project.id).all()
    if existing and not refresh:
        return existing

    if refresh:
        db.query(RiskAssessment).filter(RiskAssessment.project_id == project.id).delete()
        db.flush()

    doc_count = db.query(Document).filter(Document.project_id == project.id).count()
    open_findings = db.query(EngineeringFinding).filter(EngineeringFinding.project_id == project.id).all()
    dev_records = (
        db.query(ConstructionRecord)
        .filter(ConstructionRecord.project_id == project.id, ConstructionRecord.deviation_detected == True)  # noqa: E712
        .all()
    )

    risks_spec = [
        {
            "risk_category": "Pavement Investigation Priority",
            "chainage": "124+000 to 127+000",
            "risk_score": 82.0 if any(f.finding_code in ("AUD-001", "AUD-002") for f in open_findings) else 60.0,
            "factors": [
                "Design CBR 10% adoption vs lower individual test values (AUD-002)",
                "Trial pit chainage narrative/table discrepancy candidate (AUD-001)",
            ],
            "evidence": "Cross-document audit candidates AUD-001 and AUD-002.",
            "limitations": "Prioritization index only — not a certified pavement failure probability; lab CBR verification required.",
            "recommendation": "Conduct confirmatory DCP / soaked CBR testing between Ch. 124+000 and 127+000 before GSB/WMM laying.",
        },
        {
            "risk_category": "Data-Quality & Document Completeness Risk",
            "chainage": "116+670 to 172+900",
            "risk_score": 88.0 if doc_count == 0 else max(25.0, 65.0 - min(40.0, doc_count * 4.0)),
            "factors": [
                f"Indexed project documents: {doc_count}",
                "Unverified source archives or missing sheets increase engineering uncertainty",
            ],
            "evidence": f"Document repository count = {doc_count}.",
            "limitations": "Reflects repository ingestion completeness rather than physical site condition.",
            "recommendation": "Ensure all 5 NHAI source resources (TCS, Schedules, Reports, PATSC, Netrang Drawing) are ingested and verified.",
        },
        {
            "risk_category": "Construction Quality Risk (Demo AI-MC)",
            "chainage": ", ".join(r.chainage for r in dev_records[:3]) or "116+670 to 172+900",
            "risk_score": min(95.0, 40.0 + len(dev_records) * 20.0),
            "factors": [
                f"{len(dev_records)} telemetry record(s) flagged against illustrative demo thresholds",
                "Includes SIMULATED DEMO DATA where live machine telemetry is unavailable",
            ],
            "evidence": f"Construction records with deviation_detected=True: {len(dev_records)}.",
            "limitations": "Uses illustrative demo thresholds and simulated telemetry; not official NHAI QC certification.",
            "recommendation": "Perform field density (MDD/sand replacement) and straight-edge checks at flagged chainages.",
        },
        {
            "risk_category": "Environmental Review Priority",
            "chainage": "Corridor-wide (Shoolpaneshwar / Forest Zone)",
            "risk_score": 74.0,
            "factors": [
                "Proximity/interface with Shoolpaneshwar Wildlife Sanctuary & forest stretches mentioned in DPR scope",
                "Requires verified clearance & wildlife mitigation compliance records",
            ],
            "evidence": "NH-753B corridor passes near Sagbara–Dediapada–Netrang forest/eco-sensitive belt.",
            "limitations": "Official forest boundary GIS layers and clearance letters are not fabricated; requires user-uploaded proof.",
            "recommendation": "Verify Forest Clearance / Wildlife NBWL conditions and tree-felling permissions in Environmental Intelligence.",
        },
        {
            "risk_category": "Standards & Geometric Compliance Risk",
            "chainage": "116+670 to 172+900",
            "risk_score": 68.0,
            "factors": [
                "Schedule D references both IRC:SP:73-2018 and IRC:SP:84-2019 (AUD-003)",
                "Schedule A existing length (56.355 km) vs design length (56.230 km) delta (AUD-004)",
            ],
            "evidence": "Audit findings AUD-003 and AUD-004.",
            "limitations": "Requires Authority Engineer clarification on governing IRC manual.",
            "recommendation": "Issue formal RFI to Authority Engineer confirming IRC:SP:84-2019 applicability.",
        },
    ]

    created: list[RiskAssessment] = []
    for item in risks_spec:
        score = float(item["risk_score"])
        level = "High" if score >= 70.0 else ("Medium" if score >= 45.0 else "Low")
        ra = RiskAssessment(
            project_id=project.id,
            risk_category=item["risk_category"],
            chainage=item["chainage"],
            risk_score=round(score, 1),
            risk_level=level,
            contributing_factors_json=json.dumps(item["factors"]),
            supporting_evidence=item["evidence"],
            data_limitations=item["limitations"],
            recommended_investigation=item["recommendation"],
            status="Open",
        )
        db.add(ra)
        created.append(ra)

    record_audit_log(
        db=db,
        project_id=project.id,
        action="RISK_ASSESSMENT_COMPUTED",
        entity_type="risk_assessment",
        details=f"Computed {len(created)} explainable risk prioritization records.",
    )
    db.commit()
    return created
