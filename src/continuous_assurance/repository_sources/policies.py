"""Capture the tooling's shared policy suite and explicitly declared modules.

The loader supplies its containment-checked capture operation. This module
follows bindings, preserving usable members after independent capture failures.
"""

from pathlib import PurePosixPath

from ..contract_validation.schemas import validate_payload
from ..diagnostics import diagnostic
from ..repository_files import TOOLING_REPOSITORY
from continuous_assurance.yaml_loader import YamlLoadError, load_yaml_bytes
from ..source_models import FileSelection
from .models import ResolvedPolicySuite

POLICY_ROOT = "contracts/continuous-assurance/validation-policy"
POLICY_MANIFEST = f"{POLICY_ROOT}/manifest.yaml"


def capture_policy_suite(tooling_root, capture, captures):
    binding = capture(
        FileSelection(TOOLING_REPOSITORY, POLICY_MANIFEST),
        "policy-suite",
        package=POLICY_ROOT,
    )
    if binding is None:
        return None, []
    location = {
        **binding.binding(),
        "span": {
            "start": {"line": 1, "column": 1},
            "end": {"line": 1, "column": 1},
        },
    }
    try:
        definition = load_yaml_bytes(captures[binding][0])
    except (ValueError, TypeError, RecursionError, YamlLoadError) as exc:
        return None, [
            diagnostic(
                "corpus.policy-selection-invalid",
                f"Cannot decode the shared policy suite: {exc}",
                location=location,
            )
        ]
    errors = validate_payload(tooling_root, "policy-suite", definition)
    if errors:
        return None, [{**error, "location": location} for error in errors]
    members = set(definition["libraries"])
    for check in definition["checks"]:
        members.update([check["path"], *check["dependencies"]])
    resolved = []
    for member in sorted(members):
        source = capture(
            FileSelection(TOOLING_REPOSITORY, str(PurePosixPath(POLICY_ROOT) / member)),
            "policy-support",
            package=POLICY_ROOT,
        )
        if source is not None:
            resolved.append((member, source))
    return ResolvedPolicySuite(binding, definition, tuple(resolved)), []
