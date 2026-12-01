"""Common corpus values, input records, and explicit declaration forms."""

from copy import deepcopy

import pytest

from continuous_assurance.contract_validation.schemas import (
    schema_validator,
    validate_payload,
)


pytestmark = pytest.mark.contract


@pytest.mark.parametrize(
    "field,value",
    [
        ("convention_version", "0.1.0"),
        ("compiler_contract_version", "0.1.0"),
        (
            "policy_evaluator",
            {"version": "1.8.0", "capabilities_digest": "sha256:" + "a" * 64},
        ),
    ],
)
def test_inputs_reject_independently_selected_tooling_components(
    repository, inputs, field, value
):
    inputs[field] = value
    errors = validate_payload(repository, "corpus-common", inputs, definition="inputs")
    assert len(errors) == 1
    assert errors[0]["code"] == "corpus.schema-invalid"
    assert field in errors[0]["message"]


@pytest.mark.parametrize("missing", ["layout_version", "members"])
def test_area_inputs_require_layout_and_member_capture(repository, inputs, missing):
    binding = {"repository": "repo:semantic-areas", "path": "example/manifest.yaml"}
    inputs["areas"] = [{"id": "area:example", "version": "0.1.0", "layout_version": "0.1.0",
                        "manifest": binding, "members": []}]
    assert validate_payload(repository, "corpus-common", inputs, definition="inputs") == []
    del inputs["areas"][0][missing]
    errors = validate_payload(repository, "corpus-common", inputs, definition="inputs")
    assert len(errors) == 1
    assert errors[0]["code"] == "corpus.schema-invalid"
    assert errors[0]["pointer"] == "/areas/0" and missing in errors[0]["message"]


@pytest.mark.parametrize("name", ["source-facts", "graph-facts", "validation-result"])
@pytest.mark.parametrize("identity", ["repo:tooling", "repo:corpus"])
def test_exchange_inputs_distinguish_local_files_from_commits(repository, name, identity):
    payload = deepcopy(schema_validator(repository, name).schema["examples"][0])
    local = {"id": identity, "source": "local-files"}
    payload["inputs"]["repositories"].append(local)
    assert validate_payload(repository, name, payload) == []
    # Mutable assets must never be attributed to a commit through this branch.
    local["revision"] = "a" * 40
    errors = validate_payload(repository, name, payload)
    assert errors and {item["code"] for item in errors} == {"corpus.schema-invalid"}


@pytest.mark.parametrize(
    "change", [{"id": "repo:corpus"}, {"source": "unknown"}, {"root": "/local/path"}]
)
def test_local_tooling_origin_is_bounded_to_the_resource_provider(
    repository, inputs, change
):
    local = {"id": "repo:tooling", "source": "local-files", **change}
    assert validate_payload(repository, "corpus-common", local, definition="localTooling")


@pytest.mark.parametrize("local", [
    {"id": "repo:corpus"},
    {"id": "repo:corpus", "source": "unknown"},
    {"id": "repo:corpus", "source": "local-files", "root": "/local/path"},
    {"id": "repo:corpus", "source": "local-files", "revision": "HEAD"},
])
def test_local_corpus_provenance_rejects_unknown_or_revision_fields(repository, inputs, local):
    inputs["repositories"] = [local]
    assert validate_payload(repository, "corpus-common", inputs, definition="inputs")


@pytest.mark.parametrize(
    "name,path",
    [
        ("source-facts", ("inputs", "files", 0)),
        ("source-facts", ("documents", 0, "source")),
        ("graph-facts", ("inputs", "areas", 0, "manifest")),
        ("graph-facts", ("inputs", "registries", 0)),
        ("validation-result", ("scope", "files", 0)),
    ],
)
def test_file_bindings_use_repository_revision_without_file_digests(
    repository, name, path
):
    payload = deepcopy(schema_validator(repository, name).schema["examples"][0])
    inputs = payload["inputs"]
    inputs["repositories"] = [{"id": "repo:example", "revision": "a" * 40}]
    manifest = {"repository": "repo:example", "path": "manifest.yaml"}
    registry = {"repository": "repo:example", "path": "semantic-model.md"}
    inputs["files"].extend([manifest, registry])
    inputs["areas"] = [{"id": "area:example", "version": "0.1.0", "layout_version": "0.1.0",
                        "manifest": manifest, "members": [registry]}]
    inputs["registries"] = [registry]
    if name == "validation-result":
        payload["scope"]["files"] = [deepcopy(manifest)]
    # Each reference resolves within the selected snapshot without a file hash.
    assert validate_payload(repository, name, payload) == []
    binding = payload
    for component in path[:-1]:
        binding = binding[component]
    # Keep references independent so this mutation produces one diagnostic.
    binding[path[-1]] = {**binding[path[-1]], "digest": "sha256:" + "b" * 64}
    errors = validate_payload(repository, name, payload)
    assert len(errors) == 1
    assert errors[0]["code"] == "corpus.schema-invalid"
    assert errors[0]["pointer"] == "/" + "/".join(map(str, path))


@pytest.mark.parametrize(
    ("definition", "accepted", "rejected"),
    [
        (
            "qualifiedId",
            "queue-system:architecture:decision/queue-capacity:choice",
            "queue choice",
        ),
        (
            "qualifiedId",
            "other-queue-system:architecture:decision/queue-capacity:choice",
            "demo:../choice",
        ),
        ("kindId", "aspect", "Aspect"),
        ("kindId", "architecture:decision:choice", "architecture:"),
        ("semanticAreaId", "area:architecture", "queue-system:architecture"),
        ("semanticAreaId", "area:state-design", "area:team/state-design"),
        ("facetKindId", "architecture:subsystem", "architecture:subsystem:boundary"),
        ("aspectKindId", "architecture:subsystem:boundary", "architecture:boundary"),
        (
            "perspectiveId",
            "queue-system:architecture",
            "queue-system:architecture:subsystem/queue",
        ),
        (
            "facetId",
            "queue-system:architecture:subsystem/queue",
            "queue-system:architecture/queue",
        ),
        (
            "facetId",
            "queue-system:architecture:workers/queue",
            "queue-system:architecture:workers//queue",
        ),
        (
            "aspectId",
            "queue-system:architecture:subsystem/queue:boundary",
            "architecture:queue:boundary",
        ),
        (
            "aspectId",
            "queue-system:architecture:subsystem/queue:responsibility-allocation",
            "queue-system:architecture:subsystem/queue:responsibilities//admission",
        ),
        ("version", "0.12.0", "01.2.0"),
        ("version", "0.1.0", "0.1.0-rc.1"),
        ("versionRange", ">=0.1.0 <0.2.0", "^0.1.0"),
        ("versionRange", "0.2.3", ">=0.1.0"),
        (
            "relativePath",
            "representation-profile/decision.template.md",
            "../outside.md",
        ),
        ("relativePath", "docs/main.md", "docs//main.md"),
        ("repositoryRevision", "a" * 40, "a" * 7),
        ("repositoryRevision", "b" * 64, "main"),
        ("repositoryRevision", "0123456789abcdef" * 4, "A" * 40),
    ],
)
def test_common_lexical_boundaries(repository, definition, accepted, rejected):
    assert (
        validate_payload(repository, "corpus-common", accepted, definition=definition)
        == []
    )
    assert (
        validate_payload(repository, "corpus-common", rejected, definition=definition)[
            0
        ]["code"]
        == "corpus.schema-invalid"
    )


def test_structured_content_preserves_types_and_unknown_knowledge(repository):
    content = {
        "count": 3,
        "enabled": False,
        "limits": {"bytes": 100},
        "states": ["ready", "done"],
        "confidence": {"state": "unknown", "reason": "Not assessed"},
        "empty": [],
        "unset": None,
    }
    original = deepcopy(content)
    assert (
        validate_payload(repository, "corpus-common", content, definition="content")
        == []
    )
    assert content == original


def test_content_reference_has_one_explicit_encoding(repository):
    value = {"next": {"$ref": "queue-system:domain:lifecycle/work:done"}}
    assert (
        validate_payload(repository, "corpus-common", value, definition="content") == []
    )
    value["next"]["$ref"] = "../done.md"
    assert validate_payload(repository, "corpus-common", value, definition="content")
    value["next"] = {"$ref": "demo:done", "label": "ambiguous extra content"}
    assert validate_payload(repository, "corpus-common", value, definition="content")


@pytest.mark.parametrize(
    "declaration",
    [
        {
            "form": "node",
            "id": "queue-system:architecture",
            "node_kind": "perspective",
            "content": {"title": "Architecture"},
        },
        {
            "form": "facet",
            "id": "queue-system:architecture:decision/queue-capacity",
            "facet_kind": "architecture:decision",
            "owner": "queue-system:architecture",
            "content": {"title": "Decisions"},
        },
        {
            "form": "aspect",
            "id": "queue-system:architecture:decision/queue-capacity:choice",
            "aspect_kind": "architecture:decision:choice",
            "owner": "queue-system:architecture:decision/queue-capacity",
            "content": {
                "choice": "Bounded queue",
                "disposition": "adopted",
            },
            "evidence": [],
        },
        {
            "form": "relationship",
            "id": "queue-system:architecture:decision/queue-capacity:relationships/governs",
            "source": "queue-system:architecture:decision/queue-capacity:choice",
            "predicate": "architecture:governs",
            "target": "queue-system:architecture:subsystem/queue:responsibility-allocation",
            "conditions": [],
            "evidence": [],
        },
    ],
)
def test_explicit_declaration_forms(repository, declaration):
    assert (
        validate_payload(
            repository, "corpus-common", declaration, definition="declaration"
        )
        == []
    )
    invalid = deepcopy(declaration)
    invalid["infer_from_heading"] = True
    assert validate_payload(
        repository, "corpus-common", invalid, definition="declaration"
    )
    if declaration["form"] == "aspect":
        assert validate_payload(
            repository,
            "corpus-common",
            {**declaration, "encoding": "section"},
            definition="declaration",
        )


@pytest.mark.parametrize(
    "declaration",
    [
        {"form": "aspect", "id": "demo:choice", "content": {}},
        {"form": "node", "id": "demo:choice", "node_kind": "aspect", "content": {}},
        {"form": "node", "id": "demo:entry", "node_kind": "facet-entry", "content": {}},
        {
            "form": "aspect-table",
            "aspect_kind": "domain:lifecycle:state",
            "owner": "queue-system:domain:lifecycle/work",
        },
        {
            "form": "aspect",
            "encoding": "rows",
            "aspect_kind": "domain:lifecycle:state",
            "owner": "queue-system:domain:lifecycle/work",
        },
        {
            "form": "aspect",
            "encoding": "table",
            "aspect_kind": "domain:lifecycle:state",
            "owner": "queue-system:domain:lifecycle/work",
            "id": "demo:shared-row-id",
        },
        {
            "form": "aspect",
            "encoding": "section",
            "aspect_kind": "domain:lifecycle:state",
            "owner": "queue-system:domain:lifecycle/work",
        },
        {"form": "content-or-aspect", "owner": "demo:entry"},
    ],
)
def test_malformed_declarations_cannot_silently_become_content(repository, declaration):
    assert validate_payload(
        repository, "corpus-common", declaration, definition="declaration"
    )
