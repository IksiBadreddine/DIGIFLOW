from __future__ import annotations

import pytest

from app.ai.knowledge_extraction.conflicts import detect_conflicts
from app.ai.knowledge_extraction.context import build_context, from_orm_fragments
from app.ai.knowledge_extraction.evidence import EvidenceValidationError, validate_candidate
from app.ai.knowledge_extraction.schemas import (
    Evidence,
    ExtractionFragment,
    ExtractionMethod,
    KnowledgeCandidate,
    KnowledgeStatus,
    ReferenceData,
)
from app.ai.knowledge_extraction.service import KnowledgeExtractionService
from app.ai.knowledge_extraction.tables import merged_value, table_rows
from app.ai.knowledge_extraction.units import parse_value


def fragment(text: str, *, payload: dict | None = None, fragment_id: str = "f1") -> ExtractionFragment:
    return ExtractionFragment(
        fragment_id=fragment_id,
        document_id="d1",
        document_version_id="v1",
        extraction_run_id="r1",
        text=text,
        page=2,
        payload=payload or {},
    )


def test_units_numeric_boolean_and_conversion():
    assert parse_value("1.5 kW")[:3] == (1500, "W", "number")
    assert parse_value("false")[:3] == (False, None, "boolean")
    assert parse_value("zero")[:3] == ("zero", None, "string")


def test_table_rows_and_merged_cells():
    f = fragment("Maker | P1", payload={"rows": [{"manufacturer": "Maker", "reference": "P1", "value": "2", "row": 1}]})
    assert table_rows(f)[0]["reference"] == "P1"
    assert merged_value({"manufacturer": ""}, "manufacturer", "Maker") == "Maker"


def test_table_header_aliases_are_normalized():
    f = fragment(
        "P1 | 5 | kW",
        payload={"headers": ["Marker", "Equipment", "Quantity", "Unit"], "rows": [["P1", "UPS", "5", "kW"]]},
    )
    rows = table_rows(f)
    assert rows[0]["reference"] == "P1"
    assert rows[0]["name"] == "UPS"
    assert rows[0]["value"] == "5"


def test_context_orders_fragments_and_adapts_orm_like_objects():
    class Item:
        id = "f2"
        document_version_id = "v1"
        extraction_run_id = "r1"
        text = "later"
        content = "later"
        fragment_type = "text"
        page_number = 2
        bounding_box = None
        payload = {}
        provenance = {}
        source_metadata = {}

    ordered = build_context(
        [
            fragment(
                "first",
                fragment_id="f1",
            ),
            ExtractionFragment.model_validate(
                {
                    "fragment_id": "f0",
                    "document_id": "d1",
                    "document_version_id": "v1",
                    "extraction_run_id": "r1",
                    "page": 1,
                }
            ),
        ]
    )
    assert ordered[0].page == 1
    assert from_orm_fragments([Item()], "d1")[0].fragment_id == "f2"


def test_service_extracts_table_and_empty_references():
    f = fragment(
        "Maker | P1 | capacity | 2 kW | true",
        payload={
            "rows": [
                {
                    "manufacturer": "Maker",
                    "reference": "P1",
                    "attribute": "capacity",
                    "value": "2",
                    "unit": "kW",
                    "row": 1,
                }
            ]
        },
    )
    result = KnowledgeExtractionService().extract([f], ReferenceData())
    assert result.candidates[0].value_normalized == 2000
    assert result.candidates[0].unit_normalized == "W"
    assert result.candidates[0].status == KnowledgeStatus.PRESENT


def test_service_extracts_french_text_and_preserves_false():
    f = fragment("Fabricant: Aster. Référence: A-1. Catégorie: switch. Capacité nominale: 0 W. Option: false.")
    result = KnowledgeExtractionService().extract([f])
    values = {candidate.attribute_original: candidate.value_normalized for candidate in result.candidates}
    assert values["Capacité nominale"] == 0
    assert values["Option"] is False


def test_unknown_attribute_is_retained_without_reference_dictionary():
    f = fragment("Fabricant: Aster. Référence: A-1. CustomMetric: 7 V.")
    result = KnowledgeExtractionService().extract([f], ReferenceData())
    assert any(candidate.attribute_normalized is None for candidate in result.candidates)


@pytest.mark.parametrize(
    ("raw", "status"),
    [
        ("not specified", KnowledgeStatus.UNKNOWN),
        ("not supported", KnowledgeStatus.UNSUPPORTED),
        ("unclear", KnowledgeStatus.AMBIGUOUS),
    ],
)
def test_explicit_non_present_statuses_are_distinguished(raw, status):
    f = fragment(f"Fabricant: Aster. Référence: A-1. Support: {raw}.")
    result = KnowledgeExtractionService().extract([f])
    assert result.candidates[0].status == status


def test_invalid_evidence_fragment_is_rejected():
    candidate = KnowledgeCandidate(
        document_id="d1",
        document_version_id="v1",
        extraction_run_id="r1",
        fragment_id="bad",
        product_reference="P1",
        attribute_original="capacity",
        value_original="2",
        value_normalized=2,
        evidence=Evidence(document_id="d1", document_version_id="v1", extraction_run_id="r1", fragment_id="bad"),
        method=ExtractionMethod.LABEL_RULE,
    )
    with pytest.raises(EvidenceValidationError):
        validate_candidate(candidate, {"f1": fragment("capacity: 2")})


def test_invalid_value_quote_is_rejected():
    f = fragment("capacity: 2 kW")
    candidate = KnowledgeCandidate(
        document_id="d1",
        document_version_id="v1",
        extraction_run_id="r1",
        fragment_id="f1",
        product_reference="P1",
        attribute_original="capacity",
        value_original="9",
        value_normalized=9,
        evidence=Evidence(document_id="d1", document_version_id="v1", extraction_run_id="r1", fragment_id="f1"),
        method=ExtractionMethod.LABEL_RULE,
    )
    with pytest.raises(EvidenceValidationError):
        validate_candidate(candidate, {"f1": f})


def test_conflicts_are_preserved():
    candidates = []
    for value, fragment_id in (("10", "f1"), ("12", "f2")):
        fragment(f"capacity: {value}", fragment_id=fragment_id)
        candidates.append(
            KnowledgeCandidate(
                document_id="d1",
                document_version_id="v1",
                extraction_run_id="r1",
                fragment_id=fragment_id,
                product_reference="P1",
                attribute_original="capacity",
                value_original=value,
                value_normalized=int(value),
                evidence=Evidence(
                    document_id="d1", document_version_id="v1", extraction_run_id="r1", fragment_id=fragment_id
                ),
                method=ExtractionMethod.LABEL_RULE,
            )
        )
    conflicts = detect_conflicts(candidates)
    assert len(conflicts) == 1
    assert all(candidate.status == KnowledgeStatus.CONFLICT for candidate in candidates)


def test_assistant_is_disabled_by_default():
    f = fragment("Fabricant: Aster. Référence: A-1. Capacity: 2 kW.")
    result = KnowledgeExtractionService().extract([f])
    assert result.assistant_enabled is False


def test_optional_assistant_rejections_are_warnings():
    class Assistant:
        def propose(self, fragments, deterministic):
            return [
                {
                    "document_id": "d1",
                    "document_version_id": "v1",
                    "extraction_run_id": "r1",
                    "fragment_id": "missing",
                    "attribute_original": "x",
                    "evidence": {
                        "document_id": "d1",
                        "document_version_id": "v1",
                        "extraction_run_id": "r1",
                        "fragment_id": "missing",
                    },
                    "method": "llm_assisted_proposal",
                }
            ]

    f = fragment("Fabricant: Aster. Référence: A-1. Capacity: 2 kW.")
    result = KnowledgeExtractionService(assistant_enabled=True).extract([f], assistant=Assistant())
    assert result.assistant_enabled is True
    assert any("assistant proposal rejected" in warning for warning in result.warnings)
