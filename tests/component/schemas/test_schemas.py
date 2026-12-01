"""Exercise the schema validator through its diagnostics, resource cache, and scoped reuse.

Real repository schemas exercise input rejection and payload mutation boundaries;
operation counts qualify expansion and uniqueness limits. Integration suites
separately qualify compiler and policy composition.
"""

import json
import math
import shutil
from collections import OrderedDict
from copy import deepcopy
from enum import Enum
from pathlib import Path

import pytest
import yaml

from continuous_assurance.contract_validation.schemas import (
    SchemaConfigurationError,
    payload_validation_scope,
    schema_validator,
    validate_payload,
    validate_payload_uri,
)


@pytest.mark.parametrize(
    "payload",
    [math.nan, math.inf, {1: "integer key"}, {"items": (1, 2)}, {"value": {1, 2}}],
)
def test_non_json_values_stop_validation(repository, payload):
    errors = validate_payload(
        repository, "corpus-common", payload, definition="jsonValue"
    )
    assert [error["code"] for error in errors] == ["corpus.non-json-value"]


def test_cyclic_input_stops_without_recursive_schema_evaluation(repository):
    payload = []
    payload.append(payload)
    assert (
        validate_payload(repository, "corpus-common", payload, definition="jsonValue")[
            0
        ]["code"]
        == "corpus.non-json-value"
    )


def test_shared_container_bomb_is_rejected_before_serialization(repository, monkeypatch):
    from continuous_assurance.contract_validation import schemas

    schema_validator(repository, 'corpus-common', definition='jsonValue')
    payload = ['x']
    for _ in range(12):
        payload = [payload] * 10
    monkeypatch.setattr(schemas.json, 'dumps', lambda *a, **k: pytest.fail('Expanded serialization'))
    errors = validate_payload(repository, 'corpus-common', payload, definition='jsonValue')
    assert [e['code'] for e in errors] == ['corpus.validation-size-exceeded']
    assert 'expanded value exceeds' in errors[0]['message']


@pytest.mark.parametrize('items', [
    [True, 1], [False, 0], [1, 1.0], [{'a': 1, 'b': [2]}, {'b': [2.0], 'a': 1}],
    [None, 'null'], [[1, 2], [2, 1]], [0, -0.0],
    [2 ** 100, float(2 ** 100)], [2 ** 53 + 1, float(2 ** 53 + 1)],
])
def test_keyed_uniqueness_preserves_json_schema_equality(items):
    from jsonschema import Draft202012Validator
    from continuous_assurance.contract_validation.schema_dispatch import dispatch_validator

    schema = {'uniqueItems': True}
    expected = [e.message for e in Draft202012Validator(schema).iter_errors(items)]
    assert [e.message for e in dispatch_validator()(schema).iter_errors(items)] == expected


@pytest.mark.parametrize('count', [1000, 2000])
def test_dependency_uniqueness_visits_each_value_once(monkeypatch, count):
    from continuous_assurance.contract_validation import schema_dispatch

    original = schema_dispatch._json_key
    calls = 0

    def counted(value):
        nonlocal calls
        calls += 1
        return original(value)

    monkeypatch.setattr(schema_dispatch, '_json_key', counted)
    validator = schema_dispatch.dispatch_validator()({'uniqueItems': True})
    values = [{'target': f'ns:p{i}'} for i in range(count)]
    assert list(validator.iter_errors(values)) == []
    assert calls == count * 2
    values.append({'target': 'ns:p0'})
    assert len(list(validator.iter_errors(values))) == 1


def test_independent_errors_aggregate_in_stable_order(repository, location):
    location["path"] = "../escape"
    location["span"]["start"]["line"] = 0
    original = deepcopy(location)
    errors = validate_payload(
        repository, "corpus-common", location, definition="location"
    )
    assert [error["pointer"] for error in errors] == ["/path", "/span/start/line"]
    assert errors == validate_payload(
        repository, "corpus-common", location, definition="location"
    )
    assert location == original


@pytest.mark.parametrize("depth", [300, 1200])
def test_deep_payload_returns_a_capacity_diagnostic(repository, depth):
    payload = None
    for _ in range(depth):
        payload = [payload]
    if depth == 300:
        json.dumps(payload)  # This input reaches jsonschema's recursive evaluation.
    errors = validate_payload(
        repository, "corpus-common", payload, definition="jsonValue"
    )
    assert [item["code"] for item in errors] == ["corpus.validation-depth-exceeded"]


def test_alternative_errors_keep_independent_fields_and_bounded_messages(repository):
    declaration = {
        "form": "aspect",
        "id": "queue-system:architecture:decision/queue-capacity:choice",
        "aspect_kind": "architecture:decision:choice",
        "owner": "queue-system:architecture:decision/queue-capacity",
        "content": {},
        "evidence": ["not-an-id" * 1000] * 2,
    }
    errors = validate_payload(
        repository, "corpus-common", declaration, definition="declaration"
    )
    assert [item["pointer"] for item in errors] == [
        "/evidence",
        "/evidence/0",
        "/evidence/1",
    ]
    assert "non-unique" in errors[0]["message"]
    assert all(len(item["message"]) <= 512 for item in errors)


def test_nested_alternative_error_identifies_the_invalid_reference(repository):
    content = {"next": {"$ref": "not-qualified"}}
    errors = validate_payload(
        repository, "corpus-common", content, definition="content"
    )
    assert [item["pointer"] for item in errors] == ["/next/$ref"]
    assert "does not match" in errors[0]["message"]


@pytest.fixture
def schema_repository(repository, tmp_path):
    directory = "contracts/continuous-assurance/schemas"
    shutil.copytree(repository / directory, tmp_path / directory)
    return tmp_path


@pytest.mark.parametrize("damage", ["identity", "yaml", "missing", "definition"])
def test_broken_referenced_schema_raises_configuration_error(repository, schema_repository, damage):
    path = (
        schema_repository
        / "contracts/continuous-assurance/schemas/corpus-common.schema.yaml"
    )
    # A usable schema in another resource root must not hide this failure.
    schema_validator(repository, "semantic-area")
    if damage == "missing":
        path.unlink()
    elif damage == "identity":
        schema = yaml.safe_load(path.read_text())
        schema["$id"] += "-wrong"
        path.write_text(yaml.safe_dump(schema))
    elif damage == "definition":
        path.write_text(
            path.read_text().replace("  semanticAreaId:", "  renamedAreaId:")
        )
    else:
        path.write_text("$id: [")
    with pytest.raises(SchemaConfigurationError):
        validate_payload(schema_repository, "semantic-area", {})


@pytest.mark.parametrize("name", ["corpus-common", "semantic-area"])
@pytest.mark.parametrize("dialect", [None, "http://json-schema.org/draft-07/schema#"])
def test_missing_or_unsupported_dialect_is_a_configuration_error(
    schema_repository, name, dialect
):
    path = schema_repository / "contracts/continuous-assurance/schemas/corpus-common.schema.yaml"
    schema = yaml.safe_load(path.read_text())
    if dialect is None:
        del schema["$schema"]
    else:
        schema["$schema"] = dialect
    path.write_text(yaml.safe_dump(schema))
    with pytest.raises(SchemaConfigurationError, match="must declare.*2020-12"):
        validate_payload(schema_repository, name, {})


@pytest.mark.parametrize("target", ["#/properties/allowed", "#document", ""])
def test_definition_selection_preserves_references_to_the_full_document(
    schema_repository, target
):
    base = "https://hirendra-rathor.github.io/continuous-assurance/schema/"
    primary = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": base + "primary",
        "$anchor": "document",
        "type": "boolean",
        "properties": {"allowed": {"type": "boolean"}},
        "$defs": {"selected": {"$ref": base + "other"}},
    }
    other = {
        "$schema": primary["$schema"],
        "$id": base + "other",
        "$ref": primary["$id"] + target,
    }
    for name, schema in (("primary", primary), ("other", other)):
        path = schema_repository / f"contracts/continuous-assurance/schemas/{name}.schema.yaml"
        path.write_text(yaml.safe_dump(schema))
    for definition in (None, "selected"):
        assert validate_payload(
            schema_repository, "primary", True, definition=definition
        ) == []
        errors = validate_payload(
            schema_repository, "primary", "not a boolean", definition=definition
        )
        assert [(error["code"], error["pointer"]) for error in errors] == [
            ("corpus.schema-invalid", "")
        ]


def test_schema_selection_and_validation_reuse_prepared_resources(
    repository, monkeypatch
):
    validator = schema_validator(repository, "semantic-area")

    def unexpected_read(*args):
        pytest.fail("A prepared validator must use its captured schema resources.")

    monkeypatch.setattr(Path, "read_bytes", unexpected_read)
    assert schema_validator(repository, "semantic-area") is validator
    assert validate_payload(repository, "semantic-area", {"id": "not-an-area"})


def test_schema_cache_keys_use_resolved_roots(schema_repository, tmp_path, monkeypatch):
    other = tmp_path / "other"
    shutil.copytree(schema_repository / "contracts", other / "contracts")
    path = other / "contracts/continuous-assurance/schemas/corpus-common.schema.yaml"
    path.write_text(path.read_text().replace("^area:", "^demo:"))
    alias = tmp_path / "alias"
    alias.symlink_to(schema_repository, target_is_directory=True)
    first = schema_validator(schema_repository, "semantic-area")
    assert schema_validator(alias, "semantic-area", definition=None) is first
    monkeypatch.chdir(schema_repository.parent)
    assert schema_validator(Path(schema_repository.name), "semantic-area") is first
    assert validate_payload(
        Path(schema_repository.name), "corpus-common", "area:example", definition="semanticAreaId"
    ) == []
    monkeypatch.chdir(schema_repository)
    assert schema_validator(Path("."), "semantic-area") is first
    monkeypatch.chdir(other)
    second = schema_validator(Path("."), "semantic-area")
    assert second is not first
    assert any(list(error.path) == ["id"] for error in second.iter_errors({"id": "area:example"}))
    assert not any(list(error.path) == ["id"] for error in first.iter_errors({"id": "area:example"}))


@pytest.mark.parametrize("timestamp,valid", [
    ("2026-11-11T15:30:00Z", True),
    ("2026-11-11t15:30:00.123+05:30", True),
    ("yesterday afternoon", False),
    ("2026-02-30T15:30:00Z", False),
    ("2026-11-11T15:30:00", False),
])
@pytest.mark.parametrize("fragment", ["", "#/properties/checked_at"])
def test_runtime_schema_checks_date_time(tmp_path, timestamp, valid, fragment):
    uri = "https://hirendra-rathor.github.io/continuous-assurance/schema/probe/event"
    path = tmp_path / "contracts/probe/schemas/event.schema.yaml"
    path.parent.mkdir(parents=True)
    path.write_text(yaml.safe_dump({"$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": uri, "type": "object", "required": ["checked_at"],
        "properties": {"checked_at": {"type": "string", "format": "date-time"}}}))
    report = {"checked_at": timestamp}
    errors = validate_payload_uri(tmp_path, uri + fragment, timestamp if fragment else report)
    if valid:
        assert errors == []
    else:
        assert [(error["code"], error["pointer"]) for error in errors] == [
            ("corpus.schema-invalid", "" if fragment else "/checked_at")]
        assert "is not a 'date-time'" in errors[0]["message"]


@pytest.mark.parametrize("reverse", [False, True])
def test_broken_reference_diagnostic_uses_schema_uri_order(tmp_path, monkeypatch, reverse):
    from continuous_assurance.contract_validation import schemas
    from tools.schema_uris import schema_id_for_path

    root = tmp_path / str(reverse)
    directory = root / schemas.SCHEMA_ROOT
    directory.mkdir(parents=True)
    names = ("semantic-area", "graph-query", "corpus-common")
    uris = {name: schema_id_for_path(root, directory / f"{name}.schema.yaml") for name in names}
    for name in names:
        schema = {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "$id": uris[name],
            "title": f"{name} {reverse}",
        }
        if name == "semantic-area":
            schema["allOf"] = [{"$ref": uris[target]} for target in names[1:]]
        else:
            schema["$ref"] = f"#/$defs/missing-{name}"
        (directory / f"{name}.schema.yaml").write_text(yaml.safe_dump(schema))
    original = schemas.iter_schema_refs

    def references(schema, uri):
        return sorted(original(schema, uri), reverse=reverse)

    monkeypatch.setattr(schemas, "iter_schema_refs", references)
    with pytest.raises(SchemaConfigurationError, match="missing-corpus-common"):
        schema_validator(root, "semantic-area")


@pytest.fixture
def shape_evaluations(repository, monkeypatch):
    """Count evaluations of the selected real schema, excluding its descendants."""
    from jsonschema import Draft202012Validator

    validator = schema_validator(repository, "corpus-common", definition="jsonValue")
    evaluate = type(validator).iter_errors
    calls = []

    def counted(self, value, *args, **kwargs):
        if self is validator:
            calls.append(deepcopy(value))
        yield from evaluate(self, value, *args, **kwargs)

    monkeypatch.setattr(type(validator), "iter_errors", counted)

    def check(value):
        return validate_payload(repository, "corpus-common", value, definition="jsonValue")

    return check, calls


def test_successful_shapes_are_reused_only_within_the_operation(shape_evaluations):
    check, calls = shape_evaluations
    with payload_validation_scope():
        assert check({"values": [1, 2]}) == []
        with payload_validation_scope():
            assert check({"values": [1, 2]}) == []
        assert len(calls) == 1
    assert check({"values": [1, 2]}) == []
    with payload_validation_scope():
        assert check({"values": [1, 2]}) == []
    assert len(calls) == 3


def test_payload_edits_and_schema_selection_require_new_checks(repository):
    payload = {"$ref": "demo:target"}
    with payload_validation_scope():
        assert validate_payload(repository, "corpus-common", payload, definition="jsonValue") == []
        payload["$ref"] = "unqualified"
        errors = validate_payload(repository, "corpus-common", payload, definition="jsonValue")
        assert [(d["code"], d["pointer"]) for d in errors] == [
            ("corpus.schema-invalid", "/$ref")
        ]
        errors[0]["message"] = "Caller changed its diagnostic"
        repeated = validate_payload(
            repository, "corpus-common", payload, definition="jsonValue"
        )
        assert repeated[0]["message"] != errors[0]["message"]
        payload["$ref"] = "demo:target"
        assert validate_payload(repository, "corpus-common", payload, definition="jsonValue") == []
        assert validate_payload(repository, "corpus-common", payload, definition="location")


def test_scoped_failures_preserve_independent_diagnostics(repository, location):
    location["path"] = "../escape"
    location["span"]["start"]["line"] = 0
    expected = validate_payload(repository, "corpus-common", location, definition="location")
    with payload_validation_scope():
        assert validate_payload(
            repository, "corpus-common", location, definition="location"
        ) == expected
    assert [item["pointer"] for item in expected] == ["/path", "/span/start/line"]


@pytest.mark.parametrize("valid,invalid", [([1, 2], (1, 2)), ({"1": "value"}, {1: "value"})])
def test_reuse_cannot_hide_json_serialization_coercion(shape_evaluations, valid, invalid):
    check, calls = shape_evaluations
    with payload_validation_scope():
        assert check(valid) == []
        assert [d["code"] for d in check(invalid)] == ["corpus.non-json-value"]
    assert len(calls) == 1


def test_operation_failure_discards_saved_validation(shape_evaluations):
    check, calls = shape_evaluations
    with pytest.raises(RuntimeError):
        with payload_validation_scope():
            assert check(True) == []
            raise RuntimeError("Build stopped")
    with payload_validation_scope():
        assert check(True) == []
    assert len(calls) == 2


@pytest.mark.parametrize("limit", [0, 1])
def test_evicted_or_disabled_payloads_are_validated_again(shape_evaluations, monkeypatch, limit):
    from continuous_assurance.contract_validation import schemas

    check, calls = shape_evaluations
    monkeypatch.setattr(schemas, "_VALIDATION_CACHE_ENTRIES", limit)
    with payload_validation_scope():
        for payload in ("first", "first", "second", "first"):
            assert check(payload) == []
    assert calls == (["first", "first", "second", "first"] if limit == 0 else ["first", "second", "first"])


def test_large_payloads_do_not_evict_each_other(shape_evaluations):
    check, calls = shape_evaluations
    first, second = "a" * (9 * 1024 * 1024), "b" * (18 * 1024 * 1024)
    with payload_validation_scope():
        for payload in (first, second, first, second):
            assert check(payload) == []
    assert len(calls) == 2


@pytest.mark.parametrize("context_mode", ["fresh", "copied", "copied-with-scope"])
def test_other_threads_do_not_reuse_the_callers_validation(shape_evaluations, context_mode):
    from concurrent.futures import ThreadPoolExecutor
    from contextvars import copy_context

    check, calls = shape_evaluations

    def independent_check():
        if context_mode == "copied-with-scope":
            with payload_validation_scope():
                assert check(True) == check(True) == []
        else:
            assert check(True) == []

    with payload_validation_scope():
        assert check(True) == []
        context = copy_context()
        with ThreadPoolExecutor(max_workers=1) as executor:
            run = independent_check if context_mode == "fresh" else lambda: context.run(independent_check)
            executor.submit(run).result()
        assert check(True) == []
    assert len(calls) == 2


def test_scoped_paths_distinguish_surrogate_pairs_from_unicode_scalars(repository):
    def check(value):
        return validate_payload(repository, "corpus-common", value, definition="relativePath")

    invalid = "docs/\ud83d\ude00.md"
    expected = check(invalid)
    assert [item["code"] for item in expected] == ["corpus.schema-invalid"]
    with payload_validation_scope():
        assert check(invalid) == expected  # A miss must validate the original string.
        assert check("docs/\U0001f600.md") == []
        assert check(invalid) == expected  # A valid scalar must not hide the pair.


class StringValue(str, Enum):
    BAD = "not-an-area"
    KEY = "k"


@pytest.mark.parametrize("payload,definition,pointer", [
    (StringValue.BAD, "semanticAreaId", ""),
    (OrderedDict([("id", "not-an-area")]), "semanticAreaId", ""),
    ({StringValue.KEY: {"$ref": "invalid"}}, "content", "/StringValue.KEY/$ref"),
])
def test_scoped_diagnostics_preserve_python_string_and_mapping_representations(
    repository, payload, definition, pointer,
):
    expected = validate_payload(repository, "corpus-common", payload, definition=definition)
    assert [item["pointer"] for item in expected] == [pointer]
    with payload_validation_scope():
        assert validate_payload(
            repository, "corpus-common", payload, definition=definition
        ) == expected


@pytest.mark.parametrize('fragment', ['', '#/$defs/selected', '#chosen'])
def test_full_schema_uri_preserves_package_fragment_and_cache(tmp_path, fragment, monkeypatch):
    from continuous_assurance.contract_validation.schemas import schema_validator_uri, validate_payload_uri

    uri = 'https://hirendra-rathor.github.io/continuous-assurance/schema/custom/member'
    path = tmp_path / 'contracts/custom/schemas/member.schema.yaml'
    path.parent.mkdir(parents=True)
    schema = {'$schema': 'https://json-schema.org/draft/2020-12/schema', '$id': uri,
              'type': 'boolean', '$defs': {'selected': {'$anchor': 'chosen', 'type': 'string'}}}
    path.write_text(yaml.safe_dump(schema))
    selected = uri + fragment
    validator = schema_validator_uri(tmp_path, selected)
    monkeypatch.setattr(Path, 'read_bytes', lambda *_: pytest.fail('Prepared URI reread schemas'))
    assert schema_validator_uri(tmp_path, selected) is validator
    assert validate_payload_uri(tmp_path, selected, 'yes' if fragment else True) == []
    errors = validate_payload_uri(tmp_path, selected, 17)
    assert [(d['code'], d['pointer']) for d in errors] == [('corpus.schema-invalid', '')]


def test_shared_large_integer_cost_is_bounded_before_serialization(repository, monkeypatch):
    from continuous_assurance.contract_validation import schemas

    schema_validator(repository, 'corpus-common', definition='jsonValue')
    payload = [10 ** 4000]
    for _ in range(16):
        payload = [payload, payload]
    monkeypatch.setattr(schemas.json, 'dumps', lambda *a, **k: pytest.fail('Expanded serialization'))
    errors = validate_payload(repository, 'corpus-common', payload, definition='jsonValue')
    assert [e['code'] for e in errors] == ['corpus.validation-size-exceeded']
    assert 'expanded value exceeds' in errors[0]['message']


def test_reused_subtrees_respect_expanded_depth():
    from continuous_assurance.json_values import check_json_structure

    nested = ['x']
    for _ in range(70):
        nested = [nested]
    outer = nested
    for _ in range(70):
        outer = [outer]
    with pytest.raises(RecursionError, match='JSON nesting'):
        check_json_structure([nested, outer])



@pytest.mark.parametrize('count', [1000, 2000])
def test_uniqueness_bounds_comparisons_for_colliding_integer_hashes(monkeypatch, count):
    import sys
    from continuous_assurance.contract_validation import schema_dispatch

    original = schema_dispatch._json_key
    comparisons = 0

    class CountedKey:
        def __init__(self, value):
            self.value = value

        def __hash__(self):
            return hash(self.value)

        def __eq__(self, other):
            nonlocal comparisons
            comparisons += 1
            return self.value == other.value

    monkeypatch.setattr(schema_dispatch, '_json_key', lambda value: CountedKey(original(value)))
    values = [sys.hash_info.modulus * (index + 1) for index in range(count)]
    assert len({hash(value) for value in values}) == 1
    validator = schema_dispatch.dispatch_validator()({'uniqueItems': True})
    assert list(validator.iter_errors(values)) == []
    assert comparisons <= count * 2


@pytest.mark.parametrize("bound,payload,limit", [
    ("MAX_JSON_NODES", [1, 2, 3], 4),
    ("MAX_JSON_CHARACTERS", "abcd", 26),
    ("MAX_JSON_CHARACTERS", {"abcd": []}, 34),
])
def test_valid_json_capacity_is_distinct_from_non_json_values(repository, monkeypatch, bound, payload, limit):
    from continuous_assurance import json_values
    from continuous_assurance.contract_validation import schemas

    monkeypatch.setattr(json_values, bound, limit)
    assert validate_payload(repository, "corpus-common", payload, definition="jsonValue") == []
    monkeypatch.setattr(json_values, bound, limit - 1)
    monkeypatch.setattr(schemas.json, "dumps", lambda *a, **k: pytest.fail("Oversized JSON was serialized"))
    errors = validate_payload(repository, "corpus-common", payload, definition="jsonValue")
    assert [e["code"] for e in errors] == ["corpus.validation-size-exceeded"]
