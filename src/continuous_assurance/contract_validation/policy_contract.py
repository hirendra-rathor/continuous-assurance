"""Qualify captured policy bindings independently of package or engine callers.

Modules form a shared compilation closure. Each manifest entry owns its native
requirements, prerequisite codes and diagnostic pointer within that closure.
"""

from dataclasses import dataclass
import json
import re

from ..diagnostics import diagnostic
from ..source_models import CapturedFile, FileSelection
from .schemas import schema_validator, validate_payload


@dataclass(frozen=True)
class PolicyBinding:
    entrypoint: str
    source: FileSelection
    prerequisite_codes: tuple[str, ...] = ()
    requires_checks: tuple[str, ...] = ()
    pointer: str = ""


@dataclass(frozen=True)
class PolicyBundle:
    owner: str
    version: str
    phase: str
    modules: tuple[CapturedFile, ...]
    bindings: tuple[PolicyBinding, ...]
    origin: FileSelection | None = None


def diagnostic_literals(modules) -> set[str]:
    """Inventory owned-code candidates in Rego literals, excluding comments."""
    codes = set()
    for module in modules:
        for token in re.findall(r'#[^\n]*|"(?:[^"\\]|\\.)*"|`[^`]*`',
                                module.content.decode("utf-8", errors="replace")):
            if token.startswith("#"):
                continue
            try:
                value = token[1:-1] if token.startswith("`") else json.loads(token)
            except ValueError:
                continue
            if re.fullmatch(r"[a-z][a-z0-9-]*\.[a-z][a-z0-9-]*", value):
                codes.add(value)
    return codes


def binding_diagnostic(bundle, code, message, *, binding=None, field=None):
    pointer = binding.pointer if binding is not None else ""
    if field and pointer:
        pointer += "/" + field
    return diagnostic(
        code, message, pointer=pointer,
        location={**bundle.origin.binding(),
                  "span": {"start": {"line": 1, "column": 1},
                           "end": {"line": 1, "column": 1}}}
        if bundle.origin is not None else None,
    )


def entrypoint_is_valid(entrypoint):
    """Accept only fully qualified data decisions, never arbitrary OPA queries."""
    return re.fullmatch(r"data(?:\.[A-Za-z_][A-Za-z0-9_]*)+", entrypoint) is not None


def qualify_bindings(repository, bundle, *, code="corpus.policy-binding-invalid"):
    """Return usable bindings, located faults and blocked entrypoints.

    Unusable bundle identity or ambiguous modules stop the closure. Metadata faults
    block their decision, including other bindings naming that same entrypoint;
    distinct decisions retain the same captured modules.
    """
    assets = {item.source for item in bundle.modules}
    if (not re.fullmatch(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*", bundle.owner)
        or validate_payload(repository, "corpus-common", bundle.version,
                            definition="text" if bundle.owner == "corpus" else "version")
        or len(assets) != len(bundle.modules)):
        return (), [binding_diagnostic(
            bundle, code, "A policy bundle requires a valid release and owner and unique captured modules."
        )], tuple(sorted({b.entrypoint for b in bundle.bindings})) or ("bundle",)
    native = schema_validator(repository, "policy-suite", definition="nativeCheckName")
    literals = diagnostic_literals(bundle.modules)
    accepted, errors, blocked = [], [], []
    for binding in bundle.bindings:
        faults = []
        if binding.source not in assets:
            faults.append(("path", "The policy module must be present in the captured closure."))
        if not entrypoint_is_valid(binding.entrypoint):
            faults.append(("entrypoint", "The policy entrypoint must be a fully qualified data decision."))
        if (not set(binding.prerequisite_codes) <= literals
            or any(not name.startswith(bundle.owner + ".") for name in binding.prerequisite_codes)):
            faults.append(("prerequisite_codes", "Prerequisite codes must be owned diagnostic literals in the captured modules."))
        if binding.requires_checks and (bundle.phase != "graph"
            or any(not native.is_valid(name) for name in binding.requires_checks)):
            faults.append(("requires_checks", "Required checks must name native checks in this phase."))
        if faults:
            blocked.append(binding.entrypoint)
            errors.extend(binding_diagnostic(bundle, code, message, binding=binding, field=field)
                          for field, message in faults)
        else:
            accepted.append(binding)
    blocked = set(blocked)
    return tuple(b for b in accepted if b.entrypoint not in blocked), errors, tuple(sorted(blocked))
