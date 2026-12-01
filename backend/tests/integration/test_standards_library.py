from __future__ import annotations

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


def test_standards_rest_editions_clauses_evidence_and_history():
    _isolated()
    from app.core.database import get_db
    from app.infrastructure.storage.minio_adapter import MinioStorage
    from app.main import create_app
    from app.modules.documents.models import AuditEvent, Document, DocumentVersion
    from app.modules.standards.models import (
        ClauseEvidence,
        ClauseReference,
        Standard,
        StandardClause,
        StandardDocument,
        StandardEdition,
    )

    MinioStorage().ensure_bucket()
    client = TestClient(create_app())
    suffix = uuid4().hex
    standard_response = client.post(
        "/api/v1/standards",
        json={
            "reference": f"ISO/DEMO-{suffix}",
            "title": "Fictitious standard for integration",
            "organization": "Demo Standards Body",
            "description": "Fictitious test data; not normative content.",
            "domains": ["NETWORKING", "DATA_CENTER"],
        },
    )
    assert standard_response.status_code == 201
    standard = standard_response.json()
    standard_id = standard["id"]
    duplicate = client.post(
        "/api/v1/standards",
        json={
            "reference": f" iso/demo-{suffix.lower()} ",
            "title": "Duplicate",
            "organization": "Demo Standards Body",
            "domains": ["NETWORKING"],
        },
    )
    assert duplicate.status_code == 409

    first = client.post(
        f"/api/v1/standards/{standard_id}/editions",
        json={"reference": "2019", "publication_date": "2019-01-01", "status": "published"},
    )
    second = client.post(
        f"/api/v1/standards/{standard_id}/editions",
        json={"reference": "2024", "publication_date": "2024-01-01", "status": "published"},
    )
    assert first.status_code == 201 and second.status_code == 201
    first_edition, second_edition = first.json(), second.json()
    assert (
        client.post(
            f"/api/v1/standards/{standard_id}/editions",
            json={"reference": " 2024 ", "status": "unknown"},
        ).status_code
        == 409
    )
    replaced = client.patch(
        f"/api/v1/standards/editions/{second_edition['id']}",
        json={"status": "replaced", "replaced_edition_id": first_edition["id"]},
    )
    assert replaced.status_code == 200 and replaced.json()["status"] == "replaced"
    assert client.get(f"/api/v1/standards/{standard_id}/editions").json()["total"] == 2

    root = client.post(
        f"/api/v1/standards/editions/{second_edition['id']}/clauses",
        json={"number": "1", "title": "Fictitious root clause", "content": "Demo content only"},
    )
    child = client.post(
        f"/api/v1/standards/editions/{second_edition['id']}/clauses",
        json={"number": "1.1", "title": "Fictitious child", "parent_clause_id": root.json()["id"]},
    )
    target = client.post(
        f"/api/v1/standards/editions/{second_edition['id']}/clauses",
        json={"number": "2", "title": "Cross-reference target"},
    )
    assert root.status_code == child.status_code == target.status_code == 201
    cycle = client.patch(
        f"/api/v1/standards/clauses/{root.json()['id']}",
        json={"parent_clause_id": child.json()["id"]},
    )
    assert cycle.status_code == 422
    assert (
        client.get(
            f"/api/v1/standards/editions/{second_edition['id']}/clauses", params={"search": "child", "limit": 1}
        ).json()["total"]
        == 1
    )

    resolved = client.post(
        f"/api/v1/standards/clauses/{root.json()['id']}/references",
        json={"target_clause_id": target.json()["id"], "relation_type": "related"},
    )
    external = client.post(
        f"/api/v1/standards/clauses/{root.json()['id']}/references",
        json={"external_reference": "EXT-DEMO-001", "note": "Not resolved in this fixture"},
    )
    assert resolved.status_code == external.status_code == 201
    assert resolved.json()["resolved"] is True and external.json()["resolved"] is False

    pdf = b"%PDF-1.4 fictitious standard source " + suffix.encode()
    document_response = client.post(
        "/api/v1/documents",
        files={"file": (f"standard-{suffix}.pdf", pdf, "application/pdf")},
        data={"domains": "NETWORKING", "title": "Fictitious source document"},
    )
    assert document_response.status_code == 201
    document = document_response.json()
    version_id = document["current_version"]["id"]
    storage_key = document["current_version"]["storage_key"]
    association = client.post(
        f"/api/v1/standards/editions/{second_edition['id']}/documents",
        json={"document_version_id": version_id, "role": "source"},
    )
    assert association.status_code == 201
    evidence = client.post(
        f"/api/v1/standards/clauses/{child.json()['id']}/evidence",
        json={"document_version_id": version_id, "page_number": 3, "location": "1.1", "excerpt": "Demo excerpt"},
    )
    assert evidence.status_code == 201
    assert client.get(f"/api/v1/standards/clauses/{child.json()['id']}/evidence").json()[0]["page_number"] == 3

    listing = client.get("/api/v1/standards", params={"domain": "NETWORKING", "search": suffix, "limit": 1})
    assert listing.status_code == 200 and listing.json()["total"] == 1
    archived = client.post(f"/api/v1/standards/{standard_id}/archive")
    assert archived.status_code == 200
    assert client.get("/api/v1/standards", params={"status": "archived", "search": suffix}).json()["total"] == 1
    # Archiving the norm preserves its historical editions and clauses.
    assert client.get(f"/api/v1/standards/{standard_id}/editions").json()["total"] == 2

    with ThreadPoolExecutor(max_workers=2) as pool:
        concurrent = list(
            pool.map(
                lambda index: client.post(
                    "/api/v1/standards",
                    json={
                        "reference": f"ISO/CONCURRENT-{suffix}",
                        "title": f"Concurrent {index}",
                        "organization": "Demo Standards Body",
                        "domains": ["NETWORKING"],
                    },
                ),
                (1, 2),
            )
        )
    assert sorted(response.status_code for response in concurrent) == [201, 409]
    concurrent_ids = [response.json()["id"] for response in concurrent if response.status_code == 201]

    db = next(get_db())
    try:
        clause_ids = [root.json()["id"], child.json()["id"], target.json()["id"]]
        edition_ids = [first_edition["id"], second_edition["id"]]
        events = (
            db.query(AuditEvent).filter(AuditEvent.aggregate_id.in_([standard_id, *edition_ids, *clause_ids])).all()
        )
        assert {event.event_type for event in events} >= {
            "STANDARD_CREATED",
            "STANDARD_EDITION_CREATED",
            "STANDARD_CLAUSE_CREATED",
            "CLAUSE_REFERENCE_ADDED",
            "STANDARD_DOCUMENT_ASSOCIATED",
            "CLAUSE_EVIDENCE_ADDED",
            "STANDARD_ARCHIVED",
        }
        db.query(ClauseEvidence).filter(ClauseEvidence.clause_id.in_(clause_ids)).delete(synchronize_session=False)
        db.query(ClauseReference).filter(ClauseReference.source_clause_id.in_(clause_ids)).delete(
            synchronize_session=False
        )
        db.query(StandardDocument).filter(StandardDocument.edition_id.in_(edition_ids)).delete(
            synchronize_session=False
        )
        db.query(StandardClause).filter(StandardClause.id.in_(clause_ids)).delete(synchronize_session=False)
        db.query(StandardEdition).filter(StandardEdition.id.in_(edition_ids)).delete(synchronize_session=False)
        db.query(AuditEvent).filter(
            AuditEvent.aggregate_id.in_([standard_id, *edition_ids, *clause_ids, *concurrent_ids, document["id"]])
        ).delete(synchronize_session=False)
        db.query(Standard).filter(Standard.id.in_([standard_id, *concurrent_ids])).delete(synchronize_session=False)
        db.query(DocumentVersion).filter_by(document_id=document["id"]).delete(synchronize_session=False)
        db.query(Document).filter_by(id=document["id"]).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()
    MinioStorage().delete(storage_key)
