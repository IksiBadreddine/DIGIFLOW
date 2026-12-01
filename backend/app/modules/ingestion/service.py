from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictAppError, NotFoundAppError
from app.modules.documents.models import DocumentVersion
from config import Settings, get_settings

from .models import DocumentFragment, ExtractionArtifact, ExtractionRun, IngestionJob
from .schemas import IngestionEnqueue


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _config_hash(config: dict[str, Any]) -> str:
    encoded = json.dumps(config, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return hashlib.sha256(encoded).hexdigest()


class IngestionService:
    def __init__(self, db: Session, storage=None, settings: Settings | None = None):
        self.db = db
        self.storage = storage
        self.settings = settings or get_settings()

    def enqueue(self, request: IngestionEnqueue) -> tuple[IngestionJob, bool]:
        version = self.db.get(DocumentVersion, request.document_version_id)
        if version is None:
            raise NotFoundAppError("Version documentaire introuvable")
        config = dict(request.extraction_config)
        config_hash = _config_hash(config)
        if request.idempotency_key:
            existing = self.db.scalar(
                select(IngestionJob).where(IngestionJob.idempotency_key == request.idempotency_key)
            )
            if existing:
                if existing.config_hash != config_hash or existing.document_version_id != version.id:
                    raise ConflictAppError("La clé d'idempotence est déjà utilisée pour une autre demande.")
                return existing, False

        dedupe_key = f"{version.id}:{config_hash}"
        if not request.force_reprocess:
            existing = self.db.scalar(
                select(IngestionJob)
                .where(
                    IngestionJob.document_version_id == version.id,
                    IngestionJob.config_hash == config_hash,
                    IngestionJob.status.in_(["queued", "running", "retry_scheduled"]),
                )
                .order_by(IngestionJob.created_at.desc())
            )
            if existing:
                return existing, False
            completed = self.db.scalar(
                select(IngestionJob)
                .where(
                    IngestionJob.document_version_id == version.id,
                    IngestionJob.config_hash == config_hash,
                    IngestionJob.status.in_(["completed", "completed_with_warnings"]),
                )
                .order_by(IngestionJob.completed_at.desc())
            )
            if completed:
                return completed, False
        else:
            dedupe_key = None

        job = IngestionJob(
            id=str(uuid4()),
            document_version_id=version.id,
            status="queued",
            extraction_config=config,
            config_hash=config_hash,
            idempotency_key=request.idempotency_key,
            dedupe_key=dedupe_key,
            force_reprocess=request.force_reprocess,
            max_attempts=request.max_attempts or self.settings.ingestion_max_attempts,
        )
        self.db.add(job)
        try:
            self.db.commit()
            self.db.refresh(job)
        except IntegrityError:
            self.db.rollback()
            existing = None
            if request.idempotency_key or dedupe_key:
                identity = (
                    IngestionJob.idempotency_key == request.idempotency_key
                    if request.idempotency_key
                    else IngestionJob.dedupe_key == dedupe_key
                )
                existing = self.db.scalar(select(IngestionJob).where(identity))
            if existing:
                return existing, False
            raise
        except Exception:
            self.db.rollback()
            raise
        return job, True

    def get(self, job_id: str) -> IngestionJob:
        job = self.db.get(IngestionJob, job_id)
        if job is None:
            raise NotFoundAppError("Job d'ingestion introuvable")
        self.db.refresh(job)
        return job

    def list(self, limit: int, offset: int, status: str | None = None, document_version_id: str | None = None):
        query = select(IngestionJob)
        count_query = select(func.count()).select_from(IngestionJob)
        if status:
            query = query.where(IngestionJob.status == status)
            count_query = count_query.where(IngestionJob.status == status)
        if document_version_id:
            query = query.where(IngestionJob.document_version_id == document_version_id)
            count_query = count_query.where(IngestionJob.document_version_id == document_version_id)
        rows = list(self.db.scalars(query.order_by(IngestionJob.created_at.desc()).offset(offset).limit(limit)).all())
        total = self.db.scalar(count_query) or 0
        return rows, total

    def retry(self, job_id: str) -> IngestionJob:
        job = self.get(job_id)
        if job.status not in {"failed", "cancelled", "completed_with_warnings"}:
            raise ConflictAppError("Seuls les jobs terminés ou échoués peuvent être relancés.")
        job.status = "queued"
        job.cancel_requested = False
        job.error_type = None
        job.error_message = None
        job.completed_at = None
        job.retry_at = None
        job.available_at = _utcnow()
        job.attempts = 0
        if not job.force_reprocess:
            job.dedupe_key = f"{job.document_version_id}:{job.config_hash}"
        self.db.commit()
        self.db.refresh(job)
        return job

    def cancel(self, job_id: str) -> IngestionJob:
        job = self.get(job_id)
        if job.status in {"completed", "completed_with_warnings", "failed", "cancelled"}:
            raise ConflictAppError("Ce job ne peut plus être annulé.")
        job.cancel_requested = True
        if job.status in {"queued", "retry_scheduled"}:
            job.status = "cancelled"
            job.completed_at = _utcnow()
            job.dedupe_key = None
        self.db.commit()
        self.db.refresh(job)
        return job

    def run(self, job_id: str) -> ExtractionRun:
        run = self.db.scalar(
            select(ExtractionRun).where(ExtractionRun.job_id == job_id).order_by(ExtractionRun.started_at.desc())
        )
        if run is None:
            raise NotFoundAppError("Résultat d'extraction introuvable")
        return run

    def fragments(self, job_id: str) -> list[DocumentFragment]:
        run = self.run(job_id)
        return list(
            self.db.scalars(
                select(DocumentFragment)
                .where(DocumentFragment.extraction_run_id == run.id)
                .order_by(DocumentFragment.fragment_index)
            ).all()
        )

    def artifacts(self, job_id: str) -> list[ExtractionArtifact]:
        run = self.run(job_id)
        return list(
            self.db.scalars(
                select(ExtractionArtifact)
                .where(ExtractionArtifact.extraction_run_id == run.id)
                .order_by(ExtractionArtifact.created_at)
            ).all()
        )
