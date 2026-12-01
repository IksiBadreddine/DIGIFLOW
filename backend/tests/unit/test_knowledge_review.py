from __future__ import annotations

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictAppError, NotFoundAppError, ValidationAppError
from app.modules.documents.models import Document, DocumentBase, DocumentVersion
from app.modules.knowledge_review.models import (
    KnowledgeCandidate,
    KnowledgeCandidateRevision,
    KnowledgeDecision,
    KnowledgePublication,
)
from app.modules.knowledge_review.service import KnowledgeReviewService
from app.modules.manufacturers.models import Manufacturer
from app.modules.products.models import (
    AttributeDefinition,
    Product,
    ProductCategory,
    ProductDocument,
    ProductSpecification,
)
from app.modules.standards.models import Standard  # noqa: F401


@pytest.fixture()
def db():
    engine = create_engine("sqlite:///:memory:")
    DocumentBase.metadata.create_all(engine)
    with Session(engine) as session:
        document = Document(id="doc-1", logical_key="knowledge-synthetic")
        session.add(document)
        session.add(
            DocumentVersion(
                id="version-1",
                document_id=document.id,
                version=1,
                sha256="a" * 64,
                filename="synthetic.pdf",
                mime_type="application/pdf",
                size_bytes=100,
                storage_key="knowledge/synthetic.pdf",
            )
        )
        session.commit()
        yield session


def result(*, value=230, reference="SW-100", manufacturer="SynthCo", category="switch"):
    return {
        "document_id": "doc-1",
        "document_version_id": "version-1",
        "extraction_run_id": "non-persisted-docling-run",
        "warnings": [],
        "candidates": [
            {
                "document_id": "doc-1",
                "document_version_id": "version-1",
                "extraction_run_id": "non-persisted-docling-run",
                "fragment_id": "not-present-in-unit-db",
                "manufacturer": manufacturer,
                "product_reference": reference,
                "product_name": "Synthetic Switch",
                "category": category,
                "attribute_original": "capacity",
                "attribute_normalized": "capacity",
                "value_original": value,
                "value_normalized": value,
                "value_type": "integer",
                "unit_original": "W",
                "unit_normalized": "W",
                "method": "deterministic_table_rule",
                "evidence": {
                    "document_id": "doc-1",
                    "document_version_id": "version-1",
                    "extraction_run_id": "non-persisted-docling-run",
                    "fragment_id": "not-present-in-unit-db",
                    "page": 1,
                    "quote": "capacity 230 W",
                },
            }
        ],
    }


def test_persist_candidates_keeps_original_revision_and_is_idempotent(db):
    service = KnowledgeReviewService(db)
    first = service.create_run(result(), idempotency_key="run-1")
    second = service.create_run(result(), idempotency_key="run-1")
    assert first.id == second.id
    candidate = db.scalar(select(KnowledgeCandidate))
    assert candidate.status == "pending_review"
    assert candidate.revision == 1
    assert db.scalar(select(func.count()).select_from(KnowledgeCandidateRevision)) == 1
    assert candidate.document_version_id == "version-1"


def test_correction_requires_revision_and_preserves_history(db):
    service = KnowledgeReviewService(db)
    service.create_run(result(), idempotency_key="run-2")
    candidate = db.scalar(select(KnowledgeCandidate))
    corrected = service.correct(
        candidate.id,
        {"value_normalized": 240, "evidence_quote": "capacity 240 W"},
        expected_revision=1,
        reason="Correction humaine",
        changed_by="reviewer-label",
    )
    assert corrected.status == "needs_correction"
    assert corrected.revision == 2
    assert db.scalar(select(func.count()).select_from(KnowledgeCandidateRevision)) == 2
    with pytest.raises(ConflictAppError):
        service.correct(candidate.id, {"value_normalized": 250}, expected_revision=1, reason="stale")


def test_transitions_reject_without_reason_and_allow_approval(db):
    service = KnowledgeReviewService(db)
    service.create_run(result(), idempotency_key="run-3")
    candidate = db.scalar(select(KnowledgeCandidate))
    with pytest.raises(ValidationAppError):
        service.decide(candidate.id, "rejected")
    approved = service.decide(candidate.id, "approved", decided_by="reviewer")
    assert approved.status == "approved"
    with pytest.raises(ConflictAppError):
        service.decide(candidate.id, "approved")
    assert db.scalar(select(func.count()).select_from(KnowledgeDecision)) == 1


def test_bulk_decision_is_atomic(db):
    service = KnowledgeReviewService(db)
    service.create_run(result(reference="A"), idempotency_key="run-4")
    service.create_run(result(reference="B"), idempotency_key="run-5")
    ids = [
        row.id for row in db.scalars(select(KnowledgeCandidate).order_by(KnowledgeCandidate.product_reference)).all()
    ]
    with pytest.raises(NotFoundAppError):
        service.bulk_decide(ids + ["missing-candidate"], "approved")
    assert all(row.status == "pending_review" for row in db.scalars(select(KnowledgeCandidate)).all())


def test_publish_creates_manufacturer_product_spec_and_is_idempotent(db):
    category = ProductCategory(id="cat-1", code="switch", name="Switch", domains=["ICT"])
    definition = AttributeDefinition(
        id="attr-1", category_id=category.id, code="capacity", label="Capacity", value_type="integer", unit="W"
    )
    db.add_all([category, definition])
    db.commit()
    service = KnowledgeReviewService(db)
    service.create_run(result(), idempotency_key="run-6")
    candidate = db.scalar(select(KnowledgeCandidate))
    service.decide(candidate.id, "approved")
    publication = service.publish(candidate.id)
    duplicate = service.publish(candidate.id)
    assert publication.id == duplicate.id
    assert db.scalar(select(func.count()).select_from(Manufacturer)) == 1
    assert db.scalar(select(func.count()).select_from(Product)) == 1
    assert db.scalar(select(func.count()).select_from(ProductSpecification)) == 1
    assert db.scalar(select(func.count()).select_from(ProductDocument)) == 1
    assert db.scalar(select(func.count()).select_from(KnowledgePublication)) == 1
    assert db.scalar(select(KnowledgeCandidate).where(KnowledgeCandidate.id == candidate.id)).status == "published"


def test_unresolved_attribute_rolls_back_publication(db):
    category = ProductCategory(id="cat-2", code="switch", name="Switch", domains=["ICT"])
    db.add(category)
    db.commit()
    service = KnowledgeReviewService(db)
    service.create_run(result(), idempotency_key="run-7")
    candidate = db.scalar(select(KnowledgeCandidate))
    service.decide(candidate.id, "approved")
    with pytest.raises(ValidationAppError):
        service.publish(candidate.id)
    assert db.scalar(select(func.count()).select_from(Manufacturer)) == 0
    assert db.scalar(select(KnowledgeCandidate).where(KnowledgeCandidate.id == candidate.id)).status == "approved"


def test_standard_candidate_publication_is_human_gated(db):
    data = result(reference="NF-SYN-001")
    candidate_data = data["candidates"][0]
    candidate_data.update(
        {
            "product_reference": None,
            "product_name": None,
            "standard_reference": "NF-SYN-001",
            "standard_title": "Synthetic standard",
            "standard_organization": "Synthetic body",
        }
    )
    service = KnowledgeReviewService(db)
    service.create_run(data, idempotency_key="run-8")
    candidate = db.scalar(select(KnowledgeCandidate))
    with pytest.raises(ConflictAppError):
        service.publish(candidate.id)
    service.decide(candidate.id, "approved")
    publication = service.publish(candidate.id)
    assert publication.target_type == "standard"


def test_listing_filters_and_run_summary_are_queryable(db):
    service = KnowledgeReviewService(db)
    run = service.create_run(result(), idempotency_key="run-list")
    assert service.get_run(run.id).candidate_count == 1
    listing = service.list_candidates(10, 0, status="pending_review", search="SW-100")
    assert listing.total == 1
    assert listing.items[0].product_reference == "SW-100"
    assert service.get_candidate(listing.items[0].id).id == listing.items[0].id


def test_rejection_and_history_are_persisted(db):
    service = KnowledgeReviewService(db)
    service.create_run(result(), idempotency_key="run-reject")
    candidate = db.scalar(select(KnowledgeCandidate))
    rejected = service.decide(candidate.id, "rejected", reason="preuve insuffisante", decided_by="reviewer")
    assert rejected.status == "rejected"
    history = service.history(candidate.id)
    assert history.revisions and history.decisions[0]["to_status"] == "rejected"
    with pytest.raises(ConflictAppError):
        service.correct(candidate.id, {"value_normalized": 1}, expected_revision=1, reason="late correction")


def test_manufacturer_only_publication_is_supported(db):
    data = result()
    candidate_data = data["candidates"][0]
    candidate_data.update(
        {"product_reference": None, "product_name": None, "attribute_original": "identity", "value_normalized": None}
    )
    service = KnowledgeReviewService(db)
    service.create_run(data, idempotency_key="run-manufacturer")
    candidate = db.scalar(select(KnowledgeCandidate))
    service.decide(candidate.id, "approved")
    publication = service.publish(candidate.id)
    assert publication.target_type == "manufacturer"


def test_correction_rejects_unknown_fields(db):
    service = KnowledgeReviewService(db)
    service.create_run(result(), idempotency_key="run-invalid-correction")
    candidate = db.scalar(select(KnowledgeCandidate))
    with pytest.raises(ValidationAppError):
        service.correct(candidate.id, {"created_at": "no"}, expected_revision=1, reason="invalid")


def test_conflict_requires_resolution_before_approval(db):
    data = result()
    data["conflicts"] = [{"subject": "SW-100:capacity", "values": ["230", "240"]}]
    service = KnowledgeReviewService(db)
    service.create_run(data, idempotency_key="run-conflict")
    candidate = db.scalar(select(KnowledgeCandidate))
    assert candidate.has_conflict is True
    with pytest.raises(ConflictAppError):
        service.decide(candidate.id, "approved")
    service.correct(candidate.id, {"value_normalized": 240}, expected_revision=1, reason="resolved conflict")
    service.decide(candidate.id, "pending_review", reason="conflict resolved")
    assert service.decide(candidate.id, "approved").status == "approved"


def test_bulk_publication_is_atomic_and_idempotent(db):
    category = ProductCategory(id="cat-bulk", code="switch", name="Switch", domains=["ICT"])
    definition = AttributeDefinition(
        id="attr-bulk", category_id=category.id, code="capacity", label="Capacity", value_type="integer", unit="W"
    )
    db.add_all([category, definition])
    db.commit()
    first = result(reference="BULK-1")
    second = result(reference="BULK-2")
    first["candidates"] = first["candidates"] + [second["candidates"][0]]
    service = KnowledgeReviewService(db)
    service.create_run(first, idempotency_key="run-bulk")
    candidates = db.scalars(select(KnowledgeCandidate).order_by(KnowledgeCandidate.product_reference)).all()
    for candidate in candidates:
        service.correct(
            candidate.id,
            {"category_name": "switch", "category_id": category.id},
            expected_revision=1,
            reason="batch preparation",
        )
        service.decide(candidate.id, "pending_review", reason="batch ready")
        service.decide(candidate.id, "approved")
    publications = service.bulk_publish([candidate.id for candidate in candidates])
    assert len(publications) == 2
    assert [item.id for item in publications] == [
        item.id for item in service.bulk_publish([candidate.id for candidate in candidates])
    ]


def test_existing_contradictory_specification_rolls_back(db):
    category = ProductCategory(id="cat-conflict", code="switch", name="Switch", domains=["ICT"])
    definition = AttributeDefinition(
        id="attr-conflict", category_id=category.id, code="capacity", label="Capacity", value_type="integer", unit="W"
    )
    db.add_all([category, definition])
    db.commit()
    service = KnowledgeReviewService(db)
    service.create_run(result(value=230), idempotency_key="run-existing-1")
    first = db.scalar(select(KnowledgeCandidate))
    service.correct(
        first.id, {"category_name": "switch", "category_id": category.id}, expected_revision=1, reason="resolve"
    )
    service.decide(first.id, "pending_review", reason="ready")
    service.decide(first.id, "approved")
    service.publish(first.id)
    service.create_run(result(value=240), idempotency_key="run-existing-2")
    second = db.scalar(select(KnowledgeCandidate).where(KnowledgeCandidate.run_id != first.run_id))
    service.decide(second.id, "approved")
    with pytest.raises(ConflictAppError):
        service.publish(second.id)
    assert db.scalar(select(KnowledgeCandidate).where(KnowledgeCandidate.id == second.id)).status == "approved"
