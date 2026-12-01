from __future__ import annotations

from sqlalchemy import Text, cast, exists, func, or_, select
from sqlalchemy.orm import Session

from app.modules.documents.models import AuditEvent, Document, DocumentVersion

from .models import Manufacturer, ManufacturerAlias


class ManufacturerRepository:
    def __init__(self, db: Session):
        self.db = db

    def get(self, manufacturer_id: str) -> Manufacturer | None:
        return self.db.get(Manufacturer, manufacturer_id)

    def find_collision(self, normalized_values: set[str], exclude_id: str | None = None):
        if not normalized_values:
            return None
        name_query = self.db.query(Manufacturer).filter(Manufacturer.normalized_name.in_(normalized_values))
        alias_query = self.db.query(ManufacturerAlias).filter(ManufacturerAlias.normalized_alias.in_(normalized_values))
        if exclude_id:
            name_query = name_query.filter(Manufacturer.id != exclude_id)
            alias_query = alias_query.filter(ManufacturerAlias.manufacturer_id != exclude_id)
        return name_query.first() or alias_query.first()

    def list(self, limit, offset, *, status="active", domain=None, search=None):
        q = select(Manufacturer).where(Manufacturer.status == status)
        if domain:
            q = q.where(cast(Manufacturer.domains, Text).ilike(f'%"{domain}"%'))
        if search:
            pattern = f"%{search}%"
            alias_match = exists().where(
                ManufacturerAlias.manufacturer_id == Manufacturer.id,
                or_(
                    ManufacturerAlias.alias.ilike(pattern),
                    ManufacturerAlias.normalized_alias.ilike(pattern),
                ),
            )
            q = q.where(
                or_(
                    Manufacturer.name.ilike(pattern),
                    Manufacturer.normalized_name.ilike(pattern),
                    alias_match,
                )
            )
        q = q.order_by(Manufacturer.name.asc())
        items = list(self.db.scalars(q.offset(offset).limit(limit)).all())
        count_query = select(func.count()).select_from(q.order_by(None).subquery())
        return items, self.db.scalar(count_query) or 0

    def documents(self, manufacturer_id: str, limit: int, offset: int):
        q = (
            select(Document)
            .join(DocumentVersion, DocumentVersion.document_id == Document.id)
            .where(Document.manufacturer_id == manufacturer_id, DocumentVersion.status == "active")
            .distinct()
            .order_by(Document.created_at.desc())
        )
        items = list(self.db.scalars(q.offset(offset).limit(limit)).all())
        total = self.db.scalar(select(func.count()).select_from(q.order_by(None).subquery())) or 0
        return items, total

    def audit(self, aggregate_id: str, event_type: str, request_id: str | None = None, payload=None):
        data = dict(payload or {})
        if request_id:
            data["request_id"] = request_id
        self.db.add(
            AuditEvent(
                aggregate_type="manufacturer",
                aggregate_id=aggregate_id,
                event_type=event_type,
                payload=data,
            )
        )
