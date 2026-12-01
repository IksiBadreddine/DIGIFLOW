import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from experiments.knowledge_extraction.scripts.first_evaluation import merge, score, tuples  # noqa: E402


def test_tuple_score_requires_reference_value_and_unit():
    truth = {"products": [{"reference": "P1", "attributes": [{"name": "capacity", "value": 10, "unit": "kW"}]}]}
    doc = {"fragments": [{"id": "f1"}]}
    exact = {
        "products": [
            {
                "reference": "P1",
                "attributes": [{"name": "capacity", "value": 10, "unit": "kW", "evidence": [{"fragment_id": "f1"}]}],
            }
        ]
    }
    incomplete = {
        "products": [{"name": "P1", "attributes": [{"name": "capacity", "evidence": [{"fragment_id": "f1"}]}]}]
    }
    assert score(exact, truth, doc)["f1"] == 1.0
    assert score(incomplete, truth, doc)["f1"] == 0.0


def test_merge_never_overwrites_deterministic_value():
    base = {"products": [{"reference": "P1", "attributes": [{"name": "capacity", "value": 10, "unit": "kW"}]}]}
    proposal = {
        "products": [
            {
                "reference": "P1",
                "attributes": [{"name": "capacity", "value": 99, "unit": "kW"}, {"name": "mode", "value": "eco"}],
            }
        ]
    }
    merged = merge(base, proposal)
    attrs = merged["products"][0]["attributes"]
    assert {(a["name"], a.get("value")) for a in attrs} == {("capacity", 10), ("mode", "eco")}


def test_merge_rejects_proposal_without_matching_reference():
    base = {"products": [{"reference": "P1", "attributes": []}]}
    proposal = {"products": [{"name": "P1", "attributes": [{"name": "voltage", "value": 230}]}]}
    assert merge(base, proposal) == base


def test_tuples_preserve_boolean_and_numeric_association():
    data = {"products": [{"reference": "P1", "attributes": [{"name": "enabled", "value": True, "unit": None}]}]}
    assert tuples(data) == {("P1", "enabled", "True", None)}
