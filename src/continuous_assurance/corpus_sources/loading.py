"""Capture selected corpus documents and a supplied local Semantic Area set."""

from __future__ import annotations

from collections import Counter
from pathlib import Path, PurePosixPath

from ..contract_validation.schemas import validate_payload
from ..contract_validation.corpus.context import read_context, context_location
from ..diagnostics import diagnostic, ordered_diagnostics
from ..repository_files import (
    ToolingConfigurationError, ToolingFiles, TOOLING_REPOSITORY, AREA_REPOSITORY,
    UNIVERSAL_REGISTRY_PATH, checked_path,
)
from .git import GitCheckout, InputError, SourceChangedError
from .filesystem import FilesystemSources
from ..repository_sources.policies import capture_policy_suite
from ..repository_sources.areas import capture_areas
from ..repository_sources.modelers import MODELER_REPOSITORY, resolve_modeler
from ..source_capture import SourceCapture
from ..source_models import FileSelection, CapturedFile
from ..source_layouts import select_layout, LayoutSelectionError, LayoutDefinitionError, inspect_source_tree
from ..source_layouts.results import located_diagnostics, selection_diagnostic
from .models import FilesystemRepositorySelection, LoadedSources, SourceSelection
from .metadata import context_record
from ..repository_sources.models import ResolvedArea


def load_sources(selection: SourceSelection, *, tooling_root: Path) -> LoadedSources:
    """Aggregate independent faults for committed or filesystem corpus selections.

    Schemas use the tooling root; areas use the supplied local directory.
    Schemas are reused across captures. Only corpus repositories
    accept a revision selector, which must match checked-out HEAD. Git-backed
    selections require a clean start and retain checkout guards for the caller's
    completion check. SourceChangedError is a fatal consistency failure.
    Filesystem selections require callers to keep corpus files unchanged during
    capture and do not add Git checks.
    Unavailable Git execution raises ToolingConfigurationError. This checks
    release selection and captures bindings; it does not execute
    area policies or qualify the reusable definitions themselves.
    """
    accumulator = SourceCapture({})
    errors = accumulator.diagnostics
    repositories: dict[str, GitCheckout | FilesystemSources] = {}
    captures = accumulator.captures
    releases: list[ResolvedArea] = []
    registries: set[FileSelection] = set()
    registry_bindings: list[tuple[FileSelection, FileSelection]] = []
    systems: set[FileSelection] = set()
    captured_contexts = []
    layouts = {}
    markdown_sources = set()
    policy_suite = None
    modeler = None
    area_root = selection.area_root
    contexts = []

    def result() -> LoadedSources:
        return LoadedSources(
            repositories=tuple(
                sorted(
                    (identity, repo.revision) for identity, repo in repositories.items()
                    if isinstance(repo, GitCheckout)
                )
            ),
            local_repositories=tuple(sorted([
                *[identity for identity, repo in repositories.items()
                  if isinstance(repo, FilesystemSources)],
                *([AREA_REPOSITORY] if AREA_REPOSITORY in accumulator.readers else []),
                *([MODELER_REPOSITORY] if modeler is not None else []),
            ])),
            files=accumulator.files,
            areas=tuple(sorted(releases, key=lambda area: area.id)),
            registries=tuple(sorted(registries)),
            systems=tuple(sorted(systems)),
            contexts=tuple(captured_contexts),
            modeler=({**modeler.reference, "manifest": modeler.manifest.source.binding()}
                     if modeler is not None else None),
            diagnostics=tuple(ordered_diagnostics(errors)),
            registry_bindings=tuple(sorted(set(registry_bindings))),
            layouts=tuple(sorted(layouts.items())),
            markdown_sources=frozenset(markdown_sources),
            policy_suite=policy_suite,
            checkout_guards=tuple(repo.guard for repo in repositories.values() if isinstance(repo, GitCheckout)),
        )

    limit = accumulator.budget.limits.members
    requested = len(selection.systems) + len(selection.registries) + len(selection.supporting)
    too_many = len(selection.repositories) > limit or requested > limit
    if not too_many:
        for item in selection.repositories:
            requested += len(item.files) if item.files is not None else 0
            if requested > limit:
                too_many = True
                break
    if too_many:
        errors.append(diagnostic("corpus.input-limit-exceeded", "Selected repository or member count exceeds the supported limit."))
        return result()
    if not selection.repositories:
        errors.append(
            diagnostic(
                "corpus.input-selection-invalid",
                "Select at least one existing corpus repository or directory.",
            )
        )
        return result()
    tooling_files = ToolingFiles(tooling_root, budget=accumulator.budget)
    identities = Counter(item.id for item in selection.repositories)
    for item in sorted(selection.repositories, key=lambda item: item.id):
        if item.id in {TOOLING_REPOSITORY, AREA_REPOSITORY, MODELER_REPOSITORY}:
            errors.append(
                diagnostic(
                    "corpus.input-selection-invalid",
                    f"Repository identity {item.id} is reserved for tooling or Semantic Area resources.",
                )
            )
            continue
        if identities[item.id] != 1:
            errors.append(
                diagnostic(
                    "corpus.input-selection-invalid",
                    f"Repository identity {item.id!r} is selected more than once.",
                )
            )
            continue
        invalid = validate_payload(
            tooling_root, "corpus-common", item.id, definition="qualifiedId"
        )
        if invalid:
            errors.extend(invalid)
            continue
        try:
            repositories[item.id] = (
                FilesystemSources(item.id, item.root, budget=accumulator.budget)
                if isinstance(item, FilesystemRepositorySelection)
                else GitCheckout(item.id, item.root, item.revision, budget=accumulator.budget)
            )
        except (ToolingConfigurationError, SourceChangedError):
            raise
        except (InputError, OSError, RuntimeError) as exc:
            errors.append(
                diagnostic(
                    getattr(exc, "code", "corpus.repository-unavailable"), str(exc)
                )
            )

    accumulator.readers = {TOOLING_REPOSITORY: tooling_files, **repositories}
    capture = accumulator.capture

    for source in sorted(selection.systems):
        try:
            checked_path(source.path)
        except InputError as exc:
            errors.append(diagnostic(exc.code, str(exc)))
            continue
        context_error = None
        if PurePosixPath(source.path).name != "corpus-context.yaml":
            context_error = "A selected system context must be named corpus-context.yaml."
        elif source in systems:
            context_error = "Select each corpus-context.yaml once."
        if context_error is not None:
            errors.append(
                diagnostic(
                    "corpus.context-invalid",
                    context_error,
                    location={
                        **source.binding(),
                        "span": {
                            "start": {"line": 1, "column": 1},
                            "end": {"line": 1, "column": 1},
                        },
                    },
                )
            )
            continue
        resolved = capture(source, "system-context")
        if resolved is not None:
            if resolved != source:
                errors.append(
                    diagnostic(
                        "corpus.context-invalid",
                        "A selected system context must be a regular file, not a symlink.",
                    )
                )
            else:
                systems.add(resolved)
                entrypoint = CapturedFile(resolved, captures[resolved][0])
                context, marks, invalid = read_context(tooling_root, entrypoint)
                if invalid:
                    errors.extend(invalid)
                    continue
                if any(item["corpus"] == context["corpus"] for item in captured_contexts):
                    errors.append(diagnostic(
                        "corpus.context-invalid",
                        "Each selected corpus identity must own one context and member set.",
                        subject=context["corpus"], pointer="/corpus",
                        location=context_location(resolved, marks, "/corpus"),
                    ))
                captured_contexts.append(context_record(context, resolved))
                try:
                    layouts[resolved] = select_layout(tooling_root, entrypoint)
                    contexts.append(context)
                except LayoutSelectionError as exc:
                    errors.append(selection_diagnostic(exc, "corpus.context-invalid"))
                except LayoutDefinitionError as exc:
                    raise ToolingConfigurationError(str(exc)) from exc

    # One area namespace and one layout govern a combined load. Never combine
    # two package references.
    references = {(c["modeler"]["id"], c["modeler"]["revision"]) if "modeler" in c else None
                  for c in contexts}
    if len(references) > 1 or len({layout["version"] for layout in layouts.values()}) > 1:
        errors.append(diagnostic("corpus.modeler-selection-invalid",
                                 "A combined load requires one Corpus Layout and one modeler reference. Load contexts separately."))
        return result()
    reference = next(iter(references), None)
    if reference is not None or selection.modeler_root is not None:
        package_reference = dict(zip(("id", "revision"), reference, strict=True)) if reference else None
        package_root = selection.modeler_root or tooling_root / "modelers" / reference[0]
        try:
            modeler = resolve_modeler(package_root, tooling_root=tooling_root, reference=package_reference,
                                      require_revision=selection.require_modeler_revision, budget=accumulator.budget)
        except InputError as exc:
            errors.append(diagnostic(exc.code, str(exc)))
            return result()
        captured = modeler.manifest
        captures[captured.source] = (captured.content, set(captured.roles))
        area_root = modeler.area_root

    for item in sorted(selection.repositories, key=lambda item: item.id):
        repo = repositories.get(item.id)
        if repo is None:
            continue
        roots = [
            PurePosixPath(source.path).parent
            for source in layouts
            if source.repository == item.id
        ]
        if selection.systems and not any(source.repository == item.id for source in selection.systems):
            errors.append(
                diagnostic(
                    "corpus.context-invalid",
                    f"Selected repository {item.id} has no usable system root binding.",
                )
            )
        members = {}
        if selection.systems:
            for source, layout in layouts.items():
                if source.repository != item.id:
                    continue
                inventory = inspect_source_tree(layout, repo, str(PurePosixPath(source.path).parent))
                errors.extend(located_diagnostics(inventory, item.id, "corpus.input-selection-invalid", fallback_path=source.path))
                for entry in inventory["entries"]:
                    if entry.get("role") in {"model-source", "source-references"}:
                        capture(FileSelection(item.id, entry["path"]), entry["role"])
                members.update((entry["path"], entry) for entry in inventory["entries"]
                               if entry.get("content", {}).get("format") == "markdown")
            paths = sorted(members) if item.files is None else sorted(item.files)
            if not roots:
                continue
        elif item.files is None:
            paths, faults = repo.markdown_paths((PurePosixPath("."),))
            errors.extend(faults)
        else:
            paths = sorted(item.files)
        seen: dict[FileSelection, str] = {}
        for path in paths:
            if item.files is not None and selection.systems:
                try:
                    checked_path(path)
                except InputError as exc:
                    errors.append(diagnostic(exc.code, str(exc)))
                    continue
                try:
                    repo.entry_info(path)
                except (InputError, OSError, RuntimeError) as exc:
                    errors.append(diagnostic(getattr(exc, "code", "corpus.source-unavailable"), str(exc),
                        location={"repository": item.id, "path": path,
                                  "span": {"start": {"line": 1, "column": 1}, "end": {"line": 1, "column": 1}}}))
                    continue
            if selection.systems and path not in members:
                errors.append(diagnostic("corpus.input-selection-invalid",
                    f"Corpus source {item.id}:{path} is not a member of its selected layout."))
                continue
            if not selection.systems and not path.endswith(".md"):
                errors.append(
                    diagnostic(
                        "corpus.input-selection-invalid",
                        f"Corpus source {item.id}:{path} must select a Markdown (.md) file.",
                    )
                )
                continue
            resolved = capture(FileSelection(item.id, path), "corpus")
            if resolved is None:
                continue
            if path in members:
                markdown_sources.add(resolved)
            if item.files is not None and resolved in seen:
                errors.append(
                    diagnostic(
                        "corpus.input-selection-invalid",
                        f"Corpus selection {item.id}:{path} resolves to "
                        f"{resolved.repository}:{resolved.path}, already selected "
                        f"by {item.id}:{seen[resolved]}.",
                    )
                )
            seen.setdefault(resolved, path)

    if area_root is not None:
        releases, faults = capture_areas(area_root, tooling_root=tooling_root,
                                        capture=accumulator)
        errors.extend(faults)
    registries.update(area.model for area in releases if area.model is not None)
    if selection.include_integrity_policies:
        policy_suite, faults = capture_policy_suite(tooling_root, capture, captures)
        errors.extend(faults)
    for source in sorted(selection.registries):
        if modeler is not None:
            if source != FileSelection(TOOLING_REPOSITORY, UNIVERSAL_REGISTRY_PATH) and source not in registries:
                errors.append(diagnostic("corpus.modeler-selection-invalid",
                                         "Additional registries must belong to the selected modeler area set."))
                continue
        resolved = capture(source, "registry")
        if resolved is not None:
            registries.add(resolved)
            registry_bindings.append((source, resolved))
    for source in sorted(set(selection.supporting)):
        capture(source, "supporting")
    if not errors and not any("corpus" in roles for _, roles in captures.values()):
        errors.append(
            diagnostic(
                "corpus.input-selection-invalid",
                "The selected scope contains no readable corpus Markdown files.",
            )
        )
    return result()
