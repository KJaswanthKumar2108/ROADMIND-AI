"""Construction Monitoring & AI-MC telemetry service (with explicit SIMULATED DEMO DATA labelling)."""

import csv
import io
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from backend.app.models import ConstructionRecord, InspectionRecord, Project
from backend.app.services.audit_log import record_audit_log
from backend.app.services.chainage import parse_chainage_to_meters


def evaluate_telemetry_thresholds(
    compaction_pct: float | None,
    surface_grading_mm: float | None,
    temperature_c: float | None,
    min_compaction_pct: float = 98.0,
    max_grading_mm: float = 8.0,
    min_temp_c: float = 120.0,
    max_temp_c: float = 165.0,
) -> tuple[bool, list[str]]:
    deviations: list[str] = []
    if compaction_pct is None:
        deviations.append("Missing compaction measurement")
    elif compaction_pct < min_compaction_pct:
        deviations.append(f"Compaction {compaction_pct:.1f}% < configured demo threshold {min_compaction_pct:.1f}%")

    if surface_grading_mm is None:
        deviations.append("Missing surface grading measurement")
    elif surface_grading_mm > max_grading_mm:
        deviations.append(f"Surface grading {surface_grading_mm:.1f} mm > configured demo threshold {max_grading_mm:.1f} mm")

    if temperature_c is not None:
        if temperature_c < min_temp_c or temperature_c > max_temp_c:
            deviations.append(
                f"Mix temperature {temperature_c:.1f} °C outside configured demo band ({min_temp_c:.0f}–{max_temp_c:.0f} °C)"
            )
    return (len(deviations) > 0), deviations


def create_construction_record_with_check(
    db: Session,
    project_id: int,
    payload: dict[str, Any],
) -> tuple[ConstructionRecord, InspectionRecord | None]:
    ch_m = parse_chainage_to_meters(payload["chainage"])
    if ch_m is None:
        raise ValueError(f"Invalid chainage format: {payload['chainage']}")

    has_dev, dev_list = evaluate_telemetry_thresholds(
        compaction_pct=payload.get("compaction_pct"),
        surface_grading_mm=payload.get("surface_grading_mm"),
        temperature_c=payload.get("temperature_c"),
        min_compaction_pct=payload.get("min_compaction_pct", 98.0),
        max_grading_mm=payload.get("max_grading_mm", 8.0),
        min_temp_c=payload.get("min_temp_c", 120.0),
        max_temp_c=payload.get("max_temp_c", 165.0),
    )

    is_sim = bool(payload.get("is_simulated", True))
    rec = ConstructionRecord(
        project_id=project_id,
        chainage=payload["chainage"],
        chainage_m=ch_m,
        equipment_id=payload["equipment_id"],
        latitude=payload.get("latitude"),
        longitude=payload.get("longitude"),
        layer_name=payload["layer_name"],
        surface_grading_mm=payload.get("surface_grading_mm"),
        compaction_pct=payload.get("compaction_pct"),
        temperature_c=payload.get("temperature_c"),
        daily_progress_m=payload.get("daily_progress_m"),
        is_simulated=is_sim,
        data_label="SIMULATED DEMO DATA" if is_sim else "FIELD TELEMETRY",
        deviation_detected=has_dev,
        deviation_details="; ".join(dev_list) if dev_list else None,
        notes=payload.get("notes"),
    )
    db.add(rec)
    db.flush()

    insp: InspectionRecord | None = None
    if has_dev:
        insp = InspectionRecord(
            project_id=project_id,
            construction_record_id=rec.id,
            chainage=rec.chainage,
            issue_title=f"AI-MC Threshold Deviation at Ch. {rec.chainage} ({rec.layer_name})",
            severity="High" if any("Compaction" in d for d in dev_list) else "Medium",
            status="Open",
            inspector_name="AI-MC Automated Monitor",
            observations="; ".join(dev_list),
            recommendation="Field engineer inspection recommended against approved NHAI Schedule B / MORTH specification.",
            is_simulated=is_sim,
        )
        db.add(insp)
        db.flush()

    record_audit_log(
        db=db,
        project_id=project_id,
        action="CONSTRUCTION_TELEMETRY_RECORDED",
        entity_type="construction_record",
        entity_id=str(rec.id),
        details=f"Recorded {rec.data_label} at Ch. {rec.chainage} ({rec.layer_name}), deviation={has_dev}",
    )
    db.commit()
    db.refresh(rec)
    if insp is not None:
        db.refresh(insp)
    return rec, insp


def ingest_construction_csv(db: Session, project_id: int, csv_bytes: bytes) -> dict[str, int]:
    text = csv_bytes.decode("utf-8", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    inserted = 0
    deviations = 0
    for row in reader:
        ch = (row.get("chainage") or "").strip()
        if not ch:
            continue
        def _flt(k: str) -> float | None:
            v = (row.get(k) or "").strip()
            try:
                return float(v) if v else None
            except ValueError:
                return None

        _, insp = create_construction_record_with_check(
            db,
            project_id,
            {
                "chainage": ch,
                "equipment_id": (row.get("equipment_id") or "CSV-IMPORT").strip(),
                "layer_name": (row.get("layer_name") or "DBM / BC").strip(),
                "surface_grading_mm": _flt("surface_grading_mm"),
                "compaction_pct": _flt("compaction_pct"),
                "temperature_c": _flt("temperature_c"),
                "daily_progress_m": _flt("daily_progress_m"),
                "notes": (row.get("notes") or "CSV telemetry upload").strip(),
                "is_simulated": True,
            },
        )
        inserted += 1
        if insp:
            deviations += 1
    return {"inserted": inserted, "deviations_flagged": deviations}


def seed_simulated_demo_telemetry(db: Session, project: Project) -> None:
    if db.query(ConstructionRecord).filter(ConstructionRecord.project_id == project.id).count() > 0:
        return

    now = datetime.now(timezone.utc)
    demo_rows = [
        ("118+200", "PAVER-AI-01", "GSB", 4.2, 98.6, None, 320.0, -5),
        ("120+620", "ROLLER-IC-04", "WMM", 5.1, 98.4, None, 280.0, -4),
        ("124+000", "PAVER-AI-02", "DBM", 9.6, 95.8, 134.0, 210.0, -3),  # triggers demo deviation
        ("132+500", "ROLLER-IC-02", "BC", 3.8, 98.9, 146.5, 350.0, -2),
        ("145+800", "GRADER-3D-01", "Subgrade", 10.4, 96.2, None, 290.0, -1),  # triggers demo deviation
        ("160+100", "PAVER-AI-01", "DBM", 4.5, 98.5, 142.0, 310.0, 0),
    ]
    for ch, eq, layer, grad, comp, temp, prog, day_off in demo_rows:
        ch_m = parse_chainage_to_meters(ch) or project.start_chainage_m
        has_dev, dev_list = evaluate_telemetry_thresholds(comp, grad, temp)
        rec = ConstructionRecord(
            project_id=project.id,
            chainage=ch,
            chainage_m=ch_m,
            recorded_at=now + timedelta(days=day_off),
            equipment_id=eq,
            layer_name=layer,
            surface_grading_mm=grad,
            compaction_pct=comp,
            temperature_c=temp,
            daily_progress_m=prog,
            is_simulated=True,
            data_label="SIMULATED DEMO DATA",
            deviation_detected=has_dev,
            deviation_details="; ".join(dev_list) if dev_list else None,
            notes="Simulated AI-MC demonstration record (illustrative thresholds; not live NHAI machine telemetry).",
        )
        db.add(rec)
        db.flush()
        if has_dev:
            db.add(
                InspectionRecord(
                    project_id=project.id,
                    construction_record_id=rec.id,
                    chainage=ch,
                    issue_title=f"[DEMO] Deviation at Ch. {ch} ({layer})",
                    severity="High",
                    status="Open",
                    inspector_name="AI-MC Demo Monitor",
                    observations="; ".join(dev_list),
                    recommendation="Illustrative demo alert — verify against approved NHAI Schedule B specification.",
                    is_simulated=True,
                )
            )
    db.commit()
