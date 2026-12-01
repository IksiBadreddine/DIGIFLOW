from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fragment_id: str
    page: int | None = None
    cell: str | None = None
    quote: str | None = None


class Attribute(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    value: str | int | float | bool | list[str] | None = None
    unit: str | None = None
    status: Literal["known", "unknown", "conflict"] = "known"
    evidence: list[Evidence] = Field(default_factory=list)


class Product(BaseModel):
    model_config = ConfigDict(extra="forbid")
    manufacturer: str | None = None
    name: str
    reference: str | None = None
    category: str | None = None
    attributes: list[Attribute] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)


class StandardReference(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reference: str
    status: Literal["known", "unknown", "conflict"] = "known"
    evidence: list[Evidence] = Field(default_factory=list)


class Conflict(BaseModel):
    model_config = ConfigDict(extra="forbid")
    subject: str
    values: list[str]
    evidence: list[Evidence] = Field(default_factory=list)


class KnowledgeExtraction(BaseModel):
    """Supplier-neutral contract; evidence IDs are validated by the harness."""

    model_config = ConfigDict(extra="forbid")
    manufacturers: list[str] = Field(default_factory=list)
    products: list[Product] = Field(default_factory=list)
    standards: list[StandardReference] = Field(default_factory=list)
    conflicts: list[Conflict] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def no_blank_names(self) -> "KnowledgeExtraction":
        if any(not x.strip() for x in self.manufacturers):
            raise ValueError("manufacturer names must not be blank")
        return self
