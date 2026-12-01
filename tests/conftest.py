"""Share corpus fixtures across test layers, including Git inputs, schemas, and OPA policies."""

import json
import os
import shutil
import subprocess
from copy import deepcopy

import pytest

from tests.contract_test_support import MARKDOWN, span, write_manifest
from tests.toolchain_test_support import repository

from continuous_assurance.contract_validation.repository.policy_bindings import (
    shared_policy_modules,
)
from continuous_assurance.contract_validation.policy_capabilities import deterministic_capabilities
from continuous_assurance.contract_validation.policy_executable import opa_executable
from continuous_assurance.semantic_areas.value_sets import project_value_sets
from continuous_assurance.contract_validation.schemas import validate_payload
from tools.yaml_loader import load_yaml


@pytest.fixture
def tooling_root(repository):
    return repository


@pytest.fixture
def inputs():
    return {
        "repositories": [],
        "files": [],
        "areas": [],
        "registries": [],
    }


@pytest.fixture
def location():
    return {
        "repository": "repo:example",
        "path": "model.md",
        "span": {"start": {"line": 1, "column": 1}, "end": {"line": 2, "column": 1}},
    }


@pytest.fixture
def evaluate_policy(repository, tmp_path):
    opa = opa_executable()
    capabilities = tmp_path / "policy-capabilities.json"
    capabilities.write_text(json.dumps(deterministic_capabilities(opa)), encoding="utf-8")
    def evaluate(area, phase, payload, *, package=None):
        root = package or (
            repository
            / "contracts/continuous-assurance/examples/corpus/semantic-areas"
            / area
        )
        manifest = load_yaml(root / "manifest.yaml")
        policies = [item for item in manifest["policies"] if item["phase"] == phase]
        assert policies
        arguments = [
            opa,
            "eval",
            "--stdin-input",
            "--format=json",
            "--strict-builtin-errors",
            "--capabilities", str(capabilities),
        ]
        for library in shared_policy_modules(repository):
            arguments.extend(["--data", str(library)])
        for policy in policies:
            arguments.extend(["--data", str(root / policy["path"])])
        diagnostics = []
        for entrypoint in sorted({item["entrypoint"] for item in policies}):
            result = subprocess.run(
                arguments + [entrypoint],
                input=json.dumps(payload),
                text=True,
                encoding="utf-8",
                capture_output=True,
                timeout=30,
            )
            assert result.returncode == 0, result.stderr + result.stdout
            values = json.loads(result.stdout).get("result", [])
            assert (
                len(values) == 1
            ), f"Policy entrypoint {entrypoint} must produce a diagnostic set, including an empty set."
            value = values[0]["expressions"][0]["value"]
            assert isinstance(
                value, list
            ), f"Policy entrypoint {entrypoint} must return diagnostics as a set."
            assert len(value) == len(
                {json.dumps(item, sort_keys=True) for item in value}
            ), f"Policy entrypoint {entrypoint} must not return duplicate diagnostics."
            diagnostics.extend(value)
        for diagnostic in diagnostics:
            assert (
                validate_payload(
                    repository, "validation-result", diagnostic, definition="diagnostic"
                )
                == []
            )
            assert diagnostic["owner"] == area
            assert diagnostic["code"].startswith(area + ".")
        return diagnostics

    return evaluate


@pytest.fixture
def model_source_facts(inputs):
    """Parse bounded model inputs with the shared Markdown front end.

    These policy tests use synthetic repository provenance. Git capture and
    compilation fidelity remain covered by the integration suites.
    """
    from continuous_assurance.source_markdown.normalization import parse_document
    from continuous_assurance.source_models import CapturedFile, FileSelection

    def read(text, path="semantic-model.md"):
        capture = {"repository": "repo:example", "path": path}
        selected = deepcopy(inputs)
        selected["repositories"] = [{"id": "repo:example", "revision": "a" * 40}]
        selected["files"] = [capture]
        document = parse_document(CapturedFile(FileSelection(**capture), text.encode()))
        return {
            "schema": "https://hirendra-rathor.github.io/continuous-assurance/schema/source-facts",
            "inputs": selected,
            "complete": True,
            "documents": [document],
        }

    return read


@pytest.fixture
def package(tmp_path, repository):
    root = tmp_path / "example-area"
    members = {
        "semantic-model.md": "# Example model\n",
        "representation-profile/main.md": "# Example profile\n",
        "representation-profile/entry.template.md": "# Example entry\n",
        "validation-policy/content.rego": "package example\nimport rego.v1\ndiagnostics := set()\n",
        "validation-policy/content_test.rego": "package example_test\n",
    }
    bindings = {}
    for relative, content in members.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        bindings[relative] = {"path": relative}
    (root.parent / "shared-fields.profile.md").write_bytes((repository /
        "contracts/continuous-assurance/examples/corpus/semantic-areas/example-fields.profile.md").read_bytes())
    manifest = {
        "schema": "https://hirendra-rathor.github.io/continuous-assurance/schema/semantic-area",
        "id": "area:example",
        "layout_version": "0.5.0",
        "version": "0.1.0",
        "dependencies": [],
        "model": bindings["semantic-model.md"],
        "shared_profile": {"path": "shared-fields.profile.md", "fields": ["evidence"]},
        "profile": bindings["representation-profile/main.md"],
        "templates": [bindings["representation-profile/entry.template.md"]],
        "policies": [
            {
                **bindings["validation-policy/content.rego"],
                "phase": "graph",
                "entrypoint": "data.example.diagnostics",
            }
        ],
        "policy_tests": [bindings["validation-policy/content_test.rego"]],
    }
    write_manifest(root, manifest)
    return root, manifest


@pytest.fixture
def source_facts(inputs):
    capture = {
        "repository": "repo:example",
        "path": "queue.md",
    }
    inputs["repositories"] = [{"id": "repo:example", "revision": "a" * 40}]
    inputs["files"] = [capture]
    return {
        "schema": "https://hirendra-rathor.github.io/continuous-assurance/schema/source-facts",
        "inputs": inputs,
        "complete": True,
        "documents": [
            {
                "source": capture,
                "text": MARKDOWN,
                "facts": [
                    {
                        "id": "f1",
                        "kind": "heading",
                        "document_level": True,
                        "level": 1,
                        "text": "Queue",
                        "heading_path": [],
                        "span": span(1, 1, 2, 1),
                    },
                    {
                        "id": "f2",
                        "kind": "heading",
                        "document_level": True,
                        "level": 2,
                        "text": "Choice",
                        "heading_path": ["f1"],
                        "span": span(3, 1, 4, 1),
                    },
                    {
                        "id": "f3",
                        "kind": "code",
                        "info": "corpus",
                        "heading_path": ["f1", "f2"],
                        "text": "\n".join(MARKDOWN.splitlines()[5:12]) + "\n",
                        "span": span(5, 1, 14, 1),
                    },
                ],
            }
        ],
    }


@pytest.fixture
def graph(repository, inputs, location, model_source_facts):
    def section(name, kind, **body):
        return {
            "_name": name.lower(),
            "_heading": name,
            "_level": 3,
            "_type": kind,
            "_location": location,
            **body,
        }

    # This partial payload exercises exchange shapes. The example:related-to
    # predicate and dependency are synthetic test data; neither example area
    # declares them. Reference resolution and registry enforcement are engine checks.
    model = (
        repository
        / "contracts/continuous-assurance/examples/corpus/semantic-areas/architecture/semantic-model.md"
    )
    source = model_source_facts(
        model.read_text(), model.relative_to(repository).as_posix()
    )
    records, errors = project_value_sets(
        repository, source["documents"][0], "area:architecture"
    )
    assert errors == []
    inputs["files"] = source["inputs"]["files"]
    inputs["registries"] = source["inputs"]["files"]
    return {
        "schema": "https://hirendra-rathor.github.io/continuous-assurance/schema/graph-facts",
        "inputs": inputs,
        "complete": False,
        "nodes": [
            {
                "id": "queue-system:architecture:decision/queue-capacity:choice",
                "node_kind": "aspect",
                "aspect_kind": "architecture:decision:choice",
                "owner": "queue-system:architecture:decision/queue-capacity",
                "content": {
                    "choice": section("Choice", "string", _text="Bounded queue"),
                    "rationale": section(
                        "Rationale",
                        "object",
                        _text="Make overload visible.",
                        _sections={},
                    ),
                    "disposition": section("Disposition", "string", _text="adopted"),
                },
                "evidence": ["demo:evidence/design"],
                "location": location,
            },
            {
                "id": "queue-system:domain:lifecycle/work:state",
                "node_kind": "aspect",
                "aspect_kind": "domain:lifecycle:state",
                "owner": "queue-system:domain:lifecycle/work",
                "content": {
                    "label": section("Label", "string", _text="Active"),
                    "terminal": section("Terminal", "boolean", _value=False),
                },
                "evidence": [],
                "location": location,
            },
        ],
        "claims": [
            {
                "id": "demo:claims/example-link",
                "predicate": "example:related-to",
                "source": "queue-system:domain:lifecycle/work:state",
                "target": "queue-system:architecture:decision/queue-capacity:choice",
                "conditions": ["For this schema test"],
                "evidence": ["demo:evidence/design"],
                "location": location,
            }
        ],
        "content_references": [],
        "structural_edges": [
            {
                "predicate": "depends-on",
                "source": "queue-system:domain",
                "target": "queue-system:architecture",
                "origin": location,
            }
        ],
        "registries": [
            {
                "category": "aspect-kind",
                "id": "domain:lifecycle:state",
                "facet_kind": "domain:lifecycle",
                "location": location,
            }
        ]
        + records,
    }
