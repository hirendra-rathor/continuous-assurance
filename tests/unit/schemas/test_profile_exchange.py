"""Schema boundary for heading records and bounded profile section values.

These contract tests verify payload shapes, scalar collection members, and
consecutive heading depths. Source/profile readers own authored names and types.
"""

from copy import deepcopy

import pytest

from continuous_assurance.contract_validation.schemas import validate_payload


pytestmark = pytest.mark.contract


def section(location, kind="object", level=3, **body):
    return {
        "_name": "checks",
        "_heading": "Checks",
        "_level": level,
        "_type": kind,
        "_location": location,
        **body,
    }


@pytest.mark.parametrize(
    "kind,body",
    [
        ("string", {"_text": "One paragraph.\n\nAnother paragraph."}),
        ("boolean", {"_value": False}),
        ("reference", {"_value": {"$ref": "example:subject"}}),
        ("strings", {"_items": ["First", "Second"]}),
        ("booleans", {"_items": [False, True]}),
        ("references", {"_items": [{"$ref": "example:subject"}]}),
        (
            "records",
            {
                "_rows": [
                    {
                        "label": "Check",
                        "enabled": False,
                        "target": {"$ref": "example:subject"},
                    }
                ]
            },
        ),
        ("object", {"_text": "", "_sections": {}}),
    ],
)
def test_section_payload_shapes_preserve_display_metadata(
    repository, location, kind, body
):
    content = {"checks": section(location, kind, **body)}
    assert (
        validate_payload(repository, "corpus-common", content, definition="content")
        == []
    )


@pytest.mark.parametrize(
    "kind,body",
    [
        ("string", {"_text": "Text", "_items": []}),
        ("boolean", {"_value": "false"}),
        ("reference", {"_value": {"$ref": "not-qualified"}}),
        ("strings", {"_items": [["Nested"]]}),
        ("booleans", {"_items": ["false"]}),
        ("references", {"_items": [{"$ref": "example:subject", "title": "Extra"}]}),
        ("records", {"_rows": [{"cell": {"nested": "object"}}]}),
        ("records", {"_rows": [{"cell": ["nested list"]}]}),
        ("object", {"_text": "", "_sections": {}, "_items": [], "_rows": []}),
    ],
)
def test_section_rejects_wrong_shapes_and_container_members(
    repository, location, kind, body
):
    errors = validate_payload(
        repository,
        "corpus-common",
        section(location, kind, **body),
        definition="section",
    )
    assert errors and {e["code"] for e in errors} == {"corpus.schema-invalid"}


def test_schema_bounds_children_at_each_heading_level(repository, location):
    root = section(location, _text="", _sections={})
    parent = root
    for level in (4, 5, 6):
        parent["_sections"]["checks"] = section(
            location, level=level, _text="", _sections={}
        )
        parent = parent["_sections"]["checks"]
    assert (
        validate_payload(repository, "corpus-common", root, definition="section") == []
    )
    broken = deepcopy(root)
    broken["_sections"]["checks"]["_level"] = 5
    assert validate_payload(repository, "corpus-common", broken, definition="section")
    parent["_sections"]["checks"] = section(location, level=6, _text="", _sections={})
    assert validate_payload(repository, "corpus-common", root, definition="section")


def test_profile_field_types_belong_only_to_aspect_registry_records(
    repository, location
):
    record = {
        "category": "aspect-kind",
        "id": "example:subject:claim",
        "facet_kind": "example:subject",
        "field_types": {"checks": "object"},
        "location": location,
    }
    assert (
        validate_payload(repository, "graph-facts", record, definition="registryRecord")
        == []
    )
    record.update(category="facet-kind", id="example:subject")
    del record["facet_kind"]
    assert validate_payload(
        repository, "graph-facts", record, definition="registryRecord"
    )
