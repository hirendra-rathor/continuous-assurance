"""Capture a manifest-bound policy phase for the supplied-facts convenience API.

The integrity engine instead supplies already captured bundles to policy_runtime.
"""

from .policy_process import policy_execution_scope
from pathlib import Path

from ..source_models import CapturedFile, FileSelection
from ..diagnostics import diagnostic
from ..repository_files import TOOLING_REPOSITORY
from .policy_runtime import PolicyBinding, PolicyBundle, evaluate_bundle
from .repository.policy_bindings import shared_policy_modules
from .schemas import payload_validation_scope, validate_payload
from continuous_assurance.yaml_loader import YamlLoadError, load_yaml


@payload_validation_scope()
@policy_execution_scope()
def evaluate_policies(
    repository: Path, package: Path, phase: str, payload: dict
) -> list[dict]:
    """Capture this phase once and return ordered diagnostics for existing callers."""
    if phase not in {"source", "graph"}:
        raise ValueError("Policy phase must be source or graph.")
    errors = validate_payload(repository, f"{phase}-facts", payload)
    if errors:
        return errors
    root = package.resolve()
    tooling_root = repository.resolve()
    try:
        manifest_path = root / "manifest.yaml"
        if not manifest_path.resolve().is_relative_to(root):
            return [
                diagnostic(
                    "corpus.member-outside-package",
                    "The manifest resolves outside its package.",
                )
            ]
        manifest = load_yaml(manifest_path)
    except (OSError, ValueError, YamlLoadError) as exc:
        return [
            diagnostic(
                "corpus.manifest-unreadable", f"Cannot read the policy manifest: {exc}"
            )
        ]
    errors = validate_payload(repository, "semantic-area", manifest)
    if errors:
        return errors
    selected = [(index, item) for index, item in enumerate(manifest["policies"]) if item["phase"] == phase]
    if not selected:
        return []
    modules, bindings = {}, []
    try:
        for path in shared_policy_modules(tooling_root):
            source = FileSelection(
                TOOLING_REPOSITORY, path.relative_to(tooling_root).as_posix()
            )
            modules[source] = CapturedFile(
                source, path.read_bytes(), frozenset({"policies"})
            )
        for index, item in selected:
            path = (root / item["path"]).resolve()
            if not path.is_relative_to(root):
                return [
                    diagnostic(
                        "corpus.member-outside-package",
                        f"Policy resolves outside its package: {item['path']}",
                    )
                ]
            # External package keys identify captured modules only; this API has
            # no repository binding with which to publish their source locations.
            source = (
                FileSelection(
                    TOOLING_REPOSITORY, path.relative_to(tooling_root).as_posix()
                )
                if path.is_relative_to(tooling_root)
                else FileSelection("repo:area", path.relative_to(root).as_posix())
            )
            if source not in modules:
                modules[source] = CapturedFile(
                    source, path.read_bytes(), frozenset({"policies"})
                )
            bindings.append(PolicyBinding(item["entrypoint"], source,
                                          tuple(item.get("prerequisite_codes", ())),
                                          tuple(item.get("requires_checks", ())), f"/policies/{index}"))
    except OSError as exc:
        return [
            diagnostic(
                "corpus.member-unreadable", f"Cannot capture a bound policy: {exc}"
            )
        ]
    bundle = PolicyBundle(
        manifest["id"].removeprefix("area:"),
        manifest["version"],
        phase,
        tuple(modules.values()),
        tuple(bindings),
        origin=(
            FileSelection(
                TOOLING_REPOSITORY,
                manifest_path.resolve().relative_to(tooling_root).as_posix(),
            )
            if manifest_path.resolve().is_relative_to(tooling_root)
            else None
        ),
    )
    return list(evaluate_bundle(repository, bundle, payload).diagnostics)
