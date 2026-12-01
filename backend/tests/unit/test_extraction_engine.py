from __future__ import annotations

from pathlib import Path

import pytest

from app.ai.extraction.docling import DoclingExtractor
from app.ai.extraction.factory import ExtractorFactory
from app.ai.extraction.legacy import LegacyExtractor
from app.ai.extraction.normalization import normalize_docling_dict
from app.ai.extraction.protocol import ExtractionError, ExtractorUnavailableError
from app.ai.extraction.schemas import Availability, ExtractionStatus
from config import Settings

CORPUS = Path(__file__).resolve().parents[3] / "experiments/document_extraction/corpus/generated"


@pytest.mark.parametrize(
    "filename,expected",
    [
        ("01_simple_native.pdf", "SIMPLE-001"),
        ("02_multicolumn.pdf", "COL-01"),
        ("03_datasheet_table.pdf", "TAB-003"),
        ("04_merged_cells.pdf", "MERGED-TABLE-001"),
        ("05_scanned.pdf", "SCAN-001"),
        ("08_sample.docx", "DOCX-001"),
        ("09_sample.xlsx", "XLSX-MERGED-001"),
        ("10_sample.png", "PNG-001"),
    ],
)
def test_docling_extracts_real_synthetic_formats(filename, expected):
    result = DoclingExtractor().extract(CORPUS / filename)
    assert result.status is ExtractionStatus.COMPLETED
    assert expected in result.full_text
    assert result.source.sha256
    assert result.provenance.engine_version == "2.60.0"
    assert result.provenance.remote_services_disabled is True


def test_docling_tables_and_coordinates_are_normalized():
    result = DoclingExtractor().extract(CORPUS / "03_datasheet_table.pdf")
    assert result.field_status["tables"] is Availability.PRESENT
    assert result.field_status["coordinates"] is Availability.PRESENT
    table = result.tables[0]
    assert table.headers == ["Marker", "Equipment", "Quantity", "Unit", "Throughput"]
    assert table.rows[0] == ["TAB-001", "Synthetic switch", "24", "ports", "1 Gbps"]
    assert all(cell.bbox is not None for cell in table.cells)


def test_invalid_document_is_rejected_without_network(tmp_path):
    invalid = tmp_path / "invalid.pdf"
    invalid.write_bytes(b"not a PDF")
    with pytest.raises(ExtractionError, match="Échec Docling"):
        DoclingExtractor().extract(invalid)


def test_missing_artifacts_is_explicit(tmp_path):
    settings = Settings(extraction_artifacts_path=tmp_path / "missing")
    with pytest.raises(ExtractorUnavailableError, match="artefacts"):
        DoclingExtractor(settings).extract(CORPUS / "01_simple_native.pdf")


def test_legacy_adapter_exposes_unsupported_coordinates():
    result = LegacyExtractor().extract(CORPUS / "01_simple_native.pdf")
    assert result.engine == "legacy"
    assert result.field_status["coordinates"] is Availability.UNSUPPORTED
    assert result.warnings


def test_factory_uses_controlled_legacy_fallback(monkeypatch):
    settings = Settings(extraction_fallback_legacy=True)
    expected = LegacyExtractor().extract(CORPUS / "01_simple_native.pdf")

    def unavailable(self, path):
        raise ExtractionError("Docling indisponible")

    monkeypatch.setattr(DoclingExtractor, "extract", unavailable)
    monkeypatch.setattr(LegacyExtractor, "extract", lambda self, path: expected)
    result = ExtractorFactory(settings).extract(CORPUS / "01_simple_native.pdf")
    assert result.engine == "legacy"
    assert any("repli legacy" in warning for warning in result.warnings)


def test_normalization_preserves_pages_blocks_tables_images_and_provenance(tmp_path):
    source = tmp_path / "fixture.pdf"
    source.write_bytes(b"synthetic")
    document = {
        "origin": {"mimetype": "application/pdf"},
        "pages": {"1": {"page_no": 1, "size": {"width": 100, "height": 200}}},
        "texts": [
            {
                "text": "Heading",
                "label": "section_header",
                "level": 1,
                "prov": [{"page_no": 1, "bbox": {"l": 1, "t": 2, "r": 3, "b": 4, "coord_origin": "TOPLEFT"}}],
            },
            {"text": "Body", "prov": [{"page_no": 1, "bbox": None}]},
        ],
        "tables": [
            {
                "prov": [{"page_no": 1, "bbox": {"l": 5, "t": 6, "r": 7, "b": 8}}],
                "data": {
                    "table_cells": [
                        {
                            "text": "Header",
                            "start_row_offset_idx": 0,
                            "start_col_offset_idx": 0,
                            "column_header": True,
                            "bbox": {"l": 1, "t": 1, "r": 2, "b": 2},
                        },
                        {"text": "Value", "start_row_offset_idx": 1, "start_col_offset_idx": 0},
                    ]
                },
            }
        ],
        "pictures": [{"prov": [{"page_no": 1, "bbox": {"l": 9, "t": 9, "r": 10, "b": 10}}]}],
        "_markdown": "Heading\nBody",
    }
    result = normalize_docling_dict(
        document,
        source_path=source,
        engine_version="test",
        device_requested="cpu",
        device_used="cpu",
        artifacts_path="models",
    )
    assert result.metadata.page_count == 1
    assert result.pages[0].blocks[0].bbox.origin == "TOPLEFT"
    assert result.tables[0].headers == ["Header"]
    assert result.tables[0].rows == [["Value"]]
    assert result.images[0].bbox is not None
    assert result.provenance.model_versions["layout"]


def test_factory_cpu_fallback_is_logged(monkeypatch):
    settings = Settings(extraction_device="mps", extraction_allow_cpu_fallback=True, extraction_fallback_legacy=False)
    expected = LegacyExtractor().extract(CORPUS / "01_simple_native.pdf")

    calls = []

    def unavailable(self, path):
        calls.append(self.settings.extraction_device)
        if self.settings.extraction_device == "mps":
            raise ExtractionError("MPS indisponible")
        return expected

    monkeypatch.setattr(DoclingExtractor, "extract", unavailable)
    result = ExtractorFactory(settings).extract(CORPUS / "01_simple_native.pdf")
    assert calls == ["mps", "cpu"]
    assert result.provenance.device_used == "cpu"
    assert any("MPS" in warning for warning in result.warnings)
