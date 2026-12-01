from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ExtractionStatus(StrEnum):
    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"


class Availability(StrEnum):
    PRESENT = "present"
    ABSENT = "absent"
    UNSUPPORTED = "unsupported"
    UNCERTAIN = "uncertain"


class BoundingBox(BaseModel):
    model_config = ConfigDict(extra="forbid")

    left: float
    top: float
    right: float
    bottom: float
    origin: str = "BOTTOMLEFT"


class SourceInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filename: str
    media_type: str | None = None
    sha256: str
    size_bytes: int


class TextBlock(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str
    kind: str = "text"
    page_number: int | None = None
    level: int | None = None
    bbox: BoundingBox | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)


class PageResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    number: int
    width: float | None = None
    height: float | None = None
    text: str = ""
    blocks: list[TextBlock] = Field(default_factory=list)


class TableCell(BaseModel):
    model_config = ConfigDict(extra="forbid")

    row: int
    column: int
    text: str = ""
    row_span: int = 1
    column_span: int = 1
    is_header: bool = False
    page_number: int | None = None
    bbox: BoundingBox | None = None


class TableResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    page_number: int | None = None
    headers: list[str] = Field(default_factory=list)
    rows: list[list[str]] = Field(default_factory=list)
    cells: list[TableCell] = Field(default_factory=list)
    bbox: BoundingBox | None = None


class ImageResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    page_number: int | None = None
    mime_type: str | None = None
    sha256: str | None = None
    width: float | None = None
    height: float | None = None
    bbox: BoundingBox | None = None


class ExtractionProvenance(BaseModel):
    model_config = ConfigDict(extra="forbid")

    engine: str
    engine_version: str | None = None
    model_versions: dict[str, str] = Field(default_factory=dict)
    device_requested: str | None = None
    device_used: str | None = None
    artifacts_path: str | None = None
    remote_services_disabled: bool = True
    extraction_config: dict[str, Any] = Field(default_factory=dict)
    extracted_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ExtractionMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = None
    language: str | None = None
    page_count: int | None = None
    author: str | None = None
    extra: dict[str, Any] = Field(default_factory=dict)


class ExtractionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    engine: str
    status: ExtractionStatus
    source: SourceInfo
    metadata: ExtractionMetadata = Field(default_factory=ExtractionMetadata)
    full_text: str = ""
    pages: list[PageResult] = Field(default_factory=list)
    tables: list[TableResult] = Field(default_factory=list)
    images: list[ImageResult] = Field(default_factory=list)
    field_status: dict[str, Availability] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    error: str | None = None
    provenance: ExtractionProvenance
