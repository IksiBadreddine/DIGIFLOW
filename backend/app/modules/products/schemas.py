from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field, model_validator

from app.modules.documents.schemas import Domain


class ProductStatus(StrEnum):
    ACTIVE = "active"
    ARCHIVED = "archived"


class CategoryStatus(StrEnum):
    ACTIVE = "active"
    ARCHIVED = "archived"


class AttributeValueType(StrEnum):
    INTEGER = "integer"
    DECIMAL = "decimal"
    BOOLEAN = "boolean"
    STRING = "string"
    ENUM = "enum"
    LIST = "list"


class ProductCategoryCreate(BaseModel):
    code: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=10000)
    domains: list[Domain] = Field(min_length=1)


class ProductCategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=10000)
    domains: list[Domain] | None = Field(default=None, min_length=1)


class ProductCategoryOut(BaseModel):
    id: str
    code: str
    name: str
    description: str | None
    domains: list[Domain]
    status: CategoryStatus
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None


class AttributeDefinitionCreate(BaseModel):
    category_id: str
    code: str = Field(min_length=1, max_length=100)
    label: str = Field(min_length=1, max_length=255)
    value_type: AttributeValueType
    unit: str | None = Field(default=None, max_length=32)
    allowed_values: list[Any] = Field(default_factory=list, max_length=100)
    required: bool = False


class AttributeDefinitionUpdate(BaseModel):
    label: str | None = Field(default=None, min_length=1, max_length=255)
    unit: str | None = Field(default=None, max_length=32)
    allowed_values: list[Any] | None = Field(default=None, max_length=100)
    required: bool | None = None


class AttributeDefinitionOut(BaseModel):
    id: str
    category_id: str
    code: str
    label: str
    value_type: AttributeValueType
    unit: str | None
    allowed_values: list[Any]
    required: bool
    created_at: datetime
    updated_at: datetime


class ProductCreate(BaseModel):
    manufacturer_id: str
    reference: str = Field(min_length=1, max_length=255)
    name: str = Field(min_length=1, max_length=500)
    category_id: str | None = None
    description: str | None = Field(default=None, max_length=10000)
    version: str | None = Field(default=None, max_length=100)
    extra_data: dict[str, Any] = Field(default_factory=dict)


class ProductUpdate(BaseModel):
    reference: str | None = Field(default=None, min_length=1, max_length=255)
    name: str | None = Field(default=None, min_length=1, max_length=500)
    category_id: str | None = None
    description: str | None = Field(default=None, max_length=10000)
    version: str | None = Field(default=None, max_length=100)
    extra_data: dict[str, Any] | None = None


class SpecificationValue(BaseModel):
    value: Any | None = None
    unknown: bool = False
    unit: str | None = Field(default=None, max_length=32)

    @model_validator(mode="after")
    def validate_unknown_state(self):
        if self.unknown and self.value is not None:
            raise ValueError("Une caractéristique inconnue ne peut pas avoir de valeur.")
        if not self.unknown and self.value is None:
            raise ValueError("Une valeur est requise ou doit être explicitement inconnue.")
        return self


class ProductSpecificationOut(BaseModel):
    id: str
    attribute_definition_id: str
    code: str
    label: str
    value_type: AttributeValueType
    value: Any | None
    unknown: bool
    unit: str | None
    evidence: list[SpecificationEvidenceOut] = Field(default_factory=list)


class ProductDocumentCreate(BaseModel):
    document_version_id: str
    role: str = Field(default="reference", min_length=1, max_length=64)


class ProductDocumentOut(BaseModel):
    id: str
    product_id: str
    document_version_id: str
    role: str
    created_at: datetime


class SpecificationEvidenceCreate(BaseModel):
    document_version_id: str
    page_number: int | None = Field(default=None, ge=1)
    location: str | None = Field(default=None, max_length=500)
    excerpt: str | None = Field(default=None, max_length=10000)


class SpecificationEvidenceOut(BaseModel):
    id: str
    document_version_id: str
    page_number: int | None
    location: str | None
    excerpt: str | None
    created_at: datetime


class ProductOut(BaseModel):
    id: str
    manufacturer_id: str
    reference: str
    normalized_reference: str
    name: str
    category_id: str | None
    description: str | None
    version: str | None
    status: ProductStatus
    extra_data: dict[str, Any]
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None
    specifications: list[ProductSpecificationOut] = Field(default_factory=list)


class ProductList(BaseModel):
    items: list[ProductOut]
    total: int
    limit: int
    offset: int


class ProductCategoryList(BaseModel):
    items: list[ProductCategoryOut]
    total: int
    limit: int
    offset: int


class AttributeDefinitionList(BaseModel):
    items: list[AttributeDefinitionOut]
    total: int
    limit: int
    offset: int
