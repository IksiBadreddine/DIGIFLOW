from __future__ import annotations

from collections import defaultdict

from .schemas import ConflictCandidate, KnowledgeCandidate, KnowledgeStatus


def detect_conflicts(candidates: list[KnowledgeCandidate]) -> list[ConflictCandidate]:
    groups: dict[tuple[str | None, str | None, str | None], list[KnowledgeCandidate]] = defaultdict(list)
    for candidate in candidates:
        groups[
            (
                candidate.product_reference,
                candidate.attribute_normalized or candidate.attribute_original.lower(),
                candidate.unit_normalized,
            )
        ].append(candidate)
    conflicts = []
    for (reference, attribute, _unit), values in groups.items():
        distinct = {str(item.value_normalized) for item in values if item.status == KnowledgeStatus.PRESENT}
        if len(distinct) > 1:
            conflicts.append(
                ConflictCandidate(
                    subject=f"{reference or 'unknown'}:{attribute}", values=sorted(distinct), candidates=values
                )
            )
            for candidate in values:
                candidate.status = KnowledgeStatus.CONFLICT
                candidate.warnings.append("conflicting source values preserved")
    return conflicts
