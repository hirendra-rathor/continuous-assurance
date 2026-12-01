"""Graph Access document integration preserves captured syntax and scope.

Real Markdown, compiler, and policies qualify ordinary supporting navigation;
these queries do not turn links or diagram edges into Relationship Claims.
"""

from dataclasses import replace

import pytest
import yaml

from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.corpus_snapshots import build_corpus
from continuous_assurance.source_models import FileSelection
from continuous_assurance.graph_access import GraphAccess, GraphAccessError, GraphQuery, GraphSelection


def test_document_pages_preserve_authored_facts_and_committed_support(validation_inputs, repository):
    inputs = validation_inputs
    inputs.nest_model()
    inputs.selection = replace(inputs.selection, supporting=(FileSelection("repo:corpus", "reading.md"),))
    (inputs.corpus / "reading.md").write_text(
        "# Café\n\n## Zebra\n\n[queue](model/architecture/subsystem/queue.md#responsibility-allocation)\n\n"
        "```mermaid\ngraph LR; A --> B\n```\n\n## Alpha\n\nPlain prose.\n"
        "[typed](corpus:/architecture/subsystem/queue.md#responsibility-allocation)\n\n"
        "[identity](corpus:queue-system:architecture:subsystem/queue)\n\n"
        "[missing](corpus:missing:identity)\n\n[escape](corpus:/../outside.md)\n"
    )
    inputs.commit()
    build = build_corpus(inputs.selection, tooling_root=inputs.tooling)
    assert build.validation_result["outcome"] == "pass"
    access = GraphAccess(build.snapshot, tooling_root=inputs.tooling)
    source = FileSelection("repo:corpus", "reading.md")
    query = GraphQuery(access.snapshot_id, "document", source=source,
                       selection=GraphSelection(perspective="queue-system:architecture"), limit=2)
    records = []
    while True:
        result = access.query(query)
        assert validate_payload(repository, "graph-result", result.to_payload()) == []
        records.extend(result.records)
        if result.next_cursor is None:
            assert result.complete
            break
        query = replace(query, cursor=result.next_cursor)
    assert [r["fact"]["text"] for r in records if r["fact"]["kind"] == "heading"] == ["Café", "Zebra", "Alpha"]
    assert next(r["fact"] for r in records if r["fact"]["kind"] == "link")["target"].endswith("#responsibility-allocation")
    assert next(r["fact"] for r in records if r["fact"]["kind"] == "code")["info"] == "mermaid"
    assert all(r["source"] == source.binding() for r in records)
    links = {r["fact"]["label"]: r for r in records if r["fact"]["kind"] == "link"}
    # Supporting files outside the model have no model-relative source address.
    assert "target_identity" not in links["typed"]
    assert links["identity"]["target_identity"] == "queue-system:architecture:subsystem/queue"
    assert all("target_identity" not in links[key] for key in ("queue", "missing", "escape"))
    original = access.query(query)
    (inputs.corpus / "reading.md").unlink()
    inputs.commit()
    assert access.query(query) == original
    records[0]["fact"]["text"] = "caller edit"
    assert access.query(replace(query, cursor=None)).records[0]["fact"]["text"] == "Café"
    bounded = access.query(replace(query, cursor=None, max_work=1))
    assert bounded.truncated and bounded.limit_reasons == ("max-work",)


def test_document_identity_scope_and_missing_metadata(validation_inputs):
    build = build_corpus(validation_inputs.selection, tooling_root=validation_inputs.tooling)
    access = GraphAccess(build.snapshot, tooling_root=validation_inputs.tooling)
    result = access.query(GraphQuery(access.snapshot_id, "document",
        identity="queue-system:architecture:decision/queue-capacity"))
    assert result.records[0]["fact"]["kind"] == "heading"
    for source in (FileSelection("repo:corpus", "missing.md"), FileSelection("repo:corpus", "corpus-context.yaml")):
        with pytest.raises(GraphAccessError) as error:
            access.query(GraphQuery(access.snapshot_id, "document", source=source,
                selection=GraphSelection(perspective="queue-system:architecture")))
        assert error.value.code in {"content-unavailable", "scope-unavailable"}
    with pytest.raises(GraphAccessError, match="Perspective selection"):
        access.query(GraphQuery(access.snapshot_id, "document", source=FileSelection("repo:corpus", "missing.md")))
    from types import SimpleNamespace
    from continuous_assurance.graph_access.index import GraphIndex
    availability = build.snapshot.availability
    availability[0]["available"] = False
    access = GraphAccess(build.snapshot, tooling_root=validation_inputs.tooling)
    access._index = GraphIndex(SimpleNamespace(graph=build.snapshot.graph, inputs=build.snapshot.inputs, availability=availability))
    with pytest.raises(GraphAccessError) as error:
        access.query(GraphQuery(access.snapshot_id, "document", identity=availability[0]["perspective"]))
    assert error.value.code == "scope-unavailable"
