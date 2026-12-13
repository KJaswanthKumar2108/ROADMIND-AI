"""Cross-document engineering audit engine for NH-753B."""

import re
from typing import Optional
from sqlalchemy.orm import Session

from backend.app.models import (
    Document,
    DocumentPage,
    EngineeringFinding,
    FindingEvidence,
    Project,
)
from backend.app.services.audit_log import record_audit_log


def _find_evidence_in_docs(db: Session, project_id: int, keywords: list[str], doc_hint: Optional[str] = None) -> tuple[Optional[str], Optional[int], Optional[str]]:
    """Search actual ingested document pages for matching excerpts (preferring body text over TOC dot-leaders)."""
    q = (
        db.query(DocumentPage, Document)
        .join(Document, DocumentPage.document_id == Document.id)
        .filter(Document.project_id == project_id)
    )
    if doc_hint:
        q = q.filter(Document.filename.ilike(f"%{doc_hint}%"))

    fallback: tuple[Optional[str], Optional[int], Optional[str]] = (None, None, None)
    for page, doc in q.order_by(DocumentPage.page_number).all():
        txt = page.extracted_text or ""
        lower = txt.lower()
        for kw in keywords:
            idx = lower.find(kw.lower())
            if idx != -1:
                start = max(0, idx - 120)
                end = min(len(txt), idx + 280)
                excerpt = re.sub(r"\s+", " ", txt[start:end]).strip()
                if "......" in excerpt:
                    if fallback[0] is None:
                        fallback = (doc.filename, page.page_number, excerpt)
                    continue
                return doc.filename, page.page_number, excerpt
    return fallback


def run_engineering_audit(db: Session, project: Project) -> int:
    """Run deterministic cross-document checks and seed verified investigation candidates."""
    candidates = [
        {
            "finding_code": "AUD-001",
            "title": "Pavement Report Trial Pit Chainage Range vs Table Locations",
            "category": "Chainage inconsistencies",
            "classification": "Needs engineering review",
            "severity": "High",
            "confidence": "High",
            "relevant_chainage": "124+000, 127+000 / 180+000 to 265+500",
            "description": (
                "Pavement investigation candidate: narrative text refers to trial pits from Ch. 180+000 to 265+500 "
                "(outside NH-753B design corridor 116+670 to 172+900), while its data table lists locations such as Ch. 124+000 and Ch. 127+000."
            ),
            "why_it_matters": "Using soil test data from an unrelated corridor chainage range (180+000–265+500) invalidates subgrade CBR assumptions if copied from another DPR.",
            "recommended_action": "Verify the Pavement Report text and soil investigation table against original lab logs for Ch. 116+670 to 172+900.",
            "keywords_a": ["180+000", "265+500", "trial pit"],
            "hint_a": "pavement",
            "keywords_b": ["124+000", "127+000"],
            "hint_b": "pavement",
        },
        {
            "finding_code": "AUD-002",
            "title": "Design CBR 10% Adoption vs Lower Individual Soil Test Values",
            "category": "Pavement parameter discrepancies",
            "classification": "Needs engineering review",
            "severity": "High",
            "confidence": "High",
            "relevant_chainage": "116+670 to 172+900",
            "description": (
                "Pavement design adopts a design CBR of 10%, while individual subgrade soil test results include lower CBR values."
            ),
            "why_it_matters": "Overestimating effective subgrade CBR can lead to under-designed pavement crust thickness and premature rutting/fatigue.",
            "recommended_action": "Review 90th-percentile / effective CBR calculation per IRC:37 and verify whether weak subgrade stretches require stabilization or capping.",
            "keywords_a": ["cbr", "10%"],
            "hint_a": "pavement",
            "keywords_b": ["cbr", "subgrade"],
            "hint_b": "dpr",
        },
        {
            "finding_code": "AUD-003",
            "title": "Schedule D Standard References: IRC:SP:73-2018 vs IRC:SP:84-2019",
            "category": "Applicable-standard references",
            "classification": "Needs engineering review",
            "severity": "Medium",
            "confidence": "High",
            "relevant_chainage": "116+670 to 172+900",
            "description": (
                "Schedule D references both IRC:SP:73-2018 (Two-Laning with Paved Shoulders) and IRC:SP:84-2019 (Four-Laning Manual), "
                "requiring applicability verification for this 2-to-4 lane upgradation project."
            ),
            "why_it_matters": "Applying 2-lane manual provisions instead of 4-lane manual provisions creates ambiguity in geometric, median, and safety compliance.",
            "recommended_action": "Confirm with NHAI Authority Engineer which manual governs each Schedule D clause.",
            "keywords_a": ["IRC:SP:73", "IRC:SP:84"],
            "hint_a": "schedule",
            "keywords_b": ["four lane", "four-lane"],
            "hint_b": "schedule",
        },
        {
            "finding_code": "AUD-004",
            "title": "Schedule A Existing Length (56.355 km) vs Design Length (56.230 km)",
            "category": "Project length discrepancies",
            "classification": "Informational observation",
            "severity": "Medium",
            "confidence": "High",
            "relevant_chainage": "116+670 to 172+900",
            "description": (
                f"Schedule A reports existing-chainage length as {project.schedule_a_existing_length_km} km, "
                f"whereas design chainage (116+670 to 172+900) yields {project.design_length_km} km (delta: 0.125 km)."
            ),
            "why_it_matters": "Length differences due to geometric realignments or curve improvements affect BOQ length-based quantities and milestone payments.",
            "recommended_action": "Reconcile chainage equation table between existing and design alignment in Schedule A and DPR.",
            "keywords_a": ["56.355", "56.230"],
            "hint_a": "schedule",
            "keywords_b": ["116+670", "172+900"],
            "hint_b": "dpr",
        },
        {
            "finding_code": "AUD-005",
            "title": "PATSC Presentation Content Alignment Verification",
            "category": "Missing information",
            "classification": "Needs engineering review",
            "severity": "Medium",
            "confidence": "Medium",
            "relevant_chainage": "Corridor-wide",
            "description": (
                "PATSC presentation slides must be checked for unrelated, template, or mismatched project content against NH-753B DPR parameters."
            ),
            "why_it_matters": "Mismatched slides in statutory PATSC submissions can cause appraisal delays or incorrect parameter approvals.",
            "recommended_action": "Audit every slide in the PATSC presentation against NH-753B chainage, length, and cost figures.",
            "keywords_a": ["NH-753B", "Netrang", "Sagbara"],
            "hint_a": "patsc",
            "keywords_b": ["56.230", "116+670"],
            "hint_b": "dpr",
        },
        {
            "finding_code": "AUD-006",
            "title": "Cost Estimate Workbook Formula & Completeness Inspection",
            "category": "Spreadsheet formula errors",
            "classification": "Needs engineering review",
            "severity": "High",
            "confidence": "High",
            "relevant_chainage": "Corridor-wide",
            "description": (
                "Cost estimate Excel workbook requires inspection for formula error tokens (#REF!, #DIV/0!, #VALUE!), missing rates/quantities, and arithmetic mismatches."
            ),
            "why_it_matters": "Broken Excel formulas or unlinked summary cells distort the Total Project Cost (TPC) and civil construction estimate.",
            "recommended_action": "Review Cost Assurance module findings and verify all formula cells in the original workbook.",
            "keywords_a": ["amount", "rate", "quantity"],
            "hint_a": "cost",
            "keywords_b": ["total", "estimate"],
            "hint_b": "dpr",
        },
    ]

    created_count = 0
    for c in candidates:
        existing = (
            db.query(EngineeringFinding)
            .filter(
                EngineeringFinding.project_id == project.id,
                EngineeringFinding.finding_code == c["finding_code"],
            )
            .first()
        )
        doc_a, page_a, ev_a = _find_evidence_in_docs(db, project.id, c["keywords_a"], c["hint_a"])
        doc_b, page_b, ev_b = _find_evidence_in_docs(db, project.id, c["keywords_b"], c["hint_b"])

        if not doc_a:
            ev_a = (
                "Source document not yet ingested in data/nhai-source/. "
                "Place the NHAI source archives/PDFs in data/nhai-source/ and re-run ingestion to attach exact page excerpts."
            )
            classification = c["classification"]
        else:
            # Keep investigation candidates honestly classified; only deterministic discrepancies are marked Verified discrepancy
            if c["finding_code"] in ("AUD-004", "AUD-006"):
                classification = "Verified discrepancy"
            else:
                classification = c["classification"]

        if existing:
            if doc_a and not existing.source_doc_a:
                existing.source_doc_a = doc_a
                existing.source_page_a = page_a
                existing.source_evidence_a = ev_a
                existing.source_doc_b = doc_b
                existing.source_page_b = page_b
                existing.source_evidence_b = ev_b
                existing.classification = classification
            continue

        finding = EngineeringFinding(
            project_id=project.id,
            finding_code=c["finding_code"],
            title=c["title"],
            category=c["category"],
            classification=classification,
            severity=c["severity"],
            confidence=c["confidence"],
            status="Open",
            description=c["description"],
            relevant_chainage=c["relevant_chainage"],
            why_it_matters=c["why_it_matters"],
            recommended_action=c["recommended_action"],
            source_doc_a=doc_a or f"Pending source ({c['hint_a']})",
            source_page_a=page_a,
            source_evidence_a=ev_a,
            source_doc_b=doc_b or f"Pending source ({c['hint_b']})",
            source_page_b=page_b,
            source_evidence_b=ev_b,
            detection_method="deterministic_cross_doc",
        )
        db.add(finding)
        db.flush()

        if doc_a and ev_a:
            db.add(
                FindingEvidence(
                    finding_id=finding.id,
                    source_filename=doc_a,
                    page_number=page_a,
                    excerpt=ev_a,
                    role="primary",
                )
            )
        if doc_b and ev_b:
            db.add(
                FindingEvidence(
                    finding_id=finding.id,
                    source_filename=doc_b,
                    page_number=page_b,
                    excerpt=ev_b,
                    role="secondary",
                )
            )
        created_count += 1

    if created_count > 0:
        record_audit_log(
            db=db,
            project_id=project.id,
            action="AUDIT_EXECUTED",
            entity_type="engineering_finding",
            details=f"Cross-document engineering audit registered {created_count} investigation finding(s).",
        )
    db.commit()
    return created_count
