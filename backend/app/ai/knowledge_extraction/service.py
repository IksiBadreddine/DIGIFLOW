from __future__ import annotations

from .conflicts import detect_conflicts
from .context import build_context
from .evidence import EvidenceValidationError, validate_candidate
from .protocol import LLMKnowledgeAssistant
from .schemas import ExtractionFragment, KnowledgeCandidate, KnowledgeExtractionResult, ReferenceData
from .specifications import candidates_from_fragment


class KnowledgeExtractionService:
    """Deterministic-first extraction; optional assistance is non-destructive."""

    def __init__(self, *, assistant_enabled: bool = False):
        self.assistant_enabled = assistant_enabled

    def extract(
        self,
        fragments: list[ExtractionFragment],
        references: ReferenceData | None = None,
        assistant: LLMKnowledgeAssistant | None = None,
    ) -> KnowledgeExtractionResult:
        if not fragments:
            raise ValueError("at least one normalized fragment is required")
        references = references or ReferenceData()
        context = build_context(fragments)
        first = context[0]
        candidates = [candidate for fragment in context for candidate in candidates_from_fragment(fragment, references)]
        valid: list = []
        warnings: list[str] = []
        fragment_map = {fragment.fragment_id: fragment for fragment in context}
        for candidate in candidates:
            try:
                validate_candidate(candidate, fragment_map)
                valid.append(candidate)
            except EvidenceValidationError as exc:
                warnings.append(str(exc))
        conflicts = detect_conflicts(valid)
        result = KnowledgeExtractionResult(
            document_id=first.document_id,
            document_version_id=first.document_version_id,
            extraction_run_id=first.extraction_run_id,
            candidates=valid,
            conflicts=conflicts,
            warnings=warnings,
            assistant_enabled=False,
        )
        if self.assistant_enabled and assistant is not None:
            result = self._merge_assistant(result, assistant, context, fragment_map)
        return result

    @staticmethod
    def _merge_assistant(result, assistant, context, fragment_map):
        proposals = assistant.propose(context, result)
        existing = {
            (item.product_reference, item.attribute_normalized or item.attribute_original.lower())
            for item in result.candidates
        }
        for proposal in proposals:
            try:
                candidate = (
                    proposal
                    if isinstance(proposal, KnowledgeCandidate)
                    else KnowledgeCandidate.model_validate(proposal)
                )
                validate_candidate(candidate, fragment_map)
                key = (
                    candidate.product_reference,
                    candidate.attribute_normalized or candidate.attribute_original.lower(),
                )
                if key not in existing:
                    result.candidates.append(candidate)
                    existing.add(key)
            except (EvidenceValidationError, ValueError, IndexError) as exc:
                result.warnings.append(f"assistant proposal rejected: {exc}")
        result.assistant_enabled = True
        result.conflicts = detect_conflicts(result.candidates)
        return result
