"""Integrate captured context validation and structural declaration preparation.

Real schemas and area definitions exercise cross-root identity resolution,
authored locations, and preservation of independently usable declarations.
"""

from copy import deepcopy

import pytest
import yaml
from tests.contract_test_support import structural_payload

from continuous_assurance.contract_validation.corpus.structural import decode_corpus
from continuous_assurance.contract_validation.corpus.context import validate_context
from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.contract_validation.corpus.source_facts import (
    validate_source_facts,
)
from continuous_assurance.source_markdown import parse_document
from continuous_assurance.source_models import CapturedFile, FileSelection


def context(payload):
    value = yaml.safe_load(payload["metadata"][0]["text"])
    for member in payload["metadata"][1:3]:
        data = yaml.safe_load(member["text"])
        for key in ("repository", "source_reference"):
            if key in data:
                value[key] = data[key]
    return value


def replace_context(payload, value):
    value = deepcopy(value)
    for member, key in zip(payload["metadata"][1:3], ("repository", "source_reference")):
        data = yaml.safe_load(member["text"])
        data[key] = value.pop(key, [])
        member["text"] = yaml.safe_dump(data)
    payload["metadata"][0]["text"] = yaml.safe_dump(value)


def test_broken_layout_on_direct_decode_is_a_tooling_failure(repository, monkeypatch):
    from continuous_assurance.corpus_preparation import contexts
    from continuous_assurance.repository_files import ToolingConfigurationError
    from continuous_assurance.source_layouts import LayoutDefinitionError

    payload, files, bindings = structural_payload(repository)

    def broken_layout(*args):
        raise LayoutDefinitionError("Invalid installed Corpus Layout")

    monkeypatch.setattr(contexts, "select_layout", broken_layout)
    with pytest.raises(ToolingConfigurationError, match="Invalid installed Corpus Layout"):
        decode_corpus(repository, payload, corpus_files=files, area_bindings=bindings)


def test_context_validation_aggregates_independent_schema_errors(repository):
    payload, files, bindings = structural_payload(repository)
    value = context(payload)
    assert validate_context(repository, yaml.safe_load(payload["metadata"][0]["text"])) == []
    del value["namespace"]
    value["unknown"] = True
    replace_context(payload, value)
    declarations, errors = decode_corpus(
        repository, payload, corpus_files=files, area_bindings=bindings
    )
    assert declarations == []
    assert len(errors) == 2
    assert {e["code"] for e in errors} == {"corpus.schema-invalid"}
    assert {(e["pointer"], e["message"]) for e in errors} == {
        (e["pointer"], e["message"]) for e in validate_payload(repository, "corpus-context", yaml.safe_load(payload["metadata"][0]["text"]))
    }


@pytest.mark.parametrize("bindings", [None, {}])
def test_missing_area_bindings_report_the_selection_prerequisite(repository, bindings):
    from continuous_assurance.contract_validation.corpus.source_checks import check_sources, prepare_sources

    payload, files, _ = structural_payload(repository)
    options = {} if bindings is None else {"area_bindings": bindings}
    for errors in (
        decode_corpus(repository, payload, corpus_files=files, **options)[1],
        prepare_sources(repository, payload, corpus_files=files, **options).diagnostics,
        check_sources(repository, payload, corpus_files=files, **options),
    ):
        missing = [e for e in errors if e["code"] == "corpus.area-selection-invalid"]
        prerequisites = [e for e in missing if "area_bindings" in e["message"]]
        assert {e["subject"] for e in prerequisites} == {a["id"] for a in payload["inputs"]["areas"]}
        assert all(e["location"]["path"].endswith("manifest.yaml") for e in prerequisites)
        assert not any(e["code"] == "corpus.profile-definition-invalid" for e in errors)


def test_typed_context_objects_normalize_with_their_authored_locations(repository):
    payload, files, bindings = structural_payload(repository)
    original = context(payload)
    original["semantic_area"] = [{"id": "area:architecture", "title": "Architecture"}]
    replace_context(payload, original)
    declarations, errors = decode_corpus(
        repository, payload, corpus_files=files, area_bindings=bindings
    )
    assert errors == []
    lines = payload["metadata"][0]["text"].splitlines()
    for collection in (
        "repository",
        "modeled_system",
        "source_reference",
        "perspective",
        "semantic_area",
    ):
        for record in original[collection]:
            declaration = next(d for d in declarations if d.value["id"] == record["id"])
            assert declaration.value == {
                "form": "node",
                "id": record["id"],
                "node_kind": collection.replace("_", "-"),
                "content": {key: value for key, value in record.items() if key != "id"},
            }
            lines = next(m["text"].splitlines() for m in payload["metadata"]
                         if m["source"]["path"] == declaration.location["path"])
            start = declaration.location["span"]["start"]["line"]
            end = declaration.location["span"]["end"]["line"]
            assert f"id: {record['id']}" in "\n".join(lines[start - 1 : end])


def test_perspective_template_produces_usable_context(repository):
    payload, files, bindings = structural_payload(repository)
    example = context(payload)
    text = (
        repository
        / "contracts/continuous-assurance/authoring/perspective/perspective.template.md"
    ).read_text()
    template = text.split("```yaml\n", 1)[1].split("```", 1)[0]
    values = {
        "system_namespace": example["namespace"],
        "system_id": example["system"],
        "area_name": "architecture",
        "area_version": example["perspective"][0]["version"],
        "perspective_title": "Architecture",
    }
    for key, value in values.items():
        template = template.replace("{{" + key + "}}", value)
    assert "{{" not in template
    context_value = example
    context_value["perspective"][0] = yaml.safe_load(template)
    replace_context(payload, context_value)
    assert (
        decode_corpus(repository, payload, corpus_files=files, area_bindings=bindings)[
            1
        ]
        == []
    )


@pytest.mark.parametrize(
    "collection",
    [
        "repository",
        "modeled_system",
        "source_reference",
        "perspective",
        "semantic_area",
    ],
)
def test_typed_context_reports_missing_id_at_its_object(repository, collection):
    payload, files, bindings = structural_payload(repository)
    value = context(payload)
    value["semantic_area"] = [{"id": "area:architecture", "title": "Architecture"}]
    del value[collection][0]["id"]
    replace_context(payload, value)
    _, errors = decode_corpus(
        repository, payload, corpus_files=files, area_bindings=bindings
    )
    error = next(e for e in errors if e["code"] == "corpus.schema-invalid")
    assert error["pointer"] == f"/{collection}/0"
    assert error["location"]["span"]["start"]["line"] > 1


def test_generic_context_nodes_are_rejected(repository):
    payload, files, bindings = structural_payload(repository)
    value = context(payload)
    value["nodes"] = []
    replace_context(payload, value)
    _, errors = decode_corpus(
        repository, payload, corpus_files=files, area_bindings=bindings
    )
    assert any(
        e["code"] == "corpus.schema-invalid" and "nodes" in e["message"] for e in errors
    )


def test_record_member_named_evidence_keeps_its_declared_type(repository):
    payload, files, bindings = structural_payload(repository)
    for index, document in enumerate(payload["documents"]):
        text = document["text"]
        if (
            document["source"]["path"]
            == "architecture/representation-profile/subsystem-record.template.md"
        ):
            text = text.replace(
                "Column.required-outcome.Type: string\nColumn.required-outcome.Minimum: 1",
                "Column.evidence.Type: boolean",
            ).replace("Required Outcome", "Evidence")
        elif document["source"]["path"] == "architecture/subsystem/queue.md":
            text = (
                text.replace("Required Outcome", "Evidence")
                .replace("Accept work when capacity is available.", "true")
                .replace("Reject work when capacity is exhausted.", "false")
            )
        else:
            continue
        payload["documents"][index] = parse_document(
            CapturedFile(FileSelection(**document["source"]), text.encode())
        )
    declarations, errors = decode_corpus(
        repository, payload, corpus_files=files, area_bindings=bindings
    )
    assert errors == []
    aspect = next(
        d.value
        for d in declarations
        if d.value["id"]
        == "queue-system:architecture:subsystem/queue:responsibility-allocation"
    )
    assert [r["evidence"] for r in aspect["content"]["responsibilities"]["_rows"]] == [
        True,
        False,
    ]
    assert aspect["evidence"] == ["demo:evidence/design"]


@pytest.mark.parametrize(
    "mutation",
    [
        lambda v: v.update(namespace="other-system"),
        lambda v: v.update(system="demo:missing"),
        lambda v: v["repository"].append(deepcopy(v["repository"][0])),
        lambda v: v["repository"][0].update(node_kind="facet"),
        lambda v: v["modeled_system"][0].update(repositories=["repo:missing"]),
        lambda v: v["perspective"][-1].update(version="bad"),
        lambda v: v["perspective"][-1].update(version="9.0.0"),
        lambda v: v["perspective"][-1].update(depends_on="not a list"),
        lambda v: v["perspective"][-1].update(
            depends_on=[{"target": "queue-system:architecture", "accepts": "0.2.0"}]
        ),
        lambda v: v["perspective"][-1].update(
            depends_on=[{"target": "queue-system:missing"}]
        ),
        lambda v: v.update(documents=[{"path": "../outside.md", "role": "supporting"}]),
        lambda v: v.update(documents=[{"path": "notes.md", "role": "supporting"}] * 2),
    ],
)
def test_invalid_context_stops_dependent_decoding(repository, mutation):
    payload, files, bindings = structural_payload(repository)
    value = context(payload)
    mutation(value)
    replace_context(payload, value)
    _, errors = decode_corpus(
        repository, payload, corpus_files=files, area_bindings=bindings
    )
    assert errors
    assert {"corpus.context-invalid", "corpus.schema-invalid"} & {
        e["code"] for e in errors
    }
    assert any(
        e.get("location", {}).get("path") in {"corpus-context.yaml", "source.yaml"} for e in errors
    )


@pytest.mark.parametrize(
    "text",
    [
        "namespace: one\nnamespace: two\n",
        "namespace: &name queue-system\nsystem: *name\n",
        "namespace: !!str queue-system\n",
        "invalid: [\n",
        "42\n",
    ],
)
def test_metadata_rejects_duplicate_keys_aliases_tags_and_invalid_yaml(
    repository, text
):
    payload, files, bindings = structural_payload(repository)
    payload["metadata"][0]["text"] = text
    _, errors = decode_corpus(
        repository, payload, corpus_files=files, area_bindings=bindings
    )
    assert {"corpus.context-invalid", "corpus.schema-invalid"} & {
        e["code"] for e in errors
    }


def test_source_fact_envelope_rejects_uncaptured_or_duplicate_context(repository):
    payload, files, bindings = structural_payload(repository)
    payload["metadata"].append(deepcopy(payload["metadata"][0]))
    declarations, errors = decode_corpus(
        repository, payload, corpus_files=files, area_bindings=bindings
    )
    assert declarations == []
    assert {e["code"] for e in errors} == {"corpus.source-facts-invalid"}


def test_dependency_cycles_are_reported(repository):
    payload, files, bindings = structural_payload(repository)
    value = context(payload)
    perspectives = value["perspective"]
    for index, node in enumerate(perspectives):
        node["depends_on"] = [
            {"target": perspectives[1 - index]["id"]}
        ]
    replace_context(payload, value)
    _, errors = decode_corpus(
        repository, payload, corpus_files=files, area_bindings=bindings
    )
    assert any(
        e["code"] == "corpus.context-invalid" and "cycle" in e["message"]
        for e in errors
    )


def test_cross_perspective_reference_requires_selected_dependency(repository):
    payload, files, bindings = structural_payload(repository)
    value = context(payload)
    next(n for n in value["perspective"] if n["id"] == "queue-system:architecture")["depends_on"] = []
    replace_context(payload, value)
    index = next(
        i
        for i, d in enumerate(payload["documents"])
        if d["source"]["path"] == "architecture/decision/queue-capacity.md"
    )
    document = payload["documents"][index]
    # The dependency check and predicate endpoint-kind check are separate
    # requirements. Passing one cannot bypass the other.
    changed = document["text"].replace(
        "corpus:/architecture/subsystem/queue.md#responsibility-allocation",
        "corpus:/domain/lifecycle/work-retry.md#state",
    )
    payload["documents"][index] = parse_document(
        CapturedFile(FileSelection(**document["source"]), changed.encode())
    )
    _, errors = decode_corpus(
        repository, payload, corpus_files=files, area_bindings=bindings
    )
    assert "corpus.reference-dependency-invalid" in {e["code"] for e in errors}
    value = context(payload)
    next(n for n in value["perspective"] if n["id"] == "queue-system:architecture")[
        "depends_on"
    ] = [{"target": "queue-system:domain"}]
    replace_context(payload, value)
    declarations, errors = decode_corpus(
        repository, payload, corpus_files=files, area_bindings=bindings
    )
    # A valid dependency permits resolution, but does not override the
    # predicate's endpoint-kind requirement.
    assert {e["code"] for e in errors} == {"corpus.reference-kind-invalid"}
    assert not any(d.value["form"] == "relationship" for d in declarations)


def test_invalid_referenced_aspect_cannot_resolve_silently(repository):
    payload, files, bindings = structural_payload(repository)
    index = next(
        i
        for i, d in enumerate(payload["documents"])
        if d["source"]["path"] == "architecture/decision/queue-capacity.md"
    )
    document = payload["documents"][index]
    payload["documents"][index] = parse_document(
        CapturedFile(
            FileSelection(**document["source"]),
            document["text"].replace("### Rationale", "### Unknown").encode(),
        )
    )
    _, errors = decode_corpus(
        repository, payload, corpus_files=files, area_bindings=bindings
    )
    assert "corpus.reference-unresolved" in {e["code"] for e in errors}
    assert "corpus.field-required" in {e["code"] for e in errors}


def test_shared_context_across_repositories_is_order_independent(repository):
    payload, files, bindings = structural_payload(repository)
    value = context(payload)
    value["modeled_system"][0]["repositories"].append("repo:worker")
    replace_context(payload, value)
    other = {
        "schema": value["schema"],
        "layout_version": "0.8.0",
        "corpus": "corpus:fixture",
        "namespace": value["namespace"],
        "system": value["system"],
        "repository": [
            {
                "id": "repo:worker",
                "title": "Worker repository",
                "url": "https://example.invalid/worker",
            }
        ],
        "documents": [],
    }
    add_context(payload, other, "repo:worker")
    # A new file in the second repository uses the shared Perspective and a
    # qualified reference to a Choice in the first repository.
    original = next(
        d
        for d in payload["documents"]
        if d["source"]["path"] == "architecture/subsystem/queue.md"
    )
    text = original["text"].replace(
        "corpus:/architecture/decision/queue-capacity.md#choice",
        "corpus:queue-system:architecture:decision/queue-capacity:choice",
    )
    source = FileSelection("repo:worker", "architecture/subsystem/worker.md")
    payload["inputs"]["files"].append(source.binding())
    payload["documents"].append(parse_document(CapturedFile(source, text.encode())))
    files = (*files, source)
    declarations, errors = decode_corpus(
        repository, payload, corpus_files=files, area_bindings=bindings
    )
    assert errors == []
    assert any(
        d.value["id"]
        == "queue-system:architecture:subsystem/worker:responsibility-allocation"
        for d in declarations
    )
    payload["inputs"]["systems"].reverse()
    assert decode_corpus(
        repository, payload, corpus_files=files, area_bindings=bindings
    ) == (
        declarations,
        errors,
    )
    # A root-local path must not be satisfied by the same qualified target in
    # another repository, even when both roots share a system namespace.
    payload["documents"][-1] = parse_document(
        CapturedFile(source, original["text"].encode())
    )
    _, errors = decode_corpus(
        repository, payload, corpus_files=files, area_bindings=bindings
    )
    assert "corpus.reference-unresolved" in {e["code"] for e in errors}


def test_unusable_model_preserves_other_areas_in_the_same_context(repository):
    payload, files, bindings = structural_payload(repository)
    index = next(
        i
        for i, d in enumerate(payload["documents"])
        if d["source"]["path"]
        == "domain/semantic-model.md"
    )
    document = payload["documents"][index]
    payload["documents"][index] = parse_document(
        CapturedFile(
            FileSelection(**document["source"]),
            document["text"].replace("| Aspect kind |", "| Unknown kind |").encode(),
        )
    )
    declarations, errors = decode_corpus(
        repository, payload, corpus_files=files, area_bindings=bindings
    )
    assert "corpus.model-definition-invalid" in {e["code"] for e in errors}
    assert any(
        d.value.get("aspect_kind") == "architecture:decision:choice"
        for d in declarations
    )


def change_document(payload, path, transform):
    index = next(
        i for i, d in enumerate(payload["documents"]) if d["source"]["path"] == path
    )
    document = payload["documents"][index]
    payload["documents"][index] = parse_document(
        CapturedFile(
            FileSelection(**document["source"]), transform(document["text"]).encode()
        )
    )


def add_context(payload, value, repository_id="repo:rogue"):
    value = deepcopy(value)
    value.update(layout_version="0.8.0", modeler={"id": "compact", "revision": 1})
    value.setdefault("modeled_system", [])
    repositories = value.pop("repository", [])
    for record in repositories:
        record.setdefault("name", record["id"].split(":")[-1])
    source = {"schema": "https://hirendra-rathor.github.io/continuous-assurance/schema/model-source",
              "repository": repositories, "binding": {"repository": repository_id,
              "scope": ".", "construction_source": {"kind": "non-git"}}}
    references = {"schema": "https://hirendra-rathor.github.io/continuous-assurance/schema/source-references",
                  "source_reference": value.pop("source_reference", [])}
    payload["inputs"]["repositories"].append({"id": repository_id, "revision": "b" * 40})
    for path, data in (("corpus-context.yaml", value), ("source.yaml", source), ("source-references.yaml", references)):
        binding = {"repository": repository_id, "path": path}
        payload["inputs"]["files"].append(binding)
        if path == "corpus-context.yaml":
            payload["inputs"]["systems"].append(binding)
        payload["metadata"].append({"source": binding, "text": yaml.safe_dump(data)})


@pytest.mark.parametrize("repository_id", ["repo:a-worker", "repo:z-worker"])
@pytest.mark.parametrize("referenced", [True, False])
def test_context_collisions_drop_every_candidate_and_preserve_siblings(
    repository, repository_id, referenced
):
    payload, files, bindings = structural_payload(repository)
    value = context(payload)
    value["modeled_system"][0]["repositories"].append(repository_id)
    repeated = deepcopy(value["source_reference"][0])
    if not referenced:
        repeated["id"] = "demo:evidence/unreferenced"
        value["source_reference"].append(repeated)
        # Differing declarations are ambiguous just as identical repeats are.
        repeated = {**repeated, "title": "Another title"}
    replace_context(payload, value)
    other = {key: value[key] for key in (
        "schema", "layout_version", "namespace", "system", "documents"
    )}
    other.update(
        corpus="corpus:worker",
        repository=[{"id": repository_id, "title": "Worker", "url": "https://example.invalid/worker"}],
        source_reference=[repeated, {**repeated, "id": "demo:evidence/independent"}],
    )
    add_context(payload, other, repository_id)
    declarations, errors = decode_corpus(
        repository, payload, corpus_files=files, area_bindings=bindings
    )
    identities = {declaration.value["id"] for declaration in declarations}
    assert repeated["id"] not in identities
    assert {repository_id, "repo:corpus", "queue-system:architecture",
            "queue-system:domain", "demo:evidence/independent"} <= identities
    collisions = [error for error in errors if error["code"] == "corpus.declaration-duplicate"]
    assert len(collisions) == 2
    assert {error["subject"] for error in collisions} == {repeated["id"]}
    assert {error["location"]["repository"] for error in collisions} == {"repo:corpus", repository_id}
    assert all(error["location"]["span"]["start"]["line"] > 1 for error in collisions)
    assert any(error["code"] == "corpus.reference-unresolved" for error in errors) is referenced
    payload["inputs"]["systems"].reverse()
    assert decode_corpus(
        repository, payload, corpus_files=files, area_bindings=bindings
    ) == (declarations, errors)


@pytest.mark.parametrize("collection", ["source_reference", "perspective"])
def test_repeated_context_members_keep_distinct_diagnostic_locations(repository, collection):
    payload, files, bindings = structural_payload(repository)
    value = context(payload)
    repeated = deepcopy(value[collection][0])
    value[collection].append(repeated)
    replace_context(payload, value)
    declarations, errors = decode_corpus(
        repository, payload, corpus_files=files, area_bindings=bindings
    )
    identities = {declaration.value["id"] for declaration in declarations}
    assert repeated["id"] not in identities
    assert "queue-system:domain" in identities
    collisions = [error for error in errors if error["code"] == "corpus.declaration-duplicate"
                  and error.get("subject") == repeated["id"]]
    assert len(collisions) == 2
    assert len({error["location"]["span"]["start"]["line"] for error in collisions}) == 2


def test_lifecycle_composition_keeps_strict_identity_checks_for_direct_callers(repository):
    from continuous_assurance.contract_validation.corpus.context import read_system_context
    from continuous_assurance.corpus_preparation.contexts import read_context_inventory

    payload, _, _ = structural_payload(repository)
    value = context(payload)
    value.pop("repository")
    value.pop("source_reference")
    value.update(layout_version="0.8.0", modeler={"id": "compact", "revision": 1})
    source = {
        "schema": "https://hirendra-rathor.github.io/continuous-assurance/schema/model-source",
        "repository": [{"id": "repo:corpus", "name": "corpus", "title": "Corpus"} for _ in range(2)],
        "binding": {"repository": "repo:corpus", "scope": ".", "construction_source": {"kind": "non-git"}},
    }
    entrypoint = CapturedFile(FileSelection("repo:corpus", "model/corpus-context.yaml"),
                              yaml.safe_dump(value).encode())
    source_capture = CapturedFile(FileSelection("repo:corpus", "model/source.yaml"),
                                  yaml.safe_dump(source).encode())
    references = CapturedFile(FileSelection("repo:corpus", "model/source-references.yaml"),
        yaml.safe_dump({"schema": "https://hirendra-rathor.github.io/continuous-assurance/schema/source-references",
                       "source_reference": []}).encode())
    captures = {item.source: item for item in (entrypoint, source_capture, references)}
    _, _, errors = read_system_context(repository, entrypoint, captures)
    assert any(error["code"] == "corpus.context-invalid" and "unique" in error["message"]
               and error["location"]["path"] == "model/source.yaml" for error in errors)
    # Shared preparation inventories both candidates for global collision
    # diagnostics instead of rejecting unrelated declarations in this root.
    inventory = read_context_inventory(repository, captures, (entrypoint.source,))
    assert inventory.diagnostics == ()
    assert inventory.contexts[0].members_usable
    assert len(inventory.contexts[0].value["repository"]) == 2


@pytest.mark.parametrize("reason", ["repository", "namespace"])
def test_rejected_root_contributes_no_records_or_resolvable_evidence(
    repository, reason
):
    payload, files, bindings = structural_payload(repository)
    value = context(payload)
    rogue = {
        "schema": value["schema"],
        "layout_version": "0.8.0",
        "corpus": "corpus:fixture",
        "namespace": "rogue" if reason == "repository" else value["namespace"],
        "system": "demo:rogue",
        "repository": [
            {"id": "repo:rogue", "title": "Rogue", "url": "https://example.invalid"}
        ],
        "modeled_system": [
            {
                "id": "demo:rogue",
                "title": "Rogue",
                "repositories": [
                    "repo:corpus" if reason == "repository" else "repo:rogue"
                ],
            }
        ],
        "source_reference": [
            {
                "id": "demo:evidence/rogue",
                "title": "Rogue evidence",
                "uri": "https://example.invalid",
                "revision": "1",
            }
        ],
        "documents": [],
    }
    add_context(payload, rogue)
    change_document(
        payload,
        "architecture/subsystem/queue.md",
        lambda t: t.replace(
            "corpus:demo:evidence/design", "corpus:demo:evidence/rogue"
        ),
    )
    source = FileSelection("repo:rogue", "notes.md")
    payload["inputs"]["files"].append(source.binding())
    payload["documents"].append(parse_document(CapturedFile(source, b"# Notes\n")))
    declarations, errors = decode_corpus(
        repository, payload, corpus_files=(*files, source), area_bindings=bindings
    )
    assert "corpus.reference-unresolved" in {e["code"] for e in errors}
    assert not {"repo:rogue", "demo:rogue", "demo:evidence/rogue"} & {
        d.value["id"] for d in declarations
    }
    assert any(
        e["code"] == "corpus.context-invalid"
        and e.get("location", {}).get("repository") == "repo:rogue"
        and e.get("location", {}).get("path") in {"corpus-context.yaml", "source.yaml"}
        for e in errors
    )
    assert not any(e.get("location", {}).get("path") == "notes.md" for e in errors)
    assert any(
        d.value.get("aspect_kind") == "architecture:decision:choice"
        for d in declarations
    )


@pytest.mark.parametrize("target,copies", [("queue-system:domain", 1), ("queue-system:missing", 1), ("queue-system:domain", 2)])
def test_only_valid_dependencies_authorize_references(repository, target, copies):
    payload, files, bindings = structural_payload(repository)
    value = context(payload)
    value["perspective"][0]["depends_on"] = [
        {"target": target}
        for _ in range(copies)
    ]
    replace_context(payload, value)
    change_document(
        payload,
        "architecture/representation-profile/subsystem-record.template.md",
        lambda t: t.replace(
            "Type: string\nRequired: true\nMinimum: 1",
            "Type: reference\nTarget: domain:lifecycle:state\nRequired: true",
            1,
        ),
    )
    change_document(
        payload,
        "architecture/subsystem/queue.md",
        lambda t: t[: t.index("### Scope")]
        + "### Scope\n\n[State](corpus:/domain/lifecycle/work-retry.md#state)\n\n"
        + t[t.index("### Excludes") :],
    )
    declarations, errors = decode_corpus(
        repository, payload, corpus_files=files, area_bindings=bindings
    )
    valid = target == "queue-system:domain" and copies == 1
    expected = "corpus.schema-invalid" if copies > 1 else "corpus.reference-dependency-invalid"
    assert (expected in {e["code"] for e in errors}) is not valid
    assert any(d.value["id"].endswith("queue:boundary") for d in declarations) is valid
    if valid:
        assert errors == []


def test_identity_collision_keeps_independent_document_checks(repository):
    payload, files, bindings = structural_payload(repository)
    value = context(payload)
    collision = "queue-system:architecture:subsystem/queue:boundary"
    value["source_reference"].append({**value["source_reference"][0], "id": collision})
    replace_context(payload, value)
    change_document(
        payload,
        "architecture/subsystem/queue.md",
        lambda t: t.replace("### Scope", "### Unknown"),
    )
    declarations, errors = decode_corpus(
        repository, payload, corpus_files=files, area_bindings=bindings
    )
    assert any(
        e["code"] == "corpus.declaration-duplicate" and collision in e["message"]
        for e in errors
    )
    assert "corpus.field-required" in {e["code"] for e in errors}
    assert not any(d.value["id"] == collision for d in declarations)
    assert any(
        d.value["id"].endswith("queue:responsibility-allocation") for d in declarations
    )
    assert not any(
        e["code"] == "corpus.reference-unresolved"
        and "responsibility-allocation" in e["message"]
        for e in errors
    )


def test_context_schema_error_uses_authored_field_mark(repository):
    payload, files, bindings = structural_payload(repository)
    text = payload["metadata"][0]["text"].replace(
        "namespace: queue-system", "namespace: Bad Namespace"
    )
    payload["metadata"][0]["text"] = text
    _, errors = decode_corpus(
        repository, payload, corpus_files=files, area_bindings=bindings
    )
    error = next(e for e in errors if e.get("pointer") == "/namespace")
    assert error["code"] == "corpus.schema-invalid"
    assert error["location"]["span"]["start"]["line"] == next(
        i
        for i, line in enumerate(text.splitlines(), 1)
        if line.startswith("namespace:")
    )


@pytest.mark.parametrize(
    "kind,prefix,pointer",
    [
        ("reference", "", "/content/scope/_value"),
        ("references", "- ", "/content/scope/_items/0"),
    ],
)
def test_invalid_target_diagnostic_uses_reference_value_or_list_item(repository, kind, prefix, pointer):
    payload, files, bindings = structural_payload(repository)
    change_document(
        payload,
        "architecture/representation-profile/subsystem-record.template.md",
        lambda t: t.replace(
            "Type: string\nRequired: true\nMinimum: 1",
            f"Type: {kind}\nTarget: architecture:decision:choice\nRequired: true",
            1,
        ),
    )
    change_document(
        payload,
        "architecture/subsystem/queue.md",
        lambda t: t[: t.index("### Scope")]
        + f"### Scope\n\n{prefix}[Choice](corpus:/architecture/decision/queue-capacity.md#choice)\n\n"
        + t[t.index("### Excludes") :],
    )
    change_document(
        payload,
        "architecture/decision/queue-capacity.md",
        lambda t: t.replace("### Rationale", "### Unknown"),
    )
    _, errors = decode_corpus(
        repository, payload, corpus_files=files, area_bindings=bindings
    )
    error = next(
        e
        for e in errors
        if e["code"] == "corpus.reference-unresolved" and e.get("pointer") == pointer
    )
    document = next(
        d
        for d in payload["documents"]
        if d["source"]["path"] == "architecture/subsystem/queue.md"
    )
    marker = f"{prefix}[Choice](corpus:/architecture/decision/queue-capacity.md#choice)"
    line = document["text"].splitlines().index(marker) + 1
    assert error["location"]["span"]["start"]["line"] == line


def test_claim_postcheck_uses_authored_source_cell(repository):
    payload, files, bindings = structural_payload(repository)
    path = "architecture/decision/queue-capacity.md"
    change_document(payload, path, lambda t: t.replace("### Rationale", "### Unknown"))
    declarations, errors = decode_corpus(
        repository, payload, corpus_files=files, area_bindings=bindings
    )
    claim = next(d for d in declarations if d.value["form"] == "relationship")
    error = next(
        e
        for e in errors
        if e["code"] == "corpus.reference-unresolved" and e.get("pointer") == "/source"
    )
    assert error["location"] == claim.locations["/source"]
    assert error["location"]["span"]["start"]["column"] > 1
    assert claim.location_for("/evidence/0") == claim.locations["/evidence"]
