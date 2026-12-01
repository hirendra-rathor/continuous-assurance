"""Exercise Facet decoding, typed content, references, and located diagnostics.

The distributed layouts supply structure; small model definitions isolate the
semantic decoder from source acquisition, compilation and policy evaluation.
"""

from pathlib import Path
from dataclasses import replace

import pytest

from continuous_assurance.source_markdown import parse_document
from continuous_assurance.source_models import CapturedFile, FileSelection
from continuous_assurance.source_layouts import load_layout
from continuous_assurance.corpus_markdown.structural_declarations import (
    decode_structural_declarations,
)
from continuous_assurance.semantic_areas.models import (
    AspectDefinition,
    FieldDefinition as Field,
    ModelDefinition,
    PredicateDefinition,
)
from continuous_assurance.corpus_markdown.structure import (
    ReferenceTarget,
    StructureError,
    SystemContext,
)
from continuous_assurance.source_markdown.structure import structural_name
from continuous_assurance.corpus_markdown.values import decode_value
from continuous_assurance.corpus_markdown.section_content import without_declarations

ROOT = "systems/queue"
FACET = "queue-system:architecture:subsystem/queue"
CHOICE = "queue-system:architecture:decision/queue-capacity:choice"
EVIDENCE = "demo:evidence/design"
PATH = f"{ROOT}/architecture/subsystem/queue.md"
TOOLING_ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def context():
    return SystemContext(
        "repo:example",
        ROOT,
        "queue-system",
        {
            FACET: ReferenceTarget(
                "facet", "queue-system:architecture", "repo:example", PATH
            ),
            f"{FACET}:boundary": ReferenceTarget(
                "architecture:subsystem:boundary",
                "queue-system:architecture",
                "repo:example",
                PATH,
                "boundary",
                "aspect",
            ),
            f"{FACET}:responsibility-allocation": ReferenceTarget(
                "architecture:subsystem:responsibility-allocation",
                "queue-system:architecture",
                "repo:example",
                PATH,
                "responsibility-allocation",
                "aspect",
            ),
            CHOICE: ReferenceTarget(
                "architecture:decision:choice",
                "queue-system:architecture",
                "repo:example",
                f"{ROOT}/architecture/decision/queue-capacity.md",
                "choice",
                "aspect",
            ),
            EVIDENCE: ReferenceTarget("source-reference"),
        },
        layout=load_layout(TOOLING_ROOT, TOOLING_ROOT / "contracts/continuous-assurance/corpus-layout-release-resources.yaml"),
    )


@pytest.fixture
def model():
    return ModelDefinition(
        "area:architecture",
        "0.2.0",
        {
            "architecture:subsystem": {
                "boundary": AspectDefinition(
                    {"scope": Field("string"), "excludes": Field("strings")}, True, True
                ),
                "responsibility-allocation": AspectDefinition(
                    {
                        "responsibilities": Field(
                            "records",
                            columns={
                                "responsibility": Field("string", minimum=1),
                                "required-outcome": Field("string", minimum=1),
                                "selected-or-required-by": Field(
                                    "reference", target="architecture:decision:choice"
                                ),
                                "source-support": Field(
                                    "reference", target="source-reference"
                                ),
                            },
                        )
                    },
                    False,
                    True,
                ),
            },
        },
        {
            "architecture:governs": PredicateDefinition(
                ("architecture:subsystem:boundary",),
                ("architecture:decision:choice",),
                "The boundary constrains the choice.",
                "Zero or more.",
                False,
                False,
                "forbidden",
            )
        },
        layout=load_layout(TOOLING_ROOT, TOOLING_ROOT / "contracts/continuous-assurance/semantic-area-layout-labels.yaml"),
    )


def decode(text, context, model, path=PATH):
    document = parse_document(
        CapturedFile(FileSelection("repo:example", path), text.encode())
    )
    return decode_structural_declarations(document, context=context, model=model)


BOUNDARY = "# Queue\n\n## Boundary\n\n### Scope\n\nAdmit work.\n\n### Excludes\n\nNone.\n\n### Evidence\n\nNo evidence supplied.\n"


@pytest.mark.parametrize("prefix", ["\ufeff", "\ufeff\n\n"])
def test_bom_does_not_count_as_unassigned_content(context, model, prefix):
    values, errors = decode(prefix + BOUNDARY, context, model)
    assert errors == []
    assert [v.value["id"] for v in values] == [FACET, f"{FACET}:boundary"]


@pytest.mark.parametrize("owner", ["context", "model"])
def test_standalone_decoding_requires_explicit_layout_inputs(context, model, owner):
    from continuous_assurance.repository_files import ToolingConfigurationError

    if owner == "context":
        context = replace(context, layout=None)
    else:
        model = replace(model, layout=None)
    with pytest.raises(ToolingConfigurationError, match="Layout"):
        decode(BOUNDARY, context, model)


def test_populated_record_template_preserves_typed_rows_and_cell_locations(
    context, model
):
    root = Path(__file__).resolve().parents[3]
    text = (
        root
        / "contracts/continuous-assurance/examples/corpus/model/architecture/subsystem/queue.md"
    ).read_text()
    values, errors = decode(without_declarations(text), context, model)
    assert errors == []
    assert [v.value["id"] for v in values] == [
        FACET,
        f"{FACET}:boundary",
        f"{FACET}:responsibility-allocation",
    ]
    records = values[2].value["content"]["responsibilities"]["_rows"]
    assert len(records) == 2
    assert records[0]["responsibility"] == "Admit incoming work."
    assert records[0]["selected-or-required-by"] == {"$ref": CHOICE}
    assert records[0]["source-support"] == {"$ref": EVIDENCE}
    assert (
        values[2].locations["/content/responsibilities/_rows/1/source-support"]["span"][
            "start"
        ]["line"]
        == text.splitlines().index(
            next(
                line
                for line in text.splitlines()
                if line.startswith("| Report overload.")
            )
        )
        + 1
    )
    assert (
        values[0].location["span"]["start"]["line"]
        == text.splitlines().index("# Queue subsystem") + 1
    )


@pytest.mark.parametrize(
    ("authored", "normalized"),
    [
        (" Responsibility\t Allocation ", "responsibility-allocation"),
        ("ÉCOLE", "École"),
        ("snake_case", "snake_case"),
    ],
)
def test_structural_names_use_only_the_documented_normalization(authored, normalized):
    assert structural_name(authored) == normalized


def test_code_headings_remain_literal_string_content(context, model):
    text = BOUNDARY.replace(
        "Admit work.",
        "```markdown\n# Code heading\n```",
    )
    values, errors = decode(text, context, model)
    assert errors == []
    assert len(values) == 2
    assert "# Code heading" in values[1].value["content"]["scope"]["_text"]


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("# Queue\n# Another\n", "corpus.document-structure-invalid"),
        ("Before\n\n" + BOUNDARY, "corpus.document-structure-invalid"),
        (BOUNDARY.replace("## Boundary", "## Unknown"), "corpus.kind-unregistered"),
        (BOUNDARY.replace("### Scope", "### Unknown"), "corpus.field-unknown"),
        (
            BOUNDARY.replace("### Scope", "### Scope\nText\n### scope"),
            "corpus.field-duplicate",
        ),
        (BOUNDARY + "\n## boundary\n", "corpus.declaration-duplicate"),
        (
            BOUNDARY.replace("### Scope", "Unassigned\n\n### Scope"),
            "corpus.content-unassigned",
        ),
        (
            BOUNDARY.replace("None.", "A collection is not implicit prose."),
            "corpus.field-value-invalid",
        ),
        (
            BOUNDARY.replace("None.", "- Outer\n  - Nested"),
            "corpus.field-value-invalid",
        ),
        (
            BOUNDARY.replace("### Evidence\n\nNo evidence supplied.\n", ""),
            "corpus.evidence-required",
        ),
    ],
)
def test_structural_errors_are_diagnosed(text, code, context, model):
    _, errors = decode(text, context, model)
    assert code in {error["code"] for error in errors}
    assert all(error["location"]["path"] == PATH for error in errors)


def test_independent_missing_and_unknown_fields_aggregate(context, model):
    _, errors = decode(
        "# Queue\n\n## Boundary\n\n### Unexpected\n\nText.\n", context, model
    )
    assert {error["code"] for error in errors} == {
        "corpus.field-required",
        "corpus.field-unknown",
        "corpus.evidence-required",
    }
    assert sum(error["code"] == "corpus.field-required" for error in errors) == 2


@pytest.mark.parametrize(
    ("href", "code"),
    [
        ("../decision/queue-capacity.md#choice", "corpus.reference-invalid"),
        ("corpus:/../architecture/subsystem/queue.md", "corpus.reference-invalid"),
        (
            "corpus:/architecture/subsystem/queue.md#Boundary",
            "corpus.reference-invalid",
        ),
        ("corpus:/architecture/subsystem/missing.md", "corpus.reference-unresolved"),
        ("corpus:unknown:target", "corpus.reference-unresolved"),
    ],
)
def test_reference_rejections(href, code, context):
    with pytest.raises(StructureError) as caught:
        context.resolve(href, source=PATH)
    assert caught.value.code == code


@pytest.mark.parametrize("path", ["architecture/queue-capacity.md", "architecture/decision/Bad.md"])
def test_malformed_layout_target_is_a_reference_fault(context, path):
    with pytest.raises(StructureError) as caught:
        context.resolve(f"corpus:/{path}#choice", source=PATH)
    assert caught.value.code == "corpus.reference-invalid"
    assert "corpus:/" in str(caught.value)


def test_invalid_source_path_remains_a_facet_path_fault(context):
    with pytest.raises(StructureError) as caught:
        context.resolve("#boundary", source=f"{ROOT}/queue.md")
    assert caught.value.code == "corpus.facet-path-invalid"


def test_reference_kind_and_dependency_boundaries(context):
    assert context.resolve("#boundary", source=PATH) == f"{FACET}:boundary"
    assert (
        context.resolve("corpus:/architecture/subsystem/queue.md", source=PATH) == FACET
    )
    with pytest.raises(StructureError, match="requires source-reference") as caught:
        context.resolve("#boundary", source=PATH, target_kind="source-reference")
    assert caught.value.code == "corpus.reference-kind-invalid"
    context.targets["other:domain:item/x:state"] = ReferenceTarget(
        "domain:item:state", "other:domain"
    )
    with pytest.raises(StructureError) as caught:
        context.resolve("corpus:other:domain:item/x:state", source=PATH)
    assert caught.value.code == "corpus.reference-dependency-invalid"


@pytest.mark.parametrize(
    ("kind", "text", "expected"),
    [
        ("string", "false", "false"),
        ("boolean", "false", False),
        ("strings", "- None.\n- `false`", ["None.", "`false`"]),
        ("booleans", "- true\n- false", [True, False]),
        ("strings", "None.", []),
    ],
)
def test_values_are_directed_by_declared_types(kind, text, expected):
    assert decode_value(text, Field(kind), lambda href, kind: href) == expected


@pytest.mark.parametrize("text", ['"false"', "False", "`false`", "- false"])
def test_boolean_does_not_coerce_other_markdown(text):
    with pytest.raises(StructureError):
        decode_value(text, Field("boolean"), lambda href, kind: href)


@pytest.mark.parametrize(
    "text",
    [
        "- A\n\n  Another paragraph.",
        "- A\n\n  | X |\n  | --- |\n  | Y |",
        "- A\n\nOutside",
    ],
)
def test_simple_items_exclude_nested_blocks(text):
    with pytest.raises(StructureError):
        decode_value(text, Field("strings"), lambda href, kind: href)


@pytest.mark.parametrize(
    "table",
    [
        "| A | A |\n| --- | --- |\n| x | y |",
        "| Unknown |\n| --- |\n| x |",
        "| A |\n| --- |\n| x | extra |",
        "| A |\n| --- |\n| |",
        "| A |\n| --- |\n| x |\n\nUnassigned",
    ],
)
def test_record_table_rejections(table):
    with pytest.raises(StructureError):
        decode_value(
            table,
            Field("records", fields={"a": Field("string")}),
            lambda href, kind: href,
        )


def test_record_empty_optional_fields_and_escaped_pipe():
    definition = Field(
        "records", fields={"a": Field("string"), "b": Field("boolean", required=False)}
    )
    assert decode_value(
        "| A |\n| --- |\n| x \\| y |", definition, lambda href, kind: href
    ) == [{"a": "x | y"}]
    assert decode_value("| A |\n| --- |", definition, lambda href, kind: href) == []


def test_relationship_rows_aggregate_and_preserve_source_predicate_target(
    context, model
):
    text = (
        BOUNDARY
        + "\n## Relationships\n\n| Key | Source | Predicate | Target | Conditions | Evidence |\n| --- | --- | --- | --- | --- | --- |\n| valid | [Boundary](#boundary) | architecture:governs | [Choice](corpus:/architecture/decision/queue-capacity.md#choice) | None. | No evidence supplied. |\n| broken | [Missing](#missing) | architecture:governs | [Choice](corpus:/architecture/decision/queue-capacity.md#choice) | None. | No evidence supplied. |\n"
    )
    values, errors = decode(text, context, model)
    assert len(errors) == 1 and errors[0]["code"] == "corpus.reference-unresolved"
    claim = values[-1].value
    assert claim["id"] == f"{FACET}:relationships/valid"
    assert claim["source"] == f"{FACET}:boundary" and claim["target"] == CHOICE
    assert values[-1].location["span"]["start"]["line"] == 21


@pytest.mark.parametrize("extra", [
    "An unassigned claim.", "- An unassigned item.", "> An unassigned quote.",
    "```text\nUnassigned code.\n```", "<!-- Unassigned comment. -->",
])
@pytest.mark.parametrize("position", ["before", "after"])
def test_relationships_report_content_outside_the_claim_table(context, model, extra, position):
    table = ("| Key | Source | Predicate | Target | Conditions | Evidence |\n"
             "| --- | --- | --- | --- | --- | --- |\n"
             "| valid | [Boundary](#boundary) | architecture:governs | "
             "[Choice](corpus:/architecture/decision/queue-capacity.md#choice) | None. | No evidence supplied. |\n")
    body = extra + "\n\n" + table if position == "before" else table + "\n" + extra
    text = BOUNDARY + "\n## Relationships\n\n" + body
    values, errors = decode(text, context, model)
    assert [e["code"] for e in errors] == ["corpus.content-unassigned"]
    from continuous_assurance.source_markdown.positions import SourceText

    assert SourceText(text).slice(errors[0]["location"]["span"]) == extra
    assert values[-1].value["id"] == f"{FACET}:relationships/valid"


def test_invalid_claim_table_is_not_also_reported_as_unassigned_content(context, model):
    _, errors = decode(BOUNDARY + "\n## Relationships\n\n| Wrong |\n| --- |\n| value |\n", context, model)
    assert [e["code"] for e in errors] == ["corpus.relationship-table-invalid"]


@pytest.mark.parametrize("field", ["excludes", "evidence"])
def test_field_item_diagnostics_keep_each_pointer_and_location(context, model, field):
    if field == "excludes":
        model.facets["architecture:subsystem"]["boundary"].fields["excludes"] = Field("booleans")
        text = BOUNDARY.replace("None.", "- perhaps\n- true\n- unknown")
        prefix = "/content/excludes/_items"
    else:
        text = BOUNDARY.replace("No evidence supplied.", "- perhaps\n- [Evidence](corpus:demo:evidence/design)\n- unknown")
        prefix = "/evidence"
    values, errors = decode(text, context, model)
    assert [e["pointer"] for e in errors] == [prefix + "/0", prefix + "/2"]
    assert {e["code"] for e in errors} == {"corpus.field-value-invalid"}
    assert [text.splitlines()[e["location"]["span"]["start"]["line"] - 1] for e in errors] == ["- perhaps", "- unknown"]
    assert [v.value["form"] for v in values] == ["facet"]


def test_record_reference_error_points_to_authored_cell(context, model, tooling_root):
    path = (
        tooling_root
        / "contracts/continuous-assurance/examples/corpus/model/architecture/subsystem/queue.md"
    )
    text = path.read_text().replace(
        "corpus:/architecture/decision/queue-capacity.md#choice",
        "../decision/queue-capacity.md#choice",
        1,
    )
    _, errors = decode(without_declarations(text), context, model)
    error = next(e for e in errors if e["code"] == "corpus.reference-invalid")
    assert (
        error["pointer"] == "/content/responsibilities/_rows/0/selected-or-required-by"
    )
    assert (
        error["location"]["span"]["start"]["line"]
        == text.splitlines().index(
            next(
                line
                for line in text.splitlines()
                if line.startswith("| Admit incoming work.")
            )
        )
        + 1
    )
    assert error["location"]["span"]["start"]["column"] > 1


def test_duplicate_evidence_is_rejected(context, model):
    text = BOUNDARY.replace(
        "No evidence supplied.",
        "- [First](corpus:demo:evidence/design)\n- [Again](corpus:demo:evidence/design)",
    )
    _, errors = decode(text, context, model)
    assert any(
        e["code"] == "corpus.field-value-invalid" and e["pointer"] == "/evidence"
        for e in errors
    )


@pytest.mark.parametrize(
    "href", ["#extra-source", "corpus:/architecture/subsystem/queue.md#extra-source"]
)
def test_fragment_cannot_resolve_context_node(context, href):
    context.targets[f"{FACET}:extra-source"] = ReferenceTarget(
        "source-reference",
        repository="repo:example",
        path=PATH,
        node_kind="source-reference",
    )
    with pytest.raises(StructureError) as caught:
        context.resolve(href, source=PATH, target_kind="source-reference")
    assert caught.value.code == "corpus.reference-kind-invalid"


@pytest.mark.parametrize("suffix", [" ", "\t"])
def test_field_trailing_whitespace_does_not_change_typed_values(context, model, suffix):
    text = BOUNDARY.replace("None.", "None." + suffix).replace(
        "No evidence supplied.", "No evidence supplied." + suffix
    )
    assert decode(text, context, model) == decode(BOUNDARY, context, model)
    assert (
        decode_value(
            "candidate" + suffix, Field("string", values=("candidate",)), lambda h, k: h
        )
        == "candidate"
    )
    with pytest.raises(StructureError) as caught:
        decode_value("a" + suffix, Field("string", minimum=2), lambda h, k: h)
    assert caught.value.code == "corpus.field-value-invalid"
    assert (
        decode_value("First  \nSecond" + suffix, Field("string"), lambda h, k: h)
        == "First  \nSecond"
    )


def test_claim_structural_cells_and_headers_accept_code_spans(context, model):
    text = (
        BOUNDARY
        + "\n## Relationships\n\n| `Key` | `Source` | `Predicate` | `Target` | `Conditions` | `Evidence` |\n| --- | --- | --- | --- | --- | --- |\n| `r1` | [Boundary](#boundary) | `architecture:governs` | [Choice](corpus:/architecture/decision/queue-capacity.md#choice) | `None.` | `No evidence supplied.` |\n"
    )
    values, errors = decode(text, context, model)
    assert errors == []
    assert values[-1].value["predicate"] == "architecture:governs"
    assert values[-1].value["id"].endswith("/r1")
    assert values[-1].value["evidence"] == []


def test_record_column_code_spans_preserve_string_markup():
    definition = Field("records", fields={"a": Field("string")})
    assert decode_value(
        "| `A` |\n| --- |\n| `value` |", definition, lambda h, k: h
    ) == [{"a": "`value`"}]


CLAIM_TABLE = "\n## Relationships\n\n| Key | Source | Predicate | Target | Conditions | Evidence |\n| --- | --- | --- | --- | --- | --- |\n| valid | [Boundary](#boundary) | architecture:governs | [Choice](corpus:/architecture/decision/queue-capacity.md#choice) | None. | No evidence supplied. |\n"


@pytest.mark.parametrize("duplicate", [False, True], ids=["conditions", "claim-key"])
def test_layout_claim_faults_preserve_semantic_pointer_and_cell(context, model, duplicate):
    table = CLAIM_TABLE
    if duplicate:
        table += table.splitlines()[-1] + "\n"
        code, pointer, token = "corpus.relationship-key-invalid", "/key", "valid"
        message = "Claim keys are unique lowercase slugs within the Facet."
    else:
        table = table.replace("| None. |", "| Sometimes. |")
        code, pointer, token = "corpus.conditions-unsupported", "/conditions", "Sometimes."
        message = "Nonempty condition collections have no accepted Markdown encoding."
    text = BOUNDARY + table
    declarations, errors = decode(text, context, model)
    assert len(errors) == 1
    assert (errors[0]["code"], errors[0]["pointer"], errors[0]["message"]) == (code, pointer, message)
    span = errors[0]["location"]["span"]
    assert span["start"]["line"] == len(text.splitlines())
    assert text.splitlines()[-1][span["start"]["column"] - 1:span["end"]["column"] - 1] == token
    assert sum(d.value["form"] == "relationship" for d in declarations) == int(duplicate)


@pytest.mark.parametrize("change,code,pointer", [
    ("missing-evidence", "corpus.evidence-required", "/evidence"),
    ("duplicate-evidence", "corpus.field-duplicate", "/evidence"),
    ("duplicate-field", "corpus.field-duplicate", "/content/scope"),
    ("duplicate-aspect", "corpus.declaration-duplicate", ""),
])
def test_shared_structural_faults_have_one_specific_diagnostic(context, model, change, code, pointer):
    text = BOUNDARY
    if change == "missing-evidence":
        text = text[:text.index("### Evidence")]
    elif change == "duplicate-evidence":
        text += "\n### Evidence\n\nNo evidence supplied.\n"
    elif change == "duplicate-field":
        text = text.replace("### Excludes", "### Scope\n\nRepeated.\n\n### Excludes")
    else:
        text += "\n" + BOUNDARY[BOUNDARY.index("## Boundary"):]
    _, errors = decode(text, context, model)
    assert [(e["code"], e["pointer"]) for e in errors] == [(code, pointer)]


@pytest.mark.parametrize("shift", [0, 1])
def test_direct_fields_cannot_skip_a_heading_level(context, model, shift):
    from copy import deepcopy
    from continuous_assurance.semantic_areas.model_layout import area_layout

    layout = deepcopy(area_layout(model.layout))
    text = BOUNDARY
    if shift:
        for rule in layout["markdown"]["facet"]["rules"]:
            rule["select"]["levels"] = [level + 1 for level in rule["select"]["levels"] if level < 6]
        text = "\n".join("#" + line if line.startswith("#") else line for line in text.splitlines())
    model = replace(model, layout=layout)
    assert decode(text, context, model)[1] == []
    text = text.replace("#" * (3 + shift) + " Scope", "#" * (4 + shift) + " Scope")
    declarations, errors = decode(text, context, model)
    assert {e["code"] for e in errors} == {"corpus.content-unassigned", "corpus.field-required"}
    assert not any(d.value["form"] == "aspect" for d in declarations)


def test_nonstandard_evidence_count_retains_its_layout_diagnostic(context, model):
    from copy import deepcopy
    from continuous_assurance.semantic_areas.model_layout import area_layout

    layout = deepcopy(area_layout(model.layout))
    rule = next(r for r in layout["markdown"]["facet"]["rules"] if r["id"] == "evidence")
    rule["count"] = {"min": 2, "max": 2}
    declarations, errors = decode(BOUNDARY, context, replace(model, layout=layout))
    assert len(errors) == 1 and "layout.count-invalid" in errors[0]["message"]
    assert not any(d.value["form"] == "aspect" for d in declarations)


@pytest.mark.parametrize("explicit", [False, True])
def test_whole_facet_claims_keep_context_and_source_locations(context, model, explicit):
    context.targets[FACET] = ReferenceTarget(
        "architecture:subsystem", "queue-system:architecture", "repo:example", PATH,
        node_kind="facet",
    )
    model = replace(model, predicates={"architecture:governs": replace(
        model.predicates["architecture:governs"], source_kinds=("architecture:subsystem",)
    )})
    text = CLAIM_TABLE.replace("| Target | Conditions |", "| Target | Context | Conditions |")
    text = text.replace("| None. | No evidence", "| Limited to `admission` \\| recovery is excluded. | None. | No evidence")
    text = text.replace("| --- | --- | --- | --- | --- | --- |", "| --- | --- | --- | --- | --- | --- | --- |")
    if explicit:
        text = text.replace("[Boundary](#boundary)", f"[Queue](corpus:{FACET})")
    else:
        text = text.replace("| Key | Source |", "| Key |").replace(
            "| valid | [Boundary](#boundary) |", "| valid |"
        ).replace("| --- | --- | --- | --- | --- | --- | --- |", "| --- | --- | --- | --- | --- | --- |")
    declarations, errors = decode(BOUNDARY + text, context, model)
    assert errors == []
    claim = declarations[-1]
    assert claim.value["source"] == FACET
    assert claim.value["target"] == CHOICE
    assert claim.value["context"] == "Limited to `admission` | recovery is excluded."
    assert claim.value["id"] == FACET + ":relationships/valid"
    assert "/context" in claim.locations
    assert ("/source" in claim.locations) == explicit


@pytest.mark.parametrize("source_kind,code,message", [
    ("architecture:subsystem:boundary", "corpus.relationship-table-invalid", "Omitting Source"),
    ("architecture:decision", "corpus.reference-kind-invalid", "Reference requires architecture:decision"),
])
def test_implicit_facet_source_reports_incompatible_predicates(context, model, source_kind, code, message):
    context.targets[FACET] = replace(context.targets[FACET], kind="architecture:subsystem", node_kind="facet")
    model = replace(model, predicates={"architecture:governs": replace(
        model.predicates["architecture:governs"], source_kinds=(source_kind,)
    )})
    text = CLAIM_TABLE.replace("| Key | Source |", "| Key |").replace(
        "| valid | [Boundary](#boundary) |", "| valid |"
    ).replace("| --- | --- | --- | --- | --- | --- |", "| --- | --- | --- | --- | --- |")
    declarations, errors = decode(BOUNDARY + text, context, model)
    assert {e["code"] for e in errors} == {code}
    assert errors[0]["pointer"] == "/predicate"
    assert message in errors[0]["message"]
    row = (BOUNDARY + text).splitlines()[errors[0]["location"]["span"]["start"]["line"] - 1]
    assert row[errors[0]["location"]["span"]["start"]["column"] - 1:].startswith("architecture:governs")
    assert not any(d.value["form"] == "relationship" for d in declarations)


def test_unavailable_facet_identity_stops_dependent_decoding(context, model):
    del context.targets[FACET]
    text = CLAIM_TABLE + CLAIM_TABLE.split("\n")[-2].replace("| valid |", "| second |") + "\n"
    declarations, errors = decode(BOUNDARY + text, context, model)
    assert declarations == []
    assert len(errors) == 1
    assert errors[0]["code"] == "corpus.reference-unresolved"
    assert errors[0]["pointer"] == "/id"
    assert "Containing Facet" in errors[0]["message"]


@pytest.mark.parametrize(
    "old,new,code",
    [
        ("| Key | Source |", "| ID | Source |", "corpus.relationship-table-invalid"),
        (
            "| None. | No evidence supplied. |",
            "| None. | |",
            "corpus.relationship-table-invalid",
        ),
        ("| valid |", "| INVALID |", "corpus.relationship-key-invalid"),
        (
            "architecture:governs",
            "architecture:unknown",
            "corpus.predicate-unregistered",
        ),
        ("| None. |", "| Sometimes. |", "corpus.conditions-unsupported"),
        (
            "[Boundary](#boundary)",
            "[Evidence](corpus:demo:evidence/design)",
            "corpus.reference-kind-invalid",
        ),
        (
            "[Choice](corpus:/architecture/decision/queue-capacity.md#choice)",
            "[Boundary](#boundary)",
            "corpus.reference-kind-invalid",
        ),
    ],
)
def test_relationship_rejection_codes(old, new, code, context, model):
    declarations, errors = decode(
        BOUNDARY + CLAIM_TABLE.replace(old, new), context, model
    )
    assert {e["code"] for e in errors} == {code}
    assert not any(d.value["form"] == "relationship" for d in declarations)
    assert any(d.value["form"] == "aspect" for d in declarations)


def test_missing_required_aspect_exposes_stable_code(context, model):
    _, errors = decode("# Queue\n", context, model)
    assert {e["code"] for e in errors} == {"corpus.aspect-required"}


@pytest.mark.parametrize(
    "definition,text",
    [
        (Field("number"), "1"),
        (Field("records", fields={"a": Field("strings")}), "| A |\n| --- |\n| None. |"),
    ],
)
def test_direct_decoder_rejects_unsupported_field_definitions(definition, text):
    # Public decoder callers can construct definitions directly, bypassing the
    # model reader. These guards remain meaningful at that API boundary.
    with pytest.raises(StructureError) as caught:
        decode_value(text, definition, lambda h, k: h)
    assert caught.value.code == "corpus.field-type-unsupported"


@pytest.mark.parametrize(
    "field,old,new,code",
    [
        (
            "source",
            "[Boundary](#boundary)",
            "[Missing](#missing)",
            "corpus.reference-unresolved",
        ),
        (
            "target",
            "[Choice](corpus:/architecture/decision/queue-capacity.md#choice)",
            "[Missing](#missing)",
            "corpus.reference-unresolved",
        ),
        (
            "evidence",
            "No evidence supplied.",
            "[Missing](corpus:demo:missing)",
            "corpus.reference-unresolved",
        ),
    ],
)
def test_claim_reference_diagnostics_identify_the_cell(
    field, old, new, code, context, model
):
    text = BOUNDARY + CLAIM_TABLE.replace(old, new)
    _, errors = decode(text, context, model)
    error = next(e for e in errors if e["code"] == code)
    assert error["pointer"] == "/" + field
    line = text.splitlines()[-1]
    assert error["location"]["span"]["start"]["line"] == len(text.splitlines())
    start = error["location"]["span"]["start"]["column"] - 1
    end = error["location"]["span"]["end"]["column"] - 1
    assert new in line[start:end]


@pytest.mark.parametrize("identity", [f"{FACET}:boundary", CHOICE])
def test_generic_aspect_target_accepts_distinct_semantic_kinds(context, identity):
    resolve = lambda href, target: context.resolve(
        href, source=PATH, target_kind=target
    )
    link = f"[Consumed knowledge](corpus:{identity})"
    assert decode_value(link, Field("reference", target="aspect"), resolve) == {
        "$ref": identity
    }
    assert decode_value("- " + link, Field("references", target="aspect"), resolve) == [
        {"$ref": identity}
    ]
    assert decode_value(
        "| Target |\n| --- |\n| " + link + " |",
        Field("records", fields={"target": Field("reference", target="aspect")}),
        resolve,
    ) == [{"target": {"$ref": identity}}]


@pytest.mark.parametrize("identity", [FACET, EVIDENCE])
def test_generic_aspect_target_rejects_other_node_roles(context, identity):
    with pytest.raises(StructureError) as caught:
        context.resolve(f"corpus:{identity}", source=PATH, target_kind="aspect")
    assert caught.value.code == "corpus.reference-kind-invalid"


def test_generic_aspect_target_preserves_resolution_and_direct_dependency_checks(
    context,
):
    identity = "queue-system:domain:rule/governance:authority"
    with pytest.raises(StructureError) as missing:
        context.resolve(f"corpus:{identity}", source=PATH, target_kind="aspect")
    assert missing.value.code == "corpus.reference-unresolved"
    context.targets[identity] = ReferenceTarget(
        "domain:rule:authority", "queue-system:domain", node_kind="aspect"
    )
    with pytest.raises(StructureError) as unauthorized:
        context.resolve(f"corpus:{identity}", source=PATH, target_kind="aspect")
    assert unauthorized.value.code == "corpus.reference-dependency-invalid"
    context.dependencies["queue-system:architecture"] = frozenset(
        {"queue-system:domain"}
    )
    assert (
        context.resolve(f"corpus:{identity}", source=PATH, target_kind="aspect")
        == identity
    )
    with pytest.raises(StructureError) as wrong_kind:
        context.resolve(
            f"corpus:{identity}",
            source=PATH,
            target_kind="architecture:decision:choice",
        )
    assert wrong_kind.value.code == "corpus.reference-kind-invalid"


@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
@pytest.mark.parametrize("relationships", [False, True])
@pytest.mark.parametrize("indent", ["", "  "])
def test_reading_extents_preserve_complete_sections(context, model, newline, relationships, indent):
    from continuous_assurance.source_markdown.positions import SourceCoordinates

    root = Path(__file__).resolve().parents[3]
    text = without_declarations((root / "contracts/continuous-assurance/examples/corpus/model/architecture/subsystem/queue.md").read_text())
    text = text.replace("Admit work into", "Café λ 🐈  \n\n```markdown\n## Literal H2\n```\n\n```mermaid\ngraph LR\n  A --> B\n```\n\nAdmit work into")
    if relationships:
        text += "\n## Relationships\n\n| Key | Source | Predicate | Target | Conditions | Evidence |\n| --- | --- | --- | --- | --- | --- |\n"
    text = text.replace("- [Fictional design assumption](corpus:demo:evidence/design)", "No evidence supplied.")
    text = text.replace("\n## ", "\n" + indent + "## ")
    text = text.rstrip("\n").replace("\n", newline)
    values, errors = decode(text, context, model)
    assert errors == []
    source = SourceCoordinates(text)
    first = text.index(indent + "## Boundary")
    second = text.index(indent + "## Responsibility Allocation")
    end = text.index(indent + "## Relationships") if relationships else len(text)
    assert [source.slice(value.content_location["span"]) for value in values] == [
        text, text[first:second], text[second:end],
    ]
    assert all(value.location != value.content_location for value in values)
    assert [source.slice(value.location["span"]).strip() for value in values] == [
        "# Queue subsystem", "## Boundary", "## Responsibility Allocation",
    ]


def test_reading_extent_includes_deeply_nested_sections(context, model):
    from continuous_assurance.source_markdown.positions import SourceCoordinates

    kinds = dict(model.facets["architecture:subsystem"])
    kinds["boundary"] = replace(kinds["boundary"], fields={
        "scope": Field("object", fields={"notes": Field("object", fields={"context": Field("string")})}),
        "excludes": Field("strings"),
    })
    model = replace(model, facets={"architecture:subsystem": kinds})
    text = BOUNDARY.replace("Admit work.", "Admit work.\n\n#### Notes\n\nNested account.\n\n##### Context\n\nCafé λ 🐈.")
    values, errors = decode(text, context, model)
    assert errors == []
    assert SourceCoordinates(text).slice(values[1].content_location["span"]) == text[text.index("## Boundary"):]
