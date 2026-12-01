from __future__ import annotations

from sqlalchemy import Text, cast, func, or_, select
from sqlalchemy.orm import Session

from app.modules.documents.models import AuditEvent, DocumentVersion

from .models import (
    ClauseEvidence,
    ClauseReference,
    Standard,
    StandardClause,
    StandardDocument,
    StandardEdition,
)


class StandardRepository:
    def __init__(self, db: Session):
        self.db = db

    def standard(self, standard_id: str) -> Standard | None:
        return self.db.get(Standard, standard_id)

    def edition(self, edition_id: str) -> StandardEdition | None:
        return self.db.get(StandardEdition, edition_id)

    def clause(self, clause_id: str) -> StandardClause | None:
        return self.db.get(StandardClause, clause_id)

    def document_version(self, version_id: str) -> DocumentVersion | None:
        return self.db.get(DocumentVersion, version_id)

    def standards(self, limit, offset, *, status="active", domain=None, search=None):
        query = select(Standard).where(Standard.status == status)
        if domain:
            query = query.where(cast(Standard.domains, Text).ilike(f'%"{domain}"%'))
        if search:
            pattern = f"%{search}%"
            query = query.where(
                or_(
                    Standard.reference.ilike(pattern),
                    Standard.normalized_reference.ilike(pattern),
                    Standard.title.ilike(pattern),
                    Standard.organization.ilike(pattern),
                )
            )
        query = query.order_by(Standard.reference.asc())
        items = list(self.db.scalars(query.offset(offset).limit(limit)).all())
        total = self.db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0
        return items, total

    def editions(self, standard_id: str, limit, offset):
        query = (
            select(StandardEdition)
            .where(StandardEdition.standard_id == standard_id)
            .order_by(StandardEdition.publication_date.desc().nullslast(), StandardEdition.reference.asc())
        )
        items = list(self.db.scalars(query.offset(offset).limit(limit)).all())
        total = self.db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0
        return items, total

    def clauses(self, edition_id: str, limit, offset, search=None):
        query = select(StandardClause).where(StandardClause.edition_id == edition_id)
        if search:
            pattern = f"%{search}%"
            query = query.where(or_(StandardClause.number.ilike(pattern), StandardClause.title.ilike(pattern)))
        query = query.order_by(StandardClause.normalized_number.asc())
        items = list(self.db.scalars(query.offset(offset).limit(limit)).all())
        total = self.db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0
        return items, total

    def children(self, clause_id: str):
        return list(self.db.scalars(select(StandardClause).where(StandardClause.parent_clause_id == clause_id)).all())

    def standard_document(self, edition_id: str, version_id: str):
        return self.db.query(StandardDocument).filter_by(edition_id=edition_id, document_version_id=version_id).first()

    def documents(self, edition_id: str):
        return list(
            self.db.scalars(
                select(StandardDocument)
                .where(StandardDocument.edition_id == edition_id)
                .order_by(StandardDocument.created_at.asc())
            ).all()
        )

    def evidence(self, clause_id: str):
        return list(
            self.db.scalars(
                select(ClauseEvidence)
                .where(ClauseEvidence.clause_id == clause_id)
                .order_by(ClauseEvidence.created_at.asc())
            ).all()
        )

    def references(self, clause_id: str):
        return list(
            self.db.scalars(
                select(ClauseReference)
                .where(ClauseReference.source_clause_id == clause_id)
                .order_by(ClauseReference.created_at.asc())
            ).all()
        )

    def audit(self, aggregate_id: str, event_type: str, request_id=None, payload=None, aggregate_type="standard"):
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
