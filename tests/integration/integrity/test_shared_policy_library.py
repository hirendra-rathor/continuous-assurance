"""Run colocated shared Rego unit tests in the normal Python checkpoint.

The Rego files under ``contracts/continuous-assurance/validation-policy`` own
rule-level assertions, including assertion-collection behavior and graph scale
cases. This integration runner uses the production process, memory and output
limits, including the maintained 8,192-edge case. OPA's per-test timeout matches
the 30-second process ceiling. Every discovered suite must execute successfully
under the runtime capabilities. These fixtures qualify maintained rule behavior,
not the maximum size of every supported corpus. Production selection uses the
suite's declared libraries, rejects test-module bindings, and reports unusable manifests.
"""

import json
import shutil

import pytest

from tests.contract_test_support import write_manifest
from continuous_assurance.yaml_loader import load_yaml
from continuous_assurance.repository_files import ToolingConfigurationError
from continuous_assurance.contract_validation.policy_capabilities import deterministic_capabilities
from continuous_assurance.contract_validation.policy_executable import opa_executable
from continuous_assurance.contract_validation.policy_process import run_policy

from continuous_assurance.contract_validation.repository.policy_bindings import (
    shared_policy_modules,
)


def test_colocated_rego_suites(repository, tmp_path):
    directory = repository / "contracts/continuous-assurance/validation-policy"
    suites = sorted(directory.rglob("*_test.rego"))
    assert suites, "The shared policy library must have colocated Rego tests."
    opa = opa_executable()
    capabilities = tmp_path / "capabilities.json"
    capabilities.write_text(json.dumps(deterministic_capabilities(opa)), encoding="utf-8")
    result = run_policy(
        [
            opa,
            "test",
            "--format=json",
            "--timeout=30s",
            "--capabilities", str(capabilities),
            *map(str, sorted(p for p in directory.rglob("*.rego") if not p.name.endswith("_test.rego"))),
            *map(str, suites),
        ],
    )
    assert result.returncode == 0, result.stdout + result.stderr
    results = json.loads(result.stdout)
    assert results, "The shared policy suites must execute tests."
    assert all(
        not item.get("skip") and not item.get("fail") and not item.get("error")
        for item in results
    ), results
    executed = {item["location"]["file"] for item in results}
    assert {str(path) for path in suites} <= executed


@pytest.fixture
def policy_suite(repository, tmp_path):
    shutil.copytree(repository / "contracts/continuous-assurance", tmp_path / "contracts/continuous-assurance")
    directory = tmp_path / "contracts/continuous-assurance/validation-policy"
    return tmp_path, directory


def test_production_selection_uses_only_declared_libraries(policy_suite):
    root, directory = policy_suite
    for name in ("rules.rego", "rules_test.rego", "fixtures.json", "other.rego"):
        (directory / name).touch()
    manifest = load_yaml(directory / "manifest.yaml")
    manifest["libraries"] = ["rules.rego"]
    write_manifest(directory, manifest)
    assert shared_policy_modules(root) == [directory / "rules.rego"]


@pytest.mark.parametrize("fault", ["missing", "malformed", "declared-test"])
def test_unusable_library_manifest_is_a_tooling_error(policy_suite, fault):
    root, directory = policy_suite
    path = directory / "manifest.yaml"
    if fault == "missing":
        path.unlink()
    elif fault == "malformed":
        path.write_text("broken: [")
    else:
        manifest = load_yaml(path)
        manifest["libraries"] = ["rules_test.rego"]
        (directory / "rules_test.rego").touch()
        write_manifest(directory, manifest)
    with pytest.raises(ToolingConfigurationError):
        shared_policy_modules(root)
