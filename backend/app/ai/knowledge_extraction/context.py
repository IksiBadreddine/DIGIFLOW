from __future__ import annotations

from collections.abc import Iterable

from .schemas import ExtractionFragment


def build_context(fragments: Iterable[ExtractionFragment]) -> list[ExtractionFragment]:
    """Order fragments without altering their source text or provenance."""
    return sorted(fragments, key=lambda item: (item.page is None, item.page or 0, item.fragment_id))


def from_orm_fragments(items: Iterable[object], document_id: str) -> list[ExtractionFragment]:
    """Adapt persisted DocumentFragment rows to the engine contract."""
    result = []
    for item in items:
        result.append(
            ExtractionFragment(
                fragment_id=str(item.id),
                document_id=document_id,
                document_version_id=str(item.document_version_id),
                extraction_run_id=str(item.extraction_run_id or ""),
                text=item.text or item.content or "",
                fragment_type=item.fragment_type or "text",
                page=item.page_number,
                bounding_box=item.bounding_box,
                payload=item.payload or {},
                provenance=item.provenance or item.source_metadata or {},
            )
        )
    return build_context(result)
