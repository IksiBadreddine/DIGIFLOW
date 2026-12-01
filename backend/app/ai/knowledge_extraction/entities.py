from __future__ import annotations

import re

from .schemas import ExtractionFragment
from .tables import merged_value, table_rows

LABEL = re.compile(r"(?:manufacturer|fabricant|reference|référence|category|catégorie)\s*:\s*([^.;|]+)", re.I)


def entity_fields(fragment: ExtractionFragment, previous: dict | None = None) -> dict:
    previous = previous or {}
    rows = table_rows(fragment)
    if rows:
        row = rows[0]
        return {
            key: merged_value(row, key, previous.get(key))
            for key in ("manufacturer", "reference", "name", "category", "variant")
            if merged_value(row, key, previous.get(key)) not in (None, "")
        }
    values = {m.group(0).split(":", 1)[0].lower(): m.group(1).strip() for m in LABEL.finditer(fragment.text)}
    aliases = {"fabricant": "manufacturer", "référence": "reference", "catégorie": "category"}
    result = {aliases.get(key, key): value for key, value in values.items()}
    result.setdefault("reference", previous.get("reference"))
    result.setdefault("manufacturer", previous.get("manufacturer"))
    result.setdefault("category", previous.get("category"))
    return {key: value for key, value in result.items() if value not in (None, "")}
