from __future__ import annotations

import hashlib
import json
import logging
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
from threading import Event, Thread
from typing import Callable
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.extraction import ExtractorFactory
from app.ai.extraction.protocol import ExtractionError, ExtractorUnavailableError
from app.ai.extraction.schemas import ExtractionResult
from app.infrastructure.storage.minio_adapter import MinioStorage
from app.modules.documents.models import DocumentVersion
from config import Settings, get_settings

from .models import DocumentFragment, ExtractionArtifact, ExtractionRun, IngestionAttempt, IngestionJob
from .queue import PostgresJobQueue, QueueClaim, now_utc

logger = logging.getLogger(__name__)


class StaleLeaseError(RuntimeError):
    """Raised internally when a worker no longer owns a claimed lease."""


class IngestionWorker:
    """Process jobs without holding a database transaction during extraction."""

    def __init__(
        self,
        session_factory,
        storage=None,
        extractor_factory: Callable | None = None,
        settings: Settings | None = None,
        worker_id: str | None = None,
    ):
        self.session_factory = session_factory
        self.settings = settings or get_settings()
        self.storage = storage or MinioStorage()
        self.queue = PostgresJobQueue(session_factory, self.settings)
        self.extractor_factory = extractor_factory or ExtractorFactory
        self.worker_id = worker_id or f"worker-{uuid4().hex[:12]}"

    def run_once(self) -> bool:
        claim = self.queue.claim(self.worker_id)
        if claim is None:
            return False
        heartbeat_stop = Event()
        heartbeat_thread = Thread(
            target=self._heartbeat_loop,
            args=(claim, heartbeat_stop),
            name=f"heartbeat-{claim.job_id[:8]}",
            daemon=True,
        )
        heartbeat_thread.start()
        try:
            result = self._extract(claim)
            self._publish(claim, result)
        except StaleLeaseError:
            logger.warning("ingestion_stale_lease", extra={"job_id": claim.job_id})
        except Exception as exc:
            self._record_failure(claim, exc)
        finally:
            heartbeat_stop.set()
            heartbeat_thread.join(timeout=2)
        return True

    def _heartbeat_loop(self, claim: QueueClaim, stop_event: Event) -> None:
        interval = max(0.5, self.settings.ingestion_lease_seconds / 3)
        while not stop_event.wait(interval):
            if not self.queue.heartbeat(claim):
                logger.warning("ingestion_heartbeat_lost", extra={"job_id": claim.job_id})
                return

    def _extract(self, claim: QueueClaim) -> ExtractionResult:
        session: Session = self.session_factory()
        try:
            version = session.get(DocumentVersion, claim.document_version_id)
            if version is None:
                raise FileNotFoundError("La version documentaire demandée est introuvable.")
            filename = version.filename
            content = self.storage.download_bytes(version.storage_key)
        finally:
            session.close()
        suffix = Path(filename).suffix or ".bin"
        temporary: str | None = None
        try:
            with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as handle:
                handle.write(content)
                temporary = handle.name
            config = {
                key: value
                for key, value in claim.extraction_config.items()
                if key in {"extraction_engine", "extraction_device", "extraction_timeout_seconds"}
            }
            settings = self.settings.model_copy(update=config) if config else self.settings
            factory = self.extractor_factory
            extractor = factory(settings) if callable(factory) else factory
            return extractor.extract(Path(temporary))
        finally:
            if temporary:
                try:
                    Path(temporary).unlink()
                except FileNotFoundError:
                    pass

    def _publish(self, claim: QueueClaim, result: ExtractionResult) -> None:
        payload = result.model_dump(mode="json")
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
        digest = hashlib.sha256(encoded).hexdigest()
        key = f"{self.settings.ingestion_artifact_prefix.rstrip('/')}/{claim.document_version_id}/{digest}.json"
        stored = self.storage.upload_bytes(encoded, key, "application/json")
        session: Session = self.session_factory()
        try:
            job = session.scalar(
                select(IngestionJob)
                .where(
                    IngestionJob.id == claim.job_id,
                    IngestionJob.status == "running",
                    IngestionJob.lease_owner == claim.worker_id,
                    IngestionJob.lease_token == claim.lease_token,
                    IngestionJob.lease_expires_at >= now_utc(),
                )
                .with_for_update()
            )
            if job is None:
                raise StaleLeaseError("Lease expiré avant publication du résultat.")
            if job.cancel_requested:
                job.status = "cancelled"
                job.completed_at = now_utc()
                job.dedupe_key = None
                job.lease_owner = None
                job.lease_token = None
                job.lease_expires_at = None
                attempt = session.get(IngestionAttempt, claim.attempt_id)
                if attempt:
                    attempt.status = "cancelled"
                    attempt.finished_at = now_utc()
                session.commit()
                raise StaleLeaseError("Annulation demandée avant publication du résultat.")
            run = ExtractionRun(
                job_id=job.id,
                attempt_id=claim.attempt_id,
                document_version_id=claim.document_version_id,
                engine=result.engine,
                status="completed_with_warnings" if result.warnings else "completed",
                engine_version=result.provenance.engine_version,
                model_versions=result.provenance.model_versions,
                extraction_config=claim.extraction_config,
                warnings=result.warnings,
                result_sha256=digest,
                artifact_published=True,
                completed_at=now_utc(),
                published_at=now_utc(),
            )
            session.add(run)
            session.flush()
            self._add_fragments(session, run.id, claim.document_version_id, result)
            session.add(
                ExtractionArtifact(
                    extraction_run_id=run.id,
                    document_version_id=claim.document_version_id,
                    artifact_type="normalized_json",
                    storage_key=stored.key,
                    sha256=stored.sha256,
                    size_bytes=stored.size,
                    content_type=stored.content_type,
                )
            )
            job.status = "completed_with_warnings" if result.warnings else "completed"
            job.completed_at = now_utc()
            job.dedupe_key = None
            job.lease_owner = None
            job.lease_token = None
            job.lease_expires_at = None
            job.heartbeat_at = None
            attempt = session.get(IngestionAttempt, claim.attempt_id)
            if attempt:
                attempt.status = job.status
                attempt.finished_at = now_utc()
            session.commit()
        except Exception as exc:
            session.rollback()
            try:
                self.storage.delete(stored.key)
            except Exception:
                logger.exception("ingestion_artifact_compensation_failed", extra={"job_id": claim.job_id})
            if isinstance(exc, StaleLeaseError):
                raise
            raise
        finally:
            session.close()

    @staticmethod
    def _add_fragments(session: Session, run_id: str, version_id: str, result: ExtractionResult) -> None:
        index = 0
        ordinal_base = int(hashlib.sha256(run_id.encode()).hexdigest()[:8], 16) % 2_000_000_000

        def add(fragment_type: str, text: str | None, page_number: int | None, bbox, payload, provenance):
            nonlocal index
            raw = json.dumps(
                {"type": fragment_type, "text": text, "page": page_number, "payload": payload},
                sort_keys=True,
                default=str,
            ).encode()
            session.add(
                DocumentFragment(
                    extraction_run_id=run_id,
                    document_version_id=version_id,
                    ordinal=ordinal_base + index,
                    content=text or "",
                    source_metadata=provenance or {},
                    fragment_index=index,
                    fragment_type=fragment_type,
                    text=text,
                    page_number=page_number,
                    bounding_box=bbox,
                    payload=payload or {},
                    provenance=provenance or {},
                    content_hash=hashlib.sha256(raw).hexdigest(),
                )
            )
            index += 1

        for page in result.pages:
            if page.text:
                add("page", page.text, page.number, None, {}, {"page_number": page.number})
            for block in page.blocks:
                add(
                    "text",
                    block.text,
                    block.page_number or page.number,
                    block.bbox.model_dump(mode="json") if block.bbox else None,
                    {"kind": block.kind, "level": block.level},
                    {"page_number": block.page_number or page.number},
                )
        for table in result.tables:
            add(
                "table",
                "\n".join(" | ".join(row) for row in table.rows),
                table.page_number,
                table.bbox.model_dump(mode="json") if table.bbox else None,
                table.model_dump(mode="json"),
                {"page_number": table.page_number},
            )
        for image in result.images:
            add(
                "image",
                None,
                image.page_number,
                image.bbox.model_dump(mode="json") if image.bbox else None,
                image.model_dump(mode="json"),
                {"page_number": image.page_number},
            )
        if index == 0 and result.full_text:
            add("document", result.full_text, None, None, {}, {})

    def _record_failure(self, claim: QueueClaim, exc: Exception) -> None:
        session: Session = self.session_factory()
        try:
            job = session.scalar(
                select(IngestionJob)
                .where(
                    IngestionJob.id == claim.job_id,
                    IngestionJob.status == "running",
                    IngestionJob.lease_owner == claim.worker_id,
                    IngestionJob.lease_token == claim.lease_token,
                    IngestionJob.lease_expires_at >= now_utc(),
                )
                .with_for_update()
            )
            if job is None:
                session.rollback()
                return
            attempt = session.get(IngestionAttempt, claim.attempt_id)
            message = str(exc)[:2000]
            permanent = isinstance(exc, (ExtractionError, ExtractorUnavailableError, FileNotFoundError, ValueError))
            if job.cancel_requested:
                job.status = "cancelled"
                if attempt:
                    attempt.status = "cancelled"
            elif permanent or job.attempts >= job.max_attempts:
                job.status = "failed"
                job.dedupe_key = None
                job.error_type = type(exc).__name__
                job.error_message = message
                if attempt:
                    attempt.status = "failed"
            else:
                delay = self.settings.ingestion_retry_backoff_seconds * (2 ** max(job.attempts - 1, 0))
                retry_at = now_utc() + timedelta(seconds=delay)
                job.status = "retry_scheduled"
                job.retry_at = retry_at
                job.available_at = retry_at
                job.error_type = type(exc).__name__
                job.error_message = message
                if attempt:
                    attempt.status = "retry_scheduled"
            if attempt:
                attempt.error_type = type(exc).__name__
                attempt.error_message = message
                attempt.finished_at = now_utc()
            job.completed_at = now_utc() if job.status in {"failed", "cancelled"} else None
            job.lease_owner = None
            job.lease_token = None
            job.lease_expires_at = None
            job.heartbeat_at = None
            session.commit()
        except Exception:
            session.rollback()
            logger.exception("ingestion_failure_persistence_failed", extra={"job_id": claim.job_id})
        finally:
            session.close()

    def run_forever(self, stop_event: Event | None = None) -> None:
        stop_event = stop_event or Event()
        concurrency = self.settings.ingestion_worker_concurrency
        if concurrency == 1:
            while not stop_event.is_set():
                processed = self.run_once()
                if not processed:
                    stop_event.wait(self.settings.ingestion_poll_interval_seconds)
            return
        with ThreadPoolExecutor(max_workers=concurrency, thread_name_prefix="digiflow-ingestion") as executor:
            while not stop_event.is_set():
                futures = [executor.submit(self.run_once) for _ in range(concurrency)]
                processed = any(future.result() for future in futures)
                if not processed:
                    stop_event.wait(self.settings.ingestion_poll_interval_seconds)
