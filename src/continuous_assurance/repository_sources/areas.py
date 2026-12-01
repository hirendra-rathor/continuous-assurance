"""Capture declared Semantic Area releases and check their dependencies.

This is source acquisition; interpreting model and profile content belongs to
semantic_areas. Independent input failures are aggregated with usable captures.
"""

from collections import Counter
from pathlib import Path, PurePosixPath

from continuous_assurance.yaml_loader import YamlLoadError, load_yaml_bytes
from ..contract_validation.repository.semantic_area import manifest_members
from ..contract_validation.schemas import validate_payload
from ..diagnostics import diagnostic, ordered_diagnostics
from ..repository_files import LocalFiles, AREA_REPOSITORY, InputError, ToolingConfigurationError
from ..source_capture import SourceCapture
from ..source_models import FileSelection, CapturedFile
from ..source_layouts import select_layout, LayoutSelectionError, LayoutDefinitionError, inspect_source_tree, classify_path
from ..source_layouts.results import located_diagnostics, selection_diagnostic
from .models import ResolvedArea, LoadedAreaSources, area_layout_conflict


def _accepts(version: str, constraint: str) -> bool:
    def parts(value: str) -> tuple[int, ...]:
        return tuple(int(part) for part in value.split("."))

    if not constraint.startswith(">="):
        return version == constraint
    lower, upper = constraint.split()
    return parts(lower[2:]) <= parts(version) < parts(upper[1:])


def _release_dependencies(manifests: dict[str, dict]) -> list[dict]:
    errors = []
    edges: dict[str, set[str]] = {identity: set() for identity in manifests}
    for identity, manifest in sorted(manifests.items()):
        seen = set()
        for dependency in manifest["dependencies"]:
            target = dependency["target"]
            if (
                target in seen
                or target == identity
                or target not in manifests
                or not _accepts(manifests[target]["version"], dependency["accepts"])
            ):
                errors.append(
                    diagnostic(
                        "corpus.area-selection-invalid",
                        f"Area {identity} requires one available {target} release satisfying {dependency['accepts']}.",
                        subject=identity,
                    )
                )
            elif target in edges:
                edges[identity].add(target)
            seen.add(target)
    # Iteratively remove leaves. Remaining vertices have a cyclic prerequisite.
    pending = {identity: set(targets) for identity, targets in edges.items()}
    while pending:
        leaves = {identity for identity, targets in pending.items() if not targets}
        if not leaves:
            errors.extend(
                diagnostic(
                    "corpus.area-selection-invalid",
                    "Selected Semantic Area dependencies contain a cycle: "
                    + ", ".join(sorted(pending))
                    + ".",
                    subject=identity,
                )
                for identity in sorted(pending)
            )
            break
        pending = {
            identity: targets - leaves
            for identity, targets in pending.items()
            if identity not in leaves
        }
    return errors


def _location(source):
    return {**source.binding(), "span": {
        "start": {"line": 1, "column": 1}, "end": {"line": 1, "column": 1},
    }}


def capture_areas(area_root, *, tooling_root, capture):
    """Discover all packages in one local set and aggregate independent faults.

    A root that cannot be listed stops discovery. An unusable manifest stops
    that package before member reads; other packages remain available. Root
    files and hidden directories are not packages. Directory aliases are
    rejected so one package cannot enter the set through multiple paths.
    """
    # The definition service uses this loader, so import its contract after
    # repository_sources has initialized.
    from ..semantic_areas.model_layout import area_layout

    errors, candidates, releases = [], [], []
    capture_error_count = len(capture.diagnostics)
    try:
        reader = LocalFiles(AREA_REPOSITORY, area_root, budget=capture.budget)
        capture.readers[AREA_REPOSITORY] = reader
        names = reader.directory_entries(".")
    except (InputError, OSError, RuntimeError) as exc:
        return (), [diagnostic(getattr(exc, "code", "corpus.source-unavailable"),
            f"Cannot discover the Semantic Area directory: {exc}")]
    for name in names:
        if name.startswith("."):
            continue
        source = FileSelection(AREA_REPOSITORY, f"{name}/manifest.yaml")
        try:
            _, kind, linked = reader.entry_info(name)
            if kind != "directory":
                continue
            if linked:
                raise InputError("corpus.area-selection-invalid",
                                 "An area package directory must not be a symlink.")
        except (InputError, OSError, RuntimeError) as exc:
            errors.append(diagnostic(getattr(exc, "code", "corpus.source-unavailable"),
                                     str(exc), location=_location(source)))
            continue
        resolved = capture.capture(source, "manifest", package=name)
        if resolved is None:
            continue
        content = capture.captures[resolved][0]
        try:
            manifest = load_yaml_bytes(content)
        except (YamlLoadError, ValueError, TypeError, RecursionError) as exc:
            errors.append(diagnostic("corpus.manifest-unreadable",
                f"Cannot decode {resolved.repository}:{resolved.path}: {str(exc)[:512]}",
                location=_location(resolved)))
            continue
        identity = manifest.get("id") if isinstance(manifest, dict) else None
        subject = identity if isinstance(identity, str) else None
        invalid = validate_payload(tooling_root, "semantic-area", manifest)
        if invalid:
            errors.extend({**error, "location": _location(resolved),
                           **({"subject": subject} if subject else {})} for error in invalid)
            continue
        try:
            layout = area_layout(select_layout(tooling_root, CapturedFile(resolved, content)))
        except LayoutSelectionError as exc:
            errors.append({**selection_diagnostic(exc, "corpus.area-selection-invalid"),
                           "subject": identity})
            continue
        except LayoutDefinitionError as exc:
            raise ToolingConfigurationError(str(exc)) from exc
        candidates.append((resolved, manifest, layout))
    if not candidates and not errors and len(capture.diagnostics) == capture_error_count:
        errors.append(diagnostic("corpus.area-selection-invalid",
                                 "The supplied directory contains no Semantic Area packages."))
    conflict = area_layout_conflict(layout["version"] for _, _, layout in candidates)
    if conflict:
        errors.append(conflict)
    counts = Counter(manifest["id"] for _, manifest, _ in candidates)
    manifests = {}
    for resolved, manifest, layout in candidates:
        identity = manifest["id"]
        if counts[identity] != 1:
            errors.append(diagnostic("corpus.area-selection-invalid",
                f"The supplied set contains more than one manifest for {identity}.",
                subject=identity, location=_location(resolved)))
            continue
        manifests[identity] = manifest
        if conflict:
            continue  # Manifest dependencies can still be checked without reading members.
        package = str(PurePosixPath(resolved.path).parent)
        inventory = inspect_source_tree(layout, reader, package)
        errors.extend({**error, "subject": identity} for error in located_diagnostics(
            inventory, resolved.repository, "corpus.area-selection-invalid", fallback_path=resolved.path))
        members: set[FileSelection] = set()
        model_source = None
        member_bindings = []
        for role, binding, pointer in manifest_members(manifest):
            path = binding["path"]
            if role == "shared_profile":
                # The shared declaration must be the named file at the set root.
                source_path, boundary = path, path
            else:
                entry = classify_path(layout, path)
                expected = {"model": "semantic-model", "profile": "profile-bindings",
                            "templates": "facet-template", "policies": "rego-module", "policy_tests": "rego-module"}[role]
                if entry is None or entry["role"] != expected:
                    errors.append(diagnostic("corpus.area-selection-invalid",
                        f"Manifest member {path} must have layout role {expected}.",
                        pointer=pointer, location=_location(resolved), subject=identity))
                    continue
                source_path, boundary = str(PurePosixPath(package) / path), package
            first_error = len(capture.diagnostics)
            member = capture.capture(FileSelection(resolved.repository, source_path), role, package=boundary)
            for error in capture.diagnostics[first_error:]:
                error["subject"] = identity
            if member is None:
                continue
            if member in members:
                errors.append(diagnostic("corpus.member-duplicate",
                    f"Area {identity} binds {member.path} more than once.",
                    pointer=pointer, subject=identity))
            members.add(member)
            member_bindings.append((binding["path"], member))
            if role == "model":
                model_source = member
        releases.append(ResolvedArea(identity, manifest["version"], resolved, manifest,
                                     model_source, tuple(member_bindings), layout))
    errors.extend(_release_dependencies(manifests))
    return tuple(sorted(releases, key=lambda area: area.id)), ordered_diagnostics(errors)


def load_areas(area_root: Path, *, tooling_root: Path) -> LoadedAreaSources:
    """Capture one local Semantic Area set independently of the schema resources."""
    capture = SourceCapture({})
    areas, errors = capture_areas(area_root, tooling_root=tooling_root, capture=capture)
    return LoadedAreaSources(areas, capture.files,
                             tuple(ordered_diagnostics([*capture.diagnostics, *errors])))
