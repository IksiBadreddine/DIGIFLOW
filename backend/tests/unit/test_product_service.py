from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.errors import ConflictAppError, NotFoundAppError, ValidationAppError
from app.modules.documents.models import AuditEvent, Document, DocumentBase, DocumentVersion
from app.modules.documents.schemas import Domain
from app.modules.manufacturers.schemas import ManufacturerCreate
from app.modules.manufacturers.service import ManufacturerService
from app.modules.products.models import Product
from app.modules.products.schemas import (
    AttributeDefinitionCreate,
    AttributeDefinitionUpdate,
    AttributeValueType,
    ProductCategoryCreate,
    ProductCategoryUpdate,
    ProductCreate,
    ProductDocumentCreate,
    ProductUpdate,
    SpecificationEvidenceCreate,
    SpecificationValue,
)
from app.modules.products.service import ProductService


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:")
    DocumentBase.metadata.create_all(engine)
    session = Session(engine)
    yield session
    session.close()


def manufacturer(db, name="Fictional Test Manufacturer"):
    return ManufacturerService(db).create(ManufacturerCreate(name=name, domains=[Domain.NETWORKING]))


def category(service, code="DEMO_SWITCH"):
    return service.create_category(
        ProductCategoryCreate(code=code, name="Demo Switch Category", domains=[Domain.NETWORKING])
    )


def test_category_and_definition_validation(db):
    service = ProductService(db)
    created = category(service)
    assert created.code == "demo_switch"
    definition = service.create_definition(
        AttributeDefinitionCreate(
            category_id=created.id,
            code="PORT_COUNT",
            label="Port count",
            value_type=AttributeValueType.INTEGER,
            unit="watts",
        )
    )
    assert definition.code == "port_count" and definition.unit == "W"
    with pytest.raises(ValidationAppError):
        service.create_definition(
            AttributeDefinitionCreate(
                category_id=created.id,
                code="BAD",
                label="Bad unit",
                value_type=AttributeValueType.STRING,
                unit="furlong",
            )
        )
    with pytest.raises(ValidationAppError):
        service.create_definition(
            AttributeDefinitionCreate(
                category_id=created.id,
                code="MODE",
                label="Mode",
                value_type=AttributeValueType.ENUM,
            )
        )


def test_category_and_definition_lifecycle_and_errors(db):
    service = ProductService(db)
    first = category(service, "DEMO_LIFECYCLE")
    with pytest.raises(ConflictAppError):
        service.create_category(
            ProductCategoryCreate(code="demo_lifecycle", name="Duplicate", domains=[Domain.NETWORKING])
        )
    listed = service.list_categories(10, 0, domain="NETWORKING", search="lifecycle")
    assert listed.total == 1
    updated = service.update_category(
        first.id,
        ProductCategoryUpdate(name="Updated category", description="Changed", domains=[Domain.DATA_CENTER]),
        "category-update",
    )
    assert updated.name == "Updated category" and updated.domains == [Domain.DATA_CENTER]
    with pytest.raises(NotFoundAppError):
        service.update_category("missing", ProductCategoryUpdate(name="X"))
    with pytest.raises(NotFoundAppError):
        service.archive_category("missing")
    maker = manufacturer(db, "Category Error Manufacturer")
    product = service.create(
        ProductCreate(manufacturer_id=maker.id, category_id=first.id, reference="CAT-1", name="Active")
    )
    with pytest.raises(ConflictAppError):
        service.archive_category(first.id)
    service.archive(product.id)
    archived = service.archive_category(first.id)
    assert archived.status == "archived"
    with pytest.raises(ConflictAppError):
        service.create_definition(
            AttributeDefinitionCreate(
                category_id=first.id,
                code="OLD",
                label="Old",
                value_type=AttributeValueType.STRING,
            )
        )
    second = category(service, "DEMO_DEFINITION")
    definition = service.create_definition(
        AttributeDefinitionCreate(
            category_id=second.id,
            code="MODE",
            label="Mode",
            value_type=AttributeValueType.ENUM,
            allowed_values=["A", "B"],
        )
    )
    with pytest.raises(ConflictAppError):
        service.create_definition(
            AttributeDefinitionCreate(
                category_id=second.id,
                code="mode",
                label="Duplicate",
                value_type=AttributeValueType.ENUM,
                allowed_values=["A"],
            )
        )
    assert service.list_definitions(10, 0, category_id=second.id, search="mode").total == 1
    changed = service.update_definition(
        definition.id,
        AttributeDefinitionUpdate(label="Updated mode", allowed_values=["A", "B", "C"], required=True),
        "definition-update",
    )
    assert changed.required is True and changed.label == "Updated mode"
    with pytest.raises(NotFoundAppError):
        service.update_definition("missing", AttributeDefinitionUpdate(label="X"))


def test_product_crud_reference_normalization_and_archive(db):
    service = ProductService(db)
    maker = manufacturer(db)
    cat = category(service)
    first = service.create(
        ProductCreate(
            manufacturer_id=maker.id,
            category_id=cat.id,
            reference="  SW-100   X ",
            name="Demo Switch",
            extra_data={"fixture": True},
        ),
        "create-1",
    )
    assert first.normalized_reference == "sw-100 x"
    with pytest.raises(ConflictAppError):
        service.create(ProductCreate(manufacturer_id=maker.id, reference="sw-100 x", name="Duplicate"))
    updated = service.update(first.id, ProductUpdate(name="Demo Switch Updated"), "update-1")
    assert updated.name == "Demo Switch Updated"
    archived = service.archive(first.id, "archive-1")
    assert archived.status == "archived" and archived.archived_at is not None
    assert service.list(20, 0).total == 0
    assert service.list(20, 0, status="archived").total == 1
    events = {event.event_type for event in db.query(AuditEvent).filter_by(aggregate_id=first.id)}
    assert events >= {"PRODUCT_CREATED", "PRODUCT_UPDATED", "PRODUCT_ARCHIVED"}


def test_typed_specifications_unknown_values_and_category_guard(db):
    service = ProductService(db)
    maker = manufacturer(db, "Second Fictional Manufacturer")
    switch = category(service)
    camera = category(service, "DEMO_CAMERA")
    integer_def = service.create_definition(
        AttributeDefinitionCreate(
            category_id=switch.id,
            code="PORT_COUNT",
            label="Port count",
            value_type=AttributeValueType.INTEGER,
        )
    )
    decimal_def = service.create_definition(
        AttributeDefinitionCreate(
            category_id=switch.id,
            code="POWER",
            label="Power",
            value_type=AttributeValueType.DECIMAL,
            unit="W",
        )
    )
    bool_def = service.create_definition(
        AttributeDefinitionCreate(
            category_id=switch.id,
            code="POE",
            label="PoE",
            value_type=AttributeValueType.BOOLEAN,
        )
    )
    product = service.create(
        ProductCreate(manufacturer_id=maker.id, category_id=switch.id, reference="SW-200", name="Switch")
    )
    assert service.add_specification(product.id, integer_def.id, SpecificationValue(value=24)).value == 24
    assert (
        service.add_specification(product.id, decimal_def.id, SpecificationValue(value=12.5, unit="watts")).value
        == "12.5"
    )
    assert service.add_specification(product.id, bool_def.id, SpecificationValue(value=False)).value is False
    invalid_def = service.create_definition(
        AttributeDefinitionCreate(
            category_id=switch.id,
            code="INVALID_INTEGER",
            label="Invalid integer probe",
            value_type=AttributeValueType.INTEGER,
        )
    )
    with pytest.raises(ValidationAppError):
        service.add_specification(product.id, invalid_def.id, SpecificationValue(value=True))
    with pytest.raises(ConflictAppError):
        service.add_specification(product.id, integer_def.id, SpecificationValue(value=48))
    with pytest.raises(ConflictAppError):
        service.add_specification(
            product.id,
            service.create_definition(
                AttributeDefinitionCreate(
                    category_id=camera.id,
                    code="RESOLUTION",
                    label="Resolution",
                    value_type=AttributeValueType.STRING,
                )
            ).id,
            SpecificationValue(value="4MP"),
        )
    unknown_def = service.create_definition(
        AttributeDefinitionCreate(
            category_id=switch.id,
            code="VLAN",
            label="VLAN",
            value_type=AttributeValueType.INTEGER,
        )
    )
    unknown = service.add_specification(product.id, unknown_def.id, SpecificationValue(unknown=True))
    assert unknown.unknown is True and unknown.value is None


def test_all_specification_types_and_validation_errors(db):
    service = ProductService(db)
    maker = manufacturer(db, "Typed Manufacturer")
    cat = category(service, "DEMO_TYPED")
    definitions = {}
    for code, value_type, allowed in (
        ("DECIMAL", AttributeValueType.DECIMAL, []),
        ("BOOLEAN", AttributeValueType.BOOLEAN, []),
        ("STRING", AttributeValueType.STRING, []),
        ("ENUM", AttributeValueType.ENUM, ["indoor", "outdoor"]),
        ("LIST", AttributeValueType.LIST, ["copper", "fiber"]),
    ):
        definitions[code] = service.create_definition(
            AttributeDefinitionCreate(
                category_id=cat.id,
                code=code,
                label=code,
                value_type=value_type,
                unit="W" if code == "DECIMAL" else None,
                allowed_values=allowed,
            )
        )
    product = service.create(
        ProductCreate(manufacturer_id=maker.id, category_id=cat.id, reference="TYPED-1", name="Typed")
    )
    assert (
        service.add_specification(
            product.id, definitions["DECIMAL"].id, SpecificationValue(value=Decimal("1.25"))
        ).value
        == "1.25"
    )
    assert (
        service.add_specification(product.id, definitions["BOOLEAN"].id, SpecificationValue(value=True)).value is True
    )
    assert (
        service.add_specification(product.id, definitions["STRING"].id, SpecificationValue(value="text")).value
        == "text"
    )
    assert (
        service.add_specification(product.id, definitions["ENUM"].id, SpecificationValue(value="indoor")).value
        == "indoor"
    )
    assert service.add_specification(
        product.id, definitions["LIST"].id, SpecificationValue(value=["copper"])
    ).value == ["copper"]
    invalid_product = service.create(
        ProductCreate(manufacturer_id=maker.id, category_id=cat.id, reference="TYPED-INVALID", name="Invalid probes")
    )
    invalid_cases = (
        (definitions["DECIMAL"].id, SpecificationValue(value=True)),
        (definitions["DECIMAL"].id, SpecificationValue(value="not-decimal")),
        (definitions["BOOLEAN"].id, SpecificationValue(value=1)),
        (definitions["STRING"].id, SpecificationValue(value=1)),
        (definitions["ENUM"].id, SpecificationValue(value="unknown")),
        (definitions["LIST"].id, SpecificationValue(value="copper")),
        (definitions["LIST"].id, SpecificationValue(value=["steel"])),
    )
    for definition_id, value in invalid_cases:
        with pytest.raises(ValidationAppError):
            service.add_specification(invalid_product.id, definition_id, value)
    with pytest.raises(ValidationAppError):
        service.add_specification(invalid_product.id, definitions["DECIMAL"].id, SpecificationValue(value=2, unit="V"))


def test_search_pagination_documents_and_evidence(db):
    service = ProductService(db)
    maker = manufacturer(db, "Evidence Test Manufacturer")
    cat = category(service, "DEMO_UPS")
    definition = service.create_definition(
        AttributeDefinitionCreate(
            category_id=cat.id,
            code="CAPACITY",
            label="Capacity",
            value_type=AttributeValueType.INTEGER,
            unit="watts",
        )
    )
    product = service.create(
        ProductCreate(manufacturer_id=maker.id, category_id=cat.id, reference="UPS-1", name="Demo UPS")
    )
    specification = service.add_specification(product.id, definition.id, SpecificationValue(value=1000))
    document = Document(logical_key="evidence-sheet", manufacturer_id=maker.id)
    db.add(document)
    db.flush()
    version = DocumentVersion(
        document_id=document.id,
        version=1,
        sha256="b" * 64,
        filename="evidence.pdf",
        mime_type="application/pdf",
        size_bytes=12,
        status="active",
        storage_key="test/evidence.pdf",
    )
    db.add(version)
    db.commit()
    association = service.add_document(
        product.id, ProductDocumentCreate(document_version_id=version.id, role="datasheet")
    )
    assert association.document_version_id == version.id
    evidence = service.add_evidence(
        product.id,
        specification.id,
        SpecificationEvidenceCreate(document_version_id=version.id, page_number=3, location="Power", excerpt="1000 W"),
    )
    assert evidence.page_number == 3
    result = service.list(1, 0, manufacturer_id=maker.id, domain="NETWORKING", search="UPS")
    assert result.total == 1 and result.items[0].specifications[0].evidence[0].excerpt == "1000 W"
    assert service.documents(product.id)[0].role == "datasheet"


def test_product_update_and_association_error_paths(db):
    service = ProductService(db)
    maker = manufacturer(db, "Update Manufacturer")
    cat = category(service, "DEMO_UPDATE")
    second_cat = category(service, "DEMO_UPDATE_TWO")
    first = service.create(ProductCreate(manufacturer_id=maker.id, category_id=cat.id, reference="UP-1", name="One"))
    second = service.create(ProductCreate(manufacturer_id=maker.id, category_id=cat.id, reference="UP-2", name="Two"))
    with pytest.raises(NotFoundAppError):
        service.update("missing", ProductUpdate(name="X"))
    with pytest.raises(ConflictAppError):
        service.update(first.id, ProductUpdate(reference="up-2"))
    changed = service.update(
        first.id,
        ProductUpdate(
            reference=" UP-3 ", category_id=second_cat.id, description="D", version="v2", extra_data={"x": 1}
        ),
    )
    assert changed.normalized_reference == "up-3" and changed.category_id == second_cat.id
    assert service.update(first.id, ProductUpdate(category_id=None)).category_id is None
    with pytest.raises(NotFoundAppError):
        service.archive("missing")
    service.archive(second.id)
    with pytest.raises(ConflictAppError):
        service.create(ProductCreate(manufacturer_id=maker.id, reference="UP-2", name="Archived ref"))


def test_missing_entities_and_rollback(db):
    service = ProductService(db)
    with pytest.raises(NotFoundAppError):
        service.get("missing")
    with pytest.raises(NotFoundAppError):
        service.create(ProductCreate(manufacturer_id="missing", reference="X", name="X"))
    maker = manufacturer(db, "Rollback Manufacturer")
    original_commit = db.commit
    db.commit = lambda: (_ for _ in ()).throw(RuntimeError("rollback"))
    with pytest.raises(RuntimeError):
        service.create(ProductCreate(manufacturer_id=maker.id, reference="ROLLBACK", name="Rollback"))
    db.commit = original_commit
    assert db.query(Product).filter_by(reference="ROLLBACK").count() == 0


def test_specification_update_and_document_evidence_errors(db):
    service = ProductService(db)
    maker = manufacturer(db, "Association Manufacturer")
    other_maker = manufacturer(db, "Other Association Manufacturer")
    cat = category(service, "DEMO_ASSOC")
    definition = service.create_definition(
        AttributeDefinitionCreate(
            category_id=cat.id, code="VALUE", label="Value", value_type=AttributeValueType.INTEGER
        )
    )
    product = service.create(
        ProductCreate(manufacturer_id=maker.id, category_id=cat.id, reference="AS-1", name="Association")
    )
    specification = service.add_specification(product.id, definition.id, SpecificationValue(value=1))
    updated = service.update_specification(product.id, specification.id, SpecificationValue(value=2))
    assert updated.value == 2
    with pytest.raises(NotFoundAppError):
        service.update_specification("missing", specification.id, SpecificationValue(value=3))
    with pytest.raises(NotFoundAppError):
        service.update_specification(product.id, "missing", SpecificationValue(value=3))
    with pytest.raises(NotFoundAppError):
        service.add_document("missing", ProductDocumentCreate(document_version_id="missing"))
    with pytest.raises(NotFoundAppError):
        service.add_evidence("missing", specification.id, SpecificationEvidenceCreate(document_version_id="missing"))
    assert service.documents(product.id) == []
    document = Document(logical_key="wrong-owner", manufacturer_id=other_maker.id)
    db.add(document)
    db.flush()
    version = DocumentVersion(
        document_id=document.id,
        version=1,
        sha256="c" * 64,
        filename="wrong.pdf",
        mime_type="application/pdf",
        size_bytes=1,
        status="active",
        storage_key="test/wrong.pdf",
    )
    db.add(version)
    db.commit()
    with pytest.raises(ConflictAppError):
        service.add_document(product.id, ProductDocumentCreate(document_version_id=version.id))
    with pytest.raises(ConflictAppError):
        service.add_evidence(
            product.id,
            specification.id,
            SpecificationEvidenceCreate(document_version_id=version.id),
        )
