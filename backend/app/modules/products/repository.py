from __future__ import annotations

from sqlalchemy import Text, cast, exists, func, or_, select
from sqlalchemy.orm import Session

from app.modules.documents.models import AuditEvent, DocumentVersion
from app.modules.manufacturers.models import Manufacturer

from .models import (
    AttributeDefinition,
    Product,
    ProductCategory,
    ProductDocument,
    ProductSpecification,
    SpecificationEvidence,
)


class ProductRepository:
    def __init__(self, db: Session):
        self.db = db

    def product(self, product_id: str) -> Product | None:
        return self.db.get(Product, product_id)

    def manufacturer(self, manufacturer_id: str) -> Manufacturer | None:
        return self.db.get(Manufacturer, manufacturer_id)

    def category(self, category_id: str) -> ProductCategory | None:
        return self.db.get(ProductCategory, category_id)

    def definition(self, definition_id: str) -> AttributeDefinition | None:
        return self.db.get(AttributeDefinition, definition_id)

    def duplicate_reference(self, manufacturer_id: str, normalized_reference: str, exclude_id: str | None = None):
        query = self.db.query(Product).filter(
            Product.manufacturer_id == manufacturer_id,
            Product.normalized_reference == normalized_reference,
        )
        if exclude_id:
            query = query.filter(Product.id != exclude_id)
        return query.first()

    def products(
        self, limit, offset, *, status="active", manufacturer_id=None, category_id=None, domain=None, search=None
    ):
        query = select(Product).where(Product.status == status)
        if manufacturer_id:
            query = query.where(Product.manufacturer_id == manufacturer_id)
        if category_id:
            query = query.where(Product.category_id == category_id)
        if domain:
            query = query.where(
                exists().where(
                    ProductCategory.id == Product.category_id,
                    cast(ProductCategory.domains, Text).ilike(f'%"{domain}"%'),
                )
            )
        if search:
            pattern = f"%{search}%"
            manufacturer_match = exists().where(
                Manufacturer.id == Product.manufacturer_id,
                Manufacturer.name.ilike(pattern),
            )
            category_match = exists().where(
                ProductCategory.id == Product.category_id,
                ProductCategory.name.ilike(pattern),
            )
            query = query.where(
                or_(
                    Product.name.ilike(pattern),
                    Product.reference.ilike(pattern),
                    Product.normalized_reference.ilike(pattern),
                    manufacturer_match,
                    category_match,
                )
            )
        query = query.order_by(Product.name.asc(), Product.reference.asc())
        items = list(self.db.scalars(query.offset(offset).limit(limit)).all())
        total = self.db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0
        return items, total

    def categories(self, limit, offset, *, status="active", domain=None, search=None):
        query = select(ProductCategory).where(ProductCategory.status == status)
        if domain:
            query = query.where(cast(ProductCategory.domains, Text).ilike(f'%"{domain}"%'))
        if search:
            pattern = f"%{search}%"
            query = query.where(or_(ProductCategory.name.ilike(pattern), ProductCategory.code.ilike(pattern)))
        query = query.order_by(ProductCategory.name.asc())
        items = list(self.db.scalars(query.offset(offset).limit(limit)).all())
        total = self.db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0
        return items, total

    def definitions(self, limit, offset, *, category_id=None, search=None):
        query = select(AttributeDefinition)
        if category_id:
            query = query.where(AttributeDefinition.category_id == category_id)
        if search:
            pattern = f"%{search}%"
            query = query.where(or_(AttributeDefinition.code.ilike(pattern), AttributeDefinition.label.ilike(pattern)))
        query = query.order_by(AttributeDefinition.code.asc())
        items = list(self.db.scalars(query.offset(offset).limit(limit)).all())
        total = self.db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0
        return items, total

    def specifications(self, product_id: str):
        return list(
            self.db.scalars(
                select(ProductSpecification)
                .where(ProductSpecification.product_id == product_id)
                .order_by(ProductSpecification.created_at.asc())
            ).all()
        )

    def evidence(self, specification_id: str):
        return list(
            self.db.scalars(
                select(SpecificationEvidence)
                .where(SpecificationEvidence.specification_id == specification_id)
                .order_by(SpecificationEvidence.created_at.asc())
            ).all()
        )

    def product_document(self, product_id: str, document_version_id: str):
        return (
            self.db.query(ProductDocument)
            .filter_by(product_id=product_id, document_version_id=document_version_id)
            .first()
        )

    def document_version(self, document_version_id: str):
        return self.db.get(DocumentVersion, document_version_id)

    def documents(self, product_id: str):
        return list(
            self.db.scalars(
                select(ProductDocument)
                .where(ProductDocument.product_id == product_id)
                .order_by(ProductDocument.created_at.asc())
            ).all()
        )

    def audit(
        self,
        aggregate_id: str,
        event_type: str,
        request_id: str | None = None,
        payload=None,
        aggregate_type: str = "product",
    ):
        data = dict(payload or {})
        if request_id:
            data["request_id"] = request_id
        self.db.add(
            AuditEvent(
                aggregate_type=aggregate_type,
                aggregate_id=aggregate_id,
                event_type=event_type,
                payload=data,
            )
        )
