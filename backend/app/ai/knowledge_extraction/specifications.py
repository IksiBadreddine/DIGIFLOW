from __future__ import annotations

import re

from .entities import entity_fields
from .evidence import evidence_for
from .schemas import ExtractionFragment, ExtractionMethod, KnowledgeCandidate, KnowledgeStatus, ReferenceData
from .tables import table_rows
from .units import parse_value

LABEL_VALUE = re.compile(r"(?P<name>[A-Za-zÀ-ÿ][\wÀ-ÿ -]{1,40})\s*:\s*(?P<value>[^.;|]+)", re.I)


def candidates_from_fragment(fragment: ExtractionFragment, references: ReferenceData) -> list[KnowledgeCandidate]:
    fields = entity_fields(fragment)
    rows = table_rows(fragment)
    records = rows or [
        {"attribute": m.group("name").strip(), "value": m.group("value").strip()}
        for m in LABEL_VALUE.finditer(fragment.text)
    ]
    candidates: list[KnowledgeCandidate] = []
    for row in records:
        attribute = str(row.get("attribute") or row.get("name") or "value").strip()
        if not attribute or attribute.lower() in {
            "manufacturer",
            "fabricant",
            "reference",
            "référence",
            "category",
            "catégorie",
        }:
            continue
        raw = row.get("value", row.get("valeur"))
        if raw in (None, ""):
            continue
        unit = row.get("unit") or row.get("unité")
        normalized, unit_normalized, value_type, warnings = parse_value(raw, unit)
        status = KnowledgeStatus.PRESENT
        lowered_raw = str(raw).lower()
        if lowered_raw in {"unknown", "inconnu", "n/a", "not specified", "non indiqué", "absent"}:
            status = KnowledgeStatus.UNKNOWN
        elif lowered_raw in {"unsupported", "not supported", "non supporté", "non pris en charge"}:
            status = KnowledgeStatus.UNSUPPORTED
        elif lowered_raw in {"ambiguous", "unclear", "varies", "variable", "à confirmer"}:
            status = KnowledgeStatus.AMBIGUOUS
        candidate = KnowledgeCandidate(
            document_id=fragment.document_id,
            document_version_id=fragment.document_version_id,
            extraction_run_id=fragment.extraction_run_id,
            fragment_id=fragment.fragment_id,
            manufacturer=fields.get("manufacturer")
            or references.aliases.get(str(fields.get("manufacturer", "")).lower()),
            product_reference=fields.get("reference"),
            product_name=fields.get("name"),
            variant=fields.get("variant"),
            category=fields.get("category"),
            attribute_original=attribute,
            attribute_normalized=references.attributes.get(attribute.lower()),
            value_original=raw,
            value_normalized=normalized,
            value_type=value_type,
            unit_original=unit,
            unit_normalized=unit_normalized,
            page=fragment.page,
            table_row=row.get("row"),
            table_column=row.get("column"),
            evidence=evidence_for(fragment, quote=str(raw), table_row=row.get("row"), table_column=row.get("column")),
            method=ExtractionMethod.TABLE_RULE if rows else ExtractionMethod.LABEL_RULE,
            status=status,
            warnings=warnings,
        )
        candidates.append(candidate)
    return candidates
