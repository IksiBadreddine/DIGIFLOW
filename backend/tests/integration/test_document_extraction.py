from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.integration


def _isolated():
    if os.getenv("DIGIFLOW_INTEGRATION") != "1":
        pytest.skip("integration tests are opt-in")
    url = os.getenv("TEST_DATABASE_URL", "")
    bucket = os.getenv("MINIO_TEST_BUCKET", "")
    if not url.endswith("/digiflow_test") or not bucket.startswith("digiflow-test-"):
        pytest.fail("integration test isolation guard failed")
    os.environ["DATABASE_URL"] = url
    os.environ["MINIO_BUCKET"] = bucket
    from app.core.database import reset_database_cache
    from config import reset_settings

    reset_settings()
    reset_database_cache()


def test_extract_downloaded_document_from_isolated_library():
    _isolated()
    from app.core.database import get_db
    from app.infrastructure.storage.minio_adapter import MinioStorage
    from app.main import create_app
    from app.modules.documents.models import Document, DocumentVersion

    fixture = (
        Path(__file__).resolve().parents[3] / "experiments/document_extraction/corpus/generated/03_datasheet_table.pdf"
    )
    client = TestClient(create_app())
    filename = "extraction-engine-integration.pdf"
    document_id = None
    keys: list[str] = []
    try:
        upload = client.post(
            "/api/v1/documents",
            files={"file": (filename, fixture.read_bytes(), "application/pdf")},
        )
        assert upload.status_code == 201
        document_id = upload.json()["id"]
        downloaded = client.get(f"/api/v1/documents/{document_id}/download")
        assert downloaded.status_code == 200
        extracted = client.post(
            "/api/v1/documents/extract",
            files={"file": (filename, downloaded.content, "application/pdf")},
        )
        assert extracted.status_code == 200
        payload = extracted.json()["extraction"]
        assert payload["engine"] == "docling"
        assert payload["status"] == "completed"
        assert payload["tables"][0]["rows"][0][0] == "TAB-001"

        db = next(get_db())
        try:
            versions = db.query(DocumentVersion).filter_by(document_id=document_id).all()
            keys = [version.storage_key for version in versions]
        finally:
            db.close()
    finally:
        if document_id is not None:
            db = next(get_db())
            try:
                db.query(DocumentVersion).filter_by(document_id=document_id).delete(synchronize_session=False)
                db.query(Document).filter_by(id=document_id).delete(synchronize_session=False)
                db.commit()
            finally:
                db.close()
            storage = MinioStorage()
            for key in keys:
                storage.delete(key)
