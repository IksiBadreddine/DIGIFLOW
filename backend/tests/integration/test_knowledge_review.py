from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

pytestmark = pytest.mark.integration


def test_real_ingestion_candidates_review_and_publish_on_isolated_resources():
    if os.getenv("DIGIFLOW_INTEGRATION") != "1":
        pytest.skip("integration tests are opt-in")
    database_url = os.getenv("TEST_DATABASE_URL", "")
    bucket = os.getenv("MINIO_TEST_BUCKET", "")
    if not database_url.endswith("/digiflow_test") or not bucket.startswith("digiflow-test-"):
        pytest.fail("integration test isolation guard failed")

    os.environ["DATABASE_URL"] = database_url
    os.environ["MINIO_BUCKET"] = bucket
    from config import reset_settings

    reset_settings()
    from app.ai.knowledge_extraction.context import from_orm_fragments
    from app.ai.knowledge_extraction.service import KnowledgeExtractionService
    from app.core.database import get_db, get_session_factory, reset_database_cache
    from app.infrastructure.storage.minio_adapter import MinioStorage
    from app.main import create_app
    from app.modules.documents.models import Document, DocumentVersion
    from app.modules.ingestion.models import DocumentFragment, ExtractionArtifact, ExtractionRun, IngestionJob
    from app.modules.ingestion.worker import IngestionWorker
    from app.modules.knowledge_review.models import KnowledgeCandidate, KnowledgeExtractionRun
    from app.modules.knowledge_review.service import KnowledgeReviewService
    from app.modules.products.models import AttributeDefinition, Product, ProductCategory

    reset_database_cache()
    fixture = (
        Path(__file__).resolve().parents[3] / "experiments/document_extraction/corpus/generated/03_datasheet_table.pdf"
    )
    storage = MinioStorage()
    storage.ensure_bucket()
    client = TestClient(create_app())
    upload = client.post(
        "/api/v1/documents",
        files={"file": ("knowledge-review-synthetic.pdf", fixture.read_bytes(), "application/pdf")},
    )
    assert upload.status_code == 201, upload.text
    document_id = upload.json()["id"]
    version_id = upload.json()["current_version"]["id"]
    version_key = upload.json()["current_version"]["storage_key"]
    db = next(get_db())
    job_ids: list[str] = []
    try:
        queued = client.post("/api/v1/ingestion/jobs", json={"document_version_id": version_id})
        assert queued.status_code == 202, queued.text
        job_ids.append(queued.json()["id"])
        worker = IngestionWorker(get_session_factory(), storage=storage, worker_id="knowledge-review-integration")
        assert worker.run_once() is True
        fragments = db.scalars(select(DocumentFragment).where(DocumentFragment.document_version_id == version_id)).all()
        runs = db.scalars(select(ExtractionRun).where(ExtractionRun.document_version_id == version_id)).all()
        assert fragments and runs
        context = from_orm_fragments(fragments, document_id)
        result = KnowledgeExtractionService().extract(context)
        assert result.candidates

        review = KnowledgeReviewService(db)
        persisted = review.trigger_from_ingestion(
            version_id,
            runs[-1].id,
            idempotency_key=f"integration-knowledge-review:{version_id}",
        )
        assert persisted.candidate_count == len(result.candidates)
        candidate = db.scalar(
            select(KnowledgeCandidate)
            .where(KnowledgeCandidate.run_id == persisted.id)
            .order_by(KnowledgeCandidate.created_at)
        )
        assert candidate.source_fragment_id in {fragment.id for fragment in fragments}
        assert candidate.document_version_id == version_id

        category = ProductCategory(code="switch", name="Switch", domains=["ICT"], status="active")
        db.add(category)
        db.flush()
        db.add(
            AttributeDefinition(
                category_id=category.id, code="capacity", label="Capacity", value_type="integer", unit="W"
            )
        )
        db.commit()
        corrected = review.correct(
            candidate.id,
            {
                "manufacturer_name": "Synthetic Integration Manufacturer",
                "product_reference": "SYN-REV-001",
                "product_name": "Synthetic Integration Product",
                "category_name": "switch",
                "category_id": category.id,
                "attribute_original": "capacity",
                "attribute_normalized": "capacity",
                "value_normalized": 100,
                "unit_normalized": "W",
            },
            expected_revision=1,
            reason="Human correction for integration demonstration",
            changed_by="integration-reviewer",
        )
        assert corrected.status == "needs_correction"
        review.decide(candidate.id, "pending_review", reason="ready for validation")
        review.decide(candidate.id, "approved", decided_by="integration-reviewer")
        publication = review.publish(candidate.id)
        duplicate = review.publish(candidate.id)
        assert publication.id == duplicate.id
        assert db.scalar(select(Product).where(Product.id == publication.target_id)) is not None
        history = review.history(candidate.id)
        assert len(history.revisions) >= 2
        assert any(item["decision"] == "publish" for item in history.decisions)
        assert (
            review.create_run(result, idempotency_key=f"integration-knowledge-review:{version_id}").id == persisted.id
        )
    finally:
        db.rollback()
        knowledge_runs = db.scalars(
            select(KnowledgeExtractionRun).where(KnowledgeExtractionRun.document_version_id == version_id)
        ).all()
        for run in knowledge_runs:
            db.delete(run)
        db.flush()
        # Only remove the product created by this test; no historical rows are touched.
        db.query(Product).filter(Product.reference == "SYN-REV-001").delete(synchronize_session=False)
        db.query(AttributeDefinition).filter(AttributeDefinition.code == "capacity").delete(synchronize_session=False)
        db.query(ProductCategory).filter(ProductCategory.code == "switch").delete(synchronize_session=False)
        runs = db.scalars(select(ExtractionRun).where(ExtractionRun.document_version_id == version_id)).all()
        run_ids = [run.id for run in runs]
        if run_ids:
            db.query(DocumentFragment).filter(DocumentFragment.extraction_run_id.in_(run_ids)).delete(
                synchronize_session=False
            )
            db.query(ExtractionArtifact).filter(ExtractionArtifact.extraction_run_id.in_(run_ids)).delete(
                synchronize_session=False
            )
            db.query(ExtractionRun).filter(ExtractionRun.id.in_(run_ids)).delete(synchronize_session=False)
        if job_ids:
            db.query(IngestionJob).filter(IngestionJob.id.in_(job_ids)).delete(synchronize_session=False)
        db.query(DocumentVersion).filter_by(id=version_id).delete(synchronize_session=False)
        db.query(Document).filter_by(id=document_id).delete(synchronize_session=False)
        db.commit()
        db.close()
        storage.delete(version_key)
