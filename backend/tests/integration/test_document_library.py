from __future__ import annotations

import hashlib
import os
from uuid import uuid4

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
    # Force every settings consumer in this process onto the isolated resources.
    os.environ["DATABASE_URL"] = url
    os.environ["MINIO_BUCKET"] = bucket
    from app.core.database import reset_database_cache
    from config import reset_settings

    reset_settings()
    reset_database_cache()


def test_document_library_rest_lifecycle():
    _isolated()
    from app.core.database import get_db
    from app.infrastructure.storage.minio_adapter import MinioStorage
    from app.main import create_app
    from app.modules.documents.models import AuditEvent, Document, DocumentVersion

    app = create_app()
    client = TestClient(app)
    content = b"%PDF integration library " + uuid4().hex.encode()
    filename = f"integration-{uuid4().hex}.pdf"
    response = client.post(
        "/api/v1/documents",
        files={"file": (filename, content, "application/pdf")},
        data={"category": "TENDER_DOCUMENT", "domains": "NETWORKING", "title": "Integration"},
    )
    assert response.status_code == 201
    document = response.json()
    document_id = document["id"]
    version = document["current_version"]
    assert version["sha256"] == hashlib.sha256(content).hexdigest()

    assert client.get(f"/api/v1/documents/{document_id}").status_code == 200
    listing = client.get("/api/v1/documents", params={"category": "TENDER_DOCUMENT", "search": filename[:-4]})
    assert listing.status_code == 200 and listing.json()["total"] >= 1
    paged = client.get("/api/v1/documents", params={"limit": 1, "offset": 0, "domain": "NETWORKING"})
    assert paged.status_code == 200 and paged.json()["total"] >= 1 and len(paged.json()["items"]) == 1
    downloaded = client.get(f"/api/v1/documents/{document_id}/download")
    assert downloaded.content == content

    duplicate = client.post("/api/v1/documents", files={"file": (filename, content, "application/pdf")})
    assert duplicate.status_code == 409
    assert client.patch(f"/api/v1/documents/{document_id}", json={"title": "Updated"}).status_code == 200

    second = content + b" second version"
    created_version = client.post(
        f"/api/v1/documents/{document_id}/versions",
        files={"file": (filename, second, "application/pdf")},
    )
    assert created_version.status_code == 201
    versions = client.get(f"/api/v1/documents/{document_id}/versions").json()
    assert len(versions) == 2
    old = client.get(f"/api/v1/documents/{document_id}/versions/{versions[0]['id']}/download")
    assert old.status_code == 200

    archived = client.post(f"/api/v1/documents/{document_id}/archive")
    assert archived.status_code == 200
    assert client.get("/api/v1/documents", params={"search": filename[:-4]}).json()["total"] == 0
    assert client.get("/api/v1/documents", params={"status": "archived", "search": filename[:-4]}).json()["total"] >= 1

    db = next(get_db())
    try:
        events = db.query(AuditEvent).filter_by(aggregate_id=document_id).all()
        assert {event.event_type for event in events} >= {
            "DOCUMENT_CREATED",
            "DOCUMENT_VERSION_CREATED",
            "DOCUMENT_METADATA_UPDATED",
            "DOCUMENT_ARCHIVED",
        }
    finally:
        db.query(AuditEvent).filter_by(aggregate_id=document_id).delete(synchronize_session=False)
        db.query(DocumentVersion).filter_by(document_id=document_id).delete(synchronize_session=False)
        db.query(Document).filter_by(id=document_id).delete(synchronize_session=False)
        db.commit()
        db.close()
    storage = MinioStorage()
    for item in versions:
        storage.delete(item["storage_key"])
