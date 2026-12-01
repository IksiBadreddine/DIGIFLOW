from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.integration


def test_ingestion_fragments_feed_deterministic_knowledge_engine():
    if os.getenv("DIGIFLOW_INTEGRATION") != "1":
        pytest.skip("integration tests are opt-in")
    database_url = os.getenv("TEST_DATABASE_URL", "")
    bucket = os.getenv("MINIO_TEST_BUCKET", "")
    if not database_url.endswith("/digiflow_test") or not bucket.startswith("digiflow-test-"):
        pytest.fail("integration test isolation guard failed")
    os.environ["DATABASE_URL"] = database_url
    os.environ["MINIO_BUCKET"] = bucket
    from app.core.database import get_db, reset_database_cache
    from config import reset_settings

    reset_settings()
    reset_database_cache()
    from app.ai.knowledge_extraction.context import from_orm_fragments
    from app.ai.knowledge_extraction.service import KnowledgeExtractionService
    from app.core.database import get_session_factory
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
        "/api/v1/documents", files={"file": ("knowledge-synthetic.pdf", fixture.read_bytes(), "application/pdf")}
    )
    assert upload.status_code == 201
    document_id = upload.json()["id"]
    version_id = upload.json()["current_version"]["id"]
    version_key = upload.json()["current_version"]["storage_key"]
    try:
        queued = client.post("/api/v1/ingestion/jobs", json={"document_version_id": version_id})
        assert queued.status_code == 202
        worker = IngestionWorker(get_session_factory(), storage=storage, worker_id="knowledge-engine-integration")
        assert worker.run_once() is True
        db = next(get_db())
        fragments = db.query(DocumentFragment).filter(DocumentFragment.document_version_id == version_id).all()
        assert fragments
        context = from_orm_fragments(fragments, document_id)
        result = KnowledgeExtractionService().extract(context)
        assert result.document_id == document_id
        assert result.document_version_id == version_id
        assert result.extraction_run_id
        assert result.candidates
        assert all(
            candidate.evidence.fragment_id in {fragment.fragment_id for fragment in context}
            for candidate in result.candidates
        )
        db.close()
    finally:
        db = next(get_db())
        try:
            jobs = db.query(IngestionJob).filter(IngestionJob.document_version_id == version_id).all()
            job_ids = [job.id for job in jobs]
            runs = db.query(ExtractionRun).filter(ExtractionRun.job_id.in_(job_ids)).all() if job_ids else []
            run_ids = [run.id for run in runs]
            keys = (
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
        for key in keys:
            storage.delete(key)
