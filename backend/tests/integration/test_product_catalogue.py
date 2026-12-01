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


def test_product_catalogue_rest_three_categories_and_evidence():
    _isolated()
    from app.core.database import get_db
    from app.infrastructure.storage.minio_adapter import MinioStorage
    from app.main import create_app
    from app.modules.documents.models import AuditEvent, Document, DocumentVersion
    from app.modules.manufacturers.models import Manufacturer, ManufacturerAlias
    from app.modules.products.models import (
        AttributeDefinition,
        Product,
        ProductCategory,
        ProductDocument,
        ProductSpecification,
        SpecificationEvidence,
    )

    client = TestClient(create_app())
    suffix = uuid4().hex
    manufacturer_response = client.post(
        "/api/v1/manufacturers",
        json={"name": f"S2-T03 Fictional Manufacturer {suffix}", "domains": ["NETWORKING"]},
    )
    assert manufacturer_response.status_code == 201
    manufacturer_id = manufacturer_response.json()["id"]

    categories = {}
    for code, name, domain in (
        ("DEMO_SWITCH", "Demo Switch", "NETWORKING"),
        ("DEMO_CAMERA", "Demo IP Camera", "VIDEO_SURVEILLANCE"),
        ("DEMO_UPS", "Demo UPS", "DATA_CENTER"),
    ):
        response = client.post(
            "/api/v1/product-categories",
            json={"code": f"{code}_{suffix}", "name": name, "domains": [domain]},
        )
        assert response.status_code == 201
        categories[code] = response.json()

    definitions = {}
    definition_payloads = {
        "DEMO_SWITCH": {
            "code": f"PORT_COUNT_{suffix}",
            "label": "Port count",
            "value_type": "integer",
        },
        "DEMO_CAMERA": {
            "code": f"RESOLUTION_{suffix}",
            "label": "Resolution",
            "value_type": "enum",
            "allowed_values": ["4MP", "8MP"],
        },
        "DEMO_UPS": {
            "code": f"CAPACITY_{suffix}",
            "label": "Capacity",
            "value_type": "decimal",
            "unit": "watts",
        },
    }
    for category_code, payload in definition_payloads.items():
        response = client.post(
            "/api/v1/attribute-definitions",
            json={"category_id": categories[category_code]["id"], **payload},
        )
        assert response.status_code == 201
        definitions[category_code] = response.json()

    invalid_unit = client.post(
        "/api/v1/attribute-definitions",
        json={
            "category_id": categories["DEMO_SWITCH"]["id"],
            "code": f"BAD_UNIT_{suffix}",
            "label": "Bad unit",
            "value_type": "integer",
            "unit": "furlong",
        },
    )
    assert invalid_unit.status_code == 422

    products = {}
    product_payloads = {
        "DEMO_SWITCH": ("FICT-SWITCH-" + suffix, "Fictitious Switch"),
        "DEMO_CAMERA": ("FICT-CAMERA-" + suffix, "Fictitious IP Camera"),
        "DEMO_UPS": ("FICT-UPS-" + suffix, "Fictitious UPS"),
    }
    for category_code, (reference, name) in product_payloads.items():
        response = client.post(
            "/api/v1/products",
            json={
                "manufacturer_id": manufacturer_id,
                "category_id": categories[category_code]["id"],
                "reference": reference,
                "name": name,
                "extra_data": {"fixture": "S2-T03", "verified": False},
            },
        )
        assert response.status_code == 201
        products[category_code] = response.json()

    duplicate = client.post(
        "/api/v1/products",
        json={
            "manufacturer_id": manufacturer_id,
            "reference": product_payloads["DEMO_SWITCH"][0].lower(),
            "name": "Duplicate",
        },
    )
    assert duplicate.status_code == 409

    typed_values = {
        "DEMO_SWITCH": {"value": 24},
        "DEMO_CAMERA": {"value": "4MP"},
        "DEMO_UPS": {"value": 1000, "unit": "W"},
    }
    for category_code, value in typed_values.items():
        response = client.post(
            f"/api/v1/products/{products[category_code]['id']}/specifications/{definitions[category_code]['id']}",
            json=value,
        )
        assert response.status_code == 201
    mismatch = client.post(
        f"/api/v1/products/{products['DEMO_SWITCH']['id']}/specifications/{definitions['DEMO_CAMERA']['id']}",
        json={"value": "4MP"},
    )
    assert mismatch.status_code == 409

    listing = client.get(
        "/api/v1/products",
        params={"manufacturer_id": manufacturer_id, "domain": "NETWORKING", "search": "Switch", "limit": 1},
    )
    assert listing.status_code == 200
    assert listing.json()["total"] == 1 and len(listing.json()["items"]) == 1
    manufacturer_products = client.get(f"/api/v1/manufacturers/{manufacturer_id}/products")
    assert manufacturer_products.status_code == 200 and manufacturer_products.json()["total"] == 3

    pdf_content = b"%PDF-1.4 fictitious catalogue evidence " + suffix.encode()
    document_response = client.post(
        "/api/v1/documents",
        files={"file": (f"catalogue-{suffix}.pdf", pdf_content, "application/pdf")},
        data={"manufacturer_id": manufacturer_id, "domains": "NETWORKING"},
    )
    assert document_response.status_code == 201
    document = document_response.json()
    version_id = document["current_version"]["id"]
    storage_key = document["current_version"]["storage_key"]
    product_id = products["DEMO_SWITCH"]["id"]
    product_document = client.post(
        f"/api/v1/products/{product_id}/documents",
        json={"document_version_id": version_id, "role": "datasheet"},
    )
    assert product_document.status_code == 201
    specification_id = client.get(f"/api/v1/products/{product_id}").json()["specifications"][0]["id"]
    evidence = client.post(
        f"/api/v1/products/{product_id}/specifications/{specification_id}/evidence",
        json={"document_version_id": version_id, "page_number": 4, "location": "Ports", "excerpt": "24 ports"},
    )
    assert evidence.status_code == 201
    assert client.get(f"/api/v1/products/{product_id}").json()["specifications"][0]["evidence"][0]["page_number"] == 4

    archived = client.post(f"/api/v1/products/{products['DEMO_UPS']['id']}/archive")
    assert archived.status_code == 200
    assert client.get("/api/v1/products", params={"manufacturer_id": manufacturer_id}).json()["total"] == 2
    assert (
        client.get("/api/v1/products", params={"manufacturer_id": manufacturer_id, "status": "archived"}).json()[
            "total"
        ]
        == 1
    )

    with ThreadPoolExecutor(max_workers=2) as pool:
        concurrent = list(
            pool.map(
                lambda index: client.post(
                    "/api/v1/products",
                    json={
                        "manufacturer_id": manufacturer_id,
                        "reference": f"CONCURRENT-{suffix}",
                        "name": f"Concurrent {index}",
                    },
                ),
                (1, 2),
            )
        )
    assert sorted(response.status_code for response in concurrent) == [201, 409]
    concurrent_ids = [response.json()["id"] for response in concurrent if response.status_code == 201]

    db = next(get_db())
    try:
        product_ids = [item["id"] for item in products.values()]
        events = db.query(AuditEvent).filter(AuditEvent.aggregate_id.in_([*product_ids, manufacturer_id])).all()
        assert {event.event_type for event in events} >= {
            "PRODUCT_CREATED",
            "PRODUCT_SPECIFICATION_CREATED",
            "PRODUCT_DOCUMENT_ASSOCIATED",
            "SPECIFICATION_EVIDENCE_CREATED",
            "PRODUCT_ARCHIVED",
        }
        product_ids = product_ids + concurrent_ids
        db.query(SpecificationEvidence).filter(
            SpecificationEvidence.specification_id.in_(
                db.query(ProductSpecification.id).filter(ProductSpecification.product_id.in_(product_ids))
            )
        ).delete(synchronize_session=False)
        db.query(ProductDocument).filter(ProductDocument.product_id.in_(product_ids)).delete(synchronize_session=False)
        db.query(ProductSpecification).filter(ProductSpecification.product_id.in_(product_ids)).delete(
            synchronize_session=False
        )
        db.query(AuditEvent).filter(AuditEvent.aggregate_id.in_([*product_ids, manufacturer_id])).delete(
            synchronize_session=False
        )
        db.query(Product).filter(Product.id.in_(product_ids)).delete(synchronize_session=False)
        category_ids = [item["id"] for item in categories.values()]
        definition_ids = [item["id"] for item in definitions.values()]
        db.query(AuditEvent).filter(AuditEvent.aggregate_id.in_([*category_ids, *definition_ids])).delete(
            synchronize_session=False
        )
        db.query(AttributeDefinition).filter(AttributeDefinition.id.in_(definition_ids)).delete(
            synchronize_session=False
        )
        db.query(ProductCategory).filter(ProductCategory.id.in_(category_ids)).delete(synchronize_session=False)
        db.query(AuditEvent).filter(AuditEvent.aggregate_id.in_([manufacturer_id, document["id"]])).delete(
            synchronize_session=False
        )
        db.query(DocumentVersion).filter_by(document_id=document["id"]).delete(synchronize_session=False)
        db.query(Document).filter_by(id=document["id"]).delete(synchronize_session=False)
        db.query(ManufacturerAlias).filter_by(manufacturer_id=manufacturer_id).delete(synchronize_session=False)
        db.query(Manufacturer).filter_by(id=manufacturer_id).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()
    MinioStorage().delete(storage_key)
