from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel


class Category(StrEnum):
    DATASHEET = "DATASHEET"
    PRODUCT_CATALOGUE = "PRODUCT_CATALOGUE"
    TECHNICAL_STANDARD = "TECHNICAL_STANDARD"
    TENDER_DOCUMENT = "TENDER_DOCUMENT"
    TECHNICAL_GUIDE = "TECHNICAL_GUIDE"
    PREVIOUS_OFFER = "PREVIOUS_OFFER"
    OTHER = "OTHER"


class Domain(StrEnum):
    NETWORKING = "NETWORKING"
    DATA_CENTER = "DATA_CENTER"
    STRUCTURED_CABLING = "STRUCTURED_CABLING"
    VIDEO_SURVEILLANCE = "VIDEO_SURVEILLANCE"
    ACCESS_CONTROL = "ACCESS_CONTROL"
    FIRE_DETECTION = "FIRE_DETECTION"


class DocumentUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    category: Category | None = None
    domains: list[Domain] | None = None
    language: str | None = None


class VersionOut(BaseModel):
    id: str
    version: int
    filename: str
    mime_type: str
    size_bytes: int
    sha256: str
    storage_key: str
    status: str
    created_at: datetime


class DocumentOut(BaseModel):
    id: str
    logical_key: str
    manufacturer_id: str | None = None
    current_version: VersionOut | None
    created_at: datetime


class DocumentList(BaseModel):
    items: list[DocumentOut]
    total: int
    limit: int
    offset: int
