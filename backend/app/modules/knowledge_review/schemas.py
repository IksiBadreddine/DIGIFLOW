from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ReviewStatus(StrEnum):
    PENDING_REVIEW = "pending_review"
    NEEDS_CORRECTION = "needs_correction"
    APPROVED = "approved"
    REJECTED = "rejected"
    PUBLISHED = "published"
    SUPERSEDED = "superseded"


class ExtractionRunCreate(BaseModel):
    document_id: str
    document_version_id: str
    source_extraction_run_id: str | None = None
    idempotency_key: str = Field(min_length=1, max_length=255)
    engine: str = "deterministic-first"
    engine_version: str | None = None
    configuration: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    candidates: list[dict[str, Any]] = Field(default_factory=list)
    conflicts: list[dict[str, Any]] = Field(default_factory=list)


class ExtractionTrigger(BaseModel):
    document_version_id: str
    source_extraction_run_id: str
    idempotency_key: str = Field(min_length=1, max_length=255)
    engine: str = "deterministic-first"
    engine_version: str | None = None
    configuration: dict[str, Any] = Field(default_factory=dict)


class ExtractionRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    document_id: str
    document_version_id: str
    source_extraction_run_id: str | None
    status: str
    engine: str
    engine_version: str | None
    warnings: list[str]
    idempotency_key: str
    created_at: datetime
    completed_at: datetime | None
    candidate_count: int = 0


class CandidateCorrection(BaseModel):
    expected_revision: int = Field(ge=1)
    reason: str = Field(min_length=1, max_length=2000)
    changed_by: str | None = Field(default=None, max_length=255)
    values: dict[str, Any] = Field(min_length=1)


class DecisionRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=2000)
    decided_by: str | None = Field(default=None, max_length=255)
    expected_revision: int | None = Field(default=None, ge=1)
    idempotency_key: str | None = Field(default=None, max_length=255)


class BulkDecisionRequest(BaseModel):
    candidate_ids: list[str] = Field(min_length=1, max_length=100)
    reason: str | None = Field(default=None, max_length=2000)
    decided_by: str | None = Field(default=None, max_length=255)


class CandidateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    run_id: str
    document_id: str
    document_version_id: str
    source_extraction_run_id: str | None
    source_fragment_id: str | None
    entity_type: str
    standard_reference: str | None = None
    standard_title: str | None = None
    standard_organization: str | None = None
    manufacturer_name: str | None
    manufacturer_id: str | None
    product_reference: str | None
    product_name: str | None
    variant: str | None
    category_name: str | None
    category_id: str | None
    attribute_original: str
    attribute_normalized: str | None
    value_original: Any
    value_normalized: Any
    value_type: str | None
    unit_original: str | None
    unit_normalized: str | None
    page: int | None
    table_row: int | None
    table_column: int | None
    evidence_quote: str | None
    evidence_location: dict[str, Any] | None
    method: str
    warnings: list[str]
    status: ReviewStatus
    has_conflict: bool
    fingerprint: str
    revision: int
    correction_reason: str | None
    rejection_reason: str | None
    created_at: datetime
    updated_at: datetime


class CandidateList(BaseModel):
    items: list[CandidateOut]
    total: int
    limit: int
    offset: int


class HistoryOut(BaseModel):
    decisions: list[dict[str, Any]]
    revisions: list[dict[str, Any]]
    publications: list[dict[str, Any]]


class PublicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    candidate_id: str
    target_type: str
    target_id: str
    status: str
    result: dict[str, Any]
    idempotency_key: str
    created_at: datetime
