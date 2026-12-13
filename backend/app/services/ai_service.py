"""AI Copilot retrieval, Gemini integration, deterministic fallback, and image inspection."""

import json
import logging
import re
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.models import ChainageSegment, Document, DocumentChunk, EngineeringAsset, EngineeringFinding
from backend.app.services.chainage import extract_chainages_from_text, parse_chainage_to_meters

logger = logging.getLogger(__name__)


class GeminiCopilotStructured(BaseModel):
    answer: str = Field(..., description="Evidence-grounded engineering answer")
    confidence: str = Field(..., description="High, Medium, or Low")
    cited_chunk_indices: list[int] = Field(default_factory=list, description="1-based indices of supporting chunks")
    uncertainty_note: Optional[str] = Field(default=None, description="Explicit statement of missing data or uncertainty")


def get_ai_status() -> dict[str, Any]:
    configured = bool(settings.gemini_api_key and settings.gemini_api_key.strip())
    return {
        "provider": "Google Gemini" if configured else "Deterministic Retrieval Fallback",
        "model": settings.gemini_model if configured else "local-keyword-chainage-index",
        "gemini_configured": configured,
        "mode": "generative" if configured else "fallback",
    }


def retrieve_relevant_chunks(
    db: Session,
    project_id: int,
    query: str,
    chainage_filter: Optional[str] = None,
    top_k: int = 8,
) -> list[dict[str, Any]]:
    """Retrieve relevant document chunks using chainage matching + keyword/BM25-style scoring."""
    detected_chainages = extract_chainages_from_text(query)
    if chainage_filter:
        detected_chainages.extend(extract_chainages_from_text(chainage_filter))

    tokens = [
        t.lower()
        for t in re.findall(r"[A-Za-z0-9_+.\-]{2,}", query)
        if t.lower() not in {"what", "which", "where", "when", "find", "show", "about", "between", "from", "with", "that", "this", "the", "are", "for", "and"}
    ]

    rows = (
        db.query(DocumentChunk, Document)
        .join(Document, DocumentChunk.document_id == Document.id)
        .filter(Document.project_id == project_id)
        .all()
    )

    scored: list[tuple[float, DocumentChunk, Document]] = []
    for chunk, doc in rows:
        text_lower = chunk.content.lower()
        score = 0.0
        for tok in tokens:
            if tok in text_lower:
                score += 2.0 + min(3.0, text_lower.count(tok) * 0.5)
            if tok in doc.filename.lower() or tok in doc.category.lower():
                score += 1.5
        for ch in detected_chainages:
            if ch in chunk.content or (chunk.chainages_mentioned and ch in chunk.chainages_mentioned):
                score += 6.0
        if score > 0:
            scored.append((score, chunk, doc))

    scored.sort(key=lambda x: x[0], reverse=True)
    results: list[dict[str, Any]] = []
    for score, chunk, doc in scored[:top_k]:
        results.append(
            {
                "document_id": doc.id,
                "filename": doc.filename,
                "category": doc.category,
                "page_number": chunk.page_number,
                "excerpt": chunk.content[:600],
                "relevance_score": round(score, 2),
            }
        )
    return results


def _build_structured_context_facts(db: Session, project_id: int, detected_chainages: list[str]) -> list[str]:
    """Gather deterministic facts from chainage_segments, assets, and findings."""
    facts: list[str] = []
    for ch in detected_chainages[:3]:
        ch_m = parse_chainage_to_meters(ch)
        if ch_m is not None:
            seg = (
                db.query(ChainageSegment)
                .filter(
                    ChainageSegment.project_id == project_id,
                    ChainageSegment.start_chainage_m <= ch_m,
                    ChainageSegment.end_chainage_m >= ch_m,
                )
                .first()
            )
            if seg:
                facts.append(
                    f"Chainage {ch} falls in TCS interval {seg.tcs_id} ({seg.start_chainage} to {seg.end_chainage}, "
                    f"length {seg.length_m} m, source: {seg.source_filename or 'DB'} p.{seg.source_page or 'N/A'})."
                )
            assets = (
                db.query(EngineeringAsset)
                .filter(
                    EngineeringAsset.project_id == project_id,
                    EngineeringAsset.chainage_m >= ch_m - 500,
                    EngineeringAsset.chainage_m <= ch_m + 500,
                )
                .limit(5)
                .all()
            )
            for a in assets:
                facts.append(
                    f"Nearby asset at {a.chainage}: {a.asset_type} - {a.asset_name} (source: {a.source_filename} p.{a.source_page or 'N/A'})."
                )

    findings = db.query(EngineeringFinding).filter(EngineeringFinding.project_id == project_id).limit(6).all()
    if findings:
        facts.append(f"Total registered engineering audit findings: {len(findings)}.")
    return facts


def answer_copilot_query(
    db: Session,
    project_id: int,
    query: str,
    history: list[dict[str, str]],
    chainage_filter: Optional[str] = None,
) -> dict[str, Any]:
    detected_chainages = extract_chainages_from_text(query)
    if chainage_filter:
        for c in extract_chainages_from_text(chainage_filter):
            if c not in detected_chainages:
                detected_chainages.append(c)

    chunks = retrieve_relevant_chunks(db, project_id, query, chainage_filter=chainage_filter, top_k=8)
    facts = _build_structured_context_facts(db, project_id, detected_chainages)

    ai_status = get_ai_status()
    if ai_status["gemini_configured"] and (chunks or facts):
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=settings.gemini_api_key)
            evidence_block = "\n\n".join(
                f"[{i+1}] File: {c['filename']} | Page: {c['page_number']} | Category: {c['category']}\nExcerpt: {c['excerpt']}"
                for i, c in enumerate(chunks)
            )
            facts_block = "\n".join(f"- {f}" for f in facts) if facts else "None"
            prompt = (
                "You are ROADMIND AI, an NHAI highway engineering assurance copilot for the NH-753B project "
                "(GJ/MH Border–Sagbara–Dediapada–Netrang, Design Ch. 116+670 to 172+900, 56.230 km).\n"
                "Rules:\n"
                "1. Answer ONLY using the provided evidence chunks and verified database facts.\n"
                "2. Never invent chainages, TCS IDs, standards, or page numbers.\n"
                "3. Cite the 1-based chunk indices you relied on in cited_chunk_indices.\n"
                "4. If evidence is missing or insufficient, state that explicitly in uncertainty_note.\n\n"
                f"Structured DB Facts:\n{facts_block}\n\n"
                f"Retrieved Evidence Chunks:\n{evidence_block or 'No document chunks retrieved.'}\n\n"
                f"User Question: {query}"
            )
            response = client.models.generate_content(
                model=settings.gemini_model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=GeminiCopilotStructured,
                    temperature=0.1,
                ),
            )
            parsed = GeminiCopilotStructured.model_validate_json(response.text)
            valid_citations = []
            for idx in parsed.cited_chunk_indices:
                if 1 <= idx <= len(chunks):
                    c = chunks[idx - 1]
                    valid_citations.append(
                        {
                            "document_id": c["document_id"],
                            "filename": c["filename"],
                            "page_number": c["page_number"],
                            "excerpt": c["excerpt"],
                            "relevance_score": c["relevance_score"],
                        }
                    )
            if not valid_citations and chunks:
                valid_citations = [
                    {
                        "document_id": c["document_id"],
                        "filename": c["filename"],
                        "page_number": c["page_number"],
                        "excerpt": c["excerpt"],
                        "relevance_score": c["relevance_score"],
                    }
                    for c in chunks[:3]
                ]
            return {
                "answer": parsed.answer,
                "confidence": parsed.confidence,
                "ai_provider": f"Google Gemini ({settings.gemini_model})",
                "used_fallback": False,
                "detected_chainages": detected_chainages,
                "citations": valid_citations,
                "uncertainty_note": parsed.uncertainty_note,
            }
        except Exception as exc:
            logger.warning("Gemini API call failed, falling back to deterministic retrieval: %s", exc)

    # Deterministic Retrieval Fallback
    if not chunks and not facts:
        doc_count = db.query(Document).filter(Document.project_id == project_id).count()
        if doc_count == 0:
            answer = (
                "No NHAI source documents are currently indexed in the repository. "
                "Please place the NH-753B source archives/PDFs in `data/nhai-source/` and trigger ingestion, "
                "or upload documents in Document Intelligence to enable evidence-backed retrieval."
            )
        else:
            answer = (
                f"No matching passages were found across the {doc_count} indexed document(s) for your query. "
                "Try specifying a chainage (e.g., 120+620), a schedule (Schedule A/B/C/D), or a technical term (CBR, TCS, retaining wall)."
            )
        return {
            "answer": answer,
            "confidence": "Low",
            "ai_provider": "Deterministic Retrieval Fallback (No Gemini Key)" if not ai_status["gemini_configured"] else "Deterministic Retrieval Fallback (API Unavailable)",
            "used_fallback": True,
            "detected_chainages": detected_chainages,
            "citations": [],
            "uncertainty_note": "Insufficient indexed document evidence to answer this query.",
        }

    parts: list[str] = ["**Deterministic Retrieval Summary** (non-generative fallback):"]
    if facts:
        parts.append("\n**Verified Database Records:**\n" + "\n".join(f"- {f}" for f in facts))
    if chunks:
        parts.append("\n**Top Matching Document Excerpts:**")
        for i, c in enumerate(chunks[:4], start=1):
            parts.append(f"{i}. **{c['filename']}** (Page {c['page_number'] or 'N/A'}): {c['excerpt'][:320]}...")

    return {
        "answer": "\n".join(parts),
        "confidence": "Medium" if chunks else "Low",
        "ai_provider": "Deterministic Retrieval Fallback (No Gemini Key)" if not ai_status["gemini_configured"] else "Deterministic Retrieval Fallback",
        "used_fallback": True,
        "detected_chainages": detected_chainages,
        "citations": [
            {
                "document_id": c["document_id"],
                "filename": c["filename"],
                "page_number": c["page_number"],
                "excerpt": c["excerpt"],
                "relevance_score": c["relevance_score"],
            }
            for c in chunks[:5]
        ],
        "uncertainty_note": "Generated via deterministic keyword/chainage retrieval without LLM synthesis. Configure GEMINI_API_KEY for full multimodal reasoning.",
    }


def analyze_construction_image(image_path: Path, chainage: Optional[str] = None) -> dict[str, Any]:
    """Analyze a site photo using Gemini Vision if configured, else OpenCV visual heuristics."""
    if not image_path.exists():
        raise FileNotFoundError(f"Image not found: {image_path}")

    ai_status = get_ai_status()
    if ai_status["gemini_configured"]:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=settings.gemini_api_key)
            img_bytes = image_path.read_bytes()
            ext = image_path.suffix.lower().lstrip(".")
            mime = f"image/{'jpeg' if ext in ('jpg', 'jpeg') else 'png'}"
            prompt = (
                "Inspect this highway construction/pavement photograph. "
                "List ONLY visible surface observations (e.g., surface cracks, potholes, uneven texture, edge distress, debris, or no obvious visible defect). "
                "Explicitly distinguish visible observations from engineering diagnoses. Do NOT certify pavement quality from an image alone. "
                f"Chainage context: {chainage or 'Not specified'}."
            )
            resp = client.models.generate_content(
                model=settings.gemini_model,
                contents=[
                    types.Part.from_bytes(data=img_bytes, mime_type=mime),
                    prompt,
                ],
            )
            return {
                "provider": f"Google Gemini Vision ({settings.gemini_model})",
                "used_fallback": False,
                "visible_observations": resp.text.strip(),
                "disclaimer": "Visual observation only — not an engineering certification or structural pavement diagnosis. Field testing (NDT/core/MDD) is required.",
            }
        except Exception as exc:
            logger.warning("Gemini Vision failed, using OpenCV fallback: %s", exc)

    # OpenCV deterministic visual texture/edge analysis fallback
    import cv2
    import numpy as np

    img = cv2.imread(str(image_path))
    if img is None:
        raise ValueError("Uploaded file is not a readable image.")

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape
    edges = cv2.Canny(gray, 80, 180)
    edge_density = float(np.mean(edges > 0)) * 100.0
    lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    dark_ratio = float(np.mean(gray < 60)) * 100.0

    obs = [
        f"Image resolution: {w}x{h} px.",
        f"Surface edge-density index (Canny): {edge_density:.2f}% (higher values may indicate surface cracks, aggregate texture, or joint lines).",
        f"Texture sharpness (Laplacian variance): {lap_var:.1f}.",
        f"Dark-region ratio: {dark_ratio:.2f}% (may indicate shadows, moisture, or localized depressions/potholes).",
    ]
    if edge_density > 12.0:
        obs.append("Observation: Elevated high-frequency edge patterns detected; recommend field engineer visual check for cracking or ravelling.")
    else:
        obs.append("Observation: Moderate/low edge density; no strong linear crack signature isolated by deterministic edge filter.")

    return {
        "provider": "OpenCV Deterministic Visual Analyzer (Fallback)",
        "used_fallback": True,
        "visible_observations": " ".join(obs),
        "disclaimer": "Deterministic image-processing observation only — NOT a certified pavement quality diagnosis. Configure GEMINI_API_KEY for multimodal vision inspection.",
    }
