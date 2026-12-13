"""Environmental Intelligence extraction and obligation register service."""

import re
from sqlalchemy.orm import Session

from backend.app.models import Document, DocumentPage, EnvironmentalObligation, Project
from backend.app.services.chainage import extract_chainages_from_text

ENV_PATTERNS = [
    ("Wildlife Sanctuary & Eco-Sensitive Zone", re.compile(r"shoolpaneshwar|wildlife|sanctuary|eco[\-\s]?sensitive", re.IGNORECASE)),
    ("Forest Clearance & Diversion", re.compile(r"forest\s+(?:area|land|clearance|diversion)", re.IGNORECASE)),
    ("Tree Plantation & Compensatory Afforestation", re.compile(r"tree\s+(?:felling|cutting|plantation)|afforestation", re.IGNORECASE)),
    ("Rainwater Harvesting & Drainage", re.compile(r"rain\s*water\s*harvesting|groundwater\s*recharge", re.IGNORECASE)),
    ("Utility Shifting & Land Acquisition", re.compile(r"land\s+acquisition|utility\s+shifting", re.IGNORECASE)),
    ("Environmental Management Plan (EMP)", re.compile(r"environmental\s+management|emp\b|mitigation\s+measure", re.IGNORECASE)),
]


def extract_environmental_obligations(db: Session, project: Project) -> int:
    """Scan ingested documents for environmental obligations without fabricating clearance statuses."""
    pages = (
        db.query(DocumentPage, Document)
        .join(Document, DocumentPage.document_id == Document.id)
        .filter(Document.project_id == project.id)
        .all()
    )
    added = 0
    seen_keys: set[tuple[str, str, int]] = set()
    for eo in db.query(EnvironmentalObligation).filter(EnvironmentalObligation.project_id == project.id).all():
        seen_keys.add((eo.category, eo.source_filename, eo.source_page or 0))

    for page, doc in pages:
        txt = page.extracted_text or ""
        if not txt.strip():
            continue
        for cat, pat in ENV_PATTERNS:
            m = pat.search(txt)
            if m:
                key = (cat, doc.filename, page.page_number)
                if key in seen_keys:
                    continue
                seen_keys.add(key)
                idx = m.start()
                excerpt = re.sub(r"\s+", " ", txt[max(0, idx - 100):min(len(txt), idx + 280)]).strip()
                chs = extract_chainages_from_text(excerpt)
                db.add(
                    EnvironmentalObligation(
                        project_id=project.id,
                        category=cat,
                        obligation=f"Verify {cat} requirement referenced in {doc.filename} (Page {page.page_number}).",
                        source_filename=doc.filename,
                        source_page=page.page_number,
                        relevant_chainage=", ".join(chs[:3]) if chs else "Corridor / As per DPR",
                        responsible_party=None,
                        evidence_excerpt=excerpt,
                        status="Needs Verification",
                        verification_requirement="Upload official clearance/EMP compliance proof; do not assume approval status.",
                    )
                )
                added += 1
                break

    if added > 0:
        db.commit()
    return added
