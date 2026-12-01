from sqlalchemy import Text, cast, func, select
from sqlalchemy.orm import Session

from .models import AuditEvent, Document, DocumentVersion


class DocumentRepository:
    def __init__(self, db: Session):
        self.db = db

    def get(self, document_id):
        return self.db.get(Document, document_id)

    def versions(self, document_id):
        return list(
            self.db.scalars(
                select(DocumentVersion)
                .where(DocumentVersion.document_id == document_id)
                .order_by(DocumentVersion.version)
            ).all()
        )

    def active(self, limit, offset, category=None, domain=None, status="active", search=None):
        q = (
            select(Document)
            .join(DocumentVersion, DocumentVersion.document_id == Document.id)
            .where(DocumentVersion.status == status)
        )
        if category:
            q = q.where(DocumentVersion.category == category)
        if domain:
            # The schema deliberately uses JSON (not JSONB), so PostgreSQL does
            # not provide the JSON containment operator here. Casting to text
            # keeps the filter portable across PostgreSQL and SQLite while the
            # quoted token avoids matching a domain prefix.
            q = q.where(cast(DocumentVersion.domains, Text).ilike(f'%"{domain}"%'))
        if search:
            q = q.where(DocumentVersion.filename.ilike(f"%{search}%"))
        q = q.distinct().order_by(Document.created_at.desc())
        return list(self.db.scalars(q.offset(offset).limit(limit)).all()), self.db.scalar(
            select(func.count()).select_from(q.subquery())
        ) or 0

    def audit(self, document_id, event_type, request_id=None):
        self.db.add(
            AuditEvent(
                aggregate_type="document",
                aggregate_id=document_id,
                event_type=event_type,
                payload={"request_id": request_id} if request_id else {},
            )
        )
