from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.modules.documents.models import DocumentBase


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class KnowledgeExtractionRun(DocumentBase):
    __tablename__ = "knowledge_extraction_runs"
    __table_args__ = (UniqueConstraint("idempotency_key", name="uq_knowledge_run_idempotency"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    document_version_id: Mapped[str] = mapped_column(
        ForeignKey("document_versions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_extraction_run_id: Mapped[str | None] = mapped_column(
        ForeignKey("extraction_runs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="completed", index=True)
    engine: Mapped[str] = mapped_column(String(100), nullable=False, default="deterministic-first")
    engine_version: Mapped[str | None] = mapped_column(String(100))
    configuration: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    warnings: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class KnowledgeCandidate(DocumentBase):
    __tablename__ = "knowledge_candidates"
    __table_args__ = (UniqueConstraint("run_id", "fingerprint", name="uq_knowledge_candidate_fingerprint"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    run_id: Mapped[str] = mapped_column(
        ForeignKey("knowledge_extraction_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    document_version_id: Mapped[str] = mapped_column(
        ForeignKey("document_versions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_extraction_run_id: Mapped[str | None] = mapped_column(
        ForeignKey("extraction_runs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    source_fragment_id: Mapped[str | None] = mapped_column(
        ForeignKey("document_fragments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False, default="product")
    standard_reference: Mapped[str | None] = mapped_column(String(255))
    standard_title: Mapped[str | None] = mapped_column(String(500))
    standard_organization: Mapped[str | None] = mapped_column(String(255))
    manufacturer_name: Mapped[str | None] = mapped_column(String(500))
    manufacturer_id: Mapped[str | None] = mapped_column(ForeignKey("manufacturers.id", ondelete="SET NULL"), index=True)
    product_reference: Mapped[str | None] = mapped_column(String(255), index=True)
    product_name: Mapped[str | None] = mapped_column(String(500))
    variant: Mapped[str | None] = mapped_column(String(255))
    category_name: Mapped[str | None] = mapped_column(String(255))
    category_id: Mapped[str | None] = mapped_column(
        ForeignKey("product_categories.id", ondelete="SET NULL"), index=True
    )
    attribute_original: Mapped[str] = mapped_column(String(255), nullable=False)
    attribute_normalized: Mapped[str | None] = mapped_column(String(255), index=True)
    value_original: Mapped[object | None] = mapped_column(JSON)
    value_normalized: Mapped[object | None] = mapped_column(JSON)
    value_type: Mapped[str | None] = mapped_column(String(32))
    unit_original: Mapped[str | None] = mapped_column(String(64))
    unit_normalized: Mapped[str | None] = mapped_column(String(64))
    page: Mapped[int | None] = mapped_column(Integer)
    table_row: Mapped[int | None] = mapped_column(Integer)
    table_column: Mapped[int | None] = mapped_column(Integer)
    evidence_quote: Mapped[str | None] = mapped_column(Text)
    evidence_location: Mapped[dict | None] = mapped_column(JSON)
    method: Mapped[str] = mapped_column(String(64), nullable=False)
    warnings: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    has_conflict: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending_review", index=True)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    correction_reason: Mapped[str | None] = mapped_column(Text)
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class KnowledgeCandidateRevision(DocumentBase):
    __tablename__ = "knowledge_candidate_revisions"
    __table_args__ = (UniqueConstraint("candidate_id", "revision", name="uq_knowledge_revision"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    candidate_id: Mapped[str] = mapped_column(
        ForeignKey("knowledge_candidates.id", ondelete="CASCADE"), nullable=False, index=True
    )
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot: Mapped[dict] = mapped_column(JSON, nullable=False)
    changed_by: Mapped[str | None] = mapped_column(String(255))
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class KnowledgeCandidateEvidence(DocumentBase):
    __tablename__ = "knowledge_candidate_evidence"
    __table_args__ = (
        UniqueConstraint("candidate_id", "fragment_id", "page", "location_key", name="uq_knowledge_evidence"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    candidate_id: Mapped[str] = mapped_column(
        ForeignKey("knowledge_candidates.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_version_id: Mapped[str] = mapped_column(
        ForeignKey("document_versions.id", ondelete="CASCADE"), nullable=False
    )
    fragment_id: Mapped[str] = mapped_column(ForeignKey("document_fragments.id", ondelete="SET NULL"), nullable=False)
    page: Mapped[int | None] = mapped_column(Integer)
    location_key: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    location: Mapped[dict | None] = mapped_column(JSON)
    excerpt: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class KnowledgeDecision(DocumentBase):
    __tablename__ = "knowledge_decisions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    candidate_id: Mapped[str] = mapped_column(
        ForeignKey("knowledge_candidates.id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_status: Mapped[str] = mapped_column(String(32), nullable=False)
    to_status: Mapped[str] = mapped_column(String(32), nullable=False)
    decision: Mapped[str] = mapped_column(String(64), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    decided_by: Mapped[str | None] = mapped_column(String(255))
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(255), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class KnowledgePublication(DocumentBase):
    __tablename__ = "knowledge_publications"
    __table_args__ = (UniqueConstraint("candidate_id", "target_type", name="uq_knowledge_publication_target"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    candidate_id: Mapped[str] = mapped_column(
        ForeignKey("knowledge_candidates.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_type: Mapped[str] = mapped_column(String(64), nullable=False)
    target_id: Mapped[str] = mapped_column(String(36), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="published")
    result: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text)
    idempotency_key: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
