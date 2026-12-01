"""Exercise the model reader with compact inventories and predicate definitions.

Real Markdown parsing supplies locations; profile field constraints are tested
separately in test_profile_sections because models no longer encode those fields.
"""

from pathlib import Path

import pytest

from continuous_assurance.source_markdown import parse_document
from continuous_assurance.semantic_areas.model_definitions import read_model_definition
from continuous_assurance.semantic_areas.model_layout import area_layout
from continuous_assurance.semantic_areas.names import endpoint_node_kind
from continuous_assurance.source_models import CapturedFile, FileSelection

ASPECT = """| Aspect kind | Meaning | Multiplicity |
| --- | --- | --- |
| architecture:subsystem:boundary | Work inside the subsystem's boundary. | Exactly one. |
"""
MODEL = f"""# Model

## Facet Kinds

| Facet kind | Section | Modeling concern | Facet boundary |
| --- | --- | --- | --- |
| architecture:subsystem | Subsystems | Responsibility | A subsystem |

## Subsystems

{ASPECT}"""


def read(text, *, layout=None):
    document = parse_document(
        CapturedFile(FileSelection("repo:tooling", "semantic-model.md"), text.encode())
    )
    return read_model_definition(
        document, area_id="area:architecture", version="0.2.0", layout=layout,
        tooling_root=Path(__file__).resolve().parents[3]
    )


def test_inventory_retains_meaning_and_location_without_inventing_fields():
    model, errors = read(MODEL)
    assert errors == []
    aspect = model.facets["architecture:subsystem"]["boundary"]
    assert aspect.description == "Work inside the subsystem's boundary."
    assert aspect.fields == {}
    assert aspect.location["span"]["start"]["line"] == 13


@pytest.mark.parametrize(
    "old,new",
    [
        ("architecture:subsystem:boundary", "architecture:decision:boundary"),
        ("architecture:subsystem:boundary", "architecture:subsystem:relationships"),
        ("Work inside the subsystem's boundary.", ""),
        ("Exactly one.", ""),
        ("| Aspect kind |", "| Kind |"),
        ("## Subsystems", "## Missing"),
        ("| Subsystems |", "| Relationships |"),
    ],
)
def test_invalid_inventories_have_authored_diagnostics(old, new):
    assert old in MODEL
    model, errors = read(MODEL.replace(old, new))
    assert model is None
    assert {error["code"] for error in errors} == {"corpus.model-definition-invalid"}
    assert all(error["location"]["path"] == "semantic-model.md" for error in errors)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "# Empty model\n",
        MODEL.replace(ASPECT, ""),
        MODEL.replace(ASPECT, "```markdown\n" + ASPECT + "```\n"),
        MODEL.replace(ASPECT, "\n".join("> " + line for line in ASPECT.splitlines())),
        MODEL.replace(
            ASPECT,
            "### Aspect kind: boundary\n\n| Required | Empty Evidence |\n| --- | --- |\n| true | true |\n",
        ),
        MODEL + "\n### Aspect kind: boundary\n",
        MODEL
        + "\n| Field | Description | Type | Required | Target | Values | Minimum |\n| --- | --- | --- | --- | --- | --- | --- |\n| scope | Boundary | string | true | None. | None. | 1 |\n",
    ],
)
def test_only_direct_compact_inventories_are_supported(text):
    model, errors = read(text)
    assert model is None and errors
    assert {e["code"] for e in errors} == {"corpus.model-definition-invalid"}


def test_duplicate_inventory_stops_its_rows_without_cascaded_identity_errors():
    model, errors = read(MODEL + "\n" + ASPECT)
    assert model is None
    assert len(errors) == 1
    assert "layout.table-invalid [aspect-kinds]" in errors[0]["message"]


def test_independent_inventory_faults_aggregate():
    text = (
        MODEL + "| architecture:subsystem:boundary | Another meaning | Exactly one. |\n"
    )
    text += "| architecture:other:invalid | Wrong owner | Exactly one. |\n"
    model, errors = read(text)
    assert model is None and len(errors) == 2
    assert len({e["location"]["span"]["start"]["line"] for e in errors}) == 2


def test_literal_headings_do_not_reassign_inventory_ownership():
    literal = "\n> ### Aspect kind: ignored\n\n```markdown\n### Aspect kind: also-ignored\n```\n"
    model, errors = read(MODEL.replace(ASPECT, literal + "\n" + ASPECT))
    assert errors == []
    assert set(model.facets["architecture:subsystem"]) == {"boundary"}


def test_definition_headers_accept_one_code_span():
    text = MODEL
    for header in [
        "| Facet kind | Section | Modeling concern | Facet boundary |",
        ASPECT.splitlines()[0],
    ]:
        encoded = (
            "| "
            + " | ".join(
                "`" + cell.strip() + "`" for cell in header.strip("|").split("|")
            )
            + " |"
        )
        text = text.replace(header, encoded)
    model, errors = read(text)
    assert errors == []
    assert set(model.facets["architecture:subsystem"]) == {"boundary"}


PREDICATE_HEADER = "| Predicate | Label | Source Aspect kind | Target Aspect kind | Meaning | Outgoing count | Scope | Cycles |"
PREDICATE_ROW = "| architecture:related | is related to | architecture:subsystem:boundary | architecture:subsystem:boundary | Boundaries are related. | Zero or more. | same-perspective | forbidden |"
PREDICATES = (
    PREDICATE_HEADER
    + "\n| --- | --- | --- | --- | --- | --- | --- | --- |\n"
    + PREDICATE_ROW
    + "\n"
)


def test_rejected_facet_suppresses_dependent_endpoints_but_keeps_unknown_kinds():
    text = MODEL.replace("| architecture:subsystem |", "| other:subsystem |")
    text += "\n## Relationships\n\n" + PREDICATES.replace(
        "| architecture:subsystem:boundary | Boundaries", "| architecture:unrelated:unknown | Boundaries"
    )
    model, errors = read(text)
    assert model is None
    assert len(errors) == 2
    assert "Facet definitions require" in errors[0]["message"]
    assert "Target kind 'architecture:unrelated:unknown' is not registered" in errors[1]["message"]
    assert errors[0]["location"]["span"]["start"]["line"] < errors[1]["location"]["span"]["start"]["line"]


@pytest.mark.parametrize("field", ["Responsibility", "A subsystem", "Work inside the subsystem's boundary.", "Exactly one."])
def test_rejected_layout_row_suppresses_only_its_dependent_endpoints(field):
    unknown = "architecture:unrelated:unknown" if field in {"Responsibility", "A subsystem"} else "architecture:subsystem:unrelated"
    text = MODEL.replace(field, "") + "\n## Relationships\n\n" + PREDICATES.replace(
        "| architecture:subsystem:boundary | Boundaries", f"| {unknown} | Boundaries"
    )
    model, errors = read(text)
    assert model is None
    assert len(errors) == 2
    assert "layout.value-invalid" in errors[0]["message"]
    assert errors[0]["pointer"].startswith("/facts/")
    assert f"Target kind {unknown!r} is not registered" in errors[1]["message"]


def test_rejected_aspect_identity_uses_selected_aliases_and_column_order():
    layout = area_layout(tooling_root=Path(__file__).resolve().parents[3])
    rule = next(r for r in layout["markdown"]["model"]["rules"] if r["entity"] == "aspect-kind")
    rule["read"].update(column_order="any", column_aliases=[{"Aspect kind": "Kind"}])
    changed = "| Meaning | Kind | Multiplicity |\n| --- | --- | --- |\n| | architecture:subsystem:boundary | Exactly one. |\n"
    model, errors = read(MODEL.replace(ASPECT, changed) + "\n## Relationships\n\n" + PREDICATES, layout=layout)
    assert model is None
    assert len(errors) == 1 and "layout.value-invalid [aspect-kinds]" in errors[0]["message"]


@pytest.mark.parametrize("fault", ["blank-id", "malformed-id", "ambiguous-header", "row-width"])
def test_unreadable_rejected_identity_does_not_hide_unknown_endpoints(fault):
    if fault in {"blank-id", "malformed-id"}:
        changed = ASPECT.replace("architecture:subsystem:boundary", "" if fault == "blank-id" else "bad id")
    elif fault == "ambiguous-header":
        changed = ASPECT.replace("| Aspect kind | Meaning |", "| Aspect kind | Aspect kind |")
    else:
        changed = ASPECT.replace("| Exactly one. |", "|")
    model, errors = read(MODEL.replace(ASPECT, changed) + "\n## Relationships\n\n" + PREDICATES)
    assert model is None
    assert any("Source kind 'architecture:subsystem:boundary' is not registered" in e["message"] for e in errors)


@pytest.mark.parametrize("fault", ["aspect-owner", "aspect-area", "facet-area"])
def test_malformed_kind_identity_cannot_suppress_unrelated_endpoints(fault):
    if fault == "facet-area":
        text = MODEL.replace("| architecture:subsystem |", "| architecture |")
        row_fault = "Facet definitions require"
    else:
        identity = "architecture:subsystem" if fault == "aspect-owner" else "architecture"
        text = MODEL + f"| {identity} | Copied identity. | Exactly one. |\n"
        row_fault = "Aspect inventories require"
    predicates = PREDICATES
    if fault == "aspect-owner":
        unknown = "architecture:subsystem:unrelated"
        predicates = predicates.replace("| architecture:subsystem:boundary | Boundaries", f"| {unknown} | Boundaries")
    else:
        unknown = "architecture:unrelated"
        predicates = predicates.replace("architecture:subsystem:boundary", "architecture:subsystem")
        predicates = predicates.replace("| architecture:subsystem | Boundaries", f"| {unknown} | Boundaries")
    model, errors = read(text + "\n## Relationships\n\n" + predicates)
    assert model is None
    assert any(row_fault in e["message"] for e in errors)
    assert any(f"Target kind {unknown!r} is not registered" in e["message"] for e in errors)


@pytest.mark.parametrize(
    "scope,flags",
    [
        ("same-perspective", (False, False)),
        ("cross-perspective", (True, False)),
        ("cross-repository", (True, True)),
    ],
)
def test_predicates_retain_registry_constraints_and_prose(scope, flags):
    text = (
        MODEL + "\n## Relationships\n\n" + PREDICATES.replace("same-perspective", scope)
    )
    model, errors = read(text)
    assert errors == []
    predicate = model.predicates["architecture:related"]
    assert (
        predicate.source_kinds
        == predicate.target_kinds
        == ("architecture:subsystem:boundary",)
    )
    assert predicate.meaning == "Boundaries are related."
    assert predicate.outgoing_count == "Zero or more."
    assert (predicate.cross_perspective, predicate.cross_repository) == flags
    assert predicate.cycles == "forbidden"
    assert (
        predicate.location["span"]["start"]["line"]
        == text.splitlines().index(PREDICATE_ROW.replace("same-perspective", scope)) + 1
    )


@pytest.mark.parametrize(
    "table",
    [
        "| Predicate | Junk |\n| --- | --- |\n| architecture:related | ignored |",
        PREDICATES.replace("Source Aspect kind", "Source"),
        PREDICATES.replace("same-perspective", "anywhere"),
        PREDICATES.replace("forbidden", "sometimes"),
        PREDICATES.replace("Boundaries are related.", ""),
        PREDICATES.replace("Zero or more.", ""),
        PREDICATES.replace("architecture:subsystem:boundary", "source-reference"),
        PREDICATES.replace(
            "architecture:subsystem:boundary", "architecture:subsystem:unknown"
        ),
        PREDICATES + PREDICATE_ROW,
        PREDICATES
        + "\n"
        + PREDICATES.replace("architecture:related", "architecture:extra"),
        PREDICATES + "\n## Relationships\n\n" + PREDICATES,
    ],
)
def test_malformed_predicate_definitions_cannot_register_claims(table):
    model, errors = read(MODEL + "\n## Relationships\n\n" + table)
    assert model is None
    assert {e["code"] for e in errors} == {"corpus.model-definition-invalid"}


def test_explanatory_content_reference_table_registers_no_predicates():
    model, errors = read(
        MODEL
        + "\n## Relationships\n\n"
        + PREDICATES
        + "\n| Content reference | Source | Target | Meaning and constraint |\n| --- | --- | --- | --- |\n| architecture:extra | a | b | Explanation |\n"
    )
    assert errors == []
    assert set(model.predicates) == {"architecture:related"}


@pytest.mark.parametrize("source,target,source_node,target_node", [
    ("architecture:subsystem", "architecture:subsystem", "facet", "facet"),
    ("architecture:subsystem", "architecture:subsystem:boundary", "facet", "aspect"),
    ("architecture:subsystem:boundary", "architecture:subsystem", "aspect", "facet"),
])
@pytest.mark.parametrize("alias", [True, False])
def test_predicate_kinds_preserve_each_endpoint_classification(source, target, source_node, target_node, alias):
    table = PREDICATES if alias else PREDICATES.replace("Source Aspect kind", "Source kind").replace("Target Aspect kind", "Target kind")
    table = table.replace(
        "| architecture:subsystem:boundary | architecture:subsystem:boundary |",
        f"| {source} | {target} |",
    )
    model, errors = read(MODEL + "\n## Relationships\n\n" + table)
    assert errors == []
    record = model.predicates["architecture:related"].registry_record("architecture:related")
    for side, kind, node_kind in (("source", source, source_node), ("target", target, target_node)):
        assert record[f"{side}_kinds"] == [node_kind]
        assert record[f"{side}_{node_kind}_kinds"] == [kind]
        other = "aspect" if node_kind == "facet" else "facet"
        assert f"{side}_{other}_kinds" not in record


@pytest.mark.parametrize("endpoint", ["architecture:unknown", "facet", "architecture:subsystem:boundary:extra"])
def test_generic_predicate_columns_reject_undeclared_or_invalid_kinds(endpoint):
    table = PREDICATES.replace("Source Aspect kind", "Source kind").replace(
        "Target Aspect kind", "Target kind"
    ).replace("architecture:subsystem:boundary", endpoint)
    model, errors = read(MODEL + "\n## Relationships\n\n" + table)
    assert model is None
    assert {e["code"] for e in errors} == {"corpus.model-definition-invalid"}


@pytest.mark.parametrize("side,index", [("Source", 2), ("Target", 3)])
@pytest.mark.parametrize("endpoint,legacy,message", [
    ("architecture:unknown", True, "is not registered in this model"),
    ("architecture:missing", False, "is not registered in this model"),
    ("foreign:facet:aspect:extra", False, "must name a qualified Facet or Aspect kind"),
])
def test_endpoint_errors_identify_the_authored_side(side, index, endpoint, legacy, message):
    cells = [cell.strip() for cell in PREDICATE_ROW.strip("|").split("|")]
    cells[index] = endpoint
    row = "| " + " | ".join(cells) + " |"
    table = PREDICATES.replace(PREDICATE_ROW, row)
    if not legacy:
        table = table.replace("Source Aspect kind", "Source kind").replace("Target Aspect kind", "Target kind")
    text = MODEL + "\n## Relationships\n\n" + table
    model, errors = read(text)
    assert model is None
    assert len(errors) == 1
    error = errors[0]
    assert error["code"] == "corpus.model-definition-invalid"
    assert error["message"].startswith(side)
    assert message in error["message"]
    start = error["location"]["span"]["start"]
    assert text.splitlines()[start["line"] - 1][start["column"] - 1:].startswith(endpoint)


def test_endpoint_faults_aggregate_across_both_sides():
    table = PREDICATES.replace("architecture:subsystem:boundary", "architecture:unknown")
    model, errors = read(MODEL + "\n## Relationships\n\n" + table)
    assert model is None
    assert len(errors) == 2
    assert {error["message"].split()[0] for error in errors} == {"Source", "Target"}


@pytest.mark.parametrize("encoding", [
    "architecture:subsystem:boundary, architecture:subsystem:ownership",
    "`architecture:subsystem:boundary`, `architecture:subsystem:ownership`",
    "`architecture:subsystem:boundary, architecture:subsystem:ownership`",
])
def test_endpoint_alternatives_retain_order_and_registry_constraints(encoding):
    inventory = MODEL + "| architecture:subsystem:ownership | Assigned owner. | Exactly one. |\n"
    table = PREDICATES.replace("architecture:subsystem:boundary", encoding)
    model, errors = read(inventory + "\n## Relationships\n\n" + table)
    assert errors == []
    predicate = model.predicates["architecture:related"]
    expected = ("architecture:subsystem:boundary", "architecture:subsystem:ownership")
    assert predicate.source_kinds == predicate.target_kinds == expected
    record = predicate.registry_record("architecture:related")
    assert record["source_kinds"] == record["target_kinds"] == ["aspect"]
    assert record["source_aspect_kinds"] == record["target_aspect_kinds"] == list(expected)


@pytest.mark.parametrize("alternatives, message", [
    ("architecture:subsystem:boundary, architecture:subsystem:boundary", "must be distinct"),
    ("architecture:subsystem:boundary,", "must name a qualified"),
    ("architecture:subsystem:boundary, architecture:subsystem", "must all be Facet kinds or all be Aspect kinds"),
    ("architecture:subsystem:boundary, architecture:subsystem:unknown", "not registered in this model"),
])
def test_invalid_endpoint_alternatives_aggregate_and_locate_each_side(alternatives, message):
    table = PREDICATES.replace("architecture:subsystem:boundary", alternatives)
    model, errors = read(MODEL + "\n## Relationships\n\n" + table)
    assert model is None
    assert len(errors) == 2
    assert {e["code"] for e in errors} == {"corpus.model-definition-invalid"}
    assert all(message in e["message"] for e in errors)
    assert len({e["location"]["span"]["start"]["column"] for e in errors}) == 2
    assert {error["message"].split()[0] for error in errors} == {"Source", "Target"}


@pytest.mark.parametrize("kind", ["facet", "foreign:facet:aspect:extra", "Foreign:facet"])
def test_endpoint_classifier_rejects_invalid_identities(kind):
    with pytest.raises(ValueError, match="must name a qualified Facet or Aspect kind"):
        endpoint_node_kind(kind)


def test_facet_catalog_can_follow_its_definition_sections():
    catalog, sections = MODEL.split("## Subsystems", 1)
    reordered = (
        "# Model\n\n## Subsystems"
        + sections
        + "\n"
        + catalog.removeprefix("# Model\n\n")
    )
    model, errors = read(reordered)
    assert errors == []
    aspect = model.facets["architecture:subsystem"]["boundary"]
    assert aspect.description == "Work inside the subsystem's boundary."
    assert aspect.location["span"]["start"]["line"] == 7


def read_labeled_predicates(label_header, rows):
    from continuous_assurance.source_layouts.definitions import load_layout

    root = Path(__file__).resolve().parents[3]
    layout = load_layout(root, root / "contracts/continuous-assurance/semantic-area-layout-labels.yaml")
    header = f"| Predicate | {label_header}Source kind | Target kind | Meaning | Outgoing count | Scope | Cycles |"
    separator = "| " + "--- | " * (8 if label_header else 7)
    model_source = MODEL.replace("Facet boundary |", "Facet boundary | Label |").replace(
        "| --- | --- | --- | --- |", "| --- | --- | --- | --- | --- |"
    ).replace("| A subsystem |", "| A subsystem | Participants |")
    source = (model_source + "\n## Relationships\n\n" + "\n".join((header, separator, *rows))).encode()
    document = parse_document(CapturedFile(FileSelection("repo:tooling", "semantic-model.md"), source))
    return read_model_definition(document, area_id="area:architecture", version="0.1.0", layout=layout)


@pytest.mark.parametrize("label_header,label_cell,valid", [
    ("Label | ", "is responsible for | ", True),
    ("Label | ", " | ", False),
    ("", "", False),
])
def test_labeled_layout_requires_a_reader_facing_predicate(label_header, label_cell, valid):
    row = (f"| architecture:assigned | {label_cell}architecture:subsystem:boundary | domain:capability:description "
           "| Has assigned work. | Any | cross-perspective | forbidden |")
    model, errors = read_labeled_predicates(label_header, [row])
    if valid:
        assert errors == []
        facet = model.facet_kinds["architecture:subsystem"]
        assert (facet.label, facet.section) == ("Participants", "Subsystems")
        definition = model.predicates["architecture:assigned"]
        assert definition.registry_record("architecture:assigned")["label"] == "is responsible for"
    else:
        assert model is None
        assert {error["code"] for error in errors} == {"corpus.model-definition-invalid"}


def test_predicate_captions_distinguish_each_permitted_directed_endpoint_pair():
    boundary = "architecture:subsystem:boundary"
    concept, role = "domain:concept:meaning", "domain:participant:role"

    def row(identifier, label, source, target):
        return (f"| architecture:{identifier} | {label} | {source} | {target} "
                "| Carries a value. | Any | cross-perspective | forbidden |")

    rows = [row("output", "carries", boundary, f"{concept}, {role}"),
            row("input", "carries", concept, boundary),
            row("provider", "is provided by", boundary, role)]
    assert read_labeled_predicates("Label | ", rows)[1] == []
    ambiguous = row("other", "carries", f"{role}, {boundary}", role)
    model, errors = read_labeled_predicates("Label | ", [*rows, ambiguous])
    assert model is None
    fault, = errors
    assert fault["code"] == "corpus.model-definition-invalid"
    assert fault["message"] == ("Predicates architecture:output and architecture:other share label "
                                f"'carries' from {boundary} to {role}.")
    assert fault["location"]["span"]["start"]["column"] == ambiguous.index("carries") + 1
