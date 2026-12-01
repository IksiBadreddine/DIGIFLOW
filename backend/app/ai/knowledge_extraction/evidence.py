from __future__ import annotations

from .schemas import Evidence, ExtractionFragment, KnowledgeCandidate


class EvidenceValidationError(ValueError):
    pass


def validate_candidate(candidate: KnowledgeCandidate, fragments: dict[str, ExtractionFragment]) -> None:
    evidence = candidate.evidence
    fragment = fragments.get(evidence.fragment_id)
    if fragment is None:
        raise EvidenceValidationError(f"fragment not found: {evidence.fragment_id}")
    if evidence.document_id != fragment.document_id or evidence.document_version_id != fragment.document_version_id:
        raise EvidenceValidationError("evidence document/version does not match fragment")
    if evidence.extraction_run_id != fragment.extraction_run_id:
        raise EvidenceValidationError("evidence extraction run does not match fragment")
    if evidence.quote and evidence.quote not in fragment.text:
        raise EvidenceValidationError("evidence quote is not present in fragment text")
    if candidate.value_original is not None and candidate.status == "present":
        haystack = fragment.text.lower()
        value_text = str(candidate.value_original).lower()
        unit_text = (candidate.unit_original or "").lower()
        if value_text not in haystack and value_text not in {
            str(x).lower() for x in fragment.payload.get("values", [])
        }:
            raise EvidenceValidationError("fragment does not support the proposed value")
        if (
            unit_text
            and unit_text not in haystack
            and unit_text not in {str(x).lower() for x in fragment.payload.get("units", [])}
        ):
            raise EvidenceValidationError("fragment does not support the proposed unit")


def evidence_for(fragment: ExtractionFragment, quote: str | None = None, **location: int | float) -> Evidence:
    position = None
    if fragment.bounding_box:
        position = {
            key: float(value) for key, value in fragment.bounding_box.items() if isinstance(value, (int, float))
        }
    return Evidence(
        document_id=fragment.document_id,
        document_version_id=fragment.document_version_id,
        extraction_run_id=fragment.extraction_run_id,
        fragment_id=fragment.fragment_id,
        page=fragment.page,
        quote=quote,
        position=position or None,
        **location,
    )
