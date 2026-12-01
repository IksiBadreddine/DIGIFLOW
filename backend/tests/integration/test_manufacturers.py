from __future__ import annotations

import hashlib
import os
from concurrent.futures import ThreadPoolExecutor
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
    os.environ["DATABASE_URL"] = url
    os.environ["MINIO_BUCKET"] = bucket
    from app.core.database import reset_database_cache
    from config import reset_settings

    reset_settings()
    reset_database_cache()


def test_manufacturers_rest_and_document_association():
    _isolated()
    from app.core.database import get_db
    from app.infrastructure.storage.minio_adapter import MinioStorage
    from app.main import create_app
    from app.modules.documents.models import AuditEvent, Document, DocumentVersion
    from app.modules.manufacturers.models import Manufacturer, ManufacturerAlias

    client = TestClient(create_app())
    suffix = uuid4().hex
    name = f"Integration Vendor {suffix}"
    created = client.post(
        "/api/v1/manufacturers",
        json={
            "name": f"  {name.upper()}  ",
            "description": "isolated integration manufacturer",
            "website_url": "https://vendor.example.test",
            "country": "France",
            "domains": ["NETWORKING", "DATA_CENTER"],
            "aliases": [f"IV-{suffix}"],
        },
    )
    assert created.status_code == 201
    manufacturer = created.json()
    manufacturer_id = manufacturer["id"]
    assert manufacturer["normalized_name"] == name.casefold()

    assert client.get(f"/api/v1/manufacturers/{manufacturer_id}").status_code == 200
    duplicate = client.post("/api/v1/manufacturers", json={"name": name, "aliases": []})
    assert duplicate.status_code == 409
    alias_collision = client.post(
        "/api/v1/manufacturers", json={"name": f"Other {suffix}", "aliases": [f"iv-{suffix}"]}
    )
    assert alias_collision.status_code == 409

    listing = client.get(
        "/api/v1/manufacturers",
        params={"search": suffix, "domain": "NETWORKING", "limit": 1, "offset": 0},
    )
    assert listing.status_code == 200
    assert listing.json()["total"] == 1 and len(listing.json()["items"]) == 1

    updated = client.patch(
        f"/api/v1/manufacturers/{manufacturer_id}",
        json={"name": f"{name} Group", "aliases": [f"IVG-{suffix}"]},
    )
    assert updated.status_code == 200
    assert updated.json()["aliases"] == [f"IVG-{suffix}"]

    content = b"%PDF manufacturer association " + suffix.encode()
    filename = f"manufacturer-{suffix}.pdf"
    document_response = client.post(
        "/api/v1/documents",
        files={"file": (filename, content, "application/pdf")},
        data={"manufacturer_id": manufacturer_id, "domains": "NETWORKING"},
    )
    assert document_response.status_code == 201
    document = document_response.json()
    assert document["manufacturer_id"] == manufacturer_id
    assert document["current_version"]["sha256"] == hashlib.sha256(content).hexdigest()

    associated = client.get(f"/api/v1/manufacturers/{manufacturer_id}/documents")
    assert associated.status_code == 200
    assert associated.json()["total"] == 1
    assert associated.json()["items"][0]["id"] == document["id"]

    archived = client.post(f"/api/v1/manufacturers/{manufacturer_id}/archive")
    assert archived.status_code == 200
    assert archived.json()["status"] == "archived"
    assert client.get("/api/v1/manufacturers", params={"search": suffix}).json()["total"] == 0
    assert client.get("/api/v1/manufacturers", params={"search": suffix, "status": "archived"}).json()["total"] == 1

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(
            pool.map(
                lambda index: client.post(
                    "/api/v1/manufacturers",
                    json={"name": f"Concurrent {suffix}", "aliases": [f"c-{suffix}-{index}"]},
                ),
                (1, 2),
            )
        )
    assert sorted(response.status_code for response in responses) == [201, 409]
    concurrent_ids = [response.json()["id"] for response in responses if response.status_code == 201]

    db = next(get_db())
    try:
        events = db.query(AuditEvent).filter_by(aggregate_id=manufacturer_id).all()
        assert {event.event_type for event in events} >= {
            "MANUFACTURER_CREATED",
            "MANUFACTURER_UPDATED",
            "MANUFACTURER_ARCHIVED",
        }
        storage_key = document["current_version"]["storage_key"]
        db.query(AuditEvent).filter(AuditEvent.aggregate_id.in_([manufacturer_id, document["id"]])).delete(
            synchronize_session=False
        )
        db.query(DocumentVersion).filter_by(document_id=document["id"]).delete(synchronize_session=False)
        db.query(Document).filter_by(id=document["id"]).delete(synchronize_session=False)
        db.query(ManufacturerAlias).filter_by(manufacturer_id=manufacturer_id).delete(synchronize_session=False)
        db.query(Manufacturer).filter_by(id=manufacturer_id).delete(synchronize_session=False)
        if concurrent_ids:
            db.query(AuditEvent).filter(AuditEvent.aggregate_id.in_(concurrent_ids)).delete(synchronize_session=False)
            db.query(ManufacturerAlias).filter(ManufacturerAlias.manufacturer_id.in_(concurrent_ids)).delete(
                synchronize_session=False
            )
            db.query(Manufacturer).filter(Manufacturer.id.in_(concurrent_ids)).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()
    MinioStorage().delete(storage_key)
