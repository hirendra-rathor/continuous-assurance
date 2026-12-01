"""Maintained schemas, references, examples, and portable patterns."""

import json
import subprocess
from copy import deepcopy

import pytest

from continuous_assurance.contract_validation.schemas import (
    schema_validator,
    validate_payload,
)
from tools.schema_uris import local_schema_resolver
from tools.validate_schemas import iter_schema_refs


pytestmark = pytest.mark.contract


@pytest.mark.parametrize(
    "name",
    [
        "corpus-common",
        "semantic-area",
        "policy-suite",
        "source-facts",
        "graph-facts",
        "validation-result",
    ],
)
def test_schema_identity_metaschema_and_references(repository, name):
    validator = schema_validator(repository, name)
    registry = local_schema_resolver(repository)
    for _, reference, base_uri in iter_schema_refs(
        validator.schema, validator.schema["$id"]
    ):
        registry.resolver(base_uri=base_uri).lookup(reference)


@pytest.mark.parametrize(
    "name,definition",
    [
        ("corpus-common", "declaration"),
        ("semantic-area", None),
        ("policy-suite", None),
        ("source-facts", None),
        ("graph-facts", None),
        ("validation-result", None),
    ],
)
def test_embedded_schema_examples_conform(repository, name, definition):
    schema = schema_validator(repository, name).schema
    examples = (
        schema["$defs"][definition]["examples"] if definition else schema["examples"]
    )
    assert examples
    for example in examples:
        assert validate_payload(repository, name, example, definition=definition) == []


@pytest.mark.parametrize(
    "name",
    [
        "semantic-area",
        "policy-suite",
        "source-facts",
        "graph-facts",
        "validation-result",
    ],
)
@pytest.mark.parametrize("obsolete", ["tooling_version", "contract_version"])
def test_envelopes_accept_their_shape_without_software_selectors(repository, name, obsolete):
    payload = deepcopy(schema_validator(repository, name).schema["examples"][0])
    assert validate_payload(repository, name, payload) == []
    payload[obsolete] = "0.7.0"
    error, = validate_payload(repository, name, payload)
    assert error["code"] == "corpus.schema-invalid"
    assert obsolete in error["message"]


@pytest.mark.parametrize(
    "definition,value",
    [
        ("qualifiedId", "repo:example"),
        ("semanticAreaId", "area:example"),
        ("kindId", "architecture:decision:choice"),
        ("version", "0.1.0"),
        ("versionRange", ">=0.1.0 <0.2.0"),
        ("relativePath", "semantic-model.md"),
        ("repositoryRevision", "a" * 40),
        ("repositoryRevision", "b" * 64),
    ],
)
def test_lexical_patterns_reject_line_endings_in_python_and_ecmascript(
    repository, definition, value
):
    validator = schema_validator(repository, "corpus-common")
    pattern = validator.schema["$defs"][definition]["pattern"]
    samples = [value, value + "\n", value + "\r\n"]
    accepted = [
        not validate_payload(repository, "corpus-common", sample, definition=definition)
        for sample in samples
    ]
    assert accepted == [True, False, False]
    completed = subprocess.run(
        [
            "node",
            "-e",
            'const fs = require("node:fs"); const {pattern, samples} = JSON.parse(fs.readFileSync(0, "utf8")); process.stdout.write(JSON.stringify(samples.map(value => new RegExp(pattern).test(value))));',
        ],
        input=json.dumps({"pattern": pattern, "samples": samples}),
        text=True,
        capture_output=True,
        check=True,
    )
    assert json.loads(completed.stdout) == accepted


@pytest.mark.parametrize("name", ["policy-suite", "semantic-area"])
def test_policy_prerequisite_identifiers_reject_trailing_line_endings(repository, name):
    schema = schema_validator(repository, name).schema
    key = "checks" if name == "policy-suite" else "policies"
    properties = schema["properties"][key]["items"]["properties"]
    for field, value in (
        ("entrypoint", "data.corpus.integrity.kinds.diagnostics"),
        ("prerequisite_codes", "corpus.graph-kind-unregistered"),
    ):
        pattern = (
            properties[field]["items"]
            if field == "prerequisite_codes"
            else properties[field]
        )["pattern"]
        samples = [value, value + "\n", value + "\r\n"]
        import re

        assert [bool(re.search(pattern, sample)) for sample in samples] == [
            True,
            False,
            False,
        ]
        completed = subprocess.run(
            [
                "node",
                "-e",
                'const fs=require("node:fs");const {pattern,samples}=JSON.parse(fs.readFileSync(0,"utf8"));console.log(JSON.stringify(samples.map(s=>new RegExp(pattern).test(s))));',
            ],
            input=json.dumps({"pattern": pattern, "samples": samples}),
            text=True,
            capture_output=True,
            check=True,
        )
        assert json.loads(completed.stdout) == [True, False, False]
