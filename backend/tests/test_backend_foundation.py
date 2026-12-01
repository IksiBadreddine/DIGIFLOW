"""Focused offline checks for the S1-T03 foundation."""

from __future__ import annotations

import os
from io import BytesIO

from fastapi.testclient import TestClient
from reportlab.pdfgen import canvas


def make_pdf() -> bytes:
    stream = BytesIO()
    document = canvas.Canvas(stream)
    document.drawString(72, 720, "DIGIFLOW PDF foundation demonstration")
    document.save()
    return stream.getvalue()


def test_foundation_routes_and_request_id():
    from app.main import create_app

    response = TestClient(create_app()).get("/api/v1/health/live", headers={"X-Request-ID": "test-request"})
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.headers["X-Request-ID"] == "test-request"


def test_document_validation_error_is_structured():
    from app.main import create_app

    response = TestClient(create_app()).post(
        "/api/v1/documents/extract",
        files={"file": ("notes.txt", b"not a pdf", "text/plain")},
    )
    assert response.status_code == 422
    assert response.json()["error"] == "validation_error"
    assert response.json()["request_id"]


def test_pdf_extraction_and_temporary_cleanup():
    from app.modules.documents.service import extract_pdf

    result = extract_pdf(make_pdf(), "demo.pdf")
    assert result.status.value == "completed"
    assert "DIGIFLOW PDF foundation" in result.full_text
    assert not os.path.exists(result.file_path)


def run_all():
    test_foundation_routes_and_request_id()
    test_document_validation_error_is_structured()
    test_pdf_extraction_and_temporary_cleanup()
    print("backend foundation checks: 3 passed")


if __name__ == "__main__":
    run_all()
