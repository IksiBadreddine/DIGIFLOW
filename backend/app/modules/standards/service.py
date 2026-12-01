from __future__ import annotations

import unicodedata
from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictAppError, NotFoundAppError, ValidationAppError

from .models import ClauseEvidence, ClauseReference, Standard, StandardClause, StandardDocument, StandardEdition
from .repository import StandardRepository
from .schemas import (
    ClauseCreate,
    ClauseEvidenceCreate,
    ClauseEvidenceOut,
    ClauseList,
    ClauseOut,
    ClauseReferenceCreate,
    ClauseReferenceOut,
    ClauseUpdate,
    EditionCreate,
    EditionList,
    EditionOut,
    EditionUpdate,
    StandardCreate,
    StandardDocumentCreate,
    StandardDocumentOut,
    StandardList,
    StandardOut,
    StandardStatus,
    StandardUpdate,
)


def normalize_reference(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value or "")
    return " ".join(normalized.casefold().split())


def normalize_number(value: str) -> str:
    return normalize_reference(value)


def _standard_out(item: Standard) -> StandardOut:
    return StandardOut(
        id=item.id,
        reference=item.reference,
        normalized_reference=item.normalized_reference,
        title=item.title,
        organization=item.organization,
        description=item.description,
        domains=list(item.domains or []),
        status=item.status,
        created_at=item.created_at,
        updated_at=item.updated_at,
        archived_at=item.archived_at,
    )


def _edition_out(item: StandardEdition) -> EditionOut:
    return EditionOut(
        id=item.id,
        standard_id=item.standard_id,
        reference=item.reference,
        normalized_reference=item.normalized_reference,
        publication_date=item.publication_date,
        status=item.status,
        replaced_edition_id=item.replaced_edition_id,
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


def _clause_out(item: StandardClause) -> ClauseOut:
    return ClauseOut(
        id=item.id,
        edition_id=item.edition_id,
        parent_clause_id=item.parent_clause_id,
        number=item.number,
        normalized_number=item.normalized_number,
        title=item.title,
        content=item.content,
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


def _document_out(item: StandardDocument) -> StandardDocumentOut:
    return StandardDocumentOut(
        id=item.id,
        edition_id=item.edition_id,
        document_version_id=item.document_version_id,
        role=item.role,
        created_at=item.created_at,
    )


def _evidence_out(item: ClauseEvidence) -> ClauseEvidenceOut:
    return ClauseEvidenceOut(
        id=item.id,
        clause_id=item.clause_id,
        document_version_id=item.document_version_id,
        page_number=item.page_number,
        location=item.location,
        excerpt=item.excerpt,
        created_at=item.created_at,
    )


def _reference_out(item: ClauseReference) -> ClauseReferenceOut:
    return ClauseReferenceOut(
        id=item.id,
        source_clause_id=item.source_clause_id,
        target_clause_id=item.target_clause_id,
        target_standard_id=item.target_standard_id,
        external_reference=item.external_reference,
        relation_type=item.relation_type,
        note=item.note,
        resolved=item.resolved,
        created_at=item.created_at,
    )


class StandardService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = StandardRepository(db)

    def _commit(self, message: str):
        try:
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictAppError(message) from exc

    def create(self, data: StandardCreate, request_id=None) -> StandardOut:
        normalized = normalize_reference(data.reference)
        if not normalized:
            raise ValidationAppError("La référence normative ne peut pas être vide.")
        if self.db.query(Standard).filter_by(normalized_reference=normalized).first():
            raise ConflictAppError("Cette référence normative existe déjà.")
        item = Standard(
            reference=" ".join(data.reference.split()),
            normalized_reference=normalized,
            title=" ".join(data.title.split()),
            organization=" ".join(data.organization.split()),
            description=data.description,
            domains=[domain.value for domain in data.domains],
            status=StandardStatus.ACTIVE.value,
        )
        self.db.add(item)
        try:
            self.db.flush()
            self.repo.audit(item.id, "STANDARD_CREATED", request_id)
            self._commit("Cette référence normative existe déjà.")
            self.db.refresh(item)
            return _standard_out(item)
        except ConflictAppError:
            raise
        except Exception:
            self.db.rollback()
            raise

    def get(self, standard_id: str) -> StandardOut:
        item = self.repo.standard(standard_id)
        if not item:
            raise NotFoundAppError("Norme introuvable")
        return _standard_out(item)

    def list(self, limit, offset, *, status="active", domain=None, search=None) -> StandardList:
        rows, total = self.repo.standards(limit, offset, status=status, domain=domain, search=search)
        return StandardList(items=[_standard_out(row) for row in rows], total=total, limit=limit, offset=offset)

    def update(self, standard_id: str, data: StandardUpdate, request_id=None) -> StandardOut:
        item = self.repo.standard(standard_id)
        if not item:
            raise NotFoundAppError("Norme introuvable")
        values = data.model_dump(exclude_unset=True)
        if "reference" in values:
            normalized = normalize_reference(values["reference"])
            duplicate = (
                self.db.query(Standard)
                .filter(Standard.normalized_reference == normalized, Standard.id != standard_id)
                .first()
            )
            if duplicate:
                raise ConflictAppError("Cette référence normative existe déjà.")
            item.reference = " ".join(values["reference"].split())
            item.normalized_reference = normalized
        for field in ("title", "organization", "description"):
            if field in values:
                setattr(
                    item, field, " ".join(values[field].split()) if isinstance(values[field], str) else values[field]
                )
        if "domains" in values:
            item.domains = [value.value if hasattr(value, "value") else value for value in values["domains"]]
        item.updated_at = datetime.now(timezone.utc)
        self.repo.audit(item.id, "STANDARD_UPDATED", request_id)
        self._commit("Impossible de modifier cette norme.")
        self.db.refresh(item)
        return _standard_out(item)

    def archive(self, standard_id: str, request_id=None) -> StandardOut:
        item = self.repo.standard(standard_id)
        if not item:
            raise NotFoundAppError("Norme introuvable")
        if item.status != StandardStatus.ARCHIVED.value:
            item.status = StandardStatus.ARCHIVED.value
            item.archived_at = datetime.now(timezone.utc)
            item.updated_at = datetime.now(timezone.utc)
            self.repo.audit(item.id, "STANDARD_ARCHIVED", request_id)
            self._commit("Impossible d'archiver cette norme.")
        return _standard_out(item)

    def create_edition(self, standard_id: str, data: EditionCreate, request_id=None) -> EditionOut:
        standard = self.repo.standard(standard_id)
        if not standard:
            raise NotFoundAppError("Norme introuvable")
        reference = normalize_reference(data.reference)
        if self.db.query(StandardEdition).filter_by(standard_id=standard_id, normalized_reference=reference).first():
            raise ConflictAppError("Cette édition existe déjà pour la norme.")
        replaced = None
        if data.replaced_edition_id:
            replaced = self.repo.edition(data.replaced_edition_id)
            if not replaced or replaced.standard_id != standard_id:
                raise ValidationAppError("L'édition remplacée doit appartenir à la même norme.")
        edition = StandardEdition(
            standard_id=standard_id,
            reference=" ".join(data.reference.split()),
            normalized_reference=reference,
            publication_date=data.publication_date,
            status=data.status.value,
            replaced_edition_id=data.replaced_edition_id,
        )
        self.db.add(edition)
        try:
            self.db.flush()
            self.repo.audit(edition.id, "STANDARD_EDITION_CREATED", request_id, aggregate_type="standard_edition")
            self._commit("Cette édition existe déjà pour la norme.")
            self.db.refresh(edition)
            return _edition_out(edition)
        except ConflictAppError:
            raise
        except Exception:
            self.db.rollback()
            raise

    def list_editions(self, standard_id: str, limit, offset) -> EditionList:
        if not self.repo.standard(standard_id):
            raise NotFoundAppError("Norme introuvable")
        rows, total = self.repo.editions(standard_id, limit, offset)
        return EditionList(items=[_edition_out(row) for row in rows], total=total, limit=limit, offset=offset)

    def get_edition(self, edition_id: str) -> EditionOut:
        edition = self.repo.edition(edition_id)
        if not edition:
            raise NotFoundAppError("Édition introuvable")
        return _edition_out(edition)

    def update_edition(self, edition_id: str, data: EditionUpdate, request_id=None) -> EditionOut:
        edition = self.repo.edition(edition_id)
        if not edition:
            raise NotFoundAppError("Édition introuvable")
        values = data.model_dump(exclude_unset=True)
        if "reference" in values:
            normalized = normalize_reference(values["reference"])
            if (
                self.db.query(StandardEdition)
                .filter(
                    StandardEdition.standard_id == edition.standard_id,
                    StandardEdition.normalized_reference == normalized,
                    StandardEdition.id != edition.id,
                )
                .first()
            ):
                raise ConflictAppError("Cette édition existe déjà pour la norme.")
            edition.reference = " ".join(values["reference"].split())
            edition.normalized_reference = normalized
        if "publication_date" in values:
            edition.publication_date = values["publication_date"]
        if "status" in values:
            edition.status = values["status"].value if hasattr(values["status"], "value") else values["status"]
        if "replaced_edition_id" in values:
            target = values["replaced_edition_id"]
            if target:
                replacement = self.repo.edition(target)
                if not replacement or replacement.standard_id != edition.standard_id or replacement.id == edition.id:
                    raise ValidationAppError("L'édition remplacée est invalide.")
            edition.replaced_edition_id = target
        edition.updated_at = datetime.now(timezone.utc)
        self.repo.audit(edition.id, "STANDARD_EDITION_UPDATED", request_id, aggregate_type="standard_edition")
        self._commit("Impossible de modifier cette édition.")
        return _edition_out(edition)

    def create_clause(self, edition_id: str, data: ClauseCreate, request_id=None) -> ClauseOut:
        edition = self.repo.edition(edition_id)
        if not edition:
            raise NotFoundAppError("Édition introuvable")
        number = normalize_number(data.number)
        if self.db.query(StandardClause).filter_by(edition_id=edition_id, normalized_number=number).first():
            raise ConflictAppError("Cette clause existe déjà dans l'édition.")
        self._validate_parent(edition_id, data.parent_clause_id)
        clause = StandardClause(
            edition_id=edition_id,
            parent_clause_id=data.parent_clause_id,
            number=" ".join(data.number.split()),
            normalized_number=number,
            title=" ".join(data.title.split()),
            content=data.content,
        )
        self.db.add(clause)
        try:
            self.db.flush()
            self.repo.audit(clause.id, "STANDARD_CLAUSE_CREATED", request_id, aggregate_type="standard_clause")
            self._commit("Cette clause existe déjà dans l'édition.")
            self.db.refresh(clause)
            return _clause_out(clause)
        except ConflictAppError:
            raise
        except Exception:
            self.db.rollback()
            raise

    def _validate_parent(self, edition_id: str, parent_id: str | None, clause_id: str | None = None) -> None:
        if not parent_id:
            return
        parent = self.repo.clause(parent_id)
        if not parent or parent.edition_id != edition_id or parent.id == clause_id:
            raise ValidationAppError("La clause parent est invalide pour cette édition.")
        visited: set[str] = set()
        current = parent
        while current:
            if current.id in visited:
                raise ValidationAppError("La hiérarchie des clauses contient un cycle.")
            visited.add(current.id)
            if current.id == clause_id:
                raise ValidationAppError("La hiérarchie des clauses contient un cycle.")
            current = self.repo.clause(current.parent_clause_id) if current.parent_clause_id else None

    def get_clause(self, clause_id: str) -> ClauseOut:
        clause = self.repo.clause(clause_id)
        if not clause:
            raise NotFoundAppError("Clause introuvable")
        return _clause_out(clause)

    def list_clauses(self, edition_id: str, limit, offset, search=None) -> ClauseList:
        if not self.repo.edition(edition_id):
            raise NotFoundAppError("Édition introuvable")
        rows, total = self.repo.clauses(edition_id, limit, offset, search=search)
        return ClauseList(items=[_clause_out(row) for row in rows], total=total, limit=limit, offset=offset)

    def update_clause(self, clause_id: str, data: ClauseUpdate, request_id=None) -> ClauseOut:
        clause = self.repo.clause(clause_id)
        if not clause:
            raise NotFoundAppError("Clause introuvable")
        values = data.model_dump(exclude_unset=True)
        if "number" in values:
            normalized = normalize_number(values["number"])
            if (
                self.db.query(StandardClause)
                .filter(
                    StandardClause.edition_id == clause.edition_id,
                    StandardClause.normalized_number == normalized,
                    StandardClause.id != clause.id,
                )
                .first()
            ):
                raise ConflictAppError("Cette clause existe déjà dans l'édition.")
            clause.number = " ".join(values["number"].split())
            clause.normalized_number = normalized
        if "title" in values:
            clause.title = " ".join(values["title"].split())
        if "content" in values:
            clause.content = values["content"]
        if "parent_clause_id" in values:
            self._validate_parent(clause.edition_id, values["parent_clause_id"], clause.id)
            clause.parent_clause_id = values["parent_clause_id"]
        clause.updated_at = datetime.now(timezone.utc)
        self.repo.audit(clause.id, "STANDARD_CLAUSE_UPDATED", request_id, aggregate_type="standard_clause")
        self._commit("Impossible de modifier cette clause.")
        return _clause_out(clause)

    def add_document(self, edition_id: str, data: StandardDocumentCreate, request_id=None) -> StandardDocumentOut:
        edition = self.repo.edition(edition_id)
        if not edition:
            raise NotFoundAppError("Édition introuvable")
        if not self.repo.document_version(data.document_version_id):
            raise NotFoundAppError("Version documentaire introuvable")
        if self.repo.standard_document(edition_id, data.document_version_id):
            raise ConflictAppError("Cette version documentaire est déjà associée à l'édition.")
        item = StandardDocument(edition_id=edition_id, document_version_id=data.document_version_id, role=data.role)
        self.db.add(item)
        try:
            self.db.flush()
            self.repo.audit(edition_id, "STANDARD_DOCUMENT_ASSOCIATED", request_id, aggregate_type="standard_edition")
            self._commit("Cette version documentaire est déjà associée à l'édition.")
            self.db.refresh(item)
            return _document_out(item)
        except ConflictAppError:
            raise
        except Exception:
            self.db.rollback()
            raise

    def documents(self, edition_id: str) -> list[StandardDocumentOut]:
        if not self.repo.edition(edition_id):
            raise NotFoundAppError("Édition introuvable")
        return [_document_out(row) for row in self.repo.documents(edition_id)]

    def add_evidence(self, clause_id: str, data: ClauseEvidenceCreate, request_id=None) -> ClauseEvidenceOut:
        clause = self.repo.clause(clause_id)
        if not clause:
            raise NotFoundAppError("Clause introuvable")
        if not self.repo.document_version(data.document_version_id):
            raise NotFoundAppError("Version documentaire introuvable")
        if not self.repo.standard_document(clause.edition_id, data.document_version_id):
            raise ConflictAppError("La version documentaire doit être associée à l'édition de la clause.")
        item = ClauseEvidence(
            clause_id=clause_id,
            document_version_id=data.document_version_id,
            page_number=data.page_number,
            location=data.location,
            excerpt=data.excerpt,
        )
        self.db.add(item)
        self.db.flush()
        self.repo.audit(clause_id, "CLAUSE_EVIDENCE_ADDED", request_id, aggregate_type="standard_clause")
        self._commit("Impossible d'ajouter la preuve de clause.")
        self.db.refresh(item)
        return _evidence_out(item)

    def evidence(self, clause_id: str) -> list[ClauseEvidenceOut]:
        if not self.repo.clause(clause_id):
            raise NotFoundAppError("Clause introuvable")
        return [_evidence_out(row) for row in self.repo.evidence(clause_id)]

    def add_reference(self, clause_id: str, data: ClauseReferenceCreate, request_id=None) -> ClauseReferenceOut:
        source = self.repo.clause(clause_id)
        if not source:
            raise NotFoundAppError("Clause source introuvable")
        if data.target_clause_id:
            target = self.repo.clause(data.target_clause_id)
            if not target:
                raise NotFoundAppError("Clause cible introuvable")
            target_standard = self.repo.edition(target.edition_id)
            source_edition = self.repo.edition(source.edition_id)
            if not target_standard or not source_edition:
                raise NotFoundAppError("Édition introuvable")
            target_standard_id = target_standard.standard_id
            if data.target_standard_id and data.target_standard_id != target_standard_id:
                raise ValidationAppError("La norme cible ne correspond pas à la clause cible.")
        elif data.target_standard_id and not self.repo.standard(data.target_standard_id):
            raise NotFoundAppError("Norme cible introuvable")
        item = ClauseReference(
            source_clause_id=clause_id,
            target_clause_id=data.target_clause_id,
            target_standard_id=(
                self.repo.edition(self.repo.clause(data.target_clause_id).edition_id).standard_id
                if data.target_clause_id
                else data.target_standard_id
            ),
            external_reference=data.external_reference,
            relation_type=data.relation_type,
            note=data.note,
            resolved=bool(data.target_clause_id or data.target_standard_id),
        )
        self.db.add(item)
        try:
            self.db.flush()
            self.repo.audit(clause_id, "CLAUSE_REFERENCE_ADDED", request_id, aggregate_type="standard_clause")
            self._commit("Cette référence croisée existe déjà.")
            self.db.refresh(item)
            return _reference_out(item)
        except ConflictAppError:
            raise
        except Exception:
            self.db.rollback()
            raise

    def references(self, clause_id: str) -> list[ClauseReferenceOut]:
        if not self.repo.clause(clause_id):
            raise NotFoundAppError("Clause introuvable")
        return [_reference_out(row) for row in self.repo.references(clause_id)]
