from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum

from pydantic import BaseModel, Field, model_validator

from app.modules.documents.schemas import Domain


class StandardStatus(StrEnum):
    ACTIVE = "active"
    ARCHIVED = "archived"


class EditionStatus(StrEnum):
    PUBLISHED = "published"
    REPLACED = "replaced"
    WITHDRAWN = "withdrawn"
    UNKNOWN = "unknown"


class StandardCreate(BaseModel):
    reference: str = Field(min_length=1, max_length=255)
    title: str = Field(min_length=1, max_length=500)
    organization: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=10000)
    domains: list[Domain] = Field(min_length=1)


class StandardUpdate(BaseModel):
    reference: str | None = Field(default=None, min_length=1, max_length=255)
    title: str | None = Field(default=None, min_length=1, max_length=500)
    organization: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=10000)
    domains: list[Domain] | None = Field(default=None, min_length=1)


class StandardOut(BaseModel):
    id: str
    reference: str
    normalized_reference: str
    title: str
    organization: str
    description: str | None
    domains: list[Domain]
    status: StandardStatus
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None


class StandardList(BaseModel):
    items: list[StandardOut]
    total: int
    limit: int
    offset: int


class EditionCreate(BaseModel):
    reference: str = Field(min_length=1, max_length=255)
    publication_date: date | None = None
    status: EditionStatus = EditionStatus.UNKNOWN
    replaced_edition_id: str | None = None


class EditionUpdate(BaseModel):
    reference: str | None = Field(default=None, min_length=1, max_length=255)
    publication_date: date | None = None
    status: EditionStatus | None = None
    replaced_edition_id: str | None = None


class EditionOut(BaseModel):
    id: str
    standard_id: str
    reference: str
    normalized_reference: str
    publication_date: date | None
    status: EditionStatus
    replaced_edition_id: str | None
    created_at: datetime
    updated_at: datetime


class EditionList(BaseModel):
    items: list[EditionOut]
    total: int
    limit: int
    offset: int


class ClauseCreate(BaseModel):
    number: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=500)
    content: str | None = Field(default=None, max_length=100000)
    parent_clause_id: str | None = None


class ClauseUpdate(BaseModel):
    number: str | None = Field(default=None, min_length=1, max_length=100)
    title: str | None = Field(default=None, min_length=1, max_length=500)
    content: str | None = Field(default=None, max_length=100000)
    parent_clause_id: str | None = None


class ClauseOut(BaseModel):
    id: str
    edition_id: str
    parent_clause_id: str | None
    number: str
    normalized_number: str
    title: str
    content: str | None
    created_at: datetime
    updated_at: datetime


class ClauseList(BaseModel):
    items: list[ClauseOut]
    total: int
    limit: int
    offset: int


class StandardDocumentCreate(BaseModel):
    document_version_id: str
    role: str = Field(default="source", min_length=1, max_length=64)


class StandardDocumentOut(BaseModel):
    id: str
    edition_id: str
    document_version_id: str
    role: str
    created_at: datetime


class ClauseEvidenceCreate(BaseModel):
    document_version_id: str
    page_number: int | None = Field(default=None, ge=1)
    location: str | None = Field(default=None, max_length=500)
    excerpt: str | None = Field(default=None, max_length=10000)


class ClauseEvidenceOut(BaseModel):
    id: str
    clause_id: str
    document_version_id: str
    page_number: int | None
    location: str | None
    excerpt: str | None
    created_at: datetime


class ClauseReferenceCreate(BaseModel):
    target_clause_id: str | None = None
    target_standard_id: str | None = None
    external_reference: str | None = Field(default=None, max_length=500)
    relation_type: str = Field(default="references", min_length=1, max_length=64)
    note: str | None = Field(default=None, max_length=10000)

    @model_validator(mode="after")
    def exactly_one_target(self):
        targets = sum(
            bool(value) for value in (self.target_clause_id, self.target_standard_id, self.external_reference)
        )
        if targets != 1:
            raise ValueError("Une référence doit cibler une clause, une norme ou une référence externe.")
        return self


class ClauseReferenceOut(BaseModel):
    id: str
    source_clause_id: str
    target_clause_id: str | None
    target_standard_id: str | None
    external_reference: str | None
    relation_type: str
    note: str | None
    resolved: bool
    created_at: datetime
