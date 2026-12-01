from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import AnyHttpUrl, BaseModel, Field, field_validator

from app.modules.documents.schemas import Domain


class ManufacturerStatus(StrEnum):
    ACTIVE = "active"
    ARCHIVED = "archived"


def _clean_text(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = " ".join(value.split())
    return cleaned or None


class ManufacturerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=10000)
    website_url: AnyHttpUrl | None = None
    country: str | None = Field(default=None, max_length=100)
    domains: list[Domain] = Field(default_factory=list)
    aliases: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("name", "country", "description", mode="before")
    @classmethod
    def strip_text(cls, value):
        return _clean_text(value) if isinstance(value, str) else value

    @field_validator("aliases")
    @classmethod
    def validate_aliases(cls, values: list[str]) -> list[str]:
        cleaned = [_clean_text(value) for value in values]
        if any(not value for value in cleaned):
            raise ValueError("Les alias ne peuvent pas être vides.")
        if len(set(cleaned)) != len(cleaned):
            raise ValueError("Les alias doivent être uniques.")
        return cleaned


class ManufacturerUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=10000)
    website_url: AnyHttpUrl | None = None
    country: str | None = Field(default=None, max_length=100)
    domains: list[Domain] | None = None
    aliases: list[str] | None = Field(default=None, max_length=20)

    @field_validator("name", "country", "description", mode="before")
    @classmethod
    def strip_text(cls, value):
        return _clean_text(value) if isinstance(value, str) else value

    @field_validator("aliases")
    @classmethod
    def validate_aliases(cls, values):
        if values is None:
            return values
        cleaned = [_clean_text(value) for value in values]
        if any(not value for value in cleaned) or len(set(cleaned)) != len(cleaned):
            raise ValueError("Les alias doivent être non vides et uniques.")
        return cleaned


class ManufacturerOut(BaseModel):
    id: str
    name: str
    normalized_name: str
    description: str | None
    website_url: str | None
    country: str | None
    domains: list[Domain]
    aliases: list[str]
    status: ManufacturerStatus
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None


class ManufacturerList(BaseModel):
    items: list[ManufacturerOut]
    total: int
    limit: int
    offset: int
