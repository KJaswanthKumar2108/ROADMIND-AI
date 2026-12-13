"""PDF and CSV compliance report generation service."""

import csv
import io
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.models import (
    ChainageSegment,
    ConstructionRecord,
    CostFinding,
    Document,
    EngineeringFinding,
    EnvironmentalObligation,
    GeneratedReport,
    Project,
)
from backend.app.services.audit_log import record_audit_log


def generate_report_file(
    db: Session,
    project: Project,
    report_type: str,
    fmt: str = "pdf",
    chainage_filter: Optional[str] = None,
) -> GeneratedReport:
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    safe_type = "".join(c if c.isalnum() else "_" for c in report_type.lower()).strip("_")
    filename = f"roadmind_{safe_type}_{ts}.{fmt}"
    out_path = settings.reports_path / filename

    findings = db.query(EngineeringFinding).filter(EngineeringFinding.project_id == project.id).all()
    docs = db.query(Document).filter(Document.project_id == project.id).all()
    segments = db.query(ChainageSegment).filter(ChainageSegment.project_id == project.id).all()
    cost_findings = db.query(CostFinding).filter(CostFinding.project_id == project.id).all()
    env_obs = db.query(EnvironmentalObligation).filter(EnvironmentalObligation.project_id == project.id).all()
    cons_recs = db.query(ConstructionRecord).filter(ConstructionRecord.project_id == project.id).all()

    if chainage_filter:
        findings = [f for f in findings if f.relevant_chainage and chainage_filter in f.relevant_chainage]

    summary_text = (
        f"Project: {project.name} ({project.start_chainage} to {project.end_chainage}, {project.design_length_km} km). "
        f"Documents indexed: {len(docs)}. TCS intervals: {len(segments)}. "
        f"Engineering findings: {len(findings)}. Cost findings: {len(cost_findings)}. "
        f"Environmental obligations: {len(env_obs)}. Construction telemetry records: {len(cons_recs)}."
    )

    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["Section", "Code/ID", "Title/Item", "Severity/Status", "Chainage", "Source", "Details"])
        for f in findings:
            writer.writerow(["Engineering Finding", f.finding_code, f.title, f"{f.severity}/{f.status}", f.relevant_chainage or "", f.source_doc_a or "", f.description])
        for cf in cost_findings:
            writer.writerow(["Cost Finding", cf.cell_reference or "", cf.finding_type, f"{cf.severity}/{cf.status}", "", cf.worksheet_name, cf.description])
        for eo in env_obs:
            writer.writerow(["Environmental", str(eo.id), eo.category, eo.status, eo.relevant_chainage or "", eo.source_filename, eo.obligation])
        out_path.write_text(buf.getvalue(), encoding="utf-8")
    else:
        _build_pdf_report(
            out_path=out_path,
            project=project,
            report_type=report_type,
            summary_text=summary_text,
            findings=findings,
            cost_findings=cost_findings,
            env_obs=env_obs,
            docs_count=len(docs),
            segments_count=len(segments),
        )

    rep = GeneratedReport(
        project_id=project.id,
        report_type=report_type,
        format=fmt,
        filename=filename,
        file_path=str(out_path),
        summary_text=summary_text,
    )
    db.add(rep)
    record_audit_log(
        db=db,
        project_id=project.id,
        action="REPORT_GENERATED",
        entity_type="report",
        entity_id=filename,
        details=f"Generated {report_type} ({fmt.upper()}) report: {filename}",
    )
    db.commit()
    return rep


def _build_pdf_report(
    out_path: Path,
    project: Project,
    report_type: str,
    summary_text: str,
    findings: list[EngineeringFinding],
    cost_findings: list[CostFinding],
    env_obs: list[EnvironmentalObligation],
    docs_count: int,
    segments_count: int,
) -> None:
    doc = SimpleDocTemplate(str(out_path), pagesize=A4, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("RoadmindTitle", parent=styles["Heading1"], textColor=colors.HexColor("#0F172A"), fontSize=16, spaceAfter=6)
    sub_style = ParagraphStyle("RoadmindSub", parent=styles["Normal"], textColor=colors.HexColor("#475569"), fontSize=9, spaceAfter=12)
    h2 = ParagraphStyle("RoadmindH2", parent=styles["Heading2"], textColor=colors.HexColor("#1E3A8A"), fontSize=12, spaceBefore=12, spaceAfter=6)
    body = styles["Normal"]

    story = [
        Paragraph(f"ROADMIND AI — {report_type.upper()}", title_style),
        Paragraph(
            f"<b>Project:</b> {project.name} | <b>Corridor:</b> {project.start_chainage} to {project.end_chainage} ({project.design_length_km} km) | "
            f"<b>Generated:</b> {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
            sub_style,
        ),
        Paragraph("Executive Summary", h2),
        Paragraph(summary_text, body),
        Spacer(1, 8),
        Paragraph(
            f"<b>Limitations & Provenance Notice:</b> This report reflects only currently ingested documents ({docs_count} docs, {segments_count} TCS intervals). "
            "Simulated construction telemetry is explicitly labelled as SIMULATED DEMO DATA and does not represent official NHAI machine data or certified approval.",
            body,
        ),
    ]

    if findings:
        story.append(Paragraph("Cross-Document Engineering Audit Findings", h2))
        table_data = [["Code", "Title", "Severity", "Status", "Chainage"]]
        for f in findings[:25]:
            table_data.append([f.finding_code, f.title[:48], f.severity, f.status, (f.relevant_chainage or "-")[:22]])
        t = Table(table_data, colWidths=[55, 210, 60, 75, 110])
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        story.append(t)

    if cost_findings:
        story.append(Paragraph("Cost & Quantity Assurance Findings", h2))
        c_data = [["Type", "Worksheet", "Cell", "Severity", "Description"]]
        for cf in cost_findings[:20]:
            c_data.append([cf.finding_type, cf.worksheet_name[:20], cf.cell_reference or "-", cf.severity, cf.description[:60]])
        ct = Table(c_data, colWidths=[85, 95, 55, 55, 220])
        ct.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ]
            )
        )
        story.append(ct)

    if env_obs:
        story.append(Paragraph("Environmental Compliance Register", h2))
        e_data = [["Category", "Source", "Page", "Status"]]
        for eo in env_obs[:20]:
            e_data.append([eo.category[:35], eo.source_filename[:35], str(eo.source_page or "-"), eo.status])
        et = Table(e_data, colWidths=[190, 180, 45, 95])
        et.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#064E3B")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ]
            )
        )
        story.append(et)

    doc.build(story)
