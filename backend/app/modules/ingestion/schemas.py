from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class IngestionEnqueue(BaseModel):
    document_version_id: str
    extraction_config: dict[str, Any] = Field(default_factory=dict)
    idempotency_key: str | None = Field(default=None, max_length=255)
    force_reprocess: bool = False
    max_attempts: int | None = Field(default=None, ge=1, le=20)


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    document_version_id: str
    status: str
    extraction_config: dict[str, Any]
    config_hash: str
    attempts: int
    max_attempts: int
    cancel_requested: bool
    error_type: str | None
    error_message: str | None
    lease_expires_at: datetime | None
    requested_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class JobListOut(BaseModel):
    items: list[JobOut]
    total: int
    limit: int
    offset: int


class RunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    job_id: str
    attempt_id: str
    document_version_id: str
    engine: str
    status: str
    engine_version: str | None
    model_versions: dict[str, Any]
    extraction_config: dict[str, Any]
    warnings: list[str]
    error_message: str | None
    result_sha256: str | None
    artifact_published: bool
    started_at: datetime
    completed_at: datetime | None
    published_at: datetime | None


class FragmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    extraction_run_id: str
    document_version_id: str
    fragment_index: int
    fragment_type: str
    text: str | None
    page_number: int | None
    bounding_box: dict[str, Any] | None
    payload: dict[str, Any]
    provenance: dict[str, Any]
    content_hash: str


class ArtifactOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    extraction_run_id: str
    document_version_id: str
    artifact_type: str
    storage_key: str
    sha256: str
    size_bytes: int
    content_type: str | None
    created_at: datetime
