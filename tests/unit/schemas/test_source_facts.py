"""Source-fact payloads and syntax-fact constraints."""

from copy import deepcopy

import pytest
from tests.contract_test_support import span

from continuous_assurance.contract_validation.schemas import validate_payload


pytestmark = pytest.mark.contract


def test_authored_source_and_boundary_expectation(repository, source_facts):
    assert validate_payload(repository, "source-facts", source_facts) == []
    assert source_facts["documents"][0]["facts"][2]["text"].endswith("evidence: []\n")


@pytest.mark.parametrize(
    "fact",
    [
        {"kind": "paragraph", "text": "An ordinary explanation."},
        {"kind": "link", "label": "Choice", "target": "queue.md#choice"},
        {"kind": "code", "info": "python", "text": "print('ordinary code')\n"},
        {
            "kind": "list",
            "ordered": False,
            "items": [{"text": "one", "span": span(1, 1, 1, 6)}],
        },
        {
            "kind": "table",
            "columns": [{"text": "name", "span": span(1, 2, 1, 6)}],
            "rows": [
                {
                    "cells": [{"text": "value", "span": span(3, 2, 3, 7)}],
                    "span": span(3, 1, 4, 1),
                }
            ],
        },
    ],
)
def test_all_syntax_forms_without_parser_private_objects(repository, fact):
    fact.update(id="f1", span=span(1, 1, 4, 1), heading_path=[])
    assert validate_payload(repository, "source-facts", fact, definition="fact") == []
    fact["parser_node"] = "private AST"
    assert validate_payload(repository, "source-facts", fact, definition="fact")


@pytest.mark.parametrize(
    "change", [{"level": 7}, {"heading_path": ["f1", "f1"]}, {"id": "private-token-17"},
               {"document_level": "true"}]
)
def test_rejects_invalid_source_coordinates_and_fact_shape(
    repository, source_facts, change
):
    source_facts["documents"][0]["facts"][0].update(change)
    assert validate_payload(repository, "source-facts", source_facts)


def test_partial_parse_retains_usable_documents(repository, source_facts):
    partial = deepcopy(source_facts)
    partial["complete"] = False
    assert validate_payload(repository, "source-facts", partial) == []


def test_declared_fact_kind_preserves_independent_field_diagnostics(
    repository, location
):
    fact = {
        "id": "f1",
        "kind": "heading",
        "document_level": True,
        "level": 0,
        "text": 1,
        "heading_path": [],
        "span": location["span"],
    }
    errors = validate_payload(repository, "source-facts", fact, definition="fact")
    assert [item["pointer"] for item in errors] == ["/level", "/text"]
