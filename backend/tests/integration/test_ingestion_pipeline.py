from __future__ import annotations

import hashlib
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.integration


def _isolated():
    if os.getenv("DIGIFLOW_INTEGRATION") != "1":
        pytest.skip("integration tests are opt-in")
    database_url = os.getenv("TEST_DATABASE_URL", "")
    bucket = os.getenv("MINIO_TEST_BUCKET", "")
    if not database_url.endswith("/digiflow_test") or not bucket.startswith("digiflow-test-"):
        pytest.fail("integration test isolation guard failed")
    os.environ["DATABASE_URL"] = database_url
    os.environ["MINIO_BUCKET"] = bucket
    from app.core.database import reset_database_cache
    from config import reset_settings

    reset_settings()
    reset_database_cache()


def test_persistent_ingestion_enqueues_processes_and_persists_fragments():
    _isolated()
    from app.core.database import get_db, get_session_factory
    from app.infrastructure.storage.minio_adapter import MinioStorage
    from app.main import create_app
    from app.modules.documents.models import Document, DocumentVersion
    from app.modules.ingestion.models import DocumentFragment, ExtractionArtifact, ExtractionRun, IngestionJob
    from app.modules.ingestion.worker import IngestionWorker

    fixture = (
        Path(__file__).resolve().parents[3] / "experiments/document_extraction/corpus/generated/03_datasheet_table.pdf"
    )
    storage = MinioStorage()
    storage.ensure_bucket()
    client = TestClient(create_app())
    upload = client.post(
        "/api/v1/documents",
        files={"file": ("ingestion-synthetic.pdf", fixture.read_bytes(), "application/pdf")},
    )
    assert upload.status_code == 201
    document_id = upload.json()["id"]
    version_id = upload.json()["current_version"]["id"]
    version_key = upload.json()["current_version"]["storage_key"]
    try:
        queued = client.post("/api/v1/ingestion/jobs", json={"document_version_id": version_id})
        assert queued.status_code == 202
        job_id = queued.json()["id"]
        assert queued.json()["status"] == "queued"
        duplicate = client.post("/api/v1/ingestion/jobs", json={"document_version_id": version_id})
        assert duplicate.status_code == 202
        assert duplicate.json()["id"] == job_id

        worker = IngestionWorker(get_session_factory(), storage=storage, worker_id="integration-worker")
        assert worker.run_once() is True
        job = client.get(f"/api/v1/ingestion/jobs/{job_id}")
        assert job.status_code == 200
        assert job.json()["status"] == "completed"
        result = client.get(f"/api/v1/ingestion/jobs/{job_id}/result")
        assert result.status_code == 200
        assert result.json()["engine"] == "docling"
        fragments = client.get(f"/api/v1/ingestion/jobs/{job_id}/fragments")
        artifacts = client.get(f"/api/v1/ingestion/jobs/{job_id}/artifacts")
        assert fragments.status_code == 200 and fragments.json()
        assert artifacts.status_code == 200 and len(artifacts.json()) == 1
        artifact = artifacts.json()[0]
        artifact_bytes = storage.download_bytes(artifact["storage_key"])
        assert artifact["sha256"] == hashlib.sha256(artifact_bytes).hexdigest()
        assert storage.download_bytes(version_key) == fixture.read_bytes()
    finally:
        db = next(get_db())
        try:
            jobs = db.query(IngestionJob).filter(IngestionJob.document_version_id == version_id).all()
            job_ids = [job.id for job in jobs]
            runs = db.query(ExtractionRun).filter(ExtractionRun.job_id.in_(job_ids)).all() if job_ids else []
            run_ids = [run.id for run in runs]
            artifact_keys = (
                [
                    item.storage_key
                    for item in db.query(ExtractionArtifact)
                    .filter(ExtractionArtifact.extraction_run_id.in_(run_ids))
                    .all()
                ]
                if run_ids
                else []
            )
            db.query(DocumentFragment).filter(DocumentFragment.document_version_id == version_id).delete(
                synchronize_session=False
            )
            db.query(ExtractionArtifact).filter(ExtractionArtifact.document_version_id == version_id).delete(
                synchronize_session=False
            )
            db.query(ExtractionRun).filter(ExtractionRun.document_version_id == version_id).delete(
                synchronize_session=False
            )
            db.query(IngestionJob).filter(IngestionJob.document_version_id == version_id).delete(
                synchronize_session=False
            )
            db.query(DocumentVersion).filter_by(id=version_id).delete(synchronize_session=False)
            db.query(Document).filter_by(id=document_id).delete(synchronize_session=False)
            db.commit()
        finally:
            db.close()
        storage.delete(version_key)
        for key in artifact_keys:
            storage.delete(key)


def test_two_postgres_workers_claim_distinct_jobs():
    _isolated()
    from app.core.database import get_db, get_session_factory
    from app.modules.documents.models import Document, DocumentVersion
    from app.modules.ingestion.models import IngestionJob
    from app.modules.ingestion.queue import PostgresJobQueue
    from app.modules.ingestion.schemas import IngestionEnqueue
    from app.modules.ingestion.service import IngestionService

    token = uuid4().hex
    db = next(get_db())
    document = Document(logical_key=f"concurrent-{token}")
    db.add(document)
    db.flush()
    document_id = document.id
    versions = [
        DocumentVersion(
            document_id=document.id,
            version=index,
            sha256=hashlib.sha256(f"synthetic-{token}-{index}".encode()).hexdigest(),
            filename=f"concurrent-{token}-{index}.pdf",
            mime_type="application/pdf",
            size_bytes=12,
            storage_key=f"concurrent/{token}/{index}.pdf",
        )
        for index in (1, 2)
    ]
    db.add_all(versions)
    db.commit()
    version_ids = [version.id for version in versions]
    try:
        service = IngestionService(db)
        for version_id in version_ids:
            service.enqueue(IngestionEnqueue(document_version_id=version_id))
        db.close()
        queue = PostgresJobQueue(get_session_factory())
        with ThreadPoolExecutor(max_workers=2) as executor:
            claims = list(executor.map(lambda worker: queue.claim(worker), ("worker-a", "worker-b")))
        assert all(claims)
        assert len({claim.job_id for claim in claims}) == 2
    finally:
        cleanup = next(get_db())
        try:
            cleanup.query(IngestionJob).filter(IngestionJob.document_version_id.in_(version_ids)).delete(
                synchronize_session=False
            )
            cleanup.query(DocumentVersion).filter(DocumentVersion.id.in_(version_ids)).delete(synchronize_session=False)
            cleanup.query(Document).filter_by(id=document_id).delete(synchronize_session=False)
            cleanup.commit()
        finally:
            cleanup.close()
