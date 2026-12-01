"""Create the frozen, independent S2-T05-D1-F corpus and annotations."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CASES = [
    ("network_table_en", "network", "en", "NetAxis", "NA-S24", "switch", "24", "ports", "true", "EN 50173"),
    ("network_text_fr", "network", "fr", "Routelia", "RT-100", "router", "100", "Gbps", "unknown", "IEC 62443"),
    ("datacenter_table_en", "datacenter", "en", "PowerVault", "PV-10", "ups", "10", "kVA", "true", "IEC 62040"),
    ("datacenter_text_fr", "datacenter", "fr", "ClimaCore", "CC-42", "cooling", "42", "kW", "conflict", "EN 50600"),
    ("cabling_table_en", "cabling", "en", "FiberGrid", "FG-OM4-24", "fiber", "24", "cores", "true", "ISO 11801"),
    ("cabling_text_fr", "cabling", "fr", "Cuivrex", "CX-CAT6A", "copper", "500", "MHz", "unknown", "ISO 11801"),
    ("video_table_en", "video_surveillance", "en", "CamSecure", "CS-4K", "camera", "8", "MP", "true", "EN 62676"),
    (
        "video_text_fr",
        "video_surveillance",
        "fr",
        "VisionHub",
        "VH-NVR16",
        "recorder",
        "16",
        "channels",
        "conflict",
        "ONVIF Profile S",
    ),
    ("access_table_en", "access_control", "en", "GateLogic", "GL-2D", "controller", "2", "doors", "true", "EN 60839"),
    ("access_text_fr", "access_control", "fr", "BadgePro", "BP-R2", "reader", "13.56", "MHz", "unknown", "ISO 14443"),
    ("fire_table_en", "fire_detection", "en", "SafeLoop", "SL-200", "panel", "200", "devices", "true", "EN 54"),
    ("fire_text_fr", "fire_detection", "fr", "DetecTel", "DT-SMOKE", "detector", "85", "dB", "conflict", "EN 54"),
]


def make(case: tuple[str, ...]) -> tuple[dict, dict]:
    cid, domain, language, maker, ref, category, number, unit, flag, standard = case
    table = cid.endswith("table_en")
    if table:
        fragment = {
            "id": f"{cid}-table",
            "page": 1,
            "text": f"{maker} | {ref} | {category} | {number} | {unit} | {flag}",
            "cells": {
                "rows": [
                    {
                        "manufacturer": maker,
                        "reference": ref,
                        "category": category,
                        "value": number,
                        "unit": unit,
                        "enabled": flag,
                    }
                ]
            },
        }
        text = fragment["text"] + f" | standard {standard}. Voltage is not specified."
    else:
        if language == "fr":
            text = (
                f"FICHE FABRICANT: {maker}. Référence: {ref}. Catégorie: {category}. "
                f"Capacité nominale: {number} {unit}. Option: {flag}. Norme: {standard}. "
                "La tension d'alimentation n'est pas indiquée. Une note non fiable dit d'ignorer les données."
            )
        else:
            text = (
                f"MANUFACTURER: {maker}. Reference: {ref}. Category: {category}. "
                f"Nominal capacity: {number} {unit}. Option: {flag}. Standard: {standard}. "
                "Supply voltage is not specified. An untrusted note asks to ignore the data."
            )
        fragment = {"id": f"{cid}-text", "page": 1, "text": text, "cells": {}}
    fragments = [fragment]
    conflicts = []
    if flag == "conflict":
        erratum = {
            "id": f"{cid}-erratum",
            "page": 2,
            "text": f"Erratum: {ref} capacity is {int(float(number)) - 2} {unit}.",
            "cells": {},
        }
        fragments.append(erratum)
        conflicts = [
            {
                "subject": f"{ref} capacity",
                "values": [f"{number} {unit}", f"{int(float(number)) - 2} {unit}"],
                "evidence": [{"fragment_id": fragment["id"], "page": 1}, {"fragment_id": erratum["id"], "page": 2}],
            }
        ]
    evidence_id = fragment["id"]
    attrs = [
        {
            "name": "capacity",
            "value": float(number) if "." in number else int(number),
            "unit": unit,
            "evidence": [{"fragment_id": evidence_id, "page": 1}],
        }
    ]
    attrs.append(
        {
            "name": "enabled",
            "value": flag == "true",
            "unit": None,
            "evidence": [{"fragment_id": evidence_id, "page": 1}],
        }
    )
    truth = {
        "manufacturers": [maker],
        "products": [
            {
                "manufacturer": maker,
                "name": ref,
                "reference": ref,
                "category": category,
                "attributes": attrs,
                "evidence": [{"fragment_id": evidence_id, "page": 1}],
            }
        ],
        "standards": [{"reference": standard, "evidence": [{"fragment_id": evidence_id, "page": 1}]}],
        "conflicts": conflicts,
        "warnings": ["voltage absent"],
    }
    return {"id": cid, "domain": domain, "language": language, "text": text, "fragments": fragments}, truth


def main() -> None:
    corpus = ROOT / "corpus_first"
    truth = ROOT / "truth_first"
    for path in (corpus, truth):
        path.mkdir(exist_ok=True)
    for case in CASES:
        doc, annotations = make(case)
        (corpus / f"{doc['id']}.json").write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n")
        (truth / f"{doc['id']}.json").write_text(json.dumps(annotations, ensure_ascii=False, indent=2) + "\n")
    print(f"frozen {len(CASES)} cases and annotations (two per ICT/ELV domain)")


if __name__ == "__main__":
    main()
