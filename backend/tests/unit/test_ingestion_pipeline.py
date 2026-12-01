from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.ai.extraction.protocol import ExtractionError
from app.ai.extraction.schemas import (
    ExtractionMetadata,
    ExtractionProvenance,
    ExtractionResult,
    ExtractionStatus,
    PageResult,
    SourceInfo,
    TextBlock,
)
from app.modules.documents.models import Document, DocumentBase, DocumentVersion
from app.modules.ingestion.models import (
    DocumentFragment,
    ExtractionArtifact,
    ExtractionRun,
    IngestionBase,
    IngestionJob,
)
from app.modules.ingestion.queue import PostgresJobQueue
from app.modules.ingestion.schemas import IngestionEnqueue
from app.modules.ingestion.service import IngestionService
from app.modules.ingestion.worker import IngestionWorker, StaleLeaseError
from app.modules.manufacturers.models import Manufacturer  # noqa: F401
from config import Settings


class MemoryStorage:
    def __init__(self):
        self.objects: dict[str, bytes] = {}
        self.fail_upload = False

    def upload_bytes(self, data, key, content_type=None):
        if self.fail_upload:
            raise RuntimeError("MinIO unavailable")
        self.objects[key] = data
        from app.infrastructure.storage.minio_adapter import StoredObject

        return StoredObject(key, len(data), hashlib.sha256(data).hexdigest(), content_type)

    def download_bytes(self, key):
        return self.objects[key]

    def delete(self, key):
        self.objects.pop(key, None)


class FakeExtractor:
    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error

    def extract(self, path):
        if self.error:
            raise self.error
        return self.result


@pytest.fixture
def ingestion_context():
    engine = create_engine("sqlite:///:memory:")
    DocumentBase.metadata.create_all(engine)
    IngestionBase.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    db = factory()
    document = Document(logical_key="fixture")
    db.add(document)
    db.flush()
    version = DocumentVersion(
        document_id=document.id,
        version=1,
        sha256=hashlib.sha256(b"%PDF fixture").hexdigest(),
        filename="fixture.pdf",
        mime_type="application/pdf",
        size_bytes=12,
        storage_key="documents/fixture.pdf",
    )
    db.add(version)
    db.commit()
    storage = MemoryStorage()
    storage.objects[version.storage_key] = b"%PDF fixture"
    settings = Settings(
        database_url="sqlite:///:memory:",
        minio_access_key="test",
        minio_secret_key="test",
        ingestion_lease_seconds=60,
        ingestion_retry_backoff_seconds=0,
        ingestion_max_attempts=2,
        ingestion_artifact_prefix="test-artifacts/",
    )
    result = ExtractionResult(
        engine="fake",
        status=ExtractionStatus.COMPLETED,
        source=SourceInfo(filename="fixture.pdf", media_type="application/pdf", sha256="a" * 64, size_bytes=12),
        metadata=ExtractionMetadata(page_count=1),
        full_text="Synthetic extraction",
        pages=[PageResult(number=1, text="Synthetic extraction", blocks=[TextBlock(text="Synthetic extraction")])],
        provenance=ExtractionProvenance(engine="fake", engine_version="1", device_requested="cpu", device_used="cpu"),
    )
    yield factory, db, version, storage, settings, result
    db.close()
    engine.dispose()


def test_enqueue_is_idempotent_and_force_reprocess_is_explicit(ingestion_context):
    factory, db, version, _, settings, _ = ingestion_context
    service = IngestionService(db, settings=settings)
    request = IngestionEnqueue(document_version_id=version.id, extraction_config={"extraction_device": "cpu"})
    first, created = service.enqueue(request)
    second, created_again = service.enqueue(request)
    assert created is True
    assert created_again is False
    assert second.id == first.id
    forced, forced_created = service.enqueue(request.model_copy(update={"force_reprocess": True}))
    assert forced_created is True
    assert forced.id != first.id
    assert db.query(IngestionJob).count() == 2


def test_worker_persists_normalized_result_fragments_and_artifact(ingestion_context):
    factory, db, version, storage, settings, result = ingestion_context
    service = IngestionService(db, settings=settings)
    job, _ = service.enqueue(IngestionEnqueue(document_version_id=version.id))
    worker = IngestionWorker(
        factory,
        storage=storage,
        extractor_factory=lambda _settings: FakeExtractor(result=result),
        settings=settings,
        worker_id="unit-worker",
    )
    assert worker.run_once() is True
    db.expire_all()
    persisted = db.get(IngestionJob, job.id)
    assert persisted.status == "completed"
    run = db.scalar(select(ExtractionRun).where(ExtractionRun.job_id == job.id))
    assert run is not None and run.artifact_published is True
    assert db.query(DocumentFragment).filter_by(extraction_run_id=run.id).count() == 2
    artifact = db.scalar(select(ExtractionArtifact).where(ExtractionArtifact.extraction_run_id == run.id))
    assert artifact is not None and artifact.storage_key in storage.objects
    assert db.get(DocumentVersion, version.id).storage_key == "documents/fixture.pdf"


def test_transient_failure_retries_then_completes(ingestion_context):
    factory, db, version, storage, settings, result = ingestion_context
    job, _ = IngestionService(db, settings=settings).enqueue(IngestionEnqueue(document_version_id=version.id))
    calls = {"count": 0}

    def fake_factory(_settings):
        calls["count"] += 1
        return FakeExtractor(error=RuntimeError("temporary")) if calls["count"] == 1 else FakeExtractor(result=result)

    worker = IngestionWorker(factory, storage=storage, extractor_factory=fake_factory, settings=settings)
    worker.run_once()
    db.expire_all()
    assert db.get(IngestionJob, job.id).status == "retry_scheduled"
    db.query(IngestionJob).filter_by(id=job.id).update(
        {"available_at": datetime.now(timezone.utc) - timedelta(seconds=1)}
    )
    db.commit()
    worker.run_once()
    db.expire_all()
    assert db.get(IngestionJob, job.id).status == "completed"
    assert calls["count"] == 2


def test_permanent_extraction_error_fails_without_deleting_original(ingestion_context):
    factory, db, version, storage, settings, _ = ingestion_context
    job, _ = IngestionService(db, settings=settings).enqueue(IngestionEnqueue(document_version_id=version.id))
    worker = IngestionWorker(
        factory,
        storage=storage,
        extractor_factory=lambda _settings: FakeExtractor(error=ExtractionError("invalid PDF")),
        settings=settings,
    )
    worker.run_once()
    db.expire_all()
    persisted = db.get(IngestionJob, job.id)
    assert persisted.status == "failed"
    assert storage.objects["documents/fixture.pdf"] == b"%PDF fixture"


def test_expired_lease_reclaims_and_old_worker_cannot_publish(ingestion_context):
    factory, db, version, storage, settings, result = ingestion_context
    job, _ = IngestionService(db, settings=settings).enqueue(IngestionEnqueue(document_version_id=version.id))
    first = PostgresJobQueue(factory, settings).claim("worker-a")
    assert first is not None
    db.query(IngestionJob).filter_by(id=job.id).update(
        {"lease_expires_at": datetime.now(timezone.utc) - timedelta(seconds=1)}
    )
    db.commit()
    second = PostgresJobQueue(factory, settings).claim("worker-b")
    assert second is not None and second.lease_token != first.lease_token
    worker = IngestionWorker(factory, storage=storage, settings=settings)
    with pytest.raises(StaleLeaseError):
        worker._publish(first, result)
    assert not any(key.startswith("test-artifacts/") for key in storage.objects)


def test_queue_heartbeat_and_cancel_paths(ingestion_context):
    factory, db, version, _, settings, _ = ingestion_context
    service = IngestionService(db, settings=settings)
    queued, _ = service.enqueue(IngestionEnqueue(document_version_id=version.id))
    cancelled = service.cancel(queued.id)
    assert cancelled.status == "cancelled"
    assert PostgresJobQueue(factory, settings).claim("worker") is None

    running, _ = service.enqueue(IngestionEnqueue(document_version_id=version.id, force_reprocess=True))
    queue = PostgresJobQueue(factory, settings)
    claim = queue.claim("worker")
    assert claim is not None
    assert queue.heartbeat(claim) is True
    running_cancelled = service.cancel(running.id)
    assert running_cancelled.cancel_requested is True
    assert queue.heartbeat(claim) is True


def test_running_cancellation_prevents_publication(ingestion_context):
    factory, db, version, storage, settings, result = ingestion_context
    service = IngestionService(db, settings=settings)
    job, _ = service.enqueue(IngestionEnqueue(document_version_id=version.id))
    claim = PostgresJobQueue(factory, settings).claim("worker")
    assert claim is not None
    service.cancel(job.id)
    worker = IngestionWorker(factory, storage=storage, settings=settings)
    with pytest.raises(StaleLeaseError):
        worker._publish(claim, result)
    db.expire_all()
    assert db.get(IngestionJob, job.id).status == "cancelled"
    assert not any(key.startswith("test-artifacts/") for key in storage.objects)


def test_heartbeat_loop_stops_when_lease_is_lost(ingestion_context):
    factory, db, version, storage, settings, _ = ingestion_context
    _job, _ = IngestionService(db, settings=settings).enqueue(IngestionEnqueue(document_version_id=version.id))
    claim = PostgresJobQueue(factory, settings).claim("worker")
    assert claim is not None

    class TickEvent:
        def __init__(self):
            self.calls = 0

        def wait(self, _timeout):
            self.calls += 1
            return self.calls > 1

    worker = IngestionWorker(factory, storage=storage, settings=settings)
    worker.queue.heartbeat = lambda _claim: False
    worker._heartbeat_loop(claim, TickEvent())


def test_service_lists_retries_and_exposes_result_children(ingestion_context):
    factory, db, version, storage, settings, result = ingestion_context
    service = IngestionService(db, settings=settings)
    job, _ = service.enqueue(IngestionEnqueue(document_version_id=version.id))
    worker = IngestionWorker(
        factory,
        storage=storage,
        extractor_factory=lambda _settings: FakeExtractor(error=ExtractionError("permanent")),
        settings=settings,
    )
    worker.run_once()
    assert service.list(10, 0, status="failed")[1] == 1
    retried = service.retry(job.id)
    assert retried.status == "queued"
    assert service.cancel(job.id).status == "cancelled"

    completed, _ = service.enqueue(IngestionEnqueue(document_version_id=version.id, force_reprocess=True))
    IngestionWorker(
        factory,
        storage=storage,
        extractor_factory=lambda _settings: FakeExtractor(result=result),
        settings=settings,
    ).run_once()
    assert service.run(completed.id).status == "completed"
    assert service.fragments(completed.id)
    assert service.artifacts(completed.id)


def test_minio_failure_is_retryable_and_warning_results_are_published(ingestion_context):
    factory, db, version, storage, settings, result = ingestion_context
    job, _ = IngestionService(db, settings=settings).enqueue(IngestionEnqueue(document_version_id=version.id))
    storage.fail_upload = True
    worker = IngestionWorker(
        factory,
        storage=storage,
        extractor_factory=lambda _settings: FakeExtractor(result=result),
        settings=settings,
    )
    worker.run_once()
    db.expire_all()
    assert db.get(IngestionJob, job.id).status == "retry_scheduled"
    storage.fail_upload = False
    db.query(IngestionJob).filter_by(id=job.id).update(
        {"available_at": datetime.now(timezone.utc) - timedelta(seconds=1)}
    )
    db.commit()
    warning_result = result.model_copy(update={"warnings": ["synthetic warning"]})
    worker = IngestionWorker(
        factory,
        storage=storage,
        extractor_factory=lambda _settings: FakeExtractor(result=warning_result),
        settings=settings,
    )
    worker.run_once()
    db.expire_all()
    assert db.get(IngestionJob, job.id).status == "completed_with_warnings"


def test_sql_publication_failure_compensates_minio_artifact(ingestion_context):
    factory, db, version, storage, settings, result = ingestion_context
    service = IngestionService(db, settings=settings)
    job, _ = service.enqueue(IngestionEnqueue(document_version_id=version.id))
    claim = PostgresJobQueue(factory, settings).claim("worker")
    assert claim is not None

    def failing_factory():
        session = factory()
        session.commit = lambda: (_ for _ in ()).throw(RuntimeError("SQL unavailable"))
        return session

    worker = IngestionWorker(failing_factory, storage=storage, settings=settings)
    with pytest.raises(RuntimeError, match="SQL unavailable"):
        worker._publish(claim, result)
    assert not any(key.startswith("test-artifacts/") for key in storage.objects)
