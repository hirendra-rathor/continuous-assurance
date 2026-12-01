"""Exercise the profile reader and section decoder with synthetic contracts.

Exercise comment ownership, column descriptions, flat collections, H3–H6 content,
headings, and rejections. Maintained-area policies and captured compiler inputs
have separate integration coverage; these tests use the real Markdown parser
without OPA.
"""

from dataclasses import replace
from pathlib import Path
from copy import deepcopy

import pytest


from continuous_assurance.source_markdown import parse_document
from continuous_assurance.semantic_areas.model_definitions import read_model_definition
from continuous_assurance.semantic_areas.profile_definitions import bind_profile
from continuous_assurance.corpus_markdown.section_content import decode_section
from continuous_assurance.source_markdown.headings import document_headings
from continuous_assurance.semantic_areas.models import FieldDefinition as Field
from continuous_assurance.corpus_markdown.structure import StructureError
from continuous_assurance.source_models import CapturedFile, FileSelection

MODEL = """# Model

## Facet Kinds

| Facet kind | Section | Modeling concern | Facet boundary |
| --- | --- | --- | --- |
| architecture:subsystem | Subsystems | Responsibility | One subsystem |

## Subsystems

| Aspect kind | Meaning | Multiplicity |
| --- | --- | --- |
| architecture:subsystem:boundary | The subsystem's boundary. | One when applicable. |
"""
PROFILE = """# Profile

## Facet Templates

| Facet kind | Template | Authoring structure |
| --- | --- | --- |
| architecture:subsystem | [Subsystem](subsystem.md) | One subject |
"""
TEMPLATE = """<!--
One subsystem.
-->
# Subject

<!--
The subsystem boundary.

Required: true
-->
## Boundary

<!--
The account of operational behavior.

Type: object
Required: true
-->
### Operations

Overview.

<!--
Failure behavior and recovery.

Type: string
Required: false
Minimum: 0
-->
#### Failure And Recovery

Retry transient failures.
"""

SHARED = """# Shared Fields

## Aspect fields

<!--
Supporting source references.

EmptyEvidence: true
-->
### Evidence

No evidence supplied.
"""

TABLE_SECTION = """<!--
Questions and whether their reading route is enabled.

Type: records
Column.reader-question.Type: string
Column.enabled.Type: boolean
-->
#### Reading Routes

| Reader Question | `Enabled` |
| --- | --- |
| Where should I start? | true |

"""


def document(
    text, path="semantic-areas/architecture/representation-profile/subsystem.md"
):
    return parse_document(
        CapturedFile(FileSelection("repo:tooling", path), text.encode())
    )


def profile_model(template=TEMPLATE, profile=PROFILE, *, model_text=MODEL):
    model, errors = read_model_definition(
        document(model_text), area_id="area:architecture", version="0.3.0", tooling_root=Path(__file__).resolve().parents[3]
    )
    assert errors == []
    return bind_profile(
        model,
        document(profile, "semantic-areas/architecture/representation-profile/main.md"),
        {
            "semantic-areas/architecture/representation-profile/subsystem.md": document(
                template
            )
        },
        shared_document=document(SHARED, "shared.md"), shared_names=("evidence",),
    )


@pytest.mark.parametrize("target", ["facet", "aspect:*", "architecture:*", "bad_kind"])
def test_reference_targets_require_semantic_kinds(target):
    model, errors = profile_model(
        TEMPLATE.replace("Type: string", f"Type: reference\nTarget: {target}")
    )
    assert model is None
    assert any(
        "Target must name an accepted context or qualified kind" in e["message"]
        for e in errors
    )


def test_generic_aspect_reference_retains_the_declared_target_role():
    model, errors = profile_model(
        TEMPLATE.replace("Type: string", "Type: reference\nTarget: aspect")
    )
    assert errors == []
    field = (
        model.facets["architecture:subsystem"]["boundary"]
        .fields["operations"]
        .fields["failure-and-recovery"]
    )
    assert field.type == "reference" and field.target == "aspect"


@pytest.mark.parametrize("attrs", ["", "\nType: records", "\n\nType: records"])
def test_shared_relationships_heading_has_only_a_description(attrs):
    model, errors = profile_model(
        TEMPLATE + f"\n<!--\nDirected claims.{attrs}\n-->\n## Relationships\n"
    )
    if attrs:
        assert model is None and any(
            "layout.declaration-invalid [relationships]" in e["message"] for e in errors
        )
    else:
        assert errors == []
        assert set(model.facets["architecture:subsystem"]) == {"boundary"}


def decode(text, definition):
    source = document("### Operations\n\n" + text)
    headings = document_headings(source)
    return decode_section(
        source,
        headings[0],
        len(source["text"]),
        definition,
        lambda href, target: href.removeprefix("corpus:"),
        headings,
    )


def test_profile_joins_kind_inventory_to_typed_fields_and_display_names():
    model, errors = profile_model()
    assert errors == []
    field = model.facets["architecture:subsystem"]["boundary"].fields["operations"]
    assert field.type == "object" and field.minimum == 0
    assert field.fields["failure-and-recovery"].heading == "Failure And Recovery"
    assert field.fields["failure-and-recovery"].location["span"]["start"]["line"] == 30


def test_adjacent_attribute_lines_keep_profile_requiredness_and_evidence_rules():
    model, errors = profile_model(TEMPLATE.replace('\n\nRequired:', '\nRequired:').replace('\n\nType:', '\nType:'))
    assert errors == []
    aspect = model.facets['architecture:subsystem']['boundary']
    assert aspect.required and aspect.allow_empty_evidence
    assert aspect.fields['operations'].type == 'object'
    assert aspect.fields['operations'].required


@pytest.mark.parametrize("surface", ["template", "profile", "model_text"])
def test_profile_definition_sources_accept_a_leading_bom(surface):
    text = {"template": TEMPLATE, "profile": PROFILE, "model_text": MODEL}[surface]
    model, errors = profile_model(**{surface: "\ufeff" + text})
    assert errors == []
    assert model.facets["architecture:subsystem"]["boundary"].required


@pytest.mark.parametrize("grammar,identity,change", [
    ("facet", "evidence", "rename"),
    ("facet", "aspects", "entity"),
    ("facet", "evidence", "owner"),
    ("facet", "relationships", "output-name"),
    ("facet", "relationships", "output-type"),
    ("facet", "relationships", "optional-output"),
    ("template", "relationships", "rename"),
    ("template", "fields", "attribute-output"),
    ("profile", "template-bindings", "binding-output"),
])
def test_selected_layout_rejects_incompatible_decoder_outputs(grammar, identity, change, tooling_root):
    from continuous_assurance.semantic_areas.model_layout import area_layout
    from continuous_assurance.source_layouts import LayoutDefinitionError, load_layout

    layout = deepcopy(area_layout(tooling_root=tooling_root))
    rule = next(r for r in layout["markdown"][grammar]["rules"] if r["id"] == identity)
    if change == "rename":
        rule["id"] = "renamed"
    elif change == "entity":
        rule["entity"] = "field"
    elif change == "owner":
        rule["within"] = "facet"
    elif change == "attribute-output":
        rule["read"]["attributes"]["Type"]["field"] = "value_type"
    else:
        field = "path" if change == "binding-output" else "target"
        spec = next(c for c in rule["read"]["columns"] if c["field"] == field)
        if change in {"output-name", "binding-output"}:
            spec["field"] = "destination"
        elif change == "optional-output":
            spec["required"] = False
        else:
            spec["decode"] = "boolean"
    # These are valid generic grammars, but not valid inputs to this decoder.
    assert load_layout(tooling_root, layout) == layout
    with pytest.raises(LayoutDefinitionError, match="Semantic Area decoder requires"):
        area_layout(layout)


def test_distributed_layout_supplies_the_decoder_contract(tooling_root):
    filename = "semantic-area-layout-labels.yaml"
    from continuous_assurance.semantic_areas.model_layout import area_layout
    from continuous_assurance.source_layouts import load_layout

    layout = load_layout(tooling_root, tooling_root / "contracts/continuous-assurance" / filename)
    assert area_layout(layout) is layout


@pytest.mark.parametrize("kind", ["records", "object\nContent: records"])
def test_column_descriptions_default_to_the_template_table_headings(kind):
    section = TABLE_SECTION.replace("Type: records", f"Type: {kind}")
    if kind.startswith("object"):
        section = section.replace(
            "| Reader Question |", "Reading guidance.\n\n| Reader Question |"
        )
    model, errors = profile_model(
        TEMPLATE.replace("<!--\nFailure behavior", section + "<!--\nFailure behavior")
    )
    assert errors == []
    columns = (
        model.facets["architecture:subsystem"]["boundary"]
        .fields["operations"]
        .fields["reading-routes"]
        .columns
    )
    assert columns["reader-question"].description == "Reader Question"
    assert columns["reader-question"].heading == "Reader Question"
    assert columns["reader-question"].type == "string"
    assert columns["enabled"].description == "Enabled"
    assert columns["enabled"].type == "boolean" and columns["enabled"].required


def test_column_description_override_preserves_the_authored_heading():
    section = TABLE_SECTION.replace(
        "Column.reader-question.Type: string",
        "Column.reader-question.Type: string\n"
        "Column.reader-question.Description: Question to answer first.",
    )
    model, errors = profile_model(
        TEMPLATE.replace("<!--\nFailure behavior", section + "<!--\nFailure behavior")
    )
    assert errors == []
    column = (
        model.facets["architecture:subsystem"]["boundary"]
        .fields["operations"]
        .fields["reading-routes"]
        .columns["reader-question"]
    )
    assert column.description == "Question to answer first."
    assert column.heading == "Reader Question"


def test_column_descriptions_use_only_the_owning_sections_table():
    nested = TABLE_SECTION.replace("Type: records", "Type: object\nContent: records")
    nested += TABLE_SECTION.replace(
        "#### Reading Routes", "##### Detailed Routes"
    ).replace("| Reader Question |", "| READER question |")
    model, errors = profile_model(
        TEMPLATE.replace("<!--\nFailure behavior", nested + "<!--\nFailure behavior")
    )
    assert errors == []
    routes = (
        model.facets["architecture:subsystem"]["boundary"]
        .fields["operations"]
        .fields["reading-routes"]
    )
    assert routes.columns["reader-question"].description == "Reader Question"
    assert (
        routes.fields["detailed-routes"].columns["reader-question"].description
        == "READER question"
    )


def test_column_without_a_template_heading_defaults_to_its_declared_name():
    section = TABLE_SECTION[: TABLE_SECTION.index("| Reader Question |")]
    model, errors = profile_model(
        TEMPLATE.replace(
            "<!--\nFailure behavior", section + "None.\n\n<!--\nFailure behavior"
        )
    )
    assert errors == []
    column = (
        model.facets["architecture:subsystem"]["boundary"]
        .fields["operations"]
        .fields["reading-routes"]
        .columns["reader-question"]
    )
    assert column.description == "reader-question"


@pytest.mark.parametrize(
    "declaration, message",
    [
        (
            "Column.reader-question.Description: Reader Question",
            "layout.declaration-invalid [fields]: Missing required attribute: Type",
        ),
        (
            "Column.reader-question.Type: object",
            "layout.declaration-invalid [fields]: Value 'object' is not allowed.",
        ),
        (
            "Column.Reader-Question.Type: string",
            "Each column requires a normalized, non-reserved name.",
        ),
        (
            "Column._question.Type: string",
            "Each column requires a normalized, non-reserved name.",
        ),
    ],
)
def test_default_column_descriptions_do_not_replace_type_or_name_validation(
    declaration, message
):
    section = TABLE_SECTION.replace("Column.reader-question.Type: string", declaration)
    model, errors = profile_model(
        TEMPLATE.replace("<!--\nFailure behavior", section + "<!--\nFailure behavior")
    )
    assert model is None and len(errors) == 1
    assert errors[0]["code"] == "corpus.profile-definition-invalid"
    assert errors[0]["message"] == message


@pytest.mark.parametrize(
    "old,new",
    [
        ("Type: object", "Type: object\nType: string"),
        ("Type: object", "Type: object\nUnexpected: yes"),
        ("Type: object", "Type: number"),
        ("Type: object", "Type: string"),
        ("Required: true", "Required: maybe"),
        ("Type: object", "Type: object\nMinimum: 1"),
        ("#### Failure And Recovery", "##### Failure And Recovery"),
        ("Type: string", "Type: reference"),
        ("Type: string", "Type: string\nValues: missing:set"),
        ("The account of operational behavior.", ""),
        ("### Operations", "### _text"),
        ("### Operations", "### "),
        ("#### Failure And Recovery", "#### {{anything}}"),
        ("## Boundary", "## Unknown"),
    ],
)
def test_invalid_profile_declarations_return_no_partial_model(old, new):
    model, errors = profile_model(TEMPLATE.replace(old, new))
    assert model is None
    assert errors and {e["code"] for e in errors} == {
        "corpus.profile-definition-invalid"
    }
    assert all(e["location"]["path"].endswith("subsystem.md") for e in errors)


def test_profile_aggregates_independent_faults_and_stops_bad_mapping():
    model, errors = profile_model(
        TEMPLATE.replace("Type: object", "Type: missing").replace(
            "## Boundary", "## Missing"
        )
    )
    assert model is None and errors
    model, errors = profile_model(profile=PROFILE.replace("subsystem.md", "unbound.md"))
    assert model is None and len(errors) == 1
    assert errors[0]["location"]["path"].endswith("main.md")
    changed = TEMPLATE.replace("Required: true", "Required: invalid", 1).replace(
        "The account of operational behavior.", ""
    )
    model, errors = profile_model(changed)
    assert model is None and len(errors) >= 2


@pytest.mark.parametrize("profile", ["", "# Empty profile\n"])
def test_empty_profile_returns_a_fatal_mapping_diagnostic(profile):
    model, errors = profile_model(profile=profile)
    assert model is None and len(errors) == 1
    assert errors[0]["code"] == "corpus.profile-definition-invalid"
    assert errors[0]["location"]["span"]["start"]["line"] == 1


def test_bad_mapping_rows_preserve_independent_template_field_checks():
    model_text = MODEL.replace(
        "| architecture:subsystem | Subsystems | Responsibility | One subsystem |",
        "| architecture:subsystem | Subsystems | Responsibility | One subsystem |\n"
        "| architecture:extra | Extras | Other responsibility | One extra |\n"
        "| architecture:another | Others | Another responsibility | One other |",
    ) + (
        "\n## Extras\n\n| Aspect kind | Meaning | Multiplicity |\n| --- | --- | --- |\n| architecture:extra:boundary | Extra boundary | Exactly one. |\n"
        "\n## Others\n\n| Aspect kind | Meaning | Multiplicity |\n| --- | --- | --- |\n| architecture:another:boundary | Another boundary | Exactly one. |\n"
    )
    profile = PROFILE + (
        "| architecture:extra | [First](missing-one.md) | One subject |\n"
        "| architecture:another | [Second](missing-two.md) | One subject |\n"
    )
    model, errors = profile_model(TEMPLATE.replace("Type: string", "Type: missing"), profile, model_text=model_text)
    assert model is None
    assert len(errors) == 3
    links = [error for error in errors if "captured manifest-bound" in error["message"]]
    assert len(links) == 2
    assert {error["location"]["span"]["start"]["line"] for error in links} == {8, 9}
    fields = [error for error in errors if error not in links]
    assert fields[0]["location"]["path"].endswith("subsystem.md")
    assert "missing" in fields[0]["message"]


def test_compact_model_rejects_reserved_relationship_aspect_kind():
    model, errors = read_model_definition(
        document(
            MODEL.replace(
                "architecture:subsystem:boundary",
                "architecture:subsystem:relationships",
            )
        ),
        area_id="area:architecture",
        version="0.3.0",
        tooling_root=Path(__file__).resolve().parents[3],
    )
    assert model is None and errors[0]["code"] == "corpus.model-definition-invalid"


def test_recursive_headings_keep_prose_order_titles_empty_sections_and_h6():
    leaf = Field("string", required=False, minimum=0, strict=True)
    third = Field("object", fields={"result": leaf})
    second = Field("object", fields={"retry": third})
    root = Field("object", fields={"failure-and-recovery": second})
    value = decode(
        "First paragraph.\n\nSecond paragraph.\n\n#### Failure And Recovery\n\nRecover.\n\n##### Retry\n\nTry again.\n\n###### Result\n",
        root,
    )
    assert value["_text"] == "First paragraph.\n\nSecond paragraph."
    failure = value["_sections"]["failure-and-recovery"]
    assert failure["_heading"] == "Failure And Recovery" and failure["_level"] == 4
    result = failure["_sections"]["retry"]["_sections"]["result"]
    assert result["_level"] == 6 and result["_text"] == ""
    assert result["_location"]["span"]["start"]["line"] == 15


def test_mixed_text_and_declared_table_preserve_scalar_cell_types():
    columns = {
        "name": Field("string"),
        "enabled": Field("boolean"),
        "target": Field("reference", target="aspect"),
    }
    root = Field("object", content_type="records", columns=columns)
    value = decode(
        "An introductory paragraph.\n\n| Name | Enabled | Target |\n| --- | --- | --- |\n| Worker | false | [Peer](corpus:demo:peer) |",
        root,
    )
    assert value["_text"] == "An introductory paragraph."
    assert value["_rows"] == [
        {"name": "Worker", "enabled": False, "target": {"$ref": "demo:peer"}}
    ]


@pytest.mark.parametrize(
    "kind,body,expected",
    [
        ("strings", "- One\n- Two", ["One", "Two"]),
        ("booleans", "1. true\n2. false", [True, False]),
        ("references", "- [Peer](corpus:demo:peer)", [{"$ref": "demo:peer"}]),
    ],
)
def test_flat_typed_lists(kind, body, expected):
    value = decode(body, Field(kind, target="aspect" if kind == "references" else None))
    assert value["_items"] == expected


@pytest.mark.parametrize(
    "body",
    [
        "- One\n  - Nested",
        "- One\n\n  Another paragraph.",
        "- [x] Task",
        "- One\n\n  > Quoted",
        "- ![Image](image.png)",
    ],
)
def test_list_items_cannot_contain_containers_or_unsupported_inline_forms(body):
    with pytest.raises(StructureError):
        decode(body, Field("strings"))


@pytest.mark.parametrize(
    "body",
    [
        "| Name |\n| --- |\n| Entry |\n\nAfter the table.",
        "- First\n\nParagraph\n\n- Second",
        "#### Unknown\n\nValue.",
        "##### Skipped\n\nValue.",
        "#### Child\n\nValue.\n\n#### Child\n\nAgain.",
        "> Quoted",
        "<div>HTML</div>",
        "---",
        "![Image](a.png)",
        "[^note]: Footnote",
        ": Definition",
        "####### Too deep",
    ],
)
def test_section_structure_rejections(body):
    root = Field("object", content_type="strings", fields={"child": Field("string")})
    with pytest.raises(StructureError) as failure:
        decode(body, root)
    assert failure.value.code == "corpus.section-structure-invalid"


def test_code_is_opaque_but_string_fields_cannot_hide_tables_or_children():
    text = "Intro.\n\n```mermaid\ngraph TD\n  A --> B\n```"
    assert decode(text, Field("string"))["_text"] == text
    for text in ("#### Child\n\nBody", "| Name |\n| --- |\n| Entry |", "- Nested"):
        with pytest.raises(StructureError):
            decode(text, Field("string"))


def test_variable_source_title_binds_once_after_fixed_siblings():
    definition = Field(
        "object",
        fields={"fixed": Field("string"), "{{source_account_title}}": Field("string")},
    )
    result = decode(
        "#### Historical Review\n\nAccount.\n\n#### Fixed\n\nValue.", definition
    )
    assert result["_sections"]["historical-review"]["_heading"] == "Historical Review"
    with pytest.raises(StructureError):
        decode("#### First\n\nOne.\n\n#### Second\n\nTwo.", definition)


def test_object_content_obligations_come_from_required_children():
    with pytest.raises(StructureError) as failure:
        decode("Overview.", Field("object", fields={"required": Field("string")}))
    assert failure.value.code == "corpus.field-required"
    assert decode("", Field("object"))["_text"] == ""


def test_template_comment_removal_preserves_opaque_fenced_code():
    from continuous_assurance.corpus_markdown.section_content import (
        without_declarations,
    )

    text = "<!--\nA field.\n\nType: string\n-->\n### Operations\n\n```html\n<!-- A literal comment. -->\n<div>Example</div>\n```\n"
    stripped = without_declarations(text)
    assert len(stripped) == len(text)
    assert stripped.count("\n") == text.count("\n")
    assert "A field." not in stripped
    assert "<!-- A literal comment. -->\n<div>Example</div>" in stripped


def test_nested_cell_diagnostic_escapes_pointer_punctuation():
    definition = Field(
        "object",
        fields={
            "read-/-write": Field(
                "records", columns={"allowed/required": Field("boolean")}
            )
        },
    )
    with pytest.raises(StructureError) as failure:
        decode(
            "#### Read / Write\n\n| Allowed/Required |\n| --- |\n| False |", definition
        )
    assert failure.value.pointer == "/_sections/read-~1-write/_rows/0/allowed~1required"
    assert failure.value.location["span"]["start"]["line"] == 7


@pytest.mark.parametrize(
    "attributes",
    ["", "Type: string\nUnexpected: yes\n", "Type: string\nType: string\n"],
)
def test_rejected_aspect_cannot_inherit_the_previous_aspects_fields(attributes):
    model_text = MODEL + "| architecture:subsystem:other | Another account. | One. |\n"
    second = TEMPLATE[TEMPLATE.index("<!--\nThe subsystem boundary.") :].replace(
        "## Boundary", "## Other"
    )
    begin = second.index("<!--")
    end = second.index("## Other")
    comment = "<!--\nAnother account.\n\n" + attributes + "-->\n" if attributes else ""
    second = second[:begin] + comment + second[end:]
    model, errors = profile_model(TEMPLATE + "\n" + second, model_text=model_text)
    assert model is None and errors
    assert all(
        "Sibling headings" not in e["message"]
        and "exactly one Evidence" not in e["message"]
        for e in errors
    )
    assert any(
        "layout.declaration-invalid [aspects]" in e["message"]
        for e in errors
    )


def test_field_before_the_first_aspect_is_reported_at_the_template():
    misplaced = (
        "<!--\nA misplaced field.\n\nType: string\n-->\n### Misplaced\n\nAccount.\n\n"
    )
    model, errors = profile_model(
        TEMPLATE.replace(
            "<!--\nThe subsystem boundary.", misplaced + "<!--\nThe subsystem boundary."
        )
    )
    assert model is None
    assert [e["message"] for e in errors] == [
        "layout.heading-unmatched: No structural rule selects this heading."
    ]
    assert errors[0]["location"]["path"].endswith("subsystem.md")


def test_dotted_column_names_remain_distinct_from_their_prefix():
    section = (
        TABLE_SECTION.replace("reader-question", "status")
        .replace("enabled", "status.reason")
        .replace("Type: boolean", "Type: string")
        .replace("| Reader Question | `Enabled` |", "| Status | Status.Reason |")
    )
    model, errors = profile_model(
        TEMPLATE.replace("<!--\nFailure behavior", section + "<!--\nFailure behavior")
    )
    assert errors == []
    columns = (
        model.facets["architecture:subsystem"]["boundary"]
        .fields["operations"]
        .fields["reading-routes"]
        .columns
    )
    assert set(columns) == {"status", "status.reason"}
    assert columns["status.reason"].description == "Status.Reason"


@pytest.mark.parametrize("minimum", ["0", "1"])
def test_object_minimum_is_rejected_as_an_unsupported_constraint(minimum):
    model, errors = profile_model(
        TEMPLATE.replace("Type: object", f"Type: object\nMinimum: {minimum}")
    )
    assert model is None
    assert errors[0]["code"] == "corpus.profile-definition-invalid"
    assert (
        errors[0]["message"]
        == "Object sections do not accept Minimum; constrain their declared fields instead."
    )


def test_missing_template_text_has_a_located_profile_diagnostic():
    model, errors = read_model_definition(
        document(MODEL), area_id="area:architecture", version="0.3.0", tooling_root=Path(__file__).resolve().parents[3]
    )
    assert errors == []
    template = document(TEMPLATE)
    del template["text"]
    bound, errors = bind_profile(
        model,
        document(PROFILE, "semantic-areas/architecture/representation-profile/main.md"),
        {"semantic-areas/architecture/representation-profile/subsystem.md": template},
        shared_document=document(SHARED, "shared.md"), shared_names=("evidence",),
    )
    assert bound is None and len(errors) == 1
    assert errors[0]["message"] == "A profile template requires captured Markdown text."
    assert errors[0]["location"]["path"].endswith("subsystem.md")


def test_template_comment_index_is_built_once_per_document(monkeypatch):
    from continuous_assurance.source_layouts import sections

    original, calls = sections.declaration_blocks, []

    def counted(document, headings, tokens):
        calls.append(document["text"])
        return original(document, headings, tokens)

    monkeypatch.setattr(sections, "declaration_blocks", counted)
    model, errors = profile_model()
    assert model is not None and errors == []
    assert calls.count(TEMPLATE) == 1
    assert len(calls) == 4  # Model, profile inventory, template, and shared profile grammars.
