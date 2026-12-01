"""Preserve captured corpus membership through real compiler and policy builds.

These integration tests cover checked-out member selection, partial availability
and consistency with captured context. They use the real compiler and policies;
source commit checks remain part of explicit committed capture.
"""

from dataclasses import replace
from base64 import b64decode, b64encode

import pytest
import yaml

from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.corpus_snapshots import build_corpus, validate_snapshot
from continuous_assurance.graph_access import GraphAccess


@pytest.fixture
def capture(validation_inputs):
    inputs = validation_inputs
    path = inputs.corpus / "corpus-context.yaml"
    context = yaml.safe_load(path.read_text())
    result = build_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert result.validation_result["outcome"] == "pass", result.validation_result["diagnostics"]
    return inputs, context, result


def records(result):
    return result.snapshot.inputs["contexts"]


def test_rebuilds_preserve_supplied_members_and_reject_another_commit(capture):
    inputs, context, original = capture
    expected = records(original)
    assert expected == [{"modeler": {"id": "compact", "revision": 1},
        "corpus": context["corpus"],
        "source": {"repository": "repo:corpus", "path": "corpus-context.yaml"},
        "perspectives": [
            {"id": "queue-system:architecture", "semantic_area": "area:architecture",
             "version": "0.2.1"},
            {"id": "queue-system:domain", "semantic_area": "area:domain",
             "version": "0.2.1"},
        ],
    }]
    assert original.graph_facts["inputs"]["contexts"] == expected
    assert original.validation_result["inputs"]["contexts"] == expected
    description = GraphAccess(original.snapshot, tooling_root=inputs.tooling).describe()
    assert description["provenance"]["contexts"] == expected

    rebuilt = build_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert records(rebuilt) == expected
    assert rebuilt.id != original.id
    commit = inputs.git("rev-parse", "HEAD").strip()

    # The operator updates the changed member and retains the unchanged member.
    context["perspective"][0].update(title="Reviewed architecture")
    (inputs.corpus / "corpus-context.yaml").write_text(yaml.safe_dump(context, sort_keys=False))
    inputs.commit()
    updated = build_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert [m["version"] for m in records(updated)[0]["perspectives"]] == ["0.2.1", "0.2.1"]
    historical = build_corpus(replace(inputs.selection, repositories=(
        replace(inputs.selection.repositories[0], revision=commit),
    )), tooling_root=inputs.tooling)
    assert historical.snapshot is None
    assert "corpus.revision-unavailable" in {
        d["code"] for d in historical.validation_result["diagnostics"]
    }
    assert records(original) == expected  # Already retained snapshots remain usable.


def test_partial_build_retains_every_declared_member(capture):
    inputs, _, original = capture
    inputs.edit("architecture/decision/queue-capacity.md", "\nadopted\n", "\ninvalid\n")
    partial = build_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert records(partial) == records(original)
    description = GraphAccess(partial.snapshot, tooling_root=inputs.tooling).describe()
    assert description["provenance"]["contexts"] == records(original)
    assert {p["perspective"]: p["available"] for p in description["perspectives"]} == {
        "queue-system:architecture": False, "queue-system:domain": True,
    }


def test_snapshot_rejects_metadata_that_disagrees_with_captured_context(capture):
    inputs, _, original = capture
    for hazard in ("corpus", "member", "missing", "source", "node", "invalid-context"):
        payload = original.snapshot.to_payload()
        record = payload["inputs"]["contexts"][0]
        if hazard == "corpus":
            record["corpus"] = "corpus:other"
        elif hazard == "member":
            record["perspectives"].pop()
        elif hazard == "missing":
            del payload["inputs"]["contexts"]
        elif hazard == "source":
            record["source"]["path"] = "other/corpus-context.yaml"
        elif hazard == "invalid-context":
            content = next(item for item in payload["content"] if item["source"] == record["source"])
            text = b64decode(content["bytes"]).decode().replace("corpus: corpus:queue-system", "corpus: invalid")
            content["bytes"] = b64encode(text.encode()).decode()
            payload["inputs"]["contexts"] = []
        else:
            next(n for n in payload["graph"]["nodes"] if n["node_kind"] == "perspective")["content"]["version"] = "9.0.0"
        faults = validate_snapshot(payload, tooling_root=inputs.tooling)
        assert any(f["code"] == "corpus.snapshot-input-invalid" for f in faults), (hazard, faults)


@pytest.mark.parametrize("field,value", [("corpus", None), ("corpus", "unqualified")])
def test_context_requires_qualified_corpus_identity(repository, field, value):
    context = yaml.safe_load((repository / "contracts/continuous-assurance/examples/corpus/corpus-context.yaml").read_text())
    if value == "missing":
        del context[field]
    else:
        context[field] = value
    assert validate_payload(repository, "corpus-context", context)
