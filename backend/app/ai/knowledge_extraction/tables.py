from __future__ import annotations

from typing import Any

from .schemas import ExtractionFragment


def table_rows(fragment: ExtractionFragment) -> list[dict[str, Any]]:
    rows = fragment.payload.get("rows")
    if isinstance(rows, list) and all(isinstance(row, dict) for row in rows):
        return rows
    headers = fragment.payload.get("headers")
    raw_rows = fragment.payload.get("rows")
    if raw_rows is None and isinstance(fragment.payload.get("table"), dict):
        raw_rows = fragment.payload["table"].get("rows")
    if isinstance(headers, list) and isinstance(raw_rows, list):
        normalized = [str(header).strip().lower() for header in headers]
        result = []
        for index, row in enumerate(raw_rows, start=1):
            if not isinstance(row, list):
                continue
            item = dict(zip(normalized, row, strict=False))
            aliases = {
                "reference": ("reference", "ref", "marker", "product reference", "référence"),
                "name": ("name", "product", "equipment", "description", "produit", "description produit"),
                "attribute": ("attribute", "specification", "field", "caractéristique"),
                "value": ("value", "quantity", "valeur", "capacity", "valeur technique"),
                "unit": ("unit", "unité", "units"),
            }
            for target, candidates in aliases.items():
                for candidate in candidates:
                    if candidate in item:
                        item.setdefault(target, item[candidate])
                        break
            item.setdefault("row", index)
            result.append(item)
        return result
    return []


def merged_value(row: dict[str, Any], key: str, previous: Any = None) -> Any:
    value = row.get(key)
    return previous if value in (None, "") and previous is not None else value
