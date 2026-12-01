"""Validate the files bound by one Semantic Area manifest.

This validates a package on disk. Resolving dependencies across repositories
and capturing a computation's selected inputs belong to the corpus loader.
"""

from __future__ import annotations

from ..policy_process import policy_execution_scope

from dataclasses import dataclass
from pathlib import Path

from continuous_assurance.yaml_loader import YamlLoadError, load_yaml

from ..schemas import diagnostic, validate_payload
from .policy_bindings import shared_policy_modules, validate_policy_bindings


def manifest_members(manifest: dict):
    """Yield the role, file binding, and pointer from a schema-valid manifest."""
    for role in ("model", "profile"):
        yield role, manifest[role], f"/{role}"
    if "shared_profile" in manifest:
        yield "shared_profile", manifest["shared_profile"], "/shared_profile"
    for role in ("templates", "policies", "policy_tests"):
        for index, binding in enumerate(manifest[role]):
            yield role, binding, f"/{role}/{index}"


def _version(value: str) -> tuple[int, ...]:
    return tuple(int(part) for part in value.split("."))


@dataclass(frozen=True)
class AreaInspection:
    manifest: dict | None
    diagnostics: tuple[dict, ...]
    unusable_bindings: frozenset[str] = frozenset()


@policy_execution_scope()
def validate_semantic_area(repository: Path, package: Path) -> list[dict]:
    """Validate a package's manifest, members, dependencies and policies."""
    return list(inspect_semantic_area(repository, package).diagnostics)


@policy_execution_scope()
def inspect_semantic_area(repository: Path, package: Path) -> AreaInspection:
    """Retain usable manifest prerequisites alongside independent binding faults."""
    try:
        root = package.resolve()
        manifest_path = root / "manifest.yaml"
        if not manifest_path.resolve().is_relative_to(root):
            return AreaInspection(None, (diagnostic(
                "corpus.member-outside-package", "manifest.yaml resolves outside the package"
            ),))
        manifest = load_yaml(manifest_path)
    except (OSError, YamlLoadError, ValueError, TypeError, RecursionError, RuntimeError) as exc:
        return AreaInspection(None, (diagnostic(
            "corpus.manifest-unreadable", f"Cannot read manifest.yaml: {exc}"
        ),))

    errors = validate_payload(repository, "semantic-area", manifest)
    if errors:
        return AreaInspection(None, tuple(errors))

    declared: set[str] = set()
    physical: set[Path] = set()
    for role, binding, pointer in manifest_members(manifest):
        path = binding["path"]
        if path in declared:
            errors.append(
                diagnostic(
                    "corpus.member-duplicate",
                    f"Member is declared more than once: {path}",
                    pointer=pointer,
                )
            )
            continue
        declared.add(path)
        try:
            member = (root.parent if role == "shared_profile" else root) / path
            resolved = member.resolve()
            boundary = member if role == "shared_profile" else root
            if not resolved.is_relative_to(boundary):
                errors.append(
                    diagnostic(
                        "corpus.member-outside-package",
                        f"Member resolves outside the package: {path}",
                        pointer=pointer,
                    )
                )
                continue
            if resolved in physical:
                errors.append(
                    diagnostic(
                        "corpus.member-duplicate",
                        f"Member aliases another declared file: {path}",
                        pointer=pointer,
                    )
                )
                continue
            physical.add(resolved)
            resolved.read_bytes()
        except (OSError, RuntimeError) as exc:
            errors.append(
                diagnostic(
                    "corpus.member-unreadable",
                    f"Cannot read {path}: {exc}",
                    pointer=pointer,
                )
            )
            continue

    for directory in ("representation-profile", "validation-policy"):
        try:
            if not (root / directory).resolve().is_relative_to(root):
                # Member checks already report the escape. Do not inventory
                # files through a directory that points outside the package.
                continue
            for path in sorted((root / directory).rglob("*")):
                if path.is_file() or path.is_symlink():
                    relative = path.relative_to(root).as_posix()
                    if relative not in declared:
                        errors.append(
                            diagnostic(
                                "corpus.member-unlisted",
                                f"Member is not declared: {relative}",
                            )
                        )
        except (OSError, RuntimeError) as exc:
            errors.append(
                diagnostic(
                    "corpus.member-unreadable", f"Cannot inventory {directory}: {exc}"
                )
            )

    dependencies: set[str] = set()
    for index, dependency in enumerate(manifest["dependencies"]):
        target = dependency["target"]
        accepts = dependency["accepts"]
        invalid_interval = False
        if accepts.startswith(">="):
            lower, upper = accepts.split(" ")
            invalid_interval = _version(lower[2:]) >= _version(upper[1:])
        if target == manifest["id"] or target in dependencies or invalid_interval:
            errors.append(
                diagnostic(
                    "corpus.dependency-invalid",
                    f"Invalid dependency on {target}: {accepts}",
                    pointer=f"/dependencies/{index}",
                )
            )
        dependencies.add(target)

    for phase in ("source", "graph"):
        bindings = [
            (index, item)
            for index, item in enumerate(manifest["policies"])
            if item["phase"] == phase
        ]
        if not bindings:
            continue
        pointers = {f"/policies/{index}" for index, _ in bindings}
        if any(error["pointer"] in pointers for error in errors):
            # A missing or aliased phase module makes compilation
            # unusable. Checks for other phases and non-policy files continue.
            continue
        errors.extend(
            validate_policy_bindings(
                root, bindings, repository=repository, owner=manifest["id"].removeprefix("area:"),
                version=manifest["version"], phase=phase, libraries=shared_policy_modules(repository)
            )
        )

    unusable = frozenset(error["pointer"] for error in errors
                         if error["code"] in {"corpus.member-unreadable", "corpus.member-duplicate", "corpus.member-outside-package"}
                         and error["pointer"])
    return AreaInspection(manifest, tuple(sorted(
        errors, key=lambda item: (item["code"], item["pointer"], item["message"])
    )), unusable)
