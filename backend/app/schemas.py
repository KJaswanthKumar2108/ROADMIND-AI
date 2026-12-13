"""Pydantic schemas for ROADMIND AI API requests and responses."""

from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, Field


class SourceResourceStatusOut(BaseModel):
    id: int
    expected_name: str
    resource_type: str
    status: str
    resolved_path: Optional[str] = None
    extracted_file_count: int = 0
    error_message: Optional[str] = None
    checked_at: datetime

    model_config = {"from_attributes": True}


class ProjectOut(BaseModel):
    id: int
    code: str
    name: str
    corridor_section: str
    highway_number: str
    state: str
    scope: str
    start_chainage: str
    end_chainage: str
    start_chainage_m: float
    end_chainage_m: float
    design_length_km: float
    schedule_a_existing_length_km: Optional[float] = None
    expected_tcs_intervals: int
    data_provenance: str

    model_config = {"from_attributes": True}


class DashboardSummaryOut(BaseModel):
    project: ProjectOut
    ai_status: dict[str, Any]
    source_resources: list[SourceResourceStatusOut]
    metrics: dict[str, Any]
    findings_by_severity: dict[str, int]
    findings_by_category: dict[str, int]
    documents_by_category: dict[str, int]
    chainage_coverage: list[dict[str, Any]]
    construction_progress_series: list[dict[str, Any]]
    recent_findings: list[dict[str, Any]]
    critical_findings: list[dict[str, Any]]


class DocumentOut(BaseModel):
    id: int
    filename: str
    original_path: str
    file_type: str
    category: str
    file_size_bytes: int
    page_count: int
    processing_status: str
    extraction_error: Optional[str] = None
    is_uploaded: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class DocumentPageOut(BaseModel):
    page_number: int
    page_label: Optional[str] = None
    extracted_text: str
    ocr_used: bool
    image_url: Optional[str] = None


class DocumentDetailOut(DocumentOut):
    tables: list[dict[str, Any]] = []
    pages_preview: list[DocumentPageOut] = []


class CopilotChatRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    history: list[dict[str, str]] = Field(default_factory=list)
    chainage_filter: Optional[str] = None


class CopilotCitation(BaseModel):
    document_id: int
    filename: str
    page_number: Optional[int] = None
    excerpt: str
    relevance_score: float = 0.0


class CopilotChatResponse(BaseModel):
    answer: str
    confidence: str
    ai_provider: str
    used_fallback: bool
    detected_chainages: list[str]
    citations: list[CopilotCitation]
    uncertainty_note: Optional[str] = None


class ChainageSegmentOut(BaseModel):
    id: int
    sequence_no: int
    start_chainage: str
    end_chainage: str
    start_chainage_m: float
    end_chainage_m: float
    length_m: float
    tcs_id: str
    carriageway_config: Optional[str] = None
    median_info: Optional[str] = None
    shoulder_info: Optional[str] = None
    service_road_info: Optional[str] = None
    remarks: Optional[str] = None
    source_document_id: Optional[int] = None
    source_filename: Optional[str] = None
    source_page: Optional[int] = None
    data_provenance: str

    model_config = {"from_attributes": True}


class FindingOut(BaseModel):
    id: int
    finding_code: str
    title: str
    category: str
    classification: str
    severity: str
    confidence: str
    status: str
    description: str
    relevant_chainage: Optional[str] = None
    why_it_matters: str
    recommended_action: str
    source_doc_a: Optional[str] = None
    source_page_a: Optional[int] = None
    source_evidence_a: Optional[str] = None
    source_doc_b: Optional[str] = None
    source_page_b: Optional[int] = None
    source_evidence_b: Optional[str] = None
    detection_method: str
    detected_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class FindingUpdateRequest(BaseModel):
    status: Optional[str] = None
    severity: Optional[str] = None


class FindingCommentCreate(BaseModel):
    author: str = Field(default="Highway Engineer", min_length=1, max_length=128)
    comment_text: str = Field(..., min_length=1, max_length=2000)


class ConstructionRecordCreate(BaseModel):
    chainage: str = Field(..., min_length=3, max_length=32)
    equipment_id: str = Field(..., min_length=1, max_length=64)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    layer_name: str = Field(..., min_length=1, max_length=128)
    surface_grading_mm: Optional[float] = None
    compaction_pct: Optional[float] = None
    temperature_c: Optional[float] = None
    daily_progress_m: Optional[float] = None
    notes: Optional[str] = None
    is_simulated: bool = True
    # Configurable demo thresholds
    min_compaction_pct: float = 98.0
    max_grading_mm: float = 8.0
    min_temp_c: float = 120.0
    max_temp_c: float = 165.0


class EnvironmentalObligationCreate(BaseModel):
    category: str = Field(..., min_length=1, max_length=128)
    obligation: str = Field(..., min_length=3, max_length=2000)
    source_filename: str = Field(..., min_length=1, max_length=255)
    source_page: Optional[int] = None
    relevant_chainage: Optional[str] = None
    responsible_party: Optional[str] = None
    evidence_excerpt: str = Field(..., min_length=3, max_length=2000)
    verification_requirement: str = Field(..., min_length=3, max_length=1000)


class EnvironmentalEvidenceCreate(BaseModel):
    submitted_by: str = Field(default="Environmental Engineer", min_length=1, max_length=128)
    evidence_note: str = Field(..., min_length=2, max_length=2000)
    reference_doc: Optional[str] = None
    new_status: Optional[str] = None


class ReportGenerateRequest(BaseModel):
    report_type: str = Field(..., min_length=2, max_length=128)
    format: str = Field(default="pdf", pattern="^(pdf|csv)$")
    chainage_filter: Optional[str] = None
