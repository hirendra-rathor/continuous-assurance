"""Production structural declarations supply the graph exchange boundary."""

from copy import deepcopy

import pytest
from tests.contract_test_support import structural_payload, structural_graph

from continuous_assurance.contract_validation.corpus.structural import decode_corpus
from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.source_markdown import parse_document
from continuous_assurance.source_models import CapturedFile, FileSelection


def test_current_templates_produce_typed_records_and_claims(repository):
    payload, files, bindings = structural_payload(repository)
    original = deepcopy(payload)
    declarations, errors = decode_corpus(
        repository, payload, corpus_files=files, area_bindings=bindings
    )
    assert errors == [] and payload == original
    for declaration in declarations:
        assert (
            validate_payload(
                repository, "corpus-common", declaration.value, definition="declaration"
            )
            == []
        )
    graph = structural_graph(repository)
    assert validate_payload(repository, "graph-facts", graph) == []
    allocation = next(
        n
        for n in graph["nodes"]
        if n.get("aspect_kind") == "architecture:subsystem:responsibility-allocation"
    )
    assert len(allocation["content"]["responsibilities"]["_rows"]) == 2
    assert all(
        set(r)
        == {
            "responsibility",
            "required-outcome",
            "selected-or-required-by",
            "source-support",
        }
        for r in allocation["content"]["responsibilities"]["_rows"]
    )
    assert len(graph["claims"]) == 1
    assert graph["claims"][0]["target"] == allocation["id"]


def test_model_requiredness_replaces_the_yaml_source_policy(repository):
    payload, files, bindings = structural_payload(repository)
    index = next(
        i
        for i, d in enumerate(payload["documents"])
        if d["source"]["path"] == "architecture/decision/queue-capacity.md"
    )
    document = payload["documents"][index]
    changed = document["text"].replace("### Rationale", "### Explanation")
    payload["documents"][index] = parse_document(
        CapturedFile(FileSelection(**document["source"]), changed.encode())
    )
    _, errors = decode_corpus(
        repository, payload, corpus_files=files, area_bindings=bindings
    )
    required = [e for e in errors if e["code"] == "corpus.field-required"]
    assert len(required) == 1 and required[0]["pointer"] == "/content/rationale"
    assert required[0]["location"]["path"] == document["source"]["path"]
