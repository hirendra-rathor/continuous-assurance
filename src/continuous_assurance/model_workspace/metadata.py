"""Capture lifecycle metadata with one member policy for preparation and readers."""

from pathlib import Path

from ..contract_validation.corpus.context import metadata_members, read_system_context
from ..repository_files import InputError
from ..source_layouts.versions import CURRENT_LIFECYCLE_LAYOUT, LIFECYCLE_LAYOUTS
from ..source_models import CapturedFile, FileSelection
from .scope import named_scope
from ..yaml_loader import load_yaml_bytes, YamlLoadError


def metadata_file(reader, relative, *, default=None):
    """Read a regular metadata member, or supply bytes for a missing setup member."""
    try:
        target = reader.root
        for part in Path(relative).parts:
            target /= part
            if target.is_symlink():
                raise InputError("lifecycle.metadata-symlink",
                                 f"Lifecycle metadata cannot follow a symlink at {target}. Use regular members inside model/.")
        source = FileSelection(reader.identity, relative)
        try:
            target.stat()
        except FileNotFoundError:
            return CapturedFile(source, default) if default is not None else None
        _, raw, links = reader.read(relative)
        if links:
            raise InputError("lifecycle.metadata-symlink", f"Lifecycle metadata cannot follow a symlink at {relative}.")
        return CapturedFile(source, raw)
    except (InputError, OSError) as exc:
        if isinstance(exc, InputError) and exc.code == "lifecycle.metadata-symlink":
            raise
        raise InputError("lifecycle.invalid-metadata", f"Cannot read {relative}: {exc}") from exc


def load_lifecycle_metadata(reader, tooling, *, defaults=None):
    """Validate context, required source binding and optional evidence as one set."""
    defaults = defaults or {}
    relative = "model/corpus-context.yaml"
    entry = metadata_file(reader, relative, default=defaults.get(relative))
    if entry is None:
        raise InputError("lifecycle.invalid-metadata", f"Missing lifecycle metadata: {relative}.")
    try:
        context = load_yaml_bytes(entry.content)
    except YamlLoadError as exc:
        raise InputError("lifecycle.invalid-metadata", f"Cannot read {relative}: {exc}") from exc
    if not isinstance(context, dict):
        raise InputError("lifecycle.invalid-metadata", f"Expected a mapping in {relative}.")
    if context.get("layout_version") not in LIFECYCLE_LAYOUTS:
        raise InputError("lifecycle.update-required",
                         f"This workflow requires Corpus Layout {CURRENT_LIFECYCLE_LAYOUT}. Rebuild explicitly with the installed modeler; existing content is preserved.")
    members = {}
    for name, member in metadata_members(entry.source, context).items():
        captured = metadata_file(reader, member.path, default=defaults.get(member.path))
        if captured is None:
            if name == "source-references":
                continue
            raise InputError("lifecycle.invalid-metadata", f"Missing lifecycle metadata: {member.path}.")
        members[member] = captured
    context, _, errors = read_system_context(Path(tooling), entry, members)
    if errors:
        raise InputError("lifecycle.invalid-metadata", "; ".join(error["message"] for error in errors))
    scope = context["source_binding"]["scope"]
    if isinstance(scope, dict):
        context["source_binding"]["scope"] = named_scope(scope, tooling)
    return context


def check_source_identity(source, context):
    """Reject a comparable repository mismatch, independently of the selected branch."""
    from .checkout import git
    from .source_revision import canonical_repository_url

    bound = context["source_binding"]["repository"]
    declared = next(item for item in context["repository"] if item["id"] == bound)
    expected = canonical_repository_url(declared.get("url"))
    if expected:
        remotes = git(source, "remote", "-v").decode().splitlines()
        actual = {url for line in remotes if len(line.split()) >= 2
                  if (url := canonical_repository_url(line.split()[1]))}
        if actual and expected not in actual:
            raise InputError("corpus.workspace-repository-mismatch", "The model declares a different source repository.")
