from __future__ import annotations

import unicodedata
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictAppError, NotFoundAppError, ValidationAppError
from app.modules.documents.models import Document

from .models import (
    AttributeDefinition,
    Product,
    ProductCategory,
    ProductDocument,
    ProductSpecification,
    SpecificationEvidence,
)
from .repository import ProductRepository
from .schemas import (
    AttributeDefinitionCreate,
    AttributeDefinitionList,
    AttributeDefinitionOut,
    AttributeDefinitionUpdate,
    AttributeValueType,
    ProductCategoryCreate,
    ProductCategoryList,
    ProductCategoryOut,
    ProductCategoryUpdate,
    ProductCreate,
    ProductDocumentCreate,
    ProductDocumentOut,
    ProductList,
    ProductOut,
    ProductSpecificationOut,
    ProductStatus,
    ProductUpdate,
    SpecificationEvidenceCreate,
    SpecificationEvidenceOut,
    SpecificationValue,
)

SUPPORTED_UNITS = {
    "%": "%",
    "a": "A",
    "amp": "A",
    "ampere": "A",
    "ampères": "A",
    "bps": "bps",
    "gbps": "Gbps",
    "gigabit/s": "Gbps",
    "ghz": "GHz",
    "hz": "Hz",
    "kg": "kg",
    "khz": "kHz",
    "m": "m",
    "ma": "mA",
    "mhz": "MHz",
    "mm": "mm",
    "millimeter": "mm",
    "millimetre": "mm",
    "s": "s",
    "v": "V",
    "volt": "V",
    "volts": "V",
    "w": "W",
    "watt": "W",
    "watts": "W",
}


def normalize_text(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value or "")
    return " ".join(normalized.casefold().split())


def normalize_code(value: str) -> str:
    return normalize_text(value).replace(" ", "_")


def normalize_unit(value: str | None) -> str | None:
    if value is None:
        return None
    key = normalize_text(value)
    if not key:
        return None
    if key not in SUPPORTED_UNITS:
        raise ValidationAppError(f"Unité non supportée: {value}")
    return SUPPORTED_UNITS[key]


def normalize_reference(value: str) -> str:
    return normalize_text(value)


def _category_out(category: ProductCategory) -> ProductCategoryOut:
    return ProductCategoryOut(
        id=category.id,
        code=category.code,
        name=category.name,
        description=category.description,
        domains=list(category.domains or []),
        status=category.status,
        created_at=category.created_at,
        updated_at=category.updated_at,
        archived_at=category.archived_at,
    )


def _definition_out(definition: AttributeDefinition) -> AttributeDefinitionOut:
    return AttributeDefinitionOut(
        id=definition.id,
        category_id=definition.category_id,
        code=definition.code,
        label=definition.label,
        value_type=definition.value_type,
        unit=definition.unit,
        allowed_values=list(definition.allowed_values or []),
        required=definition.required,
        created_at=definition.created_at,
        updated_at=definition.updated_at,
    )


def _evidence_out(item: SpecificationEvidence) -> SpecificationEvidenceOut:
    return SpecificationEvidenceOut(
        id=item.id,
        document_version_id=item.document_version_id,
        page_number=item.page_number,
        location=item.location,
        excerpt=item.excerpt,
        created_at=item.created_at,
    )


class ProductService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = ProductRepository(db)

    def _commit(self, conflict_message: str):
        try:
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictAppError(conflict_message) from exc

    def _product_out(self, product: Product) -> ProductOut:
        specifications = []
        for item in self.repo.specifications(product.id):
            definition = self.repo.definition(item.attribute_definition_id)
            specifications.append(
                ProductSpecificationOut(
                    id=item.id,
                    attribute_definition_id=item.attribute_definition_id,
                    code=definition.code,
                    label=definition.label,
                    value_type=definition.value_type,
                    value=item.value_json,
                    unknown=item.is_unknown,
                    unit=item.unit or definition.unit,
                    evidence=[_evidence_out(row) for row in self.repo.evidence(item.id)],
                )
            )
        return ProductOut(
            id=product.id,
            manufacturer_id=product.manufacturer_id,
            reference=product.reference,
            normalized_reference=product.normalized_reference,
            name=product.name,
            category_id=product.category_id,
            description=product.description,
            version=product.version,
            status=product.status,
            extra_data=dict(product.extra_data or {}),
            created_at=product.created_at,
            updated_at=product.updated_at,
            archived_at=product.archived_at,
            specifications=specifications,
        )

    def create_category(self, data: ProductCategoryCreate, request_id: str | None = None) -> ProductCategoryOut:
        code = normalize_code(data.code)
        if self.db.query(ProductCategory).filter_by(code=code).first():
            raise ConflictAppError("Cette catégorie existe déjà.")
        category = ProductCategory(
            code=code,
            name=" ".join(data.name.split()),
            description=data.description,
            domains=[domain.value for domain in data.domains],
            status="active",
        )
        self.db.add(category)
        try:
            self.db.flush()
            self.repo.audit(category.id, "PRODUCT_CATEGORY_CREATED", request_id, aggregate_type="product_category")
            self._commit("Cette catégorie existe déjà.")
            self.db.refresh(category)
            return _category_out(category)
        except ConflictAppError:
            raise
        except Exception:
            self.db.rollback()
            raise

    def list_categories(self, limit, offset, *, status="active", domain=None, search=None) -> ProductCategoryList:
        rows, total = self.repo.categories(limit, offset, status=status, domain=domain, search=search)
        return ProductCategoryList(items=[_category_out(row) for row in rows], total=total, limit=limit, offset=offset)

    def update_category(self, category_id: str, data: ProductCategoryUpdate, request_id=None) -> ProductCategoryOut:
        category = self.repo.category(category_id)
        if not category:
            raise NotFoundAppError("Catégorie introuvable")
        values = data.model_dump(exclude_unset=True)
        if "name" in values:
            category.name = " ".join(values["name"].split())
        if "description" in values:
            category.description = values["description"]
        if "domains" in values:
            category.domains = [domain.value if hasattr(domain, "value") else domain for domain in values["domains"]]
        category.updated_at = datetime.now(timezone.utc)
        self.repo.audit(category.id, "PRODUCT_CATEGORY_UPDATED", request_id, aggregate_type="product_category")
        self._commit("Impossible de modifier cette catégorie.")
        self.db.refresh(category)
        return _category_out(category)

    def archive_category(self, category_id: str, request_id=None) -> ProductCategoryOut:
        category = self.repo.category(category_id)
        if not category:
            raise NotFoundAppError("Catégorie introuvable")
        active_products = self.db.query(Product).filter_by(category_id=category_id, status="active").count()
        if active_products:
            raise ConflictAppError("Une catégorie utilisée par des produits actifs ne peut pas être archivée.")
        category.status = "archived"
        category.archived_at = datetime.now(timezone.utc)
        category.updated_at = datetime.now(timezone.utc)
        self.repo.audit(category.id, "PRODUCT_CATEGORY_ARCHIVED", request_id, aggregate_type="product_category")
        self._commit("Impossible d'archiver cette catégorie.")
        return _category_out(category)

    def create_definition(self, data: AttributeDefinitionCreate, request_id=None) -> AttributeDefinitionOut:
        category = self.repo.category(data.category_id)
        if not category:
            raise NotFoundAppError("Catégorie introuvable")
        if category.status != "active":
            raise ConflictAppError("La catégorie est archivée.")
        code = normalize_code(data.code)
        if self.db.query(AttributeDefinition).filter_by(category_id=category.id, code=code).first():
            raise ConflictAppError("Cette définition existe déjà pour la catégorie.")
        unit = normalize_unit(data.unit)
        allowed = list(data.allowed_values)
        if data.value_type == AttributeValueType.ENUM and not allowed:
            raise ValidationAppError("Une définition enum doit avoir des valeurs autorisées.")
        definition = AttributeDefinition(
            category_id=category.id,
            code=code,
            label=" ".join(data.label.split()),
            value_type=data.value_type.value,
            unit=unit,
            allowed_values=allowed,
            required=data.required,
        )
        self.db.add(definition)
        try:
            self.db.flush()
            self.repo.audit(
                definition.id, "ATTRIBUTE_DEFINITION_CREATED", request_id, aggregate_type="attribute_definition"
            )
            self._commit("Cette définition existe déjà pour la catégorie.")
            self.db.refresh(definition)
            return _definition_out(definition)
        except ConflictAppError:
            raise
        except Exception:
            self.db.rollback()
            raise

    def list_definitions(self, limit, offset, *, category_id=None, search=None) -> AttributeDefinitionList:
        rows, total = self.repo.definitions(limit, offset, category_id=category_id, search=search)
        return AttributeDefinitionList(
            items=[_definition_out(row) for row in rows], total=total, limit=limit, offset=offset
        )

    def update_definition(self, definition_id: str, data: AttributeDefinitionUpdate, request_id=None):
        definition = self.repo.definition(definition_id)
        if not definition:
            raise NotFoundAppError("Définition introuvable")
        values = data.model_dump(exclude_unset=True)
        if "label" in values:
            definition.label = " ".join(values["label"].split())
        if "unit" in values:
            definition.unit = normalize_unit(values["unit"])
        if "allowed_values" in values:
            definition.allowed_values = list(values["allowed_values"])
        if "required" in values:
            definition.required = values["required"]
        definition.updated_at = datetime.now(timezone.utc)
        self.repo.audit(
            definition.id, "ATTRIBUTE_DEFINITION_UPDATED", request_id, aggregate_type="attribute_definition"
        )
        self._commit("Impossible de modifier cette définition.")
        self.db.refresh(definition)
        return _definition_out(definition)

    def create(self, data: ProductCreate, request_id=None) -> ProductOut:
        manufacturer = self.repo.manufacturer(data.manufacturer_id)
        if not manufacturer:
            raise NotFoundAppError("Fabricant introuvable")
        if manufacturer.status != "active":
            raise ConflictAppError("Le fabricant est archivé.")
        category = None
        if data.category_id:
            category = self.repo.category(data.category_id)
            if not category:
                raise NotFoundAppError("Catégorie introuvable")
            if category.status != "active":
                raise ConflictAppError("La catégorie est archivée.")
        normalized_reference = normalize_reference(data.reference)
        if self.repo.duplicate_reference(data.manufacturer_id, normalized_reference):
            raise ConflictAppError("Cette référence existe déjà pour ce fabricant.")
        product = Product(
            manufacturer_id=data.manufacturer_id,
            reference=" ".join(data.reference.split()),
            normalized_reference=normalized_reference,
            name=" ".join(data.name.split()),
            version=data.version,
            category_id=category.id if category else None,
            description=data.description,
            status=ProductStatus.ACTIVE.value,
            specifications={},
            extra_data=data.extra_data,
        )
        self.db.add(product)
        try:
            self.db.flush()
            self.repo.audit(product.id, "PRODUCT_CREATED", request_id)
            self._commit("Cette référence existe déjà pour ce fabricant.")
            self.db.refresh(product)
            return self._product_out(product)
        except ConflictAppError:
            raise
        except Exception:
            self.db.rollback()
            raise

    def get(self, product_id: str) -> ProductOut:
        product = self.repo.product(product_id)
        if not product:
            raise NotFoundAppError("Produit introuvable")
        return self._product_out(product)

    def list(self, limit, offset, *, status="active", manufacturer_id=None, category_id=None, domain=None, search=None):
        rows, total = self.repo.products(
            limit,
            offset,
            status=status,
            manufacturer_id=manufacturer_id,
            category_id=category_id,
            domain=domain,
            search=search,
        )
        return ProductList(items=[self._product_out(row) for row in rows], total=total, limit=limit, offset=offset)

    def update(self, product_id: str, data: ProductUpdate, request_id=None) -> ProductOut:
        product = self.repo.product(product_id)
        if not product:
            raise NotFoundAppError("Produit introuvable")
        values = data.model_dump(exclude_unset=True)
        if "reference" in values:
            normalized = normalize_reference(values["reference"])
            if self.repo.duplicate_reference(product.manufacturer_id, normalized, exclude_id=product.id):
                raise ConflictAppError("Cette référence existe déjà pour ce fabricant.")
            product.reference = " ".join(values["reference"].split())
            product.normalized_reference = normalized
        if "name" in values:
            product.name = " ".join(values["name"].split())
        if "category_id" in values:
            if values["category_id"] is None:
                product.category_id = None
            else:
                category = self.repo.category(values["category_id"])
                if not category:
                    raise NotFoundAppError("Catégorie introuvable")
                if category.status != "active":
                    raise ConflictAppError("La catégorie est archivée.")
                product.category_id = category.id
        for field in ("description", "version", "extra_data"):
            if field in values:
                setattr(product, field, values[field])
        product.updated_at = datetime.now(timezone.utc)
        self.repo.audit(product.id, "PRODUCT_UPDATED", request_id)
        self._commit("Impossible de modifier le produit.")
        self.db.refresh(product)
        return self._product_out(product)

    def archive(self, product_id: str, request_id=None) -> ProductOut:
        product = self.repo.product(product_id)
        if not product:
            raise NotFoundAppError("Produit introuvable")
        product.status = ProductStatus.ARCHIVED.value
        product.archived_at = datetime.now(timezone.utc)
        product.updated_at = datetime.now(timezone.utc)
        self.repo.audit(product.id, "PRODUCT_ARCHIVED", request_id)
        self._commit("Impossible d'archiver le produit.")
        return self._product_out(product)

    def _validate_value(self, definition: AttributeDefinition, data: SpecificationValue):
        unit = normalize_unit(data.unit) if data.unit else definition.unit
        if data.unit and definition.unit and unit != definition.unit:
            raise ValidationAppError(f"Unité incompatible, attendu: {definition.unit}")
        if data.unknown:
            return None, unit
        value = data.value
        kind = definition.value_type
        if kind == AttributeValueType.INTEGER.value:
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValidationAppError("La valeur doit être un entier.")
        elif kind == AttributeValueType.DECIMAL.value:
            if isinstance(value, bool):
                raise ValidationAppError("La valeur doit être décimale.")
            try:
                value = format(Decimal(str(value)), "f")
            except (InvalidOperation, ValueError):
                raise ValidationAppError("La valeur doit être décimale.") from None
        elif kind == AttributeValueType.BOOLEAN.value:
            if not isinstance(value, bool):
                raise ValidationAppError("La valeur doit être booléenne.")
        elif kind == AttributeValueType.STRING.value:
            if not isinstance(value, str):
                raise ValidationAppError("La valeur doit être une chaîne.")
        elif kind == AttributeValueType.ENUM.value:
            if not isinstance(value, str) or value not in definition.allowed_values:
                raise ValidationAppError("La valeur ne figure pas dans les valeurs autorisées.")
        elif kind == AttributeValueType.LIST.value:
            if not isinstance(value, list):
                raise ValidationAppError("La valeur doit être une liste.")
            if definition.allowed_values and any(item not in definition.allowed_values for item in value):
                raise ValidationAppError("Une valeur de la liste n'est pas autorisée.")
        if (
            definition.value_type
            not in {
                AttributeValueType.ENUM.value,
                AttributeValueType.LIST.value,
            }
            and definition.allowed_values
        ):
            if value not in definition.allowed_values:
                raise ValidationAppError("La valeur ne figure pas dans les valeurs autorisées.")
        return value, unit

    def add_specification(
        self, product_id: str, definition_id: str, data: SpecificationValue, request_id=None
    ) -> ProductSpecificationOut:
        product = self.repo.product(product_id)
        if not product:
            raise NotFoundAppError("Produit introuvable")
        definition = self.repo.definition(definition_id)
        if not definition:
            raise NotFoundAppError("Définition introuvable")
        if product.category_id != definition.category_id:
            raise ConflictAppError("La définition est incompatible avec la catégorie du produit.")
        if (
            self.db.query(ProductSpecification)
            .filter_by(product_id=product_id, attribute_definition_id=definition_id)
            .first()
        ):
            raise ConflictAppError("Cette caractéristique existe déjà pour le produit.")
        value, unit = self._validate_value(definition, data)
        specification = ProductSpecification(
            product_id=product_id,
            attribute_definition_id=definition_id,
            value_json=value,
            is_unknown=data.unknown,
            unit=unit,
        )
        self.db.add(specification)
        try:
            self.db.flush()
            self.repo.audit(product_id, "PRODUCT_SPECIFICATION_CREATED", request_id)
            self._commit("Cette caractéristique existe déjà pour le produit.")
            self.db.refresh(specification)
            return self._product_out(product).specifications[-1]
        except ConflictAppError:
            raise
        except Exception:
            self.db.rollback()
            raise

    def update_specification(self, product_id: str, specification_id: str, data: SpecificationValue, request_id=None):
        product = self.repo.product(product_id)
        if not product:
            raise NotFoundAppError("Produit introuvable")
        specification = (
            self.db.query(ProductSpecification).filter_by(id=specification_id, product_id=product_id).first()
        )
        if not specification:
            raise NotFoundAppError("Caractéristique introuvable")
        definition = self.repo.definition(specification.attribute_definition_id)
        value, unit = self._validate_value(definition, data)
        specification.value_json = value
        specification.is_unknown = data.unknown
        specification.unit = unit
        specification.updated_at = datetime.now(timezone.utc)
        self.repo.audit(product_id, "PRODUCT_SPECIFICATION_UPDATED", request_id)
        self._commit("Impossible de modifier la caractéristique.")
        self.db.refresh(product)
        return next(item for item in self._product_out(product).specifications if item.id == specification_id)

    def add_document(self, product_id: str, data: ProductDocumentCreate, request_id=None) -> ProductDocumentOut:
        product = self.repo.product(product_id)
        if not product:
            raise NotFoundAppError("Produit introuvable")
        document_version = self.repo.document_version(data.document_version_id)
        if not document_version:
            raise NotFoundAppError("Version documentaire introuvable")
        document = self.db.get(Document, document_version.document_id)
        if document.manufacturer_id and document.manufacturer_id != product.manufacturer_id:
            raise ConflictAppError("Le document appartient à un autre fabricant.")
        if self.repo.product_document(product_id, data.document_version_id):
            raise ConflictAppError("Ce document est déjà associé au produit.")
        association = ProductDocument(
            product_id=product_id, document_version_id=data.document_version_id, role=data.role
        )
        self.db.add(association)
        self.repo.audit(product_id, "PRODUCT_DOCUMENT_ASSOCIATED", request_id)
        self._commit("Ce document est déjà associé au produit.")
        self.db.refresh(association)
        return ProductDocumentOut.model_validate(association, from_attributes=True)

    def documents(self, product_id: str) -> list[ProductDocumentOut]:
        if not self.repo.product(product_id):
            raise NotFoundAppError("Produit introuvable")
        return [
            ProductDocumentOut.model_validate(item, from_attributes=True) for item in self.repo.documents(product_id)
        ]

    def add_evidence(
        self, product_id: str, specification_id: str, data: SpecificationEvidenceCreate, request_id=None
    ) -> SpecificationEvidenceOut:
        product = self.repo.product(product_id)
        if not product:
            raise NotFoundAppError("Produit introuvable")
        specification = (
            self.db.query(ProductSpecification).filter_by(id=specification_id, product_id=product_id).first()
        )
        if not specification:
            raise NotFoundAppError("Caractéristique introuvable")
        if not self.repo.document_version(data.document_version_id):
            raise NotFoundAppError("Version documentaire introuvable")
        if not self.repo.product_document(product_id, data.document_version_id):
            raise ConflictAppError("Le document doit d'abord être associé au produit.")
        evidence = SpecificationEvidence(
            specification_id=specification_id,
            document_version_id=data.document_version_id,
            page_number=data.page_number,
            location=data.location,
            excerpt=data.excerpt,
        )
        self.db.add(evidence)
        self.repo.audit(product_id, "SPECIFICATION_EVIDENCE_CREATED", request_id)
        self._commit("Impossible d'enregistrer la preuve documentaire.")
        self.db.refresh(evidence)
        return _evidence_out(evidence)
