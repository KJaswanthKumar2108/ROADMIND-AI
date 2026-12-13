"""Normalized SQLAlchemy ORM models for ROADMIND AI."""

from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from backend.app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Project(Base):
    __tablename__ = "projects"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(64), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    corridor_section = Column(String(255), nullable=False)
    highway_number = Column(String(64), nullable=False)
    state = Column(String(64), nullable=False)
    scope = Column(Text, nullable=False)
    start_chainage = Column(String(32), nullable=False)
    end_chainage = Column(String(32), nullable=False)
    start_chainage_m = Column(Float, nullable=False)
    end_chainage_m = Column(Float, nullable=False)
    design_length_km = Column(Float, nullable=False)
    schedule_a_existing_length_km = Column(Float, nullable=True)
    expected_tcs_intervals = Column(Integer, nullable=False, default=126)
    data_provenance = Column(String(64), nullable=False, default="source_context")
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    documents = relationship("Document", back_populates="project", cascade="all, delete-orphan")
    chainage_segments = relationship("ChainageSegment", back_populates="project", cascade="all, delete-orphan")
    findings = relationship("EngineeringFinding", back_populates="project", cascade="all, delete-orphan")


class SourceResourceStatus(Base):
    __tablename__ = "source_resource_statuses"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    expected_name = Column(String(255), nullable=False)
    resource_type = Column(String(64), nullable=False)  # zip | pdf
    status = Column(String(32), nullable=False)  # present | extracted | missing | error
    resolved_path = Column(Text, nullable=True)
    extracted_file_count = Column(Integer, default=0, nullable=False)
    error_message = Column(Text, nullable=True)
    checked_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (UniqueConstraint("project_id", "expected_name", name="uq_project_source_resource"),)


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    filename = Column(String(255), nullable=False)
    original_path = Column(Text, nullable=False)
    file_hash = Column(String(64), nullable=False, index=True)
    file_type = Column(String(32), nullable=False)  # pdf | xlsx | pptx | image | csv | other
    category = Column(String(64), nullable=False, index=True)  # DPR | Traffic | Pavement | Technical schedules | TCS | Road furniture | Cost estimates | Presentations | Other
    file_size_bytes = Column(Integer, default=0, nullable=False)
    page_count = Column(Integer, default=0, nullable=False)
    processing_status = Column(String(32), default="pending", nullable=False)  # processed | partial | error | pending
    extraction_error = Column(Text, nullable=True)
    is_uploaded = Column(Boolean, default=False, nullable=False)
    metadata_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    project = relationship("Project", back_populates="documents")
    pages = relationship("DocumentPage", back_populates="document", cascade="all, delete-orphan")
    chunks = relationship("DocumentChunk", back_populates="document", cascade="all, delete-orphan")
    tables = relationship("DocumentTable", back_populates="document", cascade="all, delete-orphan")

    __table_args__ = (UniqueConstraint("project_id", "original_path", name="uq_project_doc_path"),)


class DocumentPage(Base):
    __tablename__ = "document_pages"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    page_number = Column(Integer, nullable=False)
    page_label = Column(String(128), nullable=True)
    extracted_text = Column(Text, default="", nullable=False)
    ocr_used = Column(Boolean, default=False, nullable=False)
    image_path = Column(Text, nullable=True)
    metadata_json = Column(Text, nullable=True)

    document = relationship("Document", back_populates="pages")

    __table_args__ = (UniqueConstraint("document_id", "page_number", name="uq_doc_page_num"),)


class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    page_number = Column(Integer, nullable=True)
    chunk_index = Column(Integer, nullable=False)
    content = Column(Text, nullable=False)
    chainages_mentioned = Column(Text, nullable=True)  # JSON list of chainage strings
    keywords = Column(Text, nullable=True)
    token_estimate = Column(Integer, default=0, nullable=False)

    document = relationship("Document", back_populates="chunks")

    __table_args__ = (Index("ix_chunk_doc_page", "document_id", "page_number"),)


class DocumentTable(Base):
    __tablename__ = "document_tables"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    page_number = Column(Integer, nullable=True)
    sheet_name = Column(String(128), nullable=True)
    table_index = Column(Integer, default=0, nullable=False)
    headers_json = Column(Text, nullable=False, default="[]")
    rows_json = Column(Text, nullable=False, default="[]")
    row_count = Column(Integer, default=0, nullable=False)

    document = relationship("Document", back_populates="tables")


class ChainageSegment(Base):
    __tablename__ = "chainage_segments"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    sequence_no = Column(Integer, nullable=False)
    start_chainage = Column(String(32), nullable=False, index=True)
    end_chainage = Column(String(32), nullable=False, index=True)
    start_chainage_m = Column(Float, nullable=False, index=True)
    end_chainage_m = Column(Float, nullable=False, index=True)
    length_m = Column(Float, nullable=False)
    tcs_id = Column(String(64), nullable=False, index=True)
    carriageway_config = Column(String(255), nullable=True)
    median_info = Column(String(255), nullable=True)
    shoulder_info = Column(String(255), nullable=True)
    service_road_info = Column(String(255), nullable=True)
    remarks = Column(Text, nullable=True)
    source_document_id = Column(Integer, ForeignKey("documents.id", ondelete="SET NULL"), nullable=True)
    source_filename = Column(String(255), nullable=True)
    source_page = Column(Integer, nullable=True)
    data_provenance = Column(String(64), default="extracted", nullable=False)

    project = relationship("Project", back_populates="chainage_segments")


class EngineeringAsset(Base):
    __tablename__ = "engineering_assets"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    asset_type = Column(String(64), nullable=False, index=True)  # Major Bridge | Minor Bridge | Culvert | Retaining Wall | Road Furniture | Underpass | Junction | Other
    asset_name = Column(String(255), nullable=False)
    chainage = Column(String(32), nullable=True, index=True)
    chainage_m = Column(Float, nullable=True, index=True)
    end_chainage = Column(String(32), nullable=True)
    end_chainage_m = Column(Float, nullable=True)
    side = Column(String(32), nullable=True)  # LHS | RHS | Both | Median
    dimensions_or_spec = Column(Text, nullable=True)
    source_document_id = Column(Integer, ForeignKey("documents.id", ondelete="SET NULL"), nullable=True)
    source_filename = Column(String(255), nullable=True)
    source_page = Column(Integer, nullable=True)
    data_provenance = Column(String(64), default="extracted", nullable=False)


class TechnicalSpecification(Base):
    __tablename__ = "technical_specifications"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    domain = Column(String(64), nullable=False, index=True)  # Pavement | Traffic | Schedule A | Schedule B | Schedule C | Schedule D | Geometry
    parameter_name = Column(String(255), nullable=False)
    parameter_value = Column(Text, nullable=False)
    unit = Column(String(64), nullable=True)
    standard_ref = Column(String(128), nullable=True)
    source_document_id = Column(Integer, ForeignKey("documents.id", ondelete="SET NULL"), nullable=True)
    source_filename = Column(String(255), nullable=True)
    source_page = Column(Integer, nullable=True)
    notes = Column(Text, nullable=True)


class EngineeringFinding(Base):
    __tablename__ = "engineering_findings"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    finding_code = Column(String(64), unique=True, nullable=False, index=True)
    title = Column(String(255), nullable=False)
    category = Column(String(128), nullable=False, index=True)
    classification = Column(String(64), nullable=False)  # Verified discrepancy | Potential discrepancy | Missing information | Needs engineering review | Informational observation
    severity = Column(String(32), nullable=False, index=True)  # Critical | High | Medium | Low | Informational
    confidence = Column(String(32), nullable=False)  # High | Medium | Low
    status = Column(String(32), nullable=False, default="Open", index=True)  # Open | Under review | Verified | Rejected | Resolved
    description = Column(Text, nullable=False)
    relevant_chainage = Column(String(64), nullable=True, index=True)
    why_it_matters = Column(Text, nullable=False)
    recommended_action = Column(Text, nullable=False)
    source_doc_a = Column(String(255), nullable=True)
    source_page_a = Column(Integer, nullable=True)
    source_evidence_a = Column(Text, nullable=True)
    source_doc_b = Column(String(255), nullable=True)
    source_page_b = Column(Integer, nullable=True)
    source_evidence_b = Column(Text, nullable=True)
    detection_method = Column(String(64), default="deterministic", nullable=False)
    detected_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    project = relationship("Project", back_populates="findings")
    evidence_items = relationship("FindingEvidence", back_populates="finding", cascade="all, delete-orphan")
    comments = relationship("FindingComment", back_populates="finding", cascade="all, delete-orphan")


class FindingEvidence(Base):
    __tablename__ = "finding_evidence"

    id = Column(Integer, primary_key=True, index=True)
    finding_id = Column(Integer, ForeignKey("engineering_findings.id", ondelete="CASCADE"), nullable=False, index=True)
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="SET NULL"), nullable=True)
    source_filename = Column(String(255), nullable=False)
    page_number = Column(Integer, nullable=True)
    excerpt = Column(Text, nullable=False)
    role = Column(String(32), default="primary", nullable=False)

    finding = relationship("EngineeringFinding", back_populates="evidence_items")


class FindingComment(Base):
    __tablename__ = "finding_comments"

    id = Column(Integer, primary_key=True, index=True)
    finding_id = Column(Integer, ForeignKey("engineering_findings.id", ondelete="CASCADE"), nullable=False, index=True)
    author = Column(String(128), nullable=False, default="Highway Engineer")
    comment_text = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    finding = relationship("EngineeringFinding", back_populates="comments")


class ConstructionRecord(Base):
    __tablename__ = "construction_records"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    chainage = Column(String(32), nullable=False, index=True)
    chainage_m = Column(Float, nullable=False, index=True)
    recorded_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    equipment_id = Column(String(64), nullable=False)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    layer_name = Column(String(128), nullable=False)
    surface_grading_mm = Column(Float, nullable=True)
    compaction_pct = Column(Float, nullable=True)
    temperature_c = Column(Float, nullable=True)
    daily_progress_m = Column(Float, nullable=True)
    photo_path = Column(Text, nullable=True)
    is_simulated = Column(Boolean, default=True, nullable=False)
    data_label = Column(String(64), default="SIMULATED DEMO DATA", nullable=False)
    deviation_detected = Column(Boolean, default=False, nullable=False)
    deviation_details = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)


class InspectionRecord(Base):
    __tablename__ = "inspection_records"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    construction_record_id = Column(Integer, ForeignKey("construction_records.id", ondelete="SET NULL"), nullable=True)
    chainage = Column(String(32), nullable=False, index=True)
    issue_title = Column(String(255), nullable=False)
    severity = Column(String(32), nullable=False, default="Medium")
    status = Column(String(32), nullable=False, default="Open")  # Open | Under Review | Approved | Rework Required
    inspector_name = Column(String(128), nullable=False, default="AI-MC Monitor")
    observations = Column(Text, nullable=False)
    recommendation = Column(Text, nullable=False)
    is_simulated = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    risk_category = Column(String(128), nullable=False, index=True)
    chainage = Column(String(64), nullable=False, index=True)
    risk_score = Column(Float, nullable=False)  # 0 to 100
    risk_level = Column(String(32), nullable=False)  # High | Medium | Low
    contributing_factors_json = Column(Text, nullable=False, default="[]")
    supporting_evidence = Column(Text, nullable=False)
    data_limitations = Column(Text, nullable=False)
    recommended_investigation = Column(Text, nullable=False)
    status = Column(String(32), default="Open", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class BOQItem(Base):
    __tablename__ = "boq_items"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="SET NULL"), nullable=True)
    worksheet_name = Column(String(128), nullable=False, index=True)
    row_number = Column(Integer, nullable=False)
    item_code = Column(String(64), nullable=True)
    description = Column(Text, nullable=False)
    unit = Column(String(64), nullable=True)
    quantity = Column(Float, nullable=True)
    rate = Column(Float, nullable=True)
    amount = Column(Float, nullable=True)
    formula_expr = Column(Text, nullable=True)
    has_formula_error = Column(Boolean, default=False, nullable=False)
    error_token = Column(String(64), nullable=True)
    is_incomplete = Column(Boolean, default=False, nullable=False)


class CostFinding(Base):
    __tablename__ = "cost_findings"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    boq_item_id = Column(Integer, ForeignKey("boq_items.id", ondelete="SET NULL"), nullable=True)
    finding_type = Column(String(64), nullable=False)  # Formula Error | Missing Value | Arithmetic Mismatch | Duplicate Item | Unusual Value
    severity = Column(String(32), nullable=False)
    worksheet_name = Column(String(128), nullable=False)
    cell_reference = Column(String(32), nullable=True)
    description = Column(Text, nullable=False)
    calculation_details = Column(Text, nullable=True)
    status = Column(String(32), default="Open", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class EnvironmentalObligation(Base):
    __tablename__ = "environmental_obligations"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    category = Column(String(128), nullable=False, index=True)
    obligation = Column(Text, nullable=False)
    source_filename = Column(String(255), nullable=False)
    source_page = Column(Integer, nullable=True)
    relevant_chainage = Column(String(64), nullable=True)
    responsible_party = Column(String(128), nullable=True)
    evidence_excerpt = Column(Text, nullable=False)
    status = Column(String(32), default="Needs Verification", nullable=False)
    verification_requirement = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    evidences = relationship("EnvironmentalEvidence", back_populates="obligation", cascade="all, delete-orphan")


class EnvironmentalEvidence(Base):
    __tablename__ = "environmental_evidence"

    id = Column(Integer, primary_key=True, index=True)
    obligation_id = Column(Integer, ForeignKey("environmental_obligations.id", ondelete="CASCADE"), nullable=False, index=True)
    submitted_by = Column(String(128), nullable=False, default="Environmental Engineer")
    evidence_note = Column(Text, nullable=False)
    reference_doc = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    obligation = relationship("EnvironmentalObligation", back_populates="evidences")


class GeneratedReport(Base):
    __tablename__ = "generated_reports"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    report_type = Column(String(128), nullable=False)
    format = Column(String(16), nullable=False)  # pdf | csv
    filename = Column(String(255), nullable=False)
    file_path = Column(Text, nullable=False)
    summary_text = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=True, index=True)
    action = Column(String(128), nullable=False, index=True)
    entity_type = Column(String(64), nullable=True)
    entity_id = Column(String(64), nullable=True)
    actor = Column(String(128), nullable=False, default="system")
    details = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
