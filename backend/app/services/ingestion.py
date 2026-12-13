"""Multimodal document extraction, ZIP unpacking, chunking, and domain parsing."""

import hashlib
import json
import logging
import re
import zipfile
from pathlib import Path
from typing import Any, Optional

import fitz  # PyMuPDF
import openpyxl
import pdfplumber
from pptx import Presentation
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.models import (
    BOQItem,
    ChainageSegment,
    CostFinding,
    Document,
    DocumentChunk,
    DocumentPage,
    DocumentTable,
    EngineeringAsset,
    SourceResourceStatus,
)
from backend.app.services.audit_log import record_audit_log
from backend.app.services.chainage import extract_chainages_from_text, parse_chainage_to_meters

logger = logging.getLogger(__name__)

EXPECTED_NHAI_RESOURCES = [
    {"expected_name": "Typical Cross Sections-20261008T112503Z-1-001.zip", "alt_names": ["Typical Cross Sections.zip"], "type": "zip", "category": "TCS"},
    {"expected_name": "Technical Schedules (PDF Files)-20261008T112429Z-1-001.zip", "alt_names": ["Technical Schedules.zip"], "type": "zip", "category": "Technical schedules"},
    {"expected_name": "Reports-20261008T112311Z-1-001.zip", "alt_names": ["Reports.zip"], "type": "zip", "category": "DPR"},
    {"expected_name": "PATSC Documents-20261008T112013Z-1-001.zip", "alt_names": ["PATSC Documents.zip"], "type": "zip", "category": "Presentations"},
    {"expected_name": "Netrang Road Furniture Drawing.pdf", "alt_names": [], "type": "pdf", "category": "Road furniture"},
]

EXCEL_ERRORS = {"#DIV/0!", "#N/A", "#NAME?", "#NULL!", "#NUM!", "#REF!", "#VALUE!", "#SPILL!", "#CALC!"}


def sanitize_filename(filename: str) -> str:
    """Sanitize uploaded or extracted filename to prevent path traversal."""
    base = Path(filename).name
    cleaned = re.sub(r"[^A-Za-z0-9._\-\s()]", "_", base).strip()
    return cleaned or "document.bin"


def compute_sha256(file_path: Path) -> str:
    h = hashlib.sha256()
    with file_path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def classify_document_category(filename: str, path_str: str = "") -> str:
    text = f"{path_str} {filename}".lower()
    if "tcs" in text or "cross section" in text:
        return "TCS"
    if "furniture" in text or "signage" in text or "road furniture" in text:
        return "Road furniture"
    if "plan & profile" in text or "plan and profile" in text or "alignment" in text or "curve report" in text or filename.lower().endswith(".kmz"):
        return "TCS"
    if "traffic" in text:
        return "Traffic"
    if "pavement" in text or "cbr" in text or "soil" in text:
        return "Pavement"
    if "schedule" in text:
        return "Technical schedules"
    if "cost" in text or "boq" in text or "estimate" in text:
        return "Cost estimates"
    if "patsc" in text or filename.lower().endswith(".pptx"):
        return "Presentations"
    if "dpr" in text or "report" in text:
        return "DPR"
    return "Other"


def chunk_text(text: str, chunk_size: int = 1000, overlap: int = 150) -> list[str]:
    if not text or not text.strip():
        return []
    cleaned = re.sub(r"\s+", " ", text).strip()
    if len(cleaned) <= chunk_size:
        return [cleaned]
    chunks: list[str] = []
    start = 0
    while start < len(cleaned):
        end = min(len(cleaned), start + chunk_size)
        chunks.append(cleaned[start:end])
        if end >= len(cleaned):
            break
        start = max(0, end - overlap)
    return chunks


def _extract_pdf(file_path: Path, doc_id: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int, Optional[str]]:
    pages_data: list[dict[str, Any]] = []
    tables_data: list[dict[str, Any]] = []
    error_msg: Optional[str] = None
    page_count = 0

    try:
        pdf_doc = fitz.open(str(file_path))
        page_count = len(pdf_doc)
        render_dir = settings.page_images_path / f"doc_{doc_id}"
        render_dir.mkdir(parents=True, exist_ok=True)

        for idx in range(page_count):
            page = pdf_doc[idx]
            page_num = idx + 1
            text = page.get_text("text") or ""
            image_path: Optional[str] = None

            # Render page thumbnail/preview for first 30 pages (or sparse-text sheets on standard PDFs)
            if page_num <= 30 or (len(text.strip()) < 100 and file_path.stat().st_size <= 50 * 1024 * 1024):
                try:
                    scale = 0.5 if file_path.stat().st_size > 50 * 1024 * 1024 else 1.25
                    pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale))
                    img_file = render_dir / f"page_{page_num}.jpg"
                    pix.save(str(img_file), jpg_quality=70)
                    image_path = str(img_file)
                except Exception as render_exc:
                    logger.warning("Failed rendering page %s of %s: %s", page_num, file_path.name, render_exc)

            pages_data.append(
                {
                    "page_number": page_num,
                    "page_label": f"Page {page_num}",
                    "extracted_text": text.strip(),
                    "ocr_used": False,
                    "image_path": image_path,
                }
            )
        pdf_doc.close()
    except Exception as exc:
        error_msg = f"PyMuPDF error: {exc}"
        logger.error("PDF extraction error on %s: %s", file_path, exc)

    # Extract tables using pdfplumber (skip huge CAD drawing PDFs > 50 MB for speed/memory)
    if file_path.stat().st_size <= 50 * 1024 * 1024:
        try:
            with pdfplumber.open(str(file_path)) as plumber_pdf:
                for idx, p_page in enumerate(plumber_pdf.pages[:80]):
                    extracted_tables = p_page.extract_tables() or []
                    for t_idx, raw_table in enumerate(extracted_tables):
                        if not raw_table or len(raw_table) < 2:
                            continue
                        cleaned_rows = [
                            [str(cell).strip() if cell is not None else "" for cell in row]
                            for row in raw_table
                        ]
                        first_row_str = " ".join(cleaned_rows[0])
                        # If the first row contains a chainage (e.g. 128+940), it is a headerless continuation table
                        if extract_chainages_from_text(first_row_str):
                            headers = [f"Col {i + 1}" for i in range(len(cleaned_rows[0]))]
                            rows = cleaned_rows
                        else:
                            headers = cleaned_rows[0]
                            rows = cleaned_rows[1:]
                        tables_data.append(
                            {
                                "page_number": idx + 1,
                                "sheet_name": None,
                                "table_index": t_idx,
                                "headers": headers,
                                "rows": rows,
                            }
                        )
        except Exception as exc:
            logger.warning("pdfplumber table extraction warning on %s: %s", file_path.name, exc)

    return pages_data, tables_data, page_count, error_msg


def _extract_xlsx(file_path: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], int, Optional[str]]:
    pages_data: list[dict[str, Any]] = []
    tables_data: list[dict[str, Any]] = []
    boq_analysis: list[dict[str, Any]] = []
    error_msg: Optional[str] = None
    sheet_count = 0

    try:
        wb_formulas = openpyxl.load_workbook(str(file_path), data_only=False)
        wb_values = openpyxl.load_workbook(str(file_path), data_only=True)
        sheet_count = len(wb_formulas.sheetnames)

        for idx, sheet_name in enumerate(wb_formulas.sheetnames):
            ws_f = wb_formulas[sheet_name]
            ws_v = wb_values[sheet_name]
            rows_text: list[str] = []
            table_rows: list[list[str]] = []

            max_r = min(ws_f.max_row, 2500)
            for r_idx in range(1, max_r + 1):
                row_vals: list[str] = []
                row_formulas: list[Optional[str]] = []
                row_cached: list[Any] = []
                has_non_empty = False
                for c_idx in range(1, min(ws_f.max_column + 1, 25)):
                    f_val = ws_f.cell(row=r_idx, column=c_idx).value
                    v_val = ws_v.cell(row=r_idx, column=c_idx).value
                    if f_val is not None or v_val is not None:
                        has_non_empty = True
                    disp = v_val if v_val is not None else f_val
                    row_vals.append(str(disp).strip() if disp is not None else "")
                    row_formulas.append(str(f_val) if isinstance(f_val, str) and f_val.startswith("=") else None)
                    row_cached.append(v_val)

                    # Detect spreadsheet errors
                    for candidate in (f_val, v_val):
                        if isinstance(candidate, str) and candidate.strip() in EXCEL_ERRORS:
                            cell_ref = f"{openpyxl.utils.get_column_letter(c_idx)}{r_idx}"
                            boq_analysis.append(
                                {
                                    "type": "formula_error",
                                    "sheet": sheet_name,
                                    "row": r_idx,
                                    "cell": cell_ref,
                                    "error_token": candidate.strip(),
                                    "formula": str(f_val) if f_val is not None else "",
                                }
                            )

                if has_non_empty:
                    table_rows.append(row_vals)
                    rows_text.append(" | ".join([x for x in row_vals if x]))
                    boq_analysis.append(
                        {
                            "type": "row",
                            "sheet": sheet_name,
                            "row": r_idx,
                            "values": row_vals,
                            "cached": row_cached,
                            "formulas": row_formulas,
                        }
                    )

            pages_data.append(
                {
                    "page_number": idx + 1,
                    "page_label": f"Sheet: {sheet_name}",
                    "extracted_text": "\n".join(rows_text),
                    "ocr_used": False,
                    "image_path": None,
                }
            )
            if table_rows:
                tables_data.append(
                    {
                        "page_number": idx + 1,
                        "sheet_name": sheet_name,
                        "table_index": 0,
                        "headers": table_rows[0],
                        "rows": table_rows[1:200],
                    }
                )
        wb_formulas.close()
        wb_values.close()
    except Exception as exc:
        error_msg = f"OpenPyXL error: {exc}"
        logger.error("XLSX extraction error on %s: %s", file_path, exc)

    return pages_data, tables_data, boq_analysis, sheet_count, error_msg


def _extract_pptx(file_path: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int, Optional[str]]:
    pages_data: list[dict[str, Any]] = []
    tables_data: list[dict[str, Any]] = []
    error_msg: Optional[str] = None
    slide_count = 0

    try:
        prs = Presentation(str(file_path))
        slide_count = len(prs.slides)
        for idx, slide in enumerate(prs.slides):
            slide_num = idx + 1
            texts: list[str] = []
            for shape in slide.shapes:
                if shape.has_text_frame:
                    t = shape.text_frame.text.strip()
                    if t:
                        texts.append(t)
                if shape.has_table:
                    raw_rows = [
                        [cell.text.strip() for cell in row.cells]
                        for row in shape.table.rows
                    ]
                    if len(raw_rows) >= 2:
                        tables_data.append(
                            {
                                "page_number": slide_num,
                                "sheet_name": None,
                                "table_index": len(tables_data),
                                "headers": raw_rows[0],
                                "rows": raw_rows[1:],
                            }
                        )
            pages_data.append(
                {
                    "page_number": slide_num,
                    "page_label": f"Slide {slide_num}",
                    "extracted_text": "\n".join(texts),
                    "ocr_used": False,
                    "image_path": None,
                }
            )
    except Exception as exc:
        error_msg = f"PPTX error: {exc}"
        logger.error("PPTX extraction error on %s: %s", file_path, exc)

    return pages_data, tables_data, slide_count, error_msg


def _extract_kmz(file_path: Path) -> tuple[list[dict[str, Any]], int, Optional[str]]:
    import xml.etree.ElementTree as ET
    try:
        with zipfile.ZipFile(str(file_path), "r") as zf:
            kml_name = next((n for n in zf.namelist() if n.lower().endswith(".kml")), None)
            if not kml_name:
                return [], 0, "No KML file found inside KMZ archive"
            kml_bytes = zf.read(kml_name)
        root = ET.fromstring(kml_bytes)
        placemarks = []
        lats, lons = [], []
        for elem in root.iter():
            tag = elem.tag.split("}")[-1]
            if tag == "Placemark":
                name_el = next((c for c in elem if c.tag.split("}")[-1] == "name"), None)
                if name_el is not None and name_el.text:
                    placemarks.append(name_el.text.strip())
            elif tag == "coordinates" and elem.text:
                for token in elem.text.strip().split():
                    parts = token.split(",")
                    if len(parts) >= 2:
                        try:
                            lon, lat = float(parts[0]), float(parts[1])
                            lons.append(lon)
                            lats.append(lat)
                        except ValueError:
                            pass
        bounds = (
            f"Latitude range: {min(lats):.5f} to {max(lats):.5f}, Longitude range: {min(lons):.5f} to {max(lons):.5f}"
            if lats and lons
            else "No numeric coordinates parsed"
        )
        summary = (
            f"KMZ Archive: {file_path.name} (KML: {kml_name})\n"
            f"Coordinate points parsed: {len(lats)}\n{bounds}\n"
            f"Sample Placemarks ({len(placemarks)} total): {', '.join(placemarks[:40])}"
        )
        return [{"page_number": 1, "page_label": "KML Alignment Summary", "extracted_text": summary, "ocr_used": False, "image_path": None}], 1, None
    except Exception as exc:
        return [], 0, f"KMZ extraction error: {exc}"


def _extract_image(file_path: Path) -> tuple[list[dict[str, Any]], int, Optional[str]]:
    try:
        import cv2
        img = cv2.imread(str(file_path))
        if img is None:
            return [], 0, "Unable to decode image with OpenCV"
        h, w = img.shape[:2]
        info_text = f"Image file: {file_path.name} ({w}x{h} px)"
        return [
            {
                "page_number": 1,
                "page_label": "Image 1",
                "extracted_text": info_text,
                "ocr_used": False,
                "image_path": str(file_path),
            }
        ], 1, None
    except Exception as exc:
        return [], 0, f"Image extraction error: {exc}"


def _parse_tcs_from_tables_and_text(
    db: Session,
    project_id: int,
    doc: Document,
    pages_data: list[dict[str, Any]],
    tables_data: list[dict[str, Any]],
) -> int:
    """Extract TCS chainage intervals from extracted tables or text if present."""
    if doc.category not in ("TCS", "Technical schedules", "DPR"):
        return 0

    existing_count = db.query(ChainageSegment).filter(ChainageSegment.project_id == project_id).count()
    inserted = 0
    seq = existing_count + 1

    tcs_re = re.compile(r"\b(TCS[\s\-_]*\d+[A-Za-z]?)\b", re.IGNORECASE)

    for tbl in tables_data:
        headers = [h.lower() for h in tbl.get("headers", [])]
        header_joined = " ".join(headers)
        rows = tbl.get("rows", [])
        first_row_joined = " ".join(rows[0]).lower() if rows else ""
        has_tcs_header = any(k in header_joined for k in ("chainage", "tcs", "from", "to", "cross section"))
        has_tcs_rows = bool(rows and extract_chainages_from_text(first_row_joined) and tcs_re.search(first_row_joined))
        if not has_tcs_header and not has_tcs_rows:
            continue
        # Only extract canonical TCS intervals from TCS-category documents (avoid duplicate summary tables in Schedule B)
        if doc.category != "TCS" and existing_count > 0:
            continue
        for row in rows:
            row_str = " ".join(row)
            chainages = extract_chainages_from_text(row_str)
            tcs_m = tcs_re.search(row_str)
            if len(chainages) >= 2 and tcs_m:
                start_m = parse_chainage_to_meters(chainages[0])
                end_m = parse_chainage_to_meters(chainages[1])
                if start_m is not None and end_m is not None and end_m > start_m:
                    exists = (
                        db.query(ChainageSegment)
                        .filter(
                            ChainageSegment.project_id == project_id,
                            ChainageSegment.start_chainage == chainages[0],
                            ChainageSegment.end_chainage == chainages[1],
                        )
                        .first()
                    )
                    if not exists:
                        seg = ChainageSegment(
                            project_id=project_id,
                            sequence_no=seq,
                            start_chainage=chainages[0],
                            end_chainage=chainages[1],
                            start_chainage_m=start_m,
                            end_chainage_m=end_m,
                            length_m=round(end_m - start_m, 2),
                            tcs_id=tcs_m.group(1).upper().replace(" ", "-"),
                            carriageway_config=row_str[:220],
                            source_document_id=doc.id,
                            source_filename=doc.filename,
                            source_page=tbl.get("page_number"),
                            data_provenance="extracted",
                        )
                        db.add(seg)
                        seq += 1
                        inserted += 1

    # Also scan pages for structure/asset mentions
    asset_keywords = [
        ("Major Bridge", re.compile(r"major\s+bridge", re.IGNORECASE)),
        ("Minor Bridge", re.compile(r"minor\s+bridge", re.IGNORECASE)),
        ("Culvert", re.compile(r"\b(?:box|pipe|slab)\s+culvert|\bculvert\b", re.IGNORECASE)),
        ("Retaining Wall", re.compile(r"retaining\s+wall", re.IGNORECASE)),
        ("Road Furniture", re.compile(r"signage|gantry|guard\s*rail|crash\s*barrier|road\s*furniture", re.IGNORECASE)),
    ]
    for p in pages_data:
        txt = p.get("extracted_text") or ""
        for line in txt.splitlines():
            chs = extract_chainages_from_text(line)
            if not chs:
                continue
            for asset_type, pat in asset_keywords:
                if pat.search(line):
                    ch_m = parse_chainage_to_meters(chs[0])
                    db.add(
                        EngineeringAsset(
                            project_id=project_id,
                            asset_type=asset_type,
                            asset_name=line.strip()[:180],
                            chainage=chs[0],
                            chainage_m=ch_m,
                            source_document_id=doc.id,
                            source_filename=doc.filename,
                            source_page=p.get("page_number"),
                            data_provenance="extracted",
                        )
                    )
                    break

    return inserted


def _parse_boq_and_cost_findings(
    db: Session,
    project_id: int,
    doc: Document,
    boq_analysis: list[dict[str, Any]],
) -> None:
    # Track column indices for sheets that have explicit Qty, Rate, Amount headers
    sheet_cols: dict[str, dict[str, int]] = {}
    for item in boq_analysis:
        if item["type"] != "row":
            continue
        sheet = item["sheet"]
        if sheet not in sheet_cols:
            vals_lower = [v.lower() for v in item["values"]]
            qty_idx = next((i for i, v in enumerate(vals_lower) if "qty" in v or "quantity" in v), None)
            rate_idx = next((i for i, v in enumerate(vals_lower) if v == "rate" or "unit rate" in v), None)
            amt_idx = next((i for i, v in enumerate(vals_lower) if v == "amount" or "total amount" in v), None)
            if qty_idx is not None and rate_idx is not None and amt_idx is not None:
                sheet_cols[sheet] = {"qty": qty_idx, "rate": rate_idx, "amt": amt_idx}

    for item in boq_analysis:
        if item["type"] == "formula_error":
            db.add(
                CostFinding(
                    project_id=project_id,
                    finding_type="Formula Error",
                    severity="High",
                    worksheet_name=item["sheet"],
                    cell_reference=item["cell"],
                    description=f"Excel formula error {item['error_token']} detected in {item['sheet']}!{item['cell']}.",
                    calculation_details=f"Formula: {item['formula']} | Evaluated token: {item['error_token']}",
                    status="Open",
                )
            )
        elif item["type"] == "row":
            vals = item["values"]
            formulas = item["formulas"]
            cached = item["cached"]
            non_empty = [v for v in vals if v]
            if len(non_empty) < 3:
                continue
            desc = next((v for v in vals if len(v) > 8 and not re.match(r"^[\d.,\-]+$", v)), None)
            if not desc:
                continue

            cols = sheet_cols.get(item["sheet"])
            qty = rate = amt = None
            if cols:
                q_raw = cached[cols["qty"]] if cols["qty"] < len(cached) else None
                r_raw = cached[cols["rate"]] if cols["rate"] < len(cached) else None
                a_raw = cached[cols["amt"]] if cols["amt"] < len(cached) else None
                qty = float(q_raw) if isinstance(q_raw, (int, float)) and not isinstance(q_raw, bool) else None
                rate = float(r_raw) if isinstance(r_raw, (int, float)) and not isinstance(r_raw, bool) else None
                amt = float(a_raw) if isinstance(a_raw, (int, float)) and not isinstance(a_raw, bool) else None
            else:
                nums = [float(c) for c in cached if isinstance(c, (int, float)) and not isinstance(c, bool)]
                if not nums:
                    continue
                amt = nums[-1]

            formula_expr = next((f for f in formulas if f), None)
            is_incomplete = bool(cols and (qty is None or rate is None))

            boq = BOQItem(
                project_id=project_id,
                document_id=doc.id,
                worksheet_name=item["sheet"],
                row_number=item["row"],
                item_code=vals[0][:64] if vals[0] else None,
                description=desc[:500],
                unit=vals[2][:64] if len(vals) > 2 and len(vals[2]) <= 16 else None,
                quantity=qty,
                rate=rate,
                amount=amt,
                formula_expr=formula_expr,
                has_formula_error=False,
                is_incomplete=is_incomplete,
            )
            db.add(boq)
            db.flush()

            # Only flag Arithmetic Mismatch when explicit Qty, Rate, and Amount columns were matched
            if cols and qty is not None and rate is not None and amt is not None:
                expected = round(qty * rate, 2)
                if abs(expected - amt) > max(1.0, 0.02 * abs(expected)):
                    db.add(
                        CostFinding(
                            project_id=project_id,
                            boq_item_id=boq.id,
                            finding_type="Arithmetic Mismatch",
                            severity="Medium",
                            worksheet_name=item["sheet"],
                            cell_reference=f"Row {item['row']}",
                            description=f"Quantity x Rate ({qty} x {rate} = {expected}) differs from Amount ({amt}).",
                            calculation_details=f"Delta = {round(amt - expected, 2)}",
                            status="Open",
                        )
                    )


def ingest_single_file(
    db: Session,
    project_id: int,
    file_path: Path,
    category_override: Optional[str] = None,
    is_uploaded: bool = False,
) -> Document:
    """Extract, index, and persist a single file idempotently."""
    file_hash = compute_sha256(file_path)
    orig_path_str = str(file_path.resolve())

    existing = (
        db.query(Document)
        .filter(
            Document.project_id == project_id,
            (Document.original_path == orig_path_str) | ((Document.filename == file_path.name) & (Document.file_hash == file_hash)),
        )
        .first()
    )
    if existing and existing.file_hash == file_hash and existing.processing_status == "processed":
        return existing

    if existing:
        db.delete(existing)
        db.flush()

    ext = file_path.suffix.lower().lstrip(".")
    file_type = ext if ext in ("pdf", "xlsx", "xls", "pptx", "csv", "kmz", "png", "jpg", "jpeg") else "other"
    if file_type in ("png", "jpg", "jpeg"):
        file_type = "image"
    category = category_override or classify_document_category(file_path.name, orig_path_str)

    doc = Document(
        project_id=project_id,
        filename=file_path.name,
        original_path=orig_path_str,
        file_hash=file_hash,
        file_type=file_type,
        category=category,
        file_size_bytes=file_path.stat().st_size,
        page_count=0,
        processing_status="pending",
        is_uploaded=is_uploaded,
    )
    db.add(doc)
    db.flush()

    pages_data: list[dict[str, Any]] = []
    tables_data: list[dict[str, Any]] = []
    boq_analysis: list[dict[str, Any]] = []
    page_count = 0
    error_msg: Optional[str] = None

    if file_type == "pdf":
        pages_data, tables_data, page_count, error_msg = _extract_pdf(file_path, doc.id)
    elif file_type in ("xlsx", "xls"):
        pages_data, tables_data, boq_analysis, page_count, error_msg = _extract_xlsx(file_path)
    elif file_type == "pptx":
        pages_data, tables_data, page_count, error_msg = _extract_pptx(file_path)
    elif file_type == "kmz":
        pages_data, page_count, error_msg = _extract_kmz(file_path)
    elif file_type == "image":
        pages_data, page_count, error_msg = _extract_image(file_path)
    elif file_type == "csv":
        try:
            txt = file_path.read_text(encoding="utf-8", errors="replace")
            pages_data = [{"page_number": 1, "page_label": "CSV", "extracted_text": txt, "ocr_used": False, "image_path": None}]
            page_count = 1
        except Exception as exc:
            error_msg = str(exc)
    else:
        error_msg = f"Unsupported file extension: .{ext}"

    doc.page_count = page_count
    doc.extraction_error = error_msg
    doc.processing_status = "error" if error_msg and not pages_data else ("partial" if error_msg else "processed")

    for p in pages_data:
        db.add(
            DocumentPage(
                document_id=doc.id,
                page_number=p["page_number"],
                page_label=p.get("page_label"),
                extracted_text=p.get("extracted_text", ""),
                ocr_used=p.get("ocr_used", False),
                image_path=p.get("image_path"),
            )
        )
        chunks = chunk_text(p.get("extracted_text", ""))
        for c_idx, chunk_str in enumerate(chunks):
            chs = extract_chainages_from_text(chunk_str)
            db.add(
                DocumentChunk(
                    document_id=doc.id,
                    page_number=p["page_number"],
                    chunk_index=c_idx,
                    content=chunk_str,
                    chainages_mentioned=json.dumps(chs),
                    token_estimate=max(1, len(chunk_str) // 4),
                )
            )

    for tbl in tables_data:
        db.add(
            DocumentTable(
                document_id=doc.id,
                page_number=tbl.get("page_number"),
                sheet_name=tbl.get("sheet_name"),
                table_index=tbl.get("table_index", 0),
                headers_json=json.dumps(tbl.get("headers", [])),
                rows_json=json.dumps(tbl.get("rows", [])),
                row_count=len(tbl.get("rows", [])),
            )
        )

    _parse_tcs_from_tables_and_text(db, project_id, doc, pages_data, tables_data)
    if boq_analysis and doc.category == "Cost estimates":
        _parse_boq_and_cost_findings(db, project_id, doc, boq_analysis)

    record_audit_log(
        db=db,
        project_id=project_id,
        action="DOCUMENT_INGESTED",
        entity_type="document",
        entity_id=str(doc.id),
        details=f"Ingested {doc.filename} ({doc.category}, {doc.page_count} pages, status={doc.processing_status})",
    )
    db.commit()
    logger.info("Ingested %s (%s, %s pages, %s)", doc.filename, doc.category, doc.page_count, doc.processing_status)
    return doc


def scan_and_ingest_nhai_sources(db: Session, project_id: int) -> dict[str, Any]:
    """Check expected NHAI source files/archives in data/nhai-source/, extract ZIPs, and ingest all files."""
    src_dir = settings.nhai_source_path
    ext_dir = settings.extracted_path
    summary = {"processed_files": 0, "missing_resources": [], "errors": []}

    for res in EXPECTED_NHAI_RESOURCES:
        candidates = [res["expected_name"]] + res["alt_names"]
        found_path: Optional[Path] = None
        for cname in candidates:
            p = src_dir / cname
            if p.exists():
                found_path = p
                break
            # Also search recursively for extracted folders or nested files
            stem_dir = src_dir / Path(cname).stem
            if stem_dir.exists() and stem_dir.is_dir():
                found_path = stem_dir
                break
            nested = next((m for m in src_dir.rglob(cname) if m.is_file()), None)
            if nested:
                found_path = nested
                break

        status_row = (
            db.query(SourceResourceStatus)
            .filter(
                SourceResourceStatus.project_id == project_id,
                SourceResourceStatus.expected_name == res["expected_name"],
            )
            .first()
        )
        if not status_row:
            status_row = SourceResourceStatus(
                project_id=project_id,
                expected_name=res["expected_name"],
                resource_type=res["type"],
                status="missing",
            )
            db.add(status_row)

        if not found_path:
            status_row.status = "missing"
            status_row.resolved_path = None
            status_row.extracted_file_count = 0
            status_row.error_message = f"Source file not found in {src_dir.name}/"
            summary["missing_resources"].append(res["expected_name"])
            continue

        status_row.resolved_path = str(found_path)
        if found_path.is_dir():
            extracted_files = [
                f for f in found_path.rglob("*")
                if f.is_file() and f.suffix.lower() in (".pdf", ".xlsx", ".xls", ".pptx", ".kmz", ".png", ".jpg", ".jpeg", ".csv")
            ]
            for ef in extracted_files:
                ingest_single_file(db, project_id, ef, category_override=None, is_uploaded=False)
                summary["processed_files"] += 1
            status_row.status = "extracted"
            status_row.extracted_file_count = len(extracted_files)
            status_row.error_message = None
        elif res["type"] == "zip":
            target_sub = ext_dir / Path(found_path.stem).name
            target_sub.mkdir(parents=True, exist_ok=True)
            try:
                with zipfile.ZipFile(str(found_path), "r") as zf:
                    for member in zf.infolist():
                        if member.is_dir():
                            continue
                        # Prevent zip-slip
                        member_path = (target_sub / member.filename).resolve()
                        if not str(member_path).startswith(str(target_sub.resolve())):
                            continue
                        member_path.parent.mkdir(parents=True, exist_ok=True)
                        with zf.open(member) as src_f, member_path.open("wb") as dst_f:
                            dst_f.write(src_f.read())

                extracted_files = [
                    f for f in target_sub.rglob("*")
                    if f.is_file() and f.suffix.lower() in (".pdf", ".xlsx", ".xls", ".pptx", ".png", ".jpg", ".jpeg", ".csv")
                ]
                for ef in extracted_files:
                    ingest_single_file(db, project_id, ef, category_override=None, is_uploaded=False)
                    summary["processed_files"] += 1

                status_row.status = "extracted"
                status_row.extracted_file_count = len(extracted_files)
                status_row.error_message = None
            except Exception as exc:
                status_row.status = "error"
                status_row.error_message = str(exc)
                summary["errors"].append(f"{found_path.name}: {exc}")
        else:
            try:
                ingest_single_file(db, project_id, found_path, category_override=res["category"], is_uploaded=False)
                status_row.status = "present"
                status_row.extracted_file_count = 1
                status_row.error_message = None
                summary["processed_files"] += 1
            except Exception as exc:
                status_row.status = "error"
                status_row.error_message = str(exc)
                summary["errors"].append(f"{found_path.name}: {exc}")

    # Also recursively ingest any other files in data/nhai-source/ (e.g., Plan & Profile & Alignment Data/)
    supported_exts = {".pdf", ".xlsx", ".xls", ".pptx", ".kmz", ".png", ".jpg", ".jpeg", ".csv"}
    for extra_file in src_dir.rglob("*"):
        if extra_file.is_file() and extra_file.suffix.lower() in supported_exts:
            ingest_single_file(db, project_id, extra_file, is_uploaded=False)
            summary["processed_files"] += 1

    db.commit()
    return summary
