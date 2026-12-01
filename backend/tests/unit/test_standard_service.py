from __future__ import annotations

from datetime import date

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictAppError, NotFoundAppError, ValidationAppError
from app.modules.documents.models import AuditEvent, Document, DocumentBase, DocumentVersion
from app.modules.documents.schemas import Domain
from app.modules.manufacturers import models as _manufacturer_models  # noqa: F401
from app.modules.products import models as _product_models  # noqa: F401
from app.modules.standards.schemas import (
    ClauseCreate,
    ClauseEvidenceCreate,
    ClauseReferenceCreate,
    ClauseUpdate,
    EditionCreate,
    EditionStatus,
    EditionUpdate,
    StandardCreate,
    StandardDocumentCreate,
    StandardUpdate,
)
from app.modules.standards.service import StandardService


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:")
    DocumentBase.metadata.create_all(engine)
    session = Session(engine)
    yield session
    session.close()


def standard(service: StandardService, reference="ISO/DEMO 1"):
    return service.create(
        StandardCreate(
            reference=reference,
            title="Fictitious standard",
            organization="Demo Organization",
            description="Demonstration only; not normative content.",
            domains=[Domain.NETWORKING, Domain.DATA_CENTER],
        )
    )


def edition(service: StandardService, standard_id: str, reference="2024"):
    return service.create_edition(
        standard_id,
        EditionCreate(reference=reference, publication_date=date(2024, 1, 1), status=EditionStatus.PUBLISHED),
    )


def test_standard_normalization_duplicate_search_update_archive(db):
    service = StandardService(db)
    created = standard(service, " ISO/DEMO   1 ")
    assert created.normalized_reference == "iso/demo 1"
    with pytest.raises(ConflictAppError):
        standard(service, "iso/demo 1")
    assert service.list(10, 0, domain="NETWORKING", search="fictitious").total == 1
    updated = service.update(created.id, StandardUpdate(title="Updated title", domains=[Domain.VIDEO_SURVEILLANCE]))
    assert updated.title == "Updated title" and updated.domains == [Domain.VIDEO_SURVEILLANCE]
    archived = service.archive(created.id)
    assert archived.status == "archived"
    assert service.list(10, 0, status="archived").total == 1
    with pytest.raises(NotFoundAppError):
        service.get("missing")


def test_editions_uniqueness_replacement_and_updates(db):
    service = StandardService(db)
    item = standard(service)
    first = edition(service, item.id, "2019")
    second = edition(service, item.id, "2024")
    with pytest.raises(ConflictAppError):
        edition(service, item.id, " 2024 ")
    with pytest.raises(ValidationAppError):
        service.create_edition(item.id, EditionCreate(reference="foreign", replaced_edition_id="missing"))
    changed = service.update_edition(
        second.id,
        EditionUpdate(status=EditionStatus.REPLACED, replaced_edition_id=first.id),
    )
    assert changed.status == EditionStatus.REPLACED and changed.replaced_edition_id == first.id
    assert service.list_editions(item.id, 10, 0).total == 2


def test_clause_hierarchy_duplicate_and_cycle_prevention(db):
    service = StandardService(db)
    item = standard(service)
    ed = edition(service, item.id)
    root = service.create_clause(ed.id, ClauseCreate(number="1", title="Root", content="Fictitious clause"))
    child = service.create_clause(ed.id, ClauseCreate(number="1.1", title="Child", parent_clause_id=root.id))
    grandchild = service.create_clause(
        ed.id, ClauseCreate(number="1.1.1", title="Grandchild", parent_clause_id=child.id)
    )
    assert service.list_clauses(ed.id, 10, 0, search="child").total == 2
    with pytest.raises(ConflictAppError):
        service.create_clause(ed.id, ClauseCreate(number=" 1 ", title="Duplicate"))
    with pytest.raises(ValidationAppError):
        service.update_clause(root.id, ClauseUpdate(parent_clause_id=grandchild.id))
    with pytest.raises(ValidationAppError):
        service.create_clause(ed.id, ClauseCreate(number="2", title="Bad parent", parent_clause_id="missing"))
    assert service.get_clause(child.id).parent_clause_id == root.id


def test_document_evidence_requires_exact_edition_source(db):
    service = StandardService(db)
    item = standard(service)
    ed = edition(service, item.id)
    clause = service.create_clause(ed.id, ClauseCreate(number="2", title="Evidence target"))
    document = Document(logical_key="standards/demo")
    db.add(document)
    db.flush()
    version = DocumentVersion(
        document_id=document.id,
        version=1,
        sha256="a" * 64,
        filename="demo.pdf",
        mime_type="application/pdf",
        size_bytes=3,
        storage_key="demo/key.pdf",
    )
    db.add(version)
    db.commit()
    with pytest.raises(ConflictAppError):
        service.add_evidence(clause.id, ClauseEvidenceCreate(document_version_id=version.id, page_number=1))
    link = service.add_document(ed.id, StandardDocumentCreate(document_version_id=version.id, role="fictitious-source"))
    evidence = service.add_evidence(
        clause.id,
        ClauseEvidenceCreate(
            document_version_id=version.id, page_number=2, location="2.1", excerpt="Allowed demo excerpt"
        ),
    )
    assert link.document_version_id == version.id and evidence.page_number == 2
    with pytest.raises(ConflictAppError):
        service.add_document(ed.id, StandardDocumentCreate(document_version_id=version.id))
    assert len(service.documents(ed.id)) == 1 and len(service.evidence(clause.id)) == 1


def test_cross_references_resolved_and_external_unresolved(db):
    service = StandardService(db)
    item = standard(service)
    ed = edition(service, item.id)
    source = service.create_clause(ed.id, ClauseCreate(number="3", title="Source"))
    target = service.create_clause(ed.id, ClauseCreate(number="4", title="Target"))
    resolved = service.add_reference(
        source.id, ClauseReferenceCreate(target_clause_id=target.id, relation_type="related")
    )
    external = service.add_reference(
        source.id,
        ClauseReferenceCreate(external_reference="EXT-DEMO-001", note="Unresolved external reference"),
    )
    assert resolved.resolved is True and resolved.target_clause_id == target.id
    assert external.resolved is False and external.external_reference == "EXT-DEMO-001"
    with pytest.raises(ValidationError):
        service.add_reference(source.id, ClauseReferenceCreate(target_clause_id=target.id, external_reference="both"))
    assert len(service.references(source.id)) == 2


def test_missing_dependencies_and_audit_events(db):
    service = StandardService(db)
    with pytest.raises(NotFoundAppError):
        service.create_edition("missing", EditionCreate(reference="1"))
    item = standard(service)
    ed = edition(service, item.id)
    clause = service.create_clause(ed.id, ClauseCreate(number="5", title="Audit"), request_id="req-1")
    service.update_clause(clause.id, ClauseUpdate(content="demo"), request_id="req-2")
    events = db.scalars(select(AuditEvent).where(AuditEvent.aggregate_id.in_([item.id, ed.id, clause.id]))).all()
    assert len(events) >= 3
    assert any(event.payload.get("request_id") == "req-1" for event in events)
