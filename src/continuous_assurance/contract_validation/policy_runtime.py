"""Evaluate captured Rego modules without acquiring policy or corpus files.

Each bundle fixes its module bytes, owner, release, and entrypoints. Execution
status is separate from semantic findings so failed checks cannot count as done.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
import json
from pathlib import Path

from ..diagnostics import ordered_diagnostics
from ..private_workspace import private_directory
from .policy_process import PolicyResourceError, policy_execution_scope, run_policy
from .policy_executable import PolicyEvaluatorError, opa_executable
from .policy_diagnostics import failure_message
from .policy_capabilities import deterministic_capabilities
from .policy_contract import PolicyBinding as PolicyBinding, PolicyBundle, binding_diagnostic, qualify_bindings
from .schemas import schema_validator, validate_payload


_configured_opa: ContextVar[str | None] = ContextVar("configured_opa", default=None)


@contextmanager
def opa_execution_scope(executable: str):
    """Select an evaluator for this build without changing other callers' environment."""
    token = _configured_opa.set(executable)
    try:
        yield
    finally:
        _configured_opa.reset(token)


@dataclass(frozen=True)
class PolicyEvaluation:
    diagnostics: tuple[dict, ...]
    completed: tuple[str, ...] = ()
    blocked: tuple[str, ...] = ()
    prerequisite_failures: tuple[str, ...] = ()

    @property
    def complete(self) -> bool:
        return not self.blocked


@policy_execution_scope()
def evaluate_bundle(
    repository: Path, bundle: PolicyBundle, payload: dict
) -> PolicyEvaluation:
    """Aggregate entrypoint failures; raise for an unusable OPA environment.

    The repository supplies governing exchange schemas, never policy modules.
    Callers establish that the bundle and facts belong to the same captured run.
    """
    if bundle.phase not in {"source", "graph"}:
        raise ValueError("Policy phase must be source or graph.")
    entrypoints = tuple(sorted({item.entrypoint for item in bundle.bindings}))
    errors = validate_payload(repository, f"{bundle.phase}-facts", payload)
    if errors:
        return PolicyEvaluation(tuple(errors), blocked=entrypoints or ("input",))
    bindings, faults, blocked_bindings = qualify_bindings(repository, bundle)
    errors.extend(faults)
    entrypoints = tuple(sorted({item.entrypoint for item in bindings}))
    if not entrypoints:
        return PolicyEvaluation(tuple(ordered_diagnostics(errors)), blocked=blocked_bindings)
    assets = {item.source: item.content for item in bundle.modules}
    opa = opa_executable(_configured_opa.get())
    capability_data = deterministic_capabilities(opa)
    result_validator = schema_validator(
        repository, "validation-result", definition="diagnostic"
    )
    completed_entries, blocked = [], list(blocked_bindings)
    prerequisite_failures = set()

    def reject(entrypoint, code, message):
        entries = [b for b in bindings if b.entrypoint == entrypoint]
        for binding in entries:
            errors.append(binding_diagnostic(bundle, code, f"{entrypoint}: {message[:400]}", binding=binding))
        blocked.append(entrypoint)

    try:
        with private_directory(prefix="corpus-policy-") as directory:
            capabilities = directory / "capabilities.json"
            capabilities.write_text(json.dumps(capability_data), encoding="utf-8")
            command = [
                opa,
                "eval",
                "--stdin-input",
                "--format=json",
                "--strict-builtin-errors",
                "--capabilities",
                str(capabilities),
            ]
            identities = {str(directory): "<policy-workspace>"}
            for index, (source, content) in enumerate(sorted(assets.items())):
                path = directory / f"module-{index}.rego"
                path.write_bytes(content)
                identities[str(path)] = f"{source.repository}:{source.path}"
                command.extend(["--data", str(path)])
            serialized = json.dumps(payload)
            for entrypoint in entrypoints:
                try:
                    result = run_policy(
                        command + [entrypoint],
                        input=serialized,
                    )
                    response = (
                        json.loads(result.stdout) if not result.returncode else None
                    )
                except PolicyResourceError as exc:
                    reject(entrypoint, "corpus.policy-evaluation-failed", str(exc))
                    continue
                except (ValueError, RecursionError):
                    reject(entrypoint, "corpus.policy-evaluation-failed",
                           "OPA returned malformed JSON.")
                    continue
                if result.returncode:
                    reject(
                        entrypoint,
                        "corpus.policy-evaluation-failed",
                        failure_message(result.stderr, result.stdout, identities),
                    )
                    continue
                value = _decision_value(response)
                if not isinstance(value, list) or any(
                    not result_validator.is_valid(item)
                    or item["owner"] != bundle.owner
                    or not item["code"].startswith(bundle.owner + ".")
                    for item in value
                ):
                    reject(
                        entrypoint,
                        "corpus.policy-result-invalid",
                        f"Return a defined diagnostic set owned by {bundle.owner}.",
                    )
                    continue
                if len(value) != len(
                    {json.dumps(item, sort_keys=True) for item in value}
                ):
                    reject(
                        entrypoint,
                        "corpus.policy-result-invalid",
                        "Returned duplicate diagnostics.",
                    )
                    continue
                errors.extend(value)
                declared = {code for binding in bindings if binding.entrypoint == entrypoint
                            for code in binding.prerequisite_codes}
                prerequisite_failures.update(item["code"] for item in value if item["code"] in declared)
                completed_entries.append(entrypoint)
    except OSError as exc:
        raise PolicyEvaluatorError(f"Cannot execute OPA policies: {exc}") from exc
    return PolicyEvaluation(
        tuple(ordered_diagnostics(errors)), tuple(completed_entries), tuple(sorted(set(blocked))),
        tuple(sorted(prerequisite_failures)),
    )


def _decision_value(response):
    result = response.get("result") if isinstance(response, dict) else None
    if (
        not isinstance(result, list)
        or len(result) != 1
        or not isinstance(result[0], dict)
    ):
        return None
    expressions = result[0].get("expressions")
    if (
        not isinstance(expressions, list)
        or len(expressions) != 1
        or not isinstance(expressions[0], dict)
    ):
        return None
    return expressions[0].get("value")
