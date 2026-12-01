"""Exercise the section decoder for text fidelity, constraints, and location safety.

Use the real Markdown parser. Corrupted source facts are deliberate substitutes
only in location-enrichment tests; compiler integration owns source validation.
"""

import pytest

from continuous_assurance.source_markdown import parse_document
from continuous_assurance.corpus_markdown.section_content import (
    decode_section,
    without_declarations,
    _body,
)
from continuous_assurance.corpus_markdown.section_positions import SectionIndex
from continuous_assurance.source_markdown.headings import document_headings
from continuous_assurance.semantic_areas.models import FieldDefinition as Field
from continuous_assurance.corpus_markdown.structure import StructureError
from continuous_assurance.source_models import CapturedFile, FileSelection


def document(text):
    return parse_document(
        CapturedFile(FileSelection("repo:test", "facet.md"), text.encode())
    )


def decode(text, definition, *, mutate=None, template=False):
    doc = document("### Account\n\n" + text)
    headings = document_headings(doc)
    if mutate:
        mutate(doc)
    return decode_section(
        doc,
        headings[0],
        len(doc["text"]),
        definition,
        lambda link, _: link,
        headings,
        template=template,
    )


@pytest.mark.parametrize(
    "separator,newline", [("\u2028", "\n"), ("\v", "\r\n"), ("\x85", "\r")]
)
def test_parser_line_maps_preserve_prose_and_fences(separator, newline):
    prose = f"Intro.{separator}More.{separator}Last."
    code = "```text\n[label]: literal\n```"
    text = (prose + "\n\n" + code + "\n\n| A |\n| --- |\n| x |").replace("\n", newline)
    value = decode(
        text,
        Field(
            "object",
            content_type="records",
            columns={"a": Field("string", strict=True)},
        ),
    )
    assert value["_text"] == (prose + "\n\n" + code).replace("\n", newline)
    assert value["_rows"] == [{"a": "x"}]


def test_comment_removal_preserves_unicode_text_headings_and_positions():
    text = "Para.\u2028More.\vLast.\r\n\r\n<!--\r\nDescription.\r\n\r\nType: string\r\n-->\r\n### Heading\r\n\r\n```html\r\n<!-- literal -->\r\n```\r\n"
    result = without_declarations(text)
    assert result.startswith("Para.\u2028More.\vLast.")
    assert "Type: string" not in result
    assert result.index("### Heading") == text.index("### Heading")
    assert result[result.index("### Heading") :] == text[text.index("### Heading") :]


def test_template_bom_is_preserved_when_removing_its_first_declaration():
    text = "\ufeff<!-- Subject. -->\r\n# Title\r\n"
    result = without_declarations(text)
    assert result == "\ufeff" + " " * len("<!-- Subject. -->") + "\r\n# Title\r\n"
    assert document(result)["facts"][0]["text"] == "Title"


@pytest.mark.parametrize(
    "cell", ["1. Confirm", "10) Confirm", "2024. Reviewed", "- Confirm", "[x] Complete"]
)
def test_table_strings_are_inline_content(cell):
    result = decode(
        f"| Label |\n| --- |\n| {cell} |",
        Field("records", columns={"label": Field("string", strict=True)}),
    )
    assert result["_rows"] == [{"label": cell}]


@pytest.mark.parametrize(
    "continuation",
    [
        "[Boundary]: the edge is fixed.",
        "  [^note] inline caret.",
        ": continuation prose.",
    ],
)
def test_paragraph_continuation_markers_remain_text(continuation):
    text = "The boundary is fixed.\n" + continuation
    assert decode(text, Field("string", strict=True))["_text"] == text


@pytest.mark.parametrize("kind,key", [("records", "_rows"), ("strings", "_items")])
def test_content_declares_an_optional_collection_and_an_explicit_empty_value(kind, key):
    definition = Field("object", content_type=kind, columns={"label": Field("string")})
    assert key not in decode("An account without a collection.", definition)
    empty = decode("None.", definition)
    assert empty["_text"] == "" and empty[key] == []


@pytest.mark.parametrize("required", [True, False])
def test_empty_string_still_obeys_its_value_set(required):
    assert decode("", Field("string", required=required, strict=True))["_text"] == ""
    with pytest.raises(StructureError, match="model-defined values") as error:
        decode(
            "",
            Field("string", required=required, strict=True, values=("alpha", "beta")),
        )
    assert error.value.code == "corpus.field-value-invalid"


@pytest.mark.parametrize("field,body,key,expected", [
    (Field("string", values=("verified",)), "{{choose a value}}", "_text", "{{choose a value}}"),
    (Field("strings", values=("verified",)), "- {{choose a value}}", "_items", ["{{choose a value}}"]),
    (Field("records", columns={"status": Field("string", values=("verified",))}),
     "| Status |\n| --- |\n| {{choose a value}} |", "_rows", [{"status": "{{choose a value}}"}]),
])
def test_closed_value_selection_is_only_a_template_placeholder(field, body, key, expected):
    assert decode(body, field, template=True)[key] == expected
    for content, template in [(body, False), (body.replace("{{choose a value}}", "unlisted"), True)]:
        with pytest.raises(StructureError, match="model-defined values") as error:
            decode(content, field, template=template)
        assert error.value.code == "corpus.field-value-invalid"


def test_closed_value_placeholder_needs_a_choice_that_meets_the_minimum():
    field = Field("string", minimum=20, values=("short", "a sufficiently long choice"))
    assert decode("{{choose a value}}", field, template=True)["_text"] == "{{choose a value}}"
    with pytest.raises(StructureError, match="minimum length") as error:
        decode("{{choose a value}}", Field("string", minimum=20, values=("short",)), template=True)
    assert error.value.code == "corpus.field-value-invalid"


def test_variable_title_collision_reports_the_fixed_name_and_literal_is_template_only():
    definition = Field(
        "object",
        fields={
            "notes": Field("string"),
            "{{source_account_title}}": Field(
                "object", fields={"finding": Field("string")}
            ),
        },
    )
    with pytest.raises(StructureError, match="fixed sibling") as error:
        decode("#### Notes\n\n##### Finding\n\nAn account.", definition)
    assert error.value.pointer == "/_sections/notes"
    literal = "#### {{source_account_title}}\n\n##### Finding\n\nAn account."
    with pytest.raises(StructureError, match="Replace the source-account title"):
        decode(
            literal,
            Field(
                "object",
                fields={
                    "{{source_account_title}}": definition.fields[
                        "{{source_account_title}}"
                    ]
                },
            ),
        )
    assert decode(
        literal,
        Field(
            "object",
            fields={
                "{{source_account_title}}": definition.fields[
                    "{{source_account_title}}"
                ]
            },
        ),
        template=True,
    )["_sections"]


@pytest.mark.parametrize(
    "fault", ["missing-table", "missing-row", "missing-column", "short-row"]
)
def test_failed_cell_enrichment_keeps_the_original_diagnostic(fault):
    def mutate(doc):
        table = next(f for f in doc["facts"] if f["kind"] == "table")
        if fault == "missing-table":
            doc["facts"].remove(table)
        elif fault == "missing-row":
            table["rows"] = []
        elif fault == "missing-column":
            table["columns"][0]["text"] = "Other"
        else:
            table["rows"][0]["cells"] = []

    with pytest.raises(StructureError, match="boolean value") as error:
        decode(
            "| Enabled |\n| --- |\n| invalid |",
            Field("records", columns={"enabled": Field("boolean")}),
            mutate=mutate,
        )
    assert error.value.code == "corpus.field-value-invalid"
    assert error.value.location["span"]["start"]["line"] == 1


def test_location_index_does_not_cross_a_section_boundary_or_require_equal_row_widths():
    doc = document("### First\n\nText.\n\n### Second\n\n| A |\n| --- |\n| x |\n")
    headings = document_headings(doc)
    index = SectionIndex(doc, headings)
    assert index.table(headings[0], len(doc["text"])) is None
    section = decode_section(
        doc,
        headings[1],
        len(doc["text"]),
        Field("records", columns={"a": Field("string")}),
        lambda link, _: link,
        headings,
        index=index,
    )
    table = index.table(headings[1], len(doc["text"]))
    table["rows"][0]["cells"] = []
    locations = {}
    index.record_locations(section, "/content/second", len(doc["text"]), locations)
    assert set(locations) == {"/content/second"}


def test_string_body_is_block_parsed_once(monkeypatch):
    from continuous_assurance.corpus_markdown import body_syntax

    parser = body_syntax.markdown_parser()
    original, calls = parser.parse, []

    def counted(*args, **kwargs):
        calls.append(args[0])
        return original(*args, **kwargs)

    monkeypatch.setattr(parser, "parse", counted)
    assert _body("An account.", Field("string", strict=True), None) == {
        "_text": "An account."
    }
    assert calls == ["An account."]


@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
def test_scalar_reference_location_addresses_the_value(newline):
    doc = document("### From\n\n[État](#state)\n\n### Next\n".replace("\n", newline))
    headings = document_headings(doc)
    index = SectionIndex(doc, headings)
    end = index.offsets[1]
    section = decode_section(doc, headings[0], end, Field("reference"),
                             lambda link, _: link, headings, index=index)
    locations = {}
    index.record_locations(section, "/content/from", end, locations)
    assert index.source.slice(locations["/content/from/_value"]["span"]) == "[État](#state)"


def test_list_locations_follow_decoded_items_and_the_field_window():
    doc = document("### Targets\n\n- [One](#one)\n- [Two](#two)\n\n### Next\n")
    headings = document_headings(doc)
    index = SectionIndex(doc, headings)
    end = index.offsets[1]
    section = decode_section(doc, headings[0], end, Field("references"),
                             lambda link, _: link, headings, index=index)
    # Deliberately shorten decoded values: location enrichment cannot invent a field.
    section["_items"].pop()
    locations = {}
    index.record_locations(section, "/content/targets", end, locations)
    assert set(locations) == {"/content/targets", "/content/targets/_items/0"}
    assert "[One](#one)" in index.source.slice(locations["/content/targets/_items/0"]["span"])
    before_list = index.source.raw_offset(index.list(headings[0], end)["span"]["start"])
    locations = {}
    index.record_locations(section, "/content/targets", before_list, locations)
    assert set(locations) == {"/content/targets"}


def test_record_faults_aggregate_across_cells_and_rows_with_authored_locations():
    text = "| Enabled | Label |\n| --- | --- |\n| wrong | |\n| also-wrong | label |\n| true | label | excess |"
    with pytest.raises(StructureError) as caught:
        decode(text, Field("records", columns={"enabled": Field("boolean"), "label": Field("string")}))
    faults = caught.value.errors
    assert {fault.code for fault in faults} == {"corpus.field-value-invalid"}
    assert [(f.pointer, f.location["span"]["start"]["line"]) for f in faults] == [
        ("/_rows/0/enabled", 5), ("/_rows/0/label", 5),
        ("/_rows/1/enabled", 6), ("/_rows/2", 7),
    ]


def test_invalid_record_header_stops_dependent_cell_decoding():
    with pytest.raises(StructureError, match="distinct model-defined") as caught:
        decode("| Enabled | Enabled |\n| --- | --- |\n| wrong | wrong |",
               Field("records", columns={"enabled": Field("boolean")}))
    assert len(caught.value.errors) == 1
    assert caught.value.location["span"]["start"]["line"] == 1


def test_list_faults_aggregate_across_invalid_shapes_and_typed_items():
    with pytest.raises(StructureError) as caught:
        decode("- wrong\n- false\n- outer\n  - nested\n- perhaps", Field("booleans"))
    assert [(f.pointer, f.location["span"]["start"]["line"]) for f in caught.value.errors] == [
        ("/_items/0", 3), ("/_items/2", 5), ("/_items/3", 7),
    ]
    assert all(f.code == "corpus.field-value-invalid" for f in caught.value.errors)


def test_object_body_and_independent_child_faults_aggregate():
    definition = Field("object", content_type="booleans", fields={
        "enabled": Field("boolean"), "note": Field("string"),
    })
    with pytest.raises(StructureError) as caught:
        decode("- maybe\n\n#### Unknown\nText\n\n#### Enabled\nperhaps\n\n#### Enabled\ntrue", definition)
    assert {(f.code, f.pointer, f.location["span"]["start"]["line"]) for f in caught.value.errors} == {
        ("corpus.field-value-invalid", "/_items/0", 3),
        ("corpus.section-structure-invalid", "/_sections/unknown", 5),
        ("corpus.field-value-invalid", "/_sections/enabled", 8),
        ("corpus.section-structure-invalid", "/_sections/enabled", 11),
        ("corpus.field-required", "/_sections/note", 1),
    }


def test_skipped_child_level_keeps_a_later_siblings_fault():
    with pytest.raises(StructureError) as caught:
        decode("##### Skipped\nText\n\n#### Enabled\nperhaps",
               Field("object", fields={"enabled": Field("boolean")}))
    assert [(f.code, f.location["span"]["start"]["line"]) for f in caught.value.errors] == [
        ("corpus.section-structure-invalid", 3), ("corpus.field-value-invalid", 6),
    ]


def test_layout_and_decoder_indexes_share_document_collection_ownership():
    from continuous_assurance.source_layouts.sections import DocumentSections
    from continuous_assurance.source_markdown.normalization import document_tokens

    doc = document("### Account\n\n> ## Quoted\n>\n> | Nested |\n> | --- |\n> | quoted |\n\n"
                   "- - ## Listed\n\n| Direct |\n| --- |\n| value |\n")
    headings = document_headings(doc)
    index = SectionIndex(doc, headings)
    table = index.table(headings[0], len(doc["text"]))
    assert [c["text"] for c in table["columns"]] == ["Direct"]
    structure = DocumentSections(doc, document_tokens(doc))
    assert structure.tables == {headings[0]["id"]: [table]}
    assert len(index.lists[headings[0]["id"]]) == 1
