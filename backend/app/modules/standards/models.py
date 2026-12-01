from __future__ import annotations

from datetime import date, datetime, timezone
from uuid import uuid4

from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.modules.documents.models import DocumentBase


class Standard(DocumentBase):
    __tablename__ = "standards"
    __table_args__ = (UniqueConstraint("normalized_reference", name="uq_standard_normalized_reference"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    reference: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_reference: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    organization: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    domains: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active", index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class StandardEdition(DocumentBase):
    __tablename__ = "standard_editions"
    __table_args__ = (UniqueConstraint("standard_id", "normalized_reference", name="uq_standard_edition_reference"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    standard_id: Mapped[str] = mapped_column(ForeignKey("standards.id", ondelete="CASCADE"), nullable=False, index=True)
    reference: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_reference: Mapped[str] = mapped_column(String(255), nullable=False)
    publication_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="unknown", index=True)
    replaced_edition_id: Mapped[str | None] = mapped_column(
        ForeignKey("standard_editions.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class StandardClause(DocumentBase):
    __tablename__ = "standard_clauses"
    __table_args__ = (UniqueConstraint("edition_id", "normalized_number", name="uq_standard_clause_number"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    edition_id: Mapped[str] = mapped_column(
        ForeignKey("standard_editions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    parent_clause_id: Mapped[str | None] = mapped_column(
        ForeignKey("standard_clauses.id", ondelete="CASCADE"), nullable=True, index=True
    )
    number: Mapped[str] = mapped_column(String(100), nullable=False)
    normalized_number: Mapped[str] = mapped_column(String(100), nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    content: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class StandardDocument(DocumentBase):
    __tablename__ = "standard_documents"
    __table_args__ = (UniqueConstraint("edition_id", "document_version_id", name="uq_standard_document_version"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    edition_id: Mapped[str] = mapped_column(
        ForeignKey("standard_editions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_version_id: Mapped[str] = mapped_column(
        ForeignKey("document_versions.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(64), nullable=False, default="source")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class ClauseEvidence(DocumentBase):
    __tablename__ = "clause_evidence"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    clause_id: Mapped[str] = mapped_column(
        ForeignKey("standard_clauses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_version_id: Mapped[str] = mapped_column(
        ForeignKey("document_versions.id", ondelete="CASCADE"), nullable=False
    )
    page_number: Mapped[int | None] = mapped_column(Integer)
    location: Mapped[str | None] = mapped_column(String(500))
    excerpt: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class ClauseReference(DocumentBase):
    __tablename__ = "clause_references"
    __table_args__ = (
        UniqueConstraint(
            "source_clause_id",
            "target_clause_id",
            "target_standard_id",
            "external_reference",
            name="uq_clause_reference_target",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    source_clause_id: Mapped[str] = mapped_column(
        ForeignKey("standard_clauses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_clause_id: Mapped[str | None] = mapped_column(
        ForeignKey("standard_clauses.id", ondelete="SET NULL"), nullable=True
    )
    target_standard_id: Mapped[str | None] = mapped_column(
        ForeignKey("standards.id", ondelete="SET NULL"), nullable=True
    )
    external_reference: Mapped[str | None] = mapped_column(String(500))
    relation_type: Mapped[str] = mapped_column(String(64), nullable=False, default="references")
    note: Mapped[str | None] = mapped_column(Text)
    resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
