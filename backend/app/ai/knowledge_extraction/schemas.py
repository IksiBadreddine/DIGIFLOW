from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class KnowledgeStatus(StrEnum):
    PRESENT = "present"
    UNKNOWN = "unknown"
    UNSUPPORTED = "unsupported"
    AMBIGUOUS = "ambiguous"
    CONFLICT = "conflict"


class ExtractionMethod(StrEnum):
    TABLE_RULE = "deterministic_table_rule"
    LABEL_RULE = "deterministic_label_rule"
    UNIT_RULE = "deterministic_unit_rule"
    REPOSITORY = "read_only_reference"
    LLM_ASSISTED = "llm_assisted_proposal"


class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: str
    document_version_id: str
    extraction_run_id: str
    fragment_id: str
    page: int | None = None
    table_row: int | None = None
    table_column: int | None = None
    quote: str | None = None
    position: dict[str, float] | None = None


class KnowledgeCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: str
    document_version_id: str
    extraction_run_id: str
    fragment_id: str
    manufacturer: str | None = None
    product_reference: str | None = None
    product_name: str | None = None
    variant: str | None = None
    category: str | None = None
    attribute_original: str
    attribute_normalized: str | None = None
    value_original: Any = None
    value_normalized: Any = None
    value_type: str | None = None
    unit_original: str | None = None
    unit_normalized: str | None = None
    page: int | None = None
    table_row: int | None = None
    table_column: int | None = None
    evidence: Evidence
    method: ExtractionMethod
    status: KnowledgeStatus = KnowledgeStatus.PRESENT
    warnings: list[str] = Field(default_factory=list)


class ConflictCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    subject: str
    values: list[str]
    candidates: list[KnowledgeCandidate]
    status: KnowledgeStatus = KnowledgeStatus.CONFLICT


class ExtractionFragment(BaseModel):
    model_config = ConfigDict(extra="allow")

    fragment_id: str
    document_id: str
    document_version_id: str
    extraction_run_id: str
    text: str = ""
    fragment_type: str = "text"
    page: int | None = None
    bounding_box: dict[str, Any] | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    provenance: dict[str, Any] = Field(default_factory=dict)


class ReferenceData(BaseModel):
    """Read-only optional dictionaries; empty references are supported."""

    model_config = ConfigDict(extra="forbid")

    manufacturers: dict[str, str] = Field(default_factory=dict)
    aliases: dict[str, str] = Field(default_factory=dict)
    categories: set[str] = Field(default_factory=set)
    attributes: dict[str, str] = Field(default_factory=dict)


class KnowledgeExtractionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: str
    document_version_id: str
    extraction_run_id: str
    candidates: list[KnowledgeCandidate] = Field(default_factory=list)
    conflicts: list[ConflictCandidate] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    assistant_enabled: bool = False
