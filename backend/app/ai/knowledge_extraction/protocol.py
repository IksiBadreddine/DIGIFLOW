from __future__ import annotations

from typing import Protocol

from .schemas import ExtractionFragment, KnowledgeExtractionResult, ReferenceData


class LLMKnowledgeAssistant(Protocol):
    def propose(self, fragments: list[ExtractionFragment], deterministic: KnowledgeExtractionResult) -> list[dict]: ...


class KnowledgeExtractor(Protocol):
    def extract(
        self,
        fragments: list[ExtractionFragment],
        references: ReferenceData | None = None,
        assistant: LLMKnowledgeAssistant | None = None,
    ) -> KnowledgeExtractionResult: ...
