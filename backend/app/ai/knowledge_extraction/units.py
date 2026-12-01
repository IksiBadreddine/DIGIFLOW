from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

UNIT_FACTORS: dict[str, tuple[str, Decimal]] = {
    "w": ("W", Decimal("1")),
    "kw": ("W", Decimal("1000")),
    "mw": ("W", Decimal("1000000")),
    "v": ("V", Decimal("1")),
    "kv": ("V", Decimal("1000")),
    "mv": ("V", Decimal("0.001")),
    "hz": ("Hz", Decimal("1")),
    "mhz": ("Hz", Decimal("1000000")),
    "ghz": ("Hz", Decimal("1000000000")),
}

NUMBER_UNIT = re.compile(r"(?<![\w.])([-+]?\d+(?:[.,]\d+)?)\s*([A-Za-zµΩ]+)\b")


def parse_value(value: object, unit: str | None = None) -> tuple[object, str | None, str | None, list[str]]:
    warnings: list[str] = []
    if isinstance(value, bool):
        return value, unit, "boolean", warnings
    if isinstance(value, (int, float, Decimal)):
        original = str(value)
        parsed = value
    else:
        original = str(value).strip()
        match = NUMBER_UNIT.search(original)
        if match:
            parsed, unit = match.group(1).replace(",", "."), match.group(2)
        else:
            lowered = original.lower()
            if lowered in {"true", "yes", "oui", "enabled", "on"}:
                return True, unit, "boolean", warnings
            if lowered in {"false", "no", "non", "disabled", "off"}:
                return False, unit, "boolean", warnings
            if unit and re.fullmatch(r"[-+]?\d+(?:[.,]\d+)?", original):
                parsed = original.replace(",", ".")
            else:
                return original, unit, "string", warnings
    try:
        decimal = Decimal(str(parsed).replace(",", "."))
        normalized_value: int | float = int(decimal) if decimal == decimal.to_integral() else float(decimal)
    except (InvalidOperation, ValueError):
        return original, unit, "string", ["numeric value could not be normalized"]
    normalized_unit = unit
    if unit:
        key = unit.lower()
        if key in UNIT_FACTORS:
            normalized_unit, factor = UNIT_FACTORS[key]
            normalized_value = float(Decimal(str(normalized_value)) * factor)
            if normalized_value == int(normalized_value):
                normalized_value = int(normalized_value)
    return normalized_value, normalized_unit, "number", warnings
