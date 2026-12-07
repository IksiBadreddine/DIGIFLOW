from __future__ import annotations

import hashlib
import json
import unicodedata
from datetime import datetime, timezone
from typing import Any

from pydantic import ValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictAppError, NotFoundAppError, ValidationAppError
from app.modules.documents.models import AuditEvent, DocumentVersion
from app.modules.ingestion.models import DocumentFragment, ExtractionRun
from app.modules.manufacturers.models import Manufacturer, ManufacturerAlias
from app.modules.products.models import (
    AttributeDefinition,
    Product,
    ProductCategory,
    ProductDocument,
    ProductSpecification,
    SpecificationEvidence,
)

from .models import (
    KnowledgeCandidate,
    KnowledgeCandidateEvidence,
    KnowledgeCandidateRevision,
    KnowledgeDecision,
    KnowledgeExtractionRun,
    KnowledgePublication,
)
from .schemas import CandidateList, CandidateOut, ExtractionRunOut, HistoryOut, PublicationOut, ReviewStatus


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _normalise(value: str | None) -> str:
    return " ".join(unicodedata.normalize("NFKC", value or "").casefold().split())


def _hash(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


class KnowledgeReviewService:
    """Persistence and human-gated publication for extraction proposals.

    This service intentionally does not accept an authenticated identity.  ``changed_by``
    is an optional caller supplied label and is not treated as an authorization boundary.
    """

    def __init__(self, db: Session):
        self.db = db

    def _audit(self, aggregate_id: str, event_type: str, payload: dict[str, Any] | None = None) -> None:
        self.db.add(
            AuditEvent(
                aggregate_type="knowledge_candidate",
                aggregate_id=aggregate_id,
                event_type=event_type,
                payload=dict(payload or {}),
            )
        )

    @staticmethod
    def _candidate_payload(candidate: KnowledgeCandidate) -> dict[str, Any]:
        return {
            "id": candidate.id,
            "run_id": candidate.run_id,
            "document_id": candidate.document_id,
            "document_version_id": candidate.document_version_id,
            "source_extraction_run_id": candidate.source_extraction_run_id,
            "source_fragment_id": candidate.source_fragment_id,
            "entity_type": candidate.entity_type,
            "standard_reference": candidate.standard_reference,
            "standard_title": candidate.standard_title,
            "standard_organization": candidate.standard_organization,
            "manufacturer_name": candidate.manufacturer_name,
            "manufacturer_id": candidate.manufacturer_id,
            "product_reference": candidate.product_reference,
            "product_name": candidate.product_name,
            "variant": candidate.variant,
            "category_name": candidate.category_name,
            "category_id": candidate.category_id,
            "attribute_original": candidate.attribute_original,
            "attribute_normalized": candidate.attribute_normalized,
            "value_original": candidate.value_original,
            "value_normalized": candidate.value_normalized,
            "value_type": candidate.value_type,
            "unit_original": candidate.unit_original,
            "unit_normalized": candidate.unit_normalized,
            "page": candidate.page,
            "table_row": candidate.table_row,
            "table_column": candidate.table_column,
            "evidence_quote": candidate.evidence_quote,
            "evidence_location": candidate.evidence_location,
            "method": candidate.method,
            "warnings": list(candidate.warnings or []),
            "has_conflict": candidate.has_conflict,
            "status": candidate.status,
            "revision": candidate.revision,
        }

    def _out(self, item: KnowledgeCandidate) -> CandidateOut:
        return CandidateOut.model_validate(item, from_attributes=True)

    def _run_out(self, run: KnowledgeExtractionRun) -> ExtractionRunOut:
        count = (
            self.db.scalar(
                select(func.count()).select_from(KnowledgeCandidate).where(KnowledgeCandidate.run_id == run.id)
            )
            or 0
        )
        return ExtractionRunOut.model_validate({**run.__dict__, "candidate_count": count})

    def create_run(
        self,
        result: Any,
        *,
        idempotency_key: str,
        source_extraction_run_id: str | None = None,
        engine: str = "deterministic-first",
        engine_version: str | None = None,
        configuration: dict[str, Any] | None = None,
    ) -> ExtractionRunOut:
        existing = self.db.scalar(
            select(KnowledgeExtractionRun).where(KnowledgeExtractionRun.idempotency_key == idempotency_key)
        )
        result_data = result if isinstance(result, dict) else {}
        document_id = getattr(result, "document_id", None) or result_data.get("document_id")
        document_version_id = getattr(result, "document_version_id", None) or result_data.get("document_version_id")
        if existing:
            if existing.document_id != document_id or existing.document_version_id != document_version_id:
                raise ConflictAppError("Clé d'idempotence utilisée pour un autre document ou version.")
            return self._run_out(existing)
        if not document_id or not document_version_id:
            raise ValidationAppError("Le document et sa version sont obligatoires.")
        version = self.db.get(DocumentVersion, document_version_id)
        if not version:
            raise NotFoundAppError("Version documentaire introuvable.")
        if version.document_id != document_id:
            raise ValidationAppError("La version ne correspond pas au document.")
        source_run = (
            source_extraction_run_id
            or getattr(result, "extraction_run_id", None)
            or result_data.get("extraction_run_id")
        )
        if source_run:
            source = self.db.get(ExtractionRun, source_run)
            if not source or source.document_version_id != document_version_id:
                raise ValidationAppError("Le run source ne correspond pas à la version.")
        run = KnowledgeExtractionRun(
            document_id=document_id,
            document_version_id=document_version_id,
            source_extraction_run_id=source_run,
            status="completed",
            engine=engine,
            engine_version=engine_version,
            configuration=configuration or {},
            warnings=list(getattr(result, "warnings", None) or result_data.get("warnings", [])),
            idempotency_key=idempotency_key,
            completed_at=_now(),
        )
        self.db.add(run)
        try:
            self.db.flush()
            raw_candidates = getattr(result, "candidates", None)
            if raw_candidates is None:
                raw_candidates = result_data.get("candidates", [])
            conflicts = getattr(result, "conflicts", None) or result_data.get("conflicts", []) or []
            conflict_keys = {
                (
                    c.get("subject", "") if isinstance(c, dict) else getattr(c, "subject", ""),
                    str(c.get("values", []) if isinstance(c, dict) else getattr(c, "values", [])),
                )
                for c in conflicts
            }
            for raw in raw_candidates:
                data = raw.model_dump(mode="json") if hasattr(raw, "model_dump") else dict(raw)
                evidence = data.get("evidence") or {}
                fingerprint = _hash(
                    {
                        "fragment": data.get("fragment_id"),
                        "attribute": data.get("attribute_normalized") or data.get("attribute_original"),
                        "product": data.get("product_reference"),
                        "value": data.get("value_normalized", data.get("value_original")),
                    }
                )
                subject = (
                    f"{data.get('product_reference') or 'unknown'}:"
                    f"{data.get('attribute_normalized') or data.get('attribute_original')}"
                )
                source_run_id = data.get("extraction_run_id") or run.source_extraction_run_id
                if source_run_id != source_run:
                    raise ValidationAppError("Le candidat ne correspond pas au run source.")
                fragment_id = data.get("fragment_id") or evidence.get("fragment_id")
                if (
                    data.get("document_id", document_id) != document_id
                    or data.get("document_version_id", document_version_id) != document_version_id
                ):
                    raise ValidationAppError("La provenance du candidat est incohérente.")
                if fragment_id:
                    fragment = self.db.get(DocumentFragment, fragment_id)
                    if (
                        not fragment
                        or fragment.document_version_id != document_version_id
                        or (source_run and fragment.extraction_run_id != source_run)
                    ):
                        raise ValidationAppError("Le fragment ne correspond pas à la provenance du candidat.")
                item = KnowledgeCandidate(
                    run_id=run.id,
                    document_id=data.get("document_id", document_id),
                    document_version_id=data.get("document_version_id", document_version_id),
                    source_extraction_run_id=source_run_id,
                    source_fragment_id=fragment_id,
                    entity_type=(
                        "standard"
                        if data.get("standard_reference")
                        else "product"
                        if data.get("product_reference") or data.get("product_name")
                        else "manufacturer"
                    ),
                    standard_reference=data.get("standard_reference"),
                    standard_title=data.get("standard_title"),
                    standard_organization=data.get("standard_organization"),
                    manufacturer_name=data.get("manufacturer"),
                    product_reference=data.get("product_reference"),
                    product_name=data.get("product_name"),
                    variant=data.get("variant"),
                    category_name=data.get("category"),
                    attribute_original=data.get("attribute_original") or "unknown",
                    attribute_normalized=data.get("attribute_normalized"),
                    value_original=data.get("value_original"),
                    value_normalized=data.get("value_normalized"),
                    value_type=data.get("value_type"),
                    unit_original=data.get("unit_original"),
                    unit_normalized=data.get("unit_normalized"),
                    page=data.get("page", evidence.get("page")),
                    table_row=data.get("table_row", evidence.get("table_row")),
                    table_column=data.get("table_column", evidence.get("table_column")),
                    evidence_quote=evidence.get("quote"),
                    evidence_location=evidence.get("position"),
                    method=str(data.get("method", "deterministic")),
                    warnings=list(data.get("warnings", [])),
                    has_conflict=data.get("status") == "conflict" or any(key[0] == subject for key in conflict_keys),
                    fingerprint=fingerprint,
                )
                self.db.add(item)
                self.db.flush()
                self.db.add(
                    KnowledgeCandidateRevision(
                        candidate_id=item.id,
                        revision=1,
                        snapshot=self._candidate_payload(item),
                        reason="original extraction",
                    )
                )
                if fragment_id:
                    self.db.add(
                        KnowledgeCandidateEvidence(
                            candidate_id=item.id,
                            document_version_id=item.document_version_id,
                            fragment_id=fragment_id,
                            page=item.page,
                            location_key=json.dumps(item.evidence_location or {}, sort_keys=True),
                            location=item.evidence_location,
                            excerpt=item.evidence_quote,
                        )
                    )
            self.db.flush()
            self._audit(run.id, "KNOWLEDGE_EXTRACTION_PERSISTED", {"candidate_count": len(raw_candidates)})
            self.db.commit()
            self.db.refresh(run)
            return self._run_out(run)
        except IntegrityError as exc:
            self.db.rollback()
            duplicate = self.db.scalar(
                select(KnowledgeExtractionRun).where(KnowledgeExtractionRun.idempotency_key == idempotency_key)
            )
            if (
                duplicate
                and duplicate.document_id == document_id
                and duplicate.document_version_id == document_version_id
            ):
                return self._run_out(duplicate)
            raise ConflictAppError("Les propositions d'extraction sont déjà persistées.") from exc
        except Exception:
            self.db.rollback()
            raise

    def get_run(self, run_id: str) -> ExtractionRunOut:
        run = self.db.get(KnowledgeExtractionRun, run_id)
        if not run:
            raise NotFoundAppError("Run d'extraction introuvable.")
        return self._run_out(run)

    def trigger_from_ingestion(
        self,
        document_version_id: str,
        source_extraction_run_id: str,
        *,
        idempotency_key: str,
        engine: str = "deterministic-first",
        engine_version: str | None = None,
        configuration: dict[str, Any] | None = None,
    ) -> ExtractionRunOut:
        """Run deterministic extraction from persisted fragments on explicit request."""
        version = self.db.get(DocumentVersion, document_version_id)
        if not version:
            raise NotFoundAppError("Version documentaire introuvable.")
        source_run = self.db.get(ExtractionRun, source_extraction_run_id)
        if not source_run or source_run.document_version_id != document_version_id:
            raise ValidationAppError("Le run Docling ne correspond pas à la version documentaire.")
        from app.ai.knowledge_extraction.context import from_orm_fragments
        from app.ai.knowledge_extraction.service import KnowledgeExtractionService

        fragments = list(
            self.db.scalars(
                select(DocumentFragment)
                .where(DocumentFragment.extraction_run_id == source_extraction_run_id)
                .order_by(DocumentFragment.ordinal.asc())
            ).all()
        )
        if not fragments:
            raise ValidationAppError("Aucun fragment persistant n'est disponible pour ce run.")
        result = KnowledgeExtractionService(assistant_enabled=False).extract(
            from_orm_fragments(fragments, version.document_id)
        )
        return self.create_run(
            result,
            idempotency_key=idempotency_key,
            source_extraction_run_id=source_extraction_run_id,
            engine=engine,
            engine_version=engine_version,
            configuration=configuration,
        )

    def list_candidates(
        self,
        limit: int,
        offset: int,
        *,
        status: str | None = None,
        document_version_id: str | None = None,
        run_id: str | None = None,
        search: str | None = None,
    ) -> CandidateList:
        query = select(KnowledgeCandidate)
        if status:
            query = query.where(KnowledgeCandidate.status == status)
        if document_version_id:
            query = query.where(KnowledgeCandidate.document_version_id == document_version_id)
        if run_id:
            query = query.where(KnowledgeCandidate.run_id == run_id)
        if search:
            pattern = f"%{search}%"
            query = query.where(
                or_(
                    KnowledgeCandidate.product_name.ilike(pattern),
                    KnowledgeCandidate.product_reference.ilike(pattern),
                    KnowledgeCandidate.attribute_original.ilike(pattern),
                )
            )
        query = query.order_by(KnowledgeCandidate.created_at.asc())
        items = list(self.db.scalars(query.offset(offset).limit(limit)).all())
        total = self.db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0
        return CandidateList(items=[self._out(item) for item in items], total=total, limit=limit, offset=offset)

    def get_candidate(self, candidate_id: str) -> CandidateOut:
        item = self.db.get(KnowledgeCandidate, candidate_id)
        if not item:
            raise NotFoundAppError("Proposition introuvable.")
        return self._out(item)

    def _get_locked(self, candidate_id: str) -> KnowledgeCandidate:
        item = self.db.scalar(
            select(KnowledgeCandidate)
            .where(KnowledgeCandidate.id == candidate_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if not item:
            raise NotFoundAppError("Proposition introuvable.")
        return item

    def correct(
        self,
        candidate_id: str,
        values: dict[str, Any],
        *,
        expected_revision: int,
        reason: str,
        changed_by: str | None = None,
        resolve_conflict: bool = False,
    ) -> CandidateOut:
        item = self._get_locked(candidate_id)
        if item.revision != expected_revision:
            raise ConflictAppError("La proposition a été modifiée depuis sa lecture.")
        if item.status in {ReviewStatus.PUBLISHED.value, ReviewStatus.SUPERSEDED.value, ReviewStatus.REJECTED.value}:
            raise ConflictAppError("Cette proposition ne peut plus être corrigée dans son état actuel.")
        allowed = {
            "manufacturer_name",
            "manufacturer_id",
            "product_reference",
            "product_name",
            "variant",
            "category_name",
            "category_id",
            "attribute_original",
            "attribute_normalized",
            "value_original",
            "value_normalized",
            "value_type",
            "unit_original",
            "unit_normalized",
            "page",
            "table_row",
            "table_column",
            "evidence_quote",
            "evidence_location",
            "standard_reference",
            "standard_title",
            "standard_organization",
        }
        unknown = set(values) - allowed
        if unknown:
            raise ValidationAppError(f"Champs de correction non autorisés: {', '.join(sorted(unknown))}")
        if not reason.strip() or not values:
            raise ValidationAppError("Une correction et un motif explicites sont requis.")
        try:
            CandidateOut.model_validate({**self._out(item).model_dump(), **values})
        except ValidationError as exc:
            raise ValidationAppError("Les valeurs de correction sont invalides.") from exc
        if resolve_conflict and not item.has_conflict:
            raise ConflictAppError("La proposition ne présente pas de conflit.")
        previous = self._candidate_payload(item)
        for key, value in values.items():
            setattr(item, key, value)
        if resolve_conflict:
            item.has_conflict = False
        item.revision += 1
        item.status = ReviewStatus.NEEDS_CORRECTION.value
        item.correction_reason = reason
        item.updated_at = _now()
        self.db.add(
            KnowledgeCandidateRevision(
                candidate_id=item.id,
                revision=item.revision,
                snapshot=self._candidate_payload(item),
                changed_by=changed_by,
                reason=reason,
            )
        )
        self.db.add(
            KnowledgeDecision(
                candidate_id=item.id,
                from_status=previous["status"],
                to_status=item.status,
                decision="resolve_conflict" if resolve_conflict else "correction",
                reason=reason,
                decided_by=changed_by,
                revision=item.revision,
            )
        )
        self._audit(item.id, "KNOWLEDGE_CANDIDATE_CORRECTED", {"revision": item.revision, "reason": reason})
        self.db.commit()
        self.db.refresh(item)
        return self._out(item)

    def decide(
        self,
        candidate_id: str,
        target: str,
        *,
        reason: str | None = None,
        decided_by: str | None = None,
        expected_revision: int | None = None,
        idempotency_key: str | None = None,
    ) -> CandidateOut:
        item = self._get_locked(candidate_id)
        if idempotency_key:
            previous = self.db.scalar(
                select(KnowledgeDecision).where(KnowledgeDecision.idempotency_key == idempotency_key)
            )
            if previous:
                if previous.candidate_id != candidate_id or previous.to_status != target:
                    raise ConflictAppError("Clé d'idempotence utilisée pour une autre décision.")
                return self.get_candidate(candidate_id)
        if expected_revision is not None and expected_revision != item.revision:
            raise ConflictAppError("La proposition a été modifiée depuis sa lecture.")
        allowed = {
            ReviewStatus.PENDING_REVIEW.value: {
                ReviewStatus.NEEDS_CORRECTION.value,
                ReviewStatus.APPROVED.value,
                ReviewStatus.REJECTED.value,
            },
            ReviewStatus.NEEDS_CORRECTION.value: {
                ReviewStatus.PENDING_REVIEW.value,
                ReviewStatus.APPROVED.value,
                ReviewStatus.REJECTED.value,
            },
            ReviewStatus.APPROVED.value: {ReviewStatus.NEEDS_CORRECTION.value},
            ReviewStatus.REJECTED.value: {ReviewStatus.PENDING_REVIEW.value},
            ReviewStatus.PUBLISHED.value: {ReviewStatus.SUPERSEDED.value},
            ReviewStatus.SUPERSEDED.value: set(),
        }
        if target not in allowed.get(item.status, set()):
            raise ConflictAppError(f"Transition interdite: {item.status} -> {target}.")
        if target == ReviewStatus.REJECTED.value and (not reason or not reason.strip()):
            raise ValidationAppError("Un motif est obligatoire pour rejeter une proposition.")
        if target == ReviewStatus.APPROVED.value and item.has_conflict:
            raise ConflictAppError("Le conflit doit être résolu avant approbation.")
        previous = item.status
        item.status = target
        if target == ReviewStatus.REJECTED.value:
            item.rejection_reason = reason
        item.updated_at = _now()
        self.db.add(
            KnowledgeDecision(
                candidate_id=item.id,
                from_status=previous,
                to_status=target,
                decision=target,
                reason=reason,
                decided_by=decided_by,
                revision=item.revision,
                idempotency_key=idempotency_key,
            )
        )
        self._audit(item.id, f"KNOWLEDGE_CANDIDATE_{target.upper()}", {"reason": reason})
        try:
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictAppError("La décision concurrente utilise une clé déjà attribuée.") from exc
        self.db.refresh(item)
        return self._out(item)

    def bulk_decide(self, candidate_ids: list[str], target: str, **kwargs: Any) -> list[CandidateOut]:
        # A single transaction makes a partially validated batch impossible.
        try:
            if not candidate_ids or len(set(candidate_ids)) != len(candidate_ids):
                raise ValidationAppError("Le lot doit contenir des identifiants uniques.")
            locked = {key: self._get_locked(key) for key in sorted(candidate_ids)}
            rows = [locked[key] for key in candidate_ids]
            reason = kwargs.get("reason")
            decided_by = kwargs.get("decided_by")
            if target == ReviewStatus.REJECTED.value and (not reason or not reason.strip()):
                raise ValidationAppError("Un motif est obligatoire pour rejeter une proposition.")
            transitions = {
                ReviewStatus.PENDING_REVIEW.value: {
                    ReviewStatus.NEEDS_CORRECTION.value,
                    ReviewStatus.APPROVED.value,
                    ReviewStatus.REJECTED.value,
                },
                ReviewStatus.NEEDS_CORRECTION.value: {
                    ReviewStatus.PENDING_REVIEW.value,
                    ReviewStatus.APPROVED.value,
                    ReviewStatus.REJECTED.value,
                },
            }
            for row in rows:
                if target not in transitions.get(row.status, set()):
                    raise ConflictAppError(f"Transition interdite: {row.status} -> {target}.")
                if target == ReviewStatus.APPROVED.value and row.has_conflict:
                    raise ConflictAppError("Le conflit doit être résolu avant approbation.")
            for row in rows:
                previous = row.status
                row.status = target
                row.updated_at = _now()
                if target == ReviewStatus.REJECTED.value:
                    row.rejection_reason = reason
                self.db.add(
                    KnowledgeDecision(
                        candidate_id=row.id,
                        from_status=previous,
                        to_status=target,
                        decision=target,
                        reason=reason,
                        decided_by=decided_by,
                        revision=row.revision,
                    )
                )
                self._audit(row.id, f"KNOWLEDGE_CANDIDATE_{target.upper()}", {"reason": reason})
            self.db.commit()
            return [self._out(row) for row in rows]
        except Exception:
            self.db.rollback()
            raise

    def publish(self, candidate_id: str, *, idempotency_key: str | None = None) -> PublicationOut:
        item = self._get_locked(candidate_id)
        publication_key = idempotency_key or f"candidate:{item.id}:revision:{item.revision}"
        existing = self.db.scalar(
            select(KnowledgePublication).where(KnowledgePublication.idempotency_key == publication_key)
        )
        if existing:
            if existing.candidate_id != candidate_id:
                raise ConflictAppError("Clé d'idempotence utilisée pour une autre publication.")
            return PublicationOut.model_validate(existing, from_attributes=True)
        previous_publication = self.db.scalar(
            select(KnowledgePublication).where(KnowledgePublication.candidate_id == item.id)
        )
        if previous_publication:
            return PublicationOut.model_validate(previous_publication, from_attributes=True)
        if item.status != ReviewStatus.APPROVED.value:
            raise ConflictAppError("Seule une proposition approuvée peut être publiée.")
        try:
            target_type, target_id, result = self._publish_domain(item)
            publication = KnowledgePublication(
                candidate_id=item.id,
                target_type=target_type,
                target_id=target_id,
                status="published",
                result=result,
                idempotency_key=publication_key,
            )
            self.db.add(publication)
            item.status = ReviewStatus.PUBLISHED.value
            item.updated_at = _now()
            self.db.add(
                KnowledgeDecision(
                    candidate_id=item.id,
                    from_status=ReviewStatus.APPROVED.value,
                    to_status=ReviewStatus.PUBLISHED.value,
                    decision="publish",
                    reason=None,
                    revision=item.revision,
                )
            )
            self._audit(item.id, "KNOWLEDGE_CANDIDATE_PUBLISHED", {"target_type": target_type, "target_id": target_id})
            self.db.commit()
            self.db.refresh(publication)
            return PublicationOut.model_validate(publication, from_attributes=True)
        except (ConflictAppError, ValidationAppError, NotFoundAppError):
            self.db.rollback()
            raise
        except IntegrityError as exc:
            self.db.rollback()
            existing = self.db.scalar(
                select(KnowledgePublication).where(KnowledgePublication.idempotency_key == publication_key)
            )
            if existing and existing.candidate_id == candidate_id:
                return PublicationOut.model_validate(existing, from_attributes=True)
            raise ConflictAppError("La publication concurrente a échoué.") from exc
        except Exception:
            self.db.rollback()
            raise

    def bulk_publish(self, candidate_ids: list[str]) -> list[PublicationOut]:
        """Publish an approved batch in one transaction; any unresolved row rolls it back."""
        try:
            if not candidate_ids or len(set(candidate_ids)) != len(candidate_ids):
                raise ValidationAppError("Le lot doit contenir des identifiants uniques.")
            locked = {key: self._get_locked(key) for key in sorted(candidate_ids)}
            rows = [locked[key] for key in candidate_ids]
            publications: list[KnowledgePublication] = []
            for item in rows:
                publication_key = f"candidate:{item.id}:revision:{item.revision}"
                existing = self.db.scalar(
                    select(KnowledgePublication).where(KnowledgePublication.candidate_id == item.id)
                )
                if existing:
                    publications.append(existing)
                    continue
                if item.status != ReviewStatus.APPROVED.value:
                    raise ConflictAppError("Toutes les propositions du lot doivent être approuvées.")
                target_type, target_id, result = self._publish_domain(item)
                publication = KnowledgePublication(
                    candidate_id=item.id,
                    target_type=target_type,
                    target_id=target_id,
                    status="published",
                    result=result,
                    idempotency_key=publication_key,
                )
                self.db.add(publication)
                publications.append(publication)
                item.status = ReviewStatus.PUBLISHED.value
                item.updated_at = _now()
                self.db.add(
                    KnowledgeDecision(
                        candidate_id=item.id,
                        from_status=ReviewStatus.APPROVED.value,
                        to_status=ReviewStatus.PUBLISHED.value,
                        decision="publish",
                        revision=item.revision,
                    )
                )
                self._audit(
                    item.id, "KNOWLEDGE_CANDIDATE_PUBLISHED", {"target_type": target_type, "target_id": target_id}
                )
            self.db.commit()
            return [PublicationOut.model_validate(publication, from_attributes=True) for publication in publications]
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictAppError("Une publication concurrente contredit le lot.") from exc
        except Exception:
            self.db.rollback()
            raise

    def _publish_domain(self, item: KnowledgeCandidate) -> tuple[str, str, dict[str, Any]]:
        if item.has_conflict:
            raise ConflictAppError("Le conflit doit être résolu avant publication.")
        fragment = self.db.get(DocumentFragment, item.source_fragment_id) if item.source_fragment_id else None
        if not fragment or fragment.document_version_id != item.document_version_id or not item.evidence_quote:
            raise ValidationAppError("Une preuve documentaire persistante est requise.")
        if _normalise(item.evidence_quote) not in _normalise(fragment.text or fragment.content):
            raise ValidationAppError("Le passage justificatif est absent du fragment source.")
        if item.entity_type == "standard" or item.standard_reference:
            from app.modules.standards.models import Standard

            reference = item.standard_reference or item.product_reference
            if not reference:
                raise ValidationAppError("Référence normative non résolue.")
            normalized = _normalise(reference)
            standard = self.db.scalar(select(Standard).where(Standard.normalized_reference == normalized))
            if standard:
                if (item.standard_title and _normalise(standard.title) != _normalise(item.standard_title)) or (
                    item.standard_organization
                    and _normalise(standard.organization) != _normalise(item.standard_organization)
                ):
                    raise ConflictAppError("La norme existante contredit la proposition.")
            else:
                if not item.standard_title or not item.standard_organization:
                    raise ValidationAppError("Titre et organisme requis pour créer une norme.")
                standard = Standard(
                    reference=reference,
                    normalized_reference=normalized,
                    title=item.standard_title,
                    organization=item.standard_organization,
                    domains=[],
                    status="active",
                )
                self.db.add(standard)
                self.db.flush()
                self.db.add(
                    AuditEvent(
                        aggregate_type="standard",
                        aggregate_id=standard.id,
                        event_type="STANDARD_CREATED_FROM_KNOWLEDGE",
                        payload={"candidate_id": item.id},
                    )
                )
            return "standard", standard.id, {"standard_id": standard.id}
        manufacturer = None
        if item.manufacturer_id:
            manufacturer = self.db.get(Manufacturer, item.manufacturer_id)
            if not manufacturer:
                raise ValidationAppError("Fabricant référencé introuvable.")
        elif item.manufacturer_name:
            normalized = _normalise(item.manufacturer_name)
            manufacturer = self.db.scalar(select(Manufacturer).where(Manufacturer.normalized_name == normalized))
            if not manufacturer:
                alias = self.db.scalar(
                    select(ManufacturerAlias).where(ManufacturerAlias.normalized_alias == normalized)
                )
                if alias:
                    manufacturer = self.db.get(Manufacturer, alias.manufacturer_id)
        if not manufacturer and item.manufacturer_name:
            manufacturer = Manufacturer(
                name=item.manufacturer_name,
                normalized_name=_normalise(item.manufacturer_name),
                status="active",
                domains=[],
            )
            self.db.add(manufacturer)
            self.db.flush()
            self.db.add(
                AuditEvent(
                    aggregate_type="manufacturer",
                    aggregate_id=manufacturer.id,
                    event_type="MANUFACTURER_CREATED_FROM_KNOWLEDGE",
                    payload={"candidate_id": item.id},
                )
            )
        if not manufacturer:
            raise ValidationAppError("Fabricant non résolu; la proposition ne peut pas être publiée.")
        item.manufacturer_id = manufacturer.id
        if not item.product_reference and not item.product_name:
            return "manufacturer", manufacturer.id, {"manufacturer_id": manufacturer.id}
        reference = item.product_reference or item.product_name or ""
        normalized_reference = _normalise(reference)
        product = self.db.scalar(
            select(Product).where(
                Product.manufacturer_id == manufacturer.id, Product.normalized_reference == normalized_reference
            )
        )
        if product:
            if item.category_id and product.category_id != item.category_id:
                raise ConflictAppError("La catégorie contredit le produit existant.")
            if item.product_name and _normalise(product.name) != _normalise(item.product_name):
                raise ConflictAppError("Le produit existant contredit la proposition.")
        else:
            category_id = item.category_id
            if not category_id and item.category_name:
                category_id = self.db.scalar(
                    select(ProductCategory.id).where(
                        or_(
                            ProductCategory.code == _normalise(item.category_name).replace(" ", "_"),
                            func.lower(ProductCategory.name) == _normalise(item.category_name),
                        )
                    )
                )
            if not category_id or not self.db.get(ProductCategory, category_id):
                raise ValidationAppError("Catégorie non résolue; le produit n'a pas été publié.")
            product = Product(
                manufacturer_id=manufacturer.id,
                reference=reference,
                normalized_reference=normalized_reference,
                name=item.product_name or reference,
                category_id=category_id,
                status="active",
                specifications={},
                extra_data={},
            )
            self.db.add(product)
            self.db.flush()
            self.db.add(
                AuditEvent(
                    aggregate_type="product",
                    aggregate_id=product.id,
                    event_type="PRODUCT_CREATED_FROM_KNOWLEDGE",
                    payload={"candidate_id": item.id},
                )
            )
        if item.document_version_id and not self.db.scalar(
            select(ProductDocument).where(
                ProductDocument.product_id == product.id,
                ProductDocument.document_version_id == item.document_version_id,
            )
        ):
            self.db.add(
                ProductDocument(
                    product_id=product.id, document_version_id=item.document_version_id, role="knowledge_source"
                )
            )
        if item.attribute_normalized or item.attribute_original:
            attr_key = _normalise(item.attribute_normalized or item.attribute_original).replace(" ", "_")
            definition = (
                self.db.scalar(
                    select(AttributeDefinition).where(
                        AttributeDefinition.category_id == product.category_id,
                        or_(
                            AttributeDefinition.code == attr_key,
                            func.lower(AttributeDefinition.label) == _normalise(item.attribute_original),
                        ),
                    )
                )
                if product.category_id
                else None
            )
            if not definition:
                raise ValidationAppError("Définition d'attribut non résolue; aucune caractéristique n'a été publiée.")
            from app.modules.products.schemas import SpecificationValue
            from app.modules.products.service import ProductService

            value, unit = ProductService(self.db)._validate_value(
                definition,
                SpecificationValue(
                    value=item.value_normalized, unknown=item.value_normalized is None, unit=item.unit_normalized
                ),
            )
            existing_specification = (
                self.db.scalar(
                    select(ProductSpecification).where(
                        ProductSpecification.product_id == product.id,
                        ProductSpecification.attribute_definition_id == definition.id,
                    )
                )
                if definition
                else None
            )
            if existing_specification:
                if existing_specification.value_json != value or existing_specification.unit != unit:
                    raise ConflictAppError("La caractéristique existante contredit la proposition.")
            if definition and not existing_specification:
                specification = ProductSpecification(
                    product_id=product.id,
                    attribute_definition_id=definition.id,
                    value_json=value,
                    is_unknown=item.value_normalized is None,
                    unit=unit,
                )
                self.db.add(specification)
                self.db.flush()
                existing_specification = specification
            if item.evidence_quote:
                self.db.add(
                    SpecificationEvidence(
                        specification_id=existing_specification.id,
                        document_version_id=item.document_version_id,
                        page_number=item.page,
                        location=json.dumps(item.evidence_location or {}, sort_keys=True) or None,
                        excerpt=item.evidence_quote,
                    )
                )
        return "product", product.id, {"manufacturer_id": manufacturer.id, "product_id": product.id}

    def history(self, candidate_id: str) -> HistoryOut:
        if not self.db.get(KnowledgeCandidate, candidate_id):
            raise NotFoundAppError("Proposition introuvable.")
        decisions = list(
            self.db.scalars(
                select(KnowledgeDecision)
                .where(KnowledgeDecision.candidate_id == candidate_id)
                .order_by(KnowledgeDecision.created_at.asc())
            ).all()
        )
        revisions = list(
            self.db.scalars(
                select(KnowledgeCandidateRevision)
                .where(KnowledgeCandidateRevision.candidate_id == candidate_id)
                .order_by(KnowledgeCandidateRevision.revision.asc())
            ).all()
        )
        publications = list(
            self.db.scalars(
                select(KnowledgePublication)
                .where(KnowledgePublication.candidate_id == candidate_id)
                .order_by(KnowledgePublication.created_at.asc())
            ).all()
        )
        return HistoryOut(
            decisions=[{k: v for k, v in row.__dict__.items() if not k.startswith("_")} for row in decisions],
            revisions=[{k: v for k, v in row.__dict__.items() if not k.startswith("_")} for row in revisions],
            publications=[{k: v for k, v in row.__dict__.items() if not k.startswith("_")} for row in publications],
        )
