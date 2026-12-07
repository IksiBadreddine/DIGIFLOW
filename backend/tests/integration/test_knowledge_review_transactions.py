"""Real PostgreSQL locks and atomic REST batches, in a disposable migrated schema."""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from alembic import command
from app.core.database import get_db
from app.core.errors import ConflictAppError
from app.main import create_app
from app.modules.documents.models import AuditEvent, Document, DocumentVersion
from app.modules.ingestion.models import DocumentFragment
from app.modules.knowledge_review.models import KnowledgeCandidate, KnowledgePublication
from app.modules.knowledge_review.service import KnowledgeReviewService
from app.modules.manufacturers.models import Manufacturer
from app.modules.products.models import AttributeDefinition, Product, ProductCategory, ProductSpecification
from app.modules.standards.models import Standard

pytestmark = pytest.mark.integration


@pytest.fixture()
def isolated_review(monkeypatch):
    if os.getenv("DIGIFLOW_INTEGRATION") != "1":
        pytest.skip("integration tests are opt-in")
    url = make_url(os.environ["TEST_DATABASE_URL"])
    assert url.database == "digiflow_test"
    assert os.environ["MINIO_TEST_BUCKET"].startswith("digiflow-test-")
    schema = "kr_" + uuid4().hex
    admin = create_engine(url)
    with admin.begin() as conn:
        assert conn.scalar(text("SELECT current_database()")) == "digiflow_test"
        conn.execute(text(f'CREATE SCHEMA "{schema}"'))
    scoped = url.update_query_dict({"options": f"-csearch_path={schema} -clock_timeout=5000 -cstatement_timeout=15000"})
    engine = create_engine(scoped)
    factory = sessionmaker(engine, autoflush=False)
    try:
        with monkeypatch.context() as scoped_env:
            scoped_env.setenv("ALEMBIC_DATABASE_URL", scoped.render_as_string(hide_password=False))
            command.upgrade(Config("alembic.ini"), "head")
        with factory() as db:
            db.add(Document(id="doc-1", logical_key="synthetic-review"))
            db.flush()
            db.add(
                DocumentVersion(
                    id="version-1",
                    document_id="doc-1",
                    version=1,
                    sha256="a" * 64,
                    filename="synthetic.txt",
                    mime_type="text/plain",
                    size_bytes=100,
                    storage_key="synthetic-review.txt",
                )
            )
            db.flush()
            db.add(
                DocumentFragment(
                    id="fragment-1",
                    document_version_id="version-1",
                    ordinal=1,
                    content="capacity 230 W; capacity 240 W; SYN-001 Synthetic standard Body A",
                )
            )
            category = ProductCategory(code="switch", name="Switch", domains=[])
            db.add(category)
            db.flush()
            db.add(
                AttributeDefinition(
                    category_id=category.id, code="capacity", label="Capacity", value_type="integer", unit="W"
                )
            )
            db.commit()
        app = create_app()

        def session_dependency():
            with factory() as db:
                try:
                    yield db
                    db.commit()
                except Exception:
                    db.rollback()
                    raise

        app.dependency_overrides[get_db] = session_dependency
        with TestClient(app) as client:
            yield factory, client
    finally:
        engine.dispose()
        with admin.begin() as conn:
            conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


def payload(reference="SW-1", **changes):
    candidate = dict(
        document_id="doc-1",
        document_version_id="version-1",
        fragment_id="fragment-1",
        manufacturer="Synthetic Review Manufacturer",
        product_reference=reference,
        product_name="Synthetic Switch",
        category="switch",
        attribute_original="capacity",
        attribute_normalized="capacity",
        value_original=230,
        value_normalized=230,
        value_type="integer",
        unit_normalized="W",
        method="deterministic_table_rule",
        evidence={"fragment_id": "fragment-1", "quote": "capacity 230 W", "page": 1},
    )
    candidate.update(changes)
    return dict(document_id="doc-1", document_version_id="version-1", candidates=[candidate])


def create(client, data=None):
    response = client.post(
        "/api/v1/knowledge-extraction/runs", json={**(data or payload()), "idempotency_key": str(uuid4())}
    )
    assert response.status_code == 201, response.text
    run_id = response.json()["id"]
    assert client.get(f"/api/v1/knowledge-extraction/runs/{run_id}").status_code == 200
    listing = client.get("/api/v1/knowledge-candidates", params={"run_id": run_id})
    assert listing.status_code == 200
    return listing.json()["items"][0]["id"]


def test_rest_conflict_resolution_rejection_and_standard_publication(isolated_review):
    factory, client = isolated_review
    data = payload()
    data["conflicts"] = [{"subject": "SW-1:capacity", "values": ["230", "240"]}]
    data["warnings"] = ["synthetic warning"]
    candidate = create(client, data)
    base = f"/api/v1/knowledge-candidates/{candidate}"
    assert client.get(base).json()["has_conflict"] is True
    assert client.post(base + "/approve").status_code == 409
    resolved = client.post(
        base + "/resolve-conflict",
        json={
            "values": {"value_normalized": 240},
            "reason": "Human source selection",
            "expected_revision": 1,
            "changed_by": "synthetic-reviewer",
        },
    )
    assert resolved.status_code == 200, resolved.text
    assert resolved.json()["has_conflict"] is False
    assert client.post(base + "/approve", json={"expected_revision": 1}).status_code == 409
    assert client.post(base + "/approve", json={"expected_revision": 2}).status_code == 200
    assert client.post(base + "/publish").status_code == 200
    assert (
        client.patch(
            base, json={"values": {"value_normalized": 230}, "reason": "late", "expected_revision": 2}
        ).status_code
        == 409
    )
    other = create(client, payload(reference="REJECT"))
    assert client.post(f"/api/v1/knowledge-candidates/{other}/reject", json={}).status_code == 422
    assert (
        client.post(
            "/api/v1/knowledge-candidates/bulk/reject", json={"candidate_ids": [other], "reason": "Insufficient source"}
        ).status_code
        == 200
    )
    normative = create(
        client,
        payload(
            reference=None,
            product_name=None,
            standard_reference="SYN-001",
            standard_title="Synthetic standard",
            standard_organization="Body A",
        ),
    )
    assert client.post(f"/api/v1/knowledge-candidates/{normative}/publish").status_code == 409
    assert client.post(f"/api/v1/knowledge-candidates/{normative}/approve").status_code == 200
    publication = client.post(f"/api/v1/knowledge-candidates/{normative}/publish")
    assert publication.status_code == 200 and publication.json()["target_type"] == "standard"
    history = client.get(base + "/history").json()
    assert len(history["revisions"]) == 2 and len(history["publications"]) == 1
    with factory() as db:
        assert db.scalar(select(func.count()).select_from(Standard)) == 1
        assert db.scalar(select(func.count()).select_from(Product)) == 1


def test_rest_bulk_rollback_then_success_and_custom_key_replay(isolated_review):
    factory, client = isolated_review
    a = create(client, payload(reference="A"))
    b = create(client, payload(reference="B", category="unresolved"))
    prefix = "/api/v1/knowledge-candidates"
    assert client.post(prefix + "/bulk/approve", json={"candidate_ids": [a, b, "missing"]}).status_code == 404
    assert client.get(prefix + f"/{a}").json()["status"] == "pending_review"
    assert client.post(prefix + "/bulk/approve", json={"candidate_ids": [a, b]}).status_code == 200
    with factory() as db:
        before = db.scalar(select(func.count()).select_from(AuditEvent))
    response = client.post(prefix + "/bulk/publish", json={"candidate_ids": [a, b]})
    assert response.status_code == 422, response.text
    with factory() as db:
        for model in (Product, Manufacturer, ProductSpecification, KnowledgePublication):
            assert db.scalar(select(func.count()).select_from(model)) == 0
        assert db.scalar(select(func.count()).select_from(AuditEvent)) == before
    assert (
        client.patch(
            prefix + f"/{b}",
            json={"values": {"category_name": "switch"}, "reason": "Category resolved", "expected_revision": 1},
        ).status_code
        == 200
    )
    assert client.post(prefix + f"/{b}/approve").status_code == 200
    published = client.post(prefix + "/bulk/publish", json={"candidate_ids": [a, b]})
    assert published.status_code == 200, published.text
    repeated = client.post(prefix + "/bulk/publish", json={"candidate_ids": [b, a]})
    assert {row["id"] for row in published.json()} == {row["id"] for row in repeated.json()}
    assert (
        client.post(prefix + f"/{a}/publish", json={"idempotency_key": "different-key"}).json()["id"]
        == published.json()[0]["id"]
    )


def test_postgres_concurrent_corrections_refresh_preloaded_rows(isolated_review):
    factory, client = isolated_review
    candidate = create(client)
    barrier = Barrier(2)

    def correct(value):
        with factory() as db:
            # Keep the identity-map row loaded before either writer commits.
            row = db.get(KnowledgeCandidate, candidate)
            assert row.revision == 1
            barrier.wait(timeout=10)
            try:
                return (
                    KnowledgeReviewService(db)
                    .correct(
                        candidate,
                        {"value_normalized": value},
                        expected_revision=1,
                        reason="Concurrent human correction",
                    )
                    .revision
                )
            except ConflictAppError:
                db.rollback()
                return "conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(correct, [240, 250]))
    assert sorted(map(str, results)) == ["2", "conflict"]
    with factory() as db:
        assert len(KnowledgeReviewService(db).history(candidate).revisions) == 2


def test_postgres_concurrent_runs_and_publication_batches(isolated_review):
    factory, client = isolated_review
    barrier = Barrier(2)

    def persist(_):
        with factory() as db:
            barrier.wait(timeout=10)
            return KnowledgeReviewService(db).create_run(payload(), idempotency_key="concurrent-run").id

    with ThreadPoolExecutor(max_workers=2) as pool:
        runs = list(pool.map(persist, [1, 2]))
    assert runs[0] == runs[1]
    with factory() as db:
        a = db.scalar(select(KnowledgeCandidate.id).where(KnowledgeCandidate.run_id == runs[0]))
    b = create(client, payload(reference="B"))
    assert client.post("/api/v1/knowledge-candidates/bulk/approve", json={"candidate_ids": [a, b]}).status_code == 200
    barrier = Barrier(2)

    def publish(ids):
        with factory() as db:
            barrier.wait(timeout=10)
            return {p.id for p in KnowledgeReviewService(db).bulk_publish(ids)}

    with ThreadPoolExecutor(max_workers=2) as pool:
        publications = list(pool.map(publish, [[a, b], [b, a]]))
    assert publications[0] == publications[1] and len(publications[0]) == 2
    with factory() as db:
        assert db.scalar(select(func.count()).select_from(KnowledgePublication)) == 2
        assert db.scalar(select(func.count()).select_from(Product)) == 2


def test_postgres_evidence_fragment_deletion_is_restricted(isolated_review):
    from sqlalchemy.exc import IntegrityError

    factory, client = isolated_review
    candidate = create(client)
    with factory() as db:
        with pytest.raises(IntegrityError):
            db.execute(text("DELETE FROM document_fragments WHERE id='fragment-1'"))
            db.commit()
        db.rollback()
        assert db.get(DocumentFragment, "fragment-1") is not None
        assert db.get(KnowledgeCandidate, candidate).source_fragment_id == "fragment-1"


def test_postgres_concurrent_single_publication_is_idempotent(isolated_review):
    factory, client = isolated_review
    candidate = create(client)
    assert client.post(f"/api/v1/knowledge-candidates/{candidate}/approve").status_code == 200
    barrier = Barrier(2)

    def publish(_):
        with factory() as db:
            barrier.wait(timeout=10)
            return KnowledgeReviewService(db).publish(candidate).id

    with ThreadPoolExecutor(max_workers=2) as pool:
        ids = list(pool.map(publish, [1, 2]))
    assert ids[0] == ids[1]
    with factory() as db:
        assert db.scalar(select(func.count()).select_from(Product)) == 1
        assert db.scalar(select(func.count()).select_from(KnowledgePublication)) == 1


def test_concurrent_publication_key_cannot_return_another_candidate(isolated_review):
    factory, client = isolated_review
    a = create(client, payload(reference="A", manufacturer="Synthetic A"))
    b = create(client, payload(reference="B", manufacturer="Synthetic B"))
    assert client.post("/api/v1/knowledge-candidates/bulk/approve", json={"candidate_ids": [a, b]}).status_code == 200
    barrier = Barrier(2)

    def publish(candidate_id):
        with factory() as db:
            service = KnowledgeReviewService(db)
            original = service._publish_domain

            def synchronized(item):
                # Both transactions have read that the key is free before either publishes.
                barrier.wait(timeout=10)
                return original(item)

            service._publish_domain = synchronized
            try:
                publication = service.publish(candidate_id, idempotency_key="shared-publication-key")
                assert publication.candidate_id == candidate_id
                return "published"
            except ConflictAppError:
                return "conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(publish, [a, b]))
    assert sorted(outcomes) == ["conflict", "published"]
    with factory() as db:
        assert db.scalar(select(func.count()).select_from(Product)) == 1
        assert db.scalar(select(func.count()).select_from(Manufacturer)) == 1
        assert db.scalar(select(func.count()).select_from(KnowledgePublication)) == 1
