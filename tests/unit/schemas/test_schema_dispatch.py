"""Unit checks for schema branch dispatch and unchanged rejection diagnostics.

Real schema resources cover nested references; synthetic unions establish the
boundaries where selecting a single alternative would change oneOf semantics.
"""

from copy import deepcopy

import pytest
from jsonschema import Draft202012Validator

from continuous_assurance.contract_validation.schema_dispatch import dispatch_validator
from continuous_assurance.contract_validation.schemas import _validate_payload, schema_validator


def alternative(kind):
    return {"type": "object", "required": ["kind", "value"],
            "properties": {"kind": {"const": kind}, "value": {"type": "integer"}},
            "additionalProperties": False}


@pytest.mark.parametrize("payload", [
    {"kind": "b", "value": 1}, {"kind": "a", "value": "bad", "extra": True},
    {"kind": "b"}, {"value": 1}, {"kind": "unknown", "value": 1},
    {"kind": [], "value": 1}, {"kind": None}, 17,
])
def test_dispatched_unions_preserve_acceptance_and_diagnostics(payload):
    schema = {"oneOf": [alternative("a"), alternative("b")]}
    assert _validate_payload(dispatch_validator()(schema), payload) == _validate_payload(
        Draft202012Validator(schema), payload
    )


@pytest.mark.parametrize("change,payload", [
    ("duplicate", {"kind": "a", "value": 1}),
    ("optional", {"value": 1}),
    ("non-object", "a"),
    ("non-string", {"kind": True, "value": 1}),
    ("dialect", {"kind": "b", "value": 1}),
])
def test_non_disjoint_or_unsupported_unions_use_standard_semantics(change, payload):
    branches = [alternative("a"), alternative("b")]
    if change == "duplicate":
        branches[1] = deepcopy(branches[0])
    elif change == "optional":
        for branch in branches:
            branch["required"].remove("kind")
    elif change == "non-object":
        branches[1] = {"type": "string"}
    elif change == "non-string":
        branches[0]["properties"]["kind"] = {"const": 1}
        branches[1]["properties"]["kind"] = {"const": True}
    else:
        branches[1]["$schema"] = Draft202012Validator.META_SCHEMA["$id"]
    schema = {"oneOf": branches}
    assert _validate_payload(dispatch_validator()(schema), payload) == _validate_payload(
        Draft202012Validator(schema), payload
    )


def test_prepared_resources_dispatch_through_references(repository, monkeypatch):
    validator = schema_validator(repository, "source-facts", definition="fact")
    calls = []
    ordinary = type(validator).VALIDATORS["const"]

    def const(validator, expected, value, schema):
        calls.append(expected)
        yield from ordinary(validator, expected, value, schema)

    monkeypatch.setitem(type(validator).VALIDATORS, "const", const)
    payload = {"id": "f1", "kind": "paragraph", "text": "Example", "heading_path": [],
               "span": {"start": {"line": 1, "column": 1}, "end": {"line": 2, "column": 1}}}
    assert _validate_payload(validator, payload) == []
    assert calls == ["paragraph"]
    payload["span"]["start"]["line"] = 0
    payload["text"] = False
    baseline = Draft202012Validator(validator.schema, registry=validator._registry)
    assert _validate_payload(validator, payload) == _validate_payload(baseline, payload)
    assert [d["pointer"] for d in _validate_payload(validator, payload)] == ["/span/start/line", "/text"]
