from __future__ import annotations

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.errors import ConflictAppError, NotFoundAppError, ValidationAppError
from app.modules.documents.models import AuditEvent, Document, DocumentBase, DocumentVersion
from app.modules.documents.schemas import Domain
from app.modules.manufacturers.schemas import ManufacturerCreate, ManufacturerUpdate
from app.modules.manufacturers.service import ManufacturerService


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:")
    DocumentBase.metadata.create_all(engine)
    session = Session(engine)
    yield session
    session.close()


def make_data(name="  Élite   Networks ", **kwargs):
    return ManufacturerCreate(
        name=name,
        aliases=kwargs.pop("aliases", ["Elite Net"]),
        domains=kwargs.pop("domains", [Domain.NETWORKING, Domain.DATA_CENTER]),
        website_url=kwargs.pop("website_url", "https://example.test"),
        **kwargs,
    )


def test_create_normalizes_name_and_persists_aliases_and_audit(db):
    manufacturer = ManufacturerService(db).create(make_data(), "request-1")
    assert manufacturer.normalized_name == "élite networks"
    assert manufacturer.aliases == ["Elite Net"]
    assert manufacturer.domains == [Domain.NETWORKING, Domain.DATA_CENTER]
    event = db.query(AuditEvent).filter_by(aggregate_id=manufacturer.id).one()
    assert event.event_type == "MANUFACTURER_CREATED"
    assert event.payload["request_id"] == "request-1"


def test_validation_rejects_bad_url_and_name_alias_overlap(db):
    with pytest.raises(ValidationError):
        ManufacturerCreate(name="Vendor", website_url="not-a-url")
    with pytest.raises(ValidationAppError):
        ManufacturerService(db).create(make_data(name="Vendor", aliases=[" vendor "]))


def test_name_and_alias_collisions_are_rejected(db):
    service = ManufacturerService(db)
    service.create(make_data(name="Acme Networks", aliases=["ACME"]))
    with pytest.raises(ConflictAppError):
        service.create(make_data(name=" acme ", aliases=["other"]))
    with pytest.raises(ConflictAppError):
        service.create(make_data(name="Other", aliases=[" acme networks "]))
    with pytest.raises(ConflictAppError):
        service.create(make_data(name="Third", aliases=["acme"]))


def test_list_search_domain_pagination_update_and_archive(db):
    service = ManufacturerService(db)
    first = service.create(make_data(name="Alpha Networks", aliases=["Alpha"]), "create")
    service.create(make_data(name="Beta Security", aliases=["Beta"], domains=[Domain.ACCESS_CONTROL]))
    result = service.list(1, 0, domain="NETWORKING", search="alpha")
    assert result.total == 1 and [item.id for item in result.items] == [first.id]
    updated = service.update(
        first.id,
        ManufacturerUpdate(name="Alpha Network Group", aliases=["ANG"], country="France"),
        "update",
    )
    assert updated.normalized_name == "alpha network group"
    assert updated.aliases == ["ANG"]
    archived = service.archive(first.id, "archive")
    assert archived.status == "archived" and archived.archived_at is not None
    assert service.list(20, 0).total == 1
    assert service.list(20, 0, status="archived").total == 1
    events = {event.event_type for event in db.query(AuditEvent).filter_by(aggregate_id=first.id)}
    assert events == {"MANUFACTURER_CREATED", "MANUFACTURER_UPDATED", "MANUFACTURER_ARCHIVED"}


def test_missing_manufacturer_and_document_association(db):
    service = ManufacturerService(db)
    with pytest.raises(NotFoundAppError):
        service.get("missing")
    with pytest.raises(NotFoundAppError):
        service.update("missing", ManufacturerUpdate(name="X"))
    with pytest.raises(NotFoundAppError):
        service.archive("missing")
    with pytest.raises(NotFoundAppError):
        service.documents("missing", 20, 0)

    manufacturer = service.create(make_data(name="Document Vendor"))
    document = Document(logical_key="associated", manufacturer_id=manufacturer.id)
    db.add(document)
    db.flush()
    db.add(
        DocumentVersion(
            document_id=document.id,
            version=1,
            sha256="a" * 64,
            filename="associated.pdf",
            mime_type="application/pdf",
            size_bytes=10,
            status="active",
            storage_key="documents/associated.pdf",
            domains=["NETWORKING"],
        )
    )
    db.commit()
    associated = service.documents(manufacturer.id, 20, 0)
    assert associated.total == 1
    assert associated.items[0].manufacturer_id == manufacturer.id
