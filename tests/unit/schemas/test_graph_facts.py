"""Graph-fact payload shapes, registry constraints, and shared claim context.

Claim context must also conform at the normalized declaration boundary before
compilation; the remaining cases own graph exchange shapes.
"""

from copy import deepcopy

import pytest

from continuous_assurance.contract_validation.schemas import validate_payload


pytestmark = pytest.mark.contract


def test_distinct_aspect_content_and_cross_perspective_claim(repository, graph):
    assert validate_payload(repository, "graph-facts", graph) == []


@pytest.mark.parametrize("pointer,valid", [
    ("/content/references/_items/0", True),
    ("/content/a~1b~0c", True), ("/content/bad~2escape", False),
    ("/owner", False),
])
def test_content_references_retain_located_field_addresses(repository, graph, location, pointer, valid):
    reference = {"source": graph["nodes"][0]["id"], "target": graph["nodes"][1]["id"],
                 "pointer": pointer, "location": location}
    graph["content_references"] = [reference]
    assert (validate_payload(repository, "graph-facts", graph) == []) == valid
    del reference["location"]
    assert validate_payload(repository, "graph-facts", graph)


@pytest.mark.parametrize("include_dependent_fields", [False, True])
def test_missing_discriminator_stops_only_its_dependent_rules(
    repository, graph, include_dependent_fields
):
    node = graph["nodes"][0]
    edge = graph["structural_edges"][0]
    registry = graph["registries"][0]
    del node["node_kind"], edge["predicate"], registry["category"]
    if not include_dependent_fields:
        for field in ("aspect_kind", "owner", "evidence"):
            del node[field]
    else:
        edge["accepts"] = "0.1.0"
        registry["cycles"] = "forbidden"
    errors = validate_payload(repository, "graph-facts", graph)
    assert [(item["pointer"], item["message"]) for item in errors] == [
        ("/nodes/0", "'node_kind' is a required property"),
        ("/registries/0", "'category' is a required property"),
        ("/structural_edges/0", "'predicate' is a required property"),
    ]


@pytest.mark.parametrize(
    "field", ["id", "aspect_kind", "owner", "evidence", "location"]
)
def test_aspects_require_identity_kind_ownership_and_provenance(
    repository, graph, field
):
    del graph["nodes"][0][field]
    assert validate_payload(repository, "graph-facts", graph)


@pytest.mark.parametrize(
    "field",
    ["id", "predicate", "source", "target", "conditions", "evidence", "location"],
)
def test_claims_require_explicit_fields(repository, graph, field):
    del graph["claims"][0][field]
    assert validate_payload(repository, "graph-facts", graph)


@pytest.mark.parametrize("form", ["claim", "declaration"])
@pytest.mark.parametrize("context,valid", [("Partial support; recovery remains unverified.", True), ("", False), ("  ", False), (False, False)])
def test_claim_context_is_optional_nonempty_markdown(repository, graph, context, valid, form):
    claim = graph["claims"][0]
    schema = "graph-facts"
    if form == "declaration":
        claim = {k: v for k, v in claim.items() if k != "location"}
        claim["form"] = "relationship"
        schema = "corpus-common"
    assert validate_payload(repository, schema, claim, definition=form) == []
    claim["context"] = context
    assert (validate_payload(repository, schema, claim, definition=form) == []) == valid


@pytest.mark.parametrize(
    "node_kind",
    [
        "repository",
        "modeled-system",
        "semantic-area",
        "perspective",
        "facet",
        "source-reference",
        "extension:additional-kind",
    ],
)
def test_non_aspect_nodes_do_not_acquire_aspect_fields(
    repository, graph, location, node_kind
):
    node = {
        "id": "perspective:unit" if node_kind == "perspective" else "demo:unit",
        "node_kind": node_kind,
        "content": {},
        "location": location,
    }
    if node_kind == "facet":
        node.update(
            id="perspective:architecture:subsystem/queue",
            owner="perspective:architecture",
            facet_kind="architecture:subsystem",
        )
    assert validate_payload(repository, "graph-facts", node, definition="node") == []
    node["aspect_kind"] = "architecture:decision:choice"
    assert validate_payload(repository, "graph-facts", node, definition="node")


def test_structural_edges_are_not_authored_claims(repository, graph):
    edge = graph["structural_edges"][0]
    edge["accepts"] = "0.1.0"
    assert validate_payload(repository, "graph-facts", graph)
    edge["source"] = "area:domain"
    assert validate_payload(repository, "graph-facts", graph) == []
    del edge["accepts"]
    assert validate_payload(repository, "graph-facts", graph)
    edge["predicate"] = "contains"
    assert validate_payload(repository, "graph-facts", graph) == []
    edge["id"] = "demo:invented-claim"
    assert validate_payload(repository, "graph-facts", graph)


@pytest.fixture
def predicate_record(location):
    return {
        "category": "predicate",
        "id": "example:related-to",
        "location": location,
        "source_kinds": ["aspect"],
        "target_kinds": ["aspect"],
        "source_aspect_kinds": ["domain:lifecycle:state"],
        "target_aspect_kinds": ["architecture:decision:choice"],
        "cross_perspective": True,
        "cross_repository": False,
        "cycles": "forbidden",
    }


def test_predicate_registration_exposes_endpoint_and_cycle_rules(repository, predicate_record):
    record = predicate_record
    assert (
        validate_payload(repository, "graph-facts", record, definition="registryRecord")
        == []
    )
    for field in ["source_kinds", "target_kinds", "cycles", "cross_perspective"]:
        invalid = deepcopy(record)
        del invalid[field]
        assert validate_payload(
            repository, "graph-facts", invalid, definition="registryRecord"
        )


@pytest.mark.parametrize("field", ["source_aspect_kinds", "target_aspect_kinds"])
def test_predicate_endpoints_require_an_aspect_kind(repository, predicate_record, field):
    predicate_record[field] = []
    errors = validate_payload(
        repository, "graph-facts", predicate_record, definition="registryRecord"
    )
    assert [(error["code"], error["pointer"]) for error in errors] == [
        ("corpus.schema-invalid", f"/{field}")
    ]
    assert "non-empty" in errors[0]["message"]


@pytest.mark.parametrize("side", ["source", "target"])
def test_facet_endpoints_require_facet_refinement_instead_of_aspect_refinement(repository, predicate_record, side):
    record = predicate_record
    record[f"{side}_kinds"] = ["facet"]
    del record[f"{side}_aspect_kinds"]
    assert validate_payload(repository, "graph-facts", record, definition="registryRecord")
    record[f"{side}_facet_kinds"] = ["architecture:subsystem"]
    assert validate_payload(repository, "graph-facts", record, definition="registryRecord") == []
    record[f"{side}_facet_kinds"] = []
    assert validate_payload(repository, "graph-facts", record, definition="registryRecord")


def test_shape_does_not_claim_semantic_validation(repository, graph):
    graph["nodes"][0]["content"] = {"undeclared_field": "Needs area validation"}
    graph["claims"][0]["target"] = "demo:unresolved"
    assert validate_payload(repository, "graph-facts", graph) == []


@pytest.mark.parametrize("hazard", ["missing-owner", "invalid-owner", "wrong-category"])
def test_aspect_kind_requires_a_classified_facet_owner(repository, location, hazard):
    record = {"category": "aspect-kind", "id": "example:subject:claim",
              "facet_kind": "example:subject", "location": location}
    assert not validate_payload(repository, "graph-facts", record, definition="registryRecord")
    if hazard == "missing-owner":
        del record["facet_kind"]
    elif hazard == "invalid-owner":
        record["facet_kind"] = "example:subject:claim"
    else:
        record.update(category="facet-kind", id="example:subject")
    errors = validate_payload(repository, "graph-facts", record, definition="registryRecord")
    assert errors and all(error["code"] == "corpus.schema-invalid" for error in errors)
    if hazard != "wrong-category":
        assert any("facet_kind" in error["pointer"] or "facet_kind" in error["message"] for error in errors)


@pytest.mark.parametrize("field", ["label", "description", "concern", "boundary"])
@pytest.mark.parametrize("value", ["", " \n ", False])
def test_authored_definition_text_cannot_be_blank_or_nontext(repository, location, field, value):
    record = {"category": "facet-kind", "id": "example:facet", "location": location, field: value}
    assert validate_payload(repository, "graph-facts", record, definition="registryRecord")


def test_optional_predicate_text_preserves_absence_and_false(repository, predicate_record):
    assert "description" not in predicate_record and not predicate_record["cross_repository"]
    assert validate_payload(repository, "graph-facts", predicate_record, definition="registryRecord") == []
    predicate_record.update(description="The subject constrains the target.", outgoing_count="Zero or more.")
    assert validate_payload(repository, "graph-facts", predicate_record, definition="registryRecord") == []
    predicate_record["outgoing_count"] = " "
    assert validate_payload(repository, "graph-facts", predicate_record, definition="registryRecord")


@pytest.mark.parametrize("side,kinds", [
    ("source", ["perspective"]),
    ("target", ["source-reference"]),
    ("source", ["facet", "aspect"]),
])
def test_area_predicates_require_one_classified_endpoint_family(repository, predicate_record, side, kinds):
    predicate_record[f"{side}_kinds"] = kinds
    if "aspect" not in kinds:
        del predicate_record[f"{side}_aspect_kinds"]
    if "facet" in kinds:
        predicate_record[f"{side}_facet_kinds"] = ["architecture:subsystem"]
    errors = validate_payload(repository, "graph-facts", predicate_record, definition="registryRecord")
    assert errors
    assert any(error["pointer"].startswith(f"/{side}_kinds") for error in errors)


@pytest.mark.parametrize("values", [[], ["same", "same"], [False], [" "]])
def test_registry_schema_rejects_invalid_value_collections(
    repository, location, values
):
    record = {
        "category": "value-set",
        "id": "example:availability",
        "values": values,
        "location": location,
    }
    assert validate_payload(
        repository, "graph-facts", record, definition="registryRecord"
    )


def test_only_value_set_records_carry_values(repository, location):
    record = {
        "category": "facet-kind",
        "id": "example:facets",
        "values": ["a"],
        "location": location,
    }
    assert validate_payload(
        repository, "graph-facts", record, definition="registryRecord"
    )
    record["category"] = "value-set"
    del record["values"]
    assert validate_payload(
        repository, "graph-facts", record, definition="registryRecord"
    )


@pytest.fixture
def universal_predicate(location):
    return {
        "category": "predicate",
        "id": "contains",
        "location": location,
        "endpoint_pairs": [
            {"source_kind": "perspective", "target_kind": "facet", "location": location},
            {"source_kind": "facet", "target_kind": "aspect", "location": location},
        ],
    }


def test_universal_predicates_preserve_endpoint_pairs(repository, universal_predicate):
    assert validate_payload(
        repository, "graph-facts", universal_predicate, definition="registryRecord"
    ) == []


@pytest.mark.parametrize(
    "mutation",
    ["empty", "missing_target", "missing_location", "extra", "area_fields", "area_id", "non_predicate"],
)
def test_universal_predicate_shape_rejects_ambiguous_or_mixed_forms(
    repository, universal_predicate, mutation
):
    record = universal_predicate
    if mutation == "empty":
        record["endpoint_pairs"] = []
    elif mutation.startswith("missing_"):
        field = "target_kind" if mutation == "missing_target" else "location"
        del record["endpoint_pairs"][0][field]
    elif mutation == "extra":
        record["endpoint_pairs"][0]["source_aspect_kind"] = "example:facet:aspect"
    elif mutation == "area_fields":
        record["source_aspect_kinds"] = ["example:facet:aspect"]
    elif mutation == "area_id":
        record["id"] = "example:contains"
    else:
        record["category"] = "node-kind"
    errors = validate_payload(repository, "graph-facts", record, definition="registryRecord")
    assert errors and {error["code"] for error in errors} == {"corpus.schema-invalid"}


def test_area_predicates_do_not_accept_universal_endpoint_pairs(
    repository, predicate_record, universal_predicate
):
    predicate_record["endpoint_pairs"] = universal_predicate["endpoint_pairs"]
    assert validate_payload(
        repository, "graph-facts", predicate_record, definition="registryRecord"
    )
