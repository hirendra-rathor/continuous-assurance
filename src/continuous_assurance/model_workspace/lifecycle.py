"""Prepare lifecycle metadata from explicit identities and local Git context."""

from contextlib import ExitStack
import os

import yaml

from continuous_assurance.contract_validation.schema_uris import schema_id
from continuous_assurance.yaml_loader import load_yaml_bytes, YamlLoadError
from ..contract_validation.schemas import validate_payload
from ..source_layouts.versions import CURRENT_LIFECYCLE_LAYOUT, LIFECYCLE_LAYOUTS
from ..file_boundary import descend, ensure_child_directory, entry_stat, open_directory, owned
from ..repository_files import InputError, LocalFiles, scan_directory
from .scope import areas, check_committed_locations, extend, named_scope, roots
from .paths import write_context, _write_failure, reject_nested_models
from .metadata import check_source_identity, metadata_file, load_lifecycle_metadata
from .checkout import admit_source, observe_checkout
from .source_revision import _git, canonical_repository_url


def prepare(source, scope, root, package, *, tooling, corpus_id, namespace, system_id, repository_id,
            system_title=None, repository_title=None, repository_url=None, branch=None, checkout=None, accept_dirty=False, git_clone=False):
    root_identity = root.stat(follow_symlinks=False)
    metadata = root / "model"
    if metadata.exists() and not metadata.is_dir():
        raise InputError("corpus.workspace-root-unavailable", "Preserve and correct the non-directory model entry before preparation.")
    reject_nested_models(root)
    reader = LocalFiles(repository_id, root)
    context_path, source_path = metadata / "corpus-context.yaml", metadata / "source.yaml"
    def existing_metadata(path):
        try:
            entry = metadata_file(reader, path.relative_to(root).as_posix())
            return (True, load_yaml_bytes(entry.content)) if entry is not None else (False, None)
        except InputError as exc:
            if exc.code == "lifecycle.metadata-symlink":
                raise
            raise InputError("corpus.workspace-context-invalid", str(exc)) from exc
        except (OSError, YamlLoadError) as exc:
            raise InputError("corpus.workspace-context-invalid", f"Cannot read {path.name}: {exc}") from exc
    has_context, existing = existing_metadata(context_path)
    if (isinstance(existing, dict) and isinstance(existing.get("layout_version"), str)
            and existing["layout_version"] not in LIFECYCLE_LAYOUTS):
        raise InputError("lifecycle.update-required", "Existing content uses another layout. Explicitly rebuild the model with the installed modeler; preparation does not migrate or discard it.")
    has_source, binding = existing_metadata(source_path)
    # Validate existing members before reading binding fields. Malformed metadata
    # must produce an actionable diagnostic without creating replacement files.
    for name, value, present, schema in (("context", existing, has_context, "corpus-context"),
                                        ("source", binding, has_source, "model-source")):
        if present:
            failures = validate_payload(tooling, schema, value)
            if failures:
                raise InputError("corpus.workspace-context-invalid", f"Invalid {name}: {failures}")
    layout_version = CURRENT_LIFECYCLE_LAYOUT if existing is None else existing.get("layout_version")
    if layout_version is None:
        raise InputError("lifecycle.update-required",
                         "The existing model context has no Corpus Layout version. Rebuild explicitly with the installed modeler.")
    # Existing source declarations preserve their established branch and target.
    # Preparation never relabels a model merely because the checkout moved.
    if binding:
        origin = binding["binding"].get("construction_source")
        branch = branch or binding["binding"].get("branch")
    else:
        origin = admit_source(checkout if checkout is not None else observe_checkout(source), accept_dirty=accept_dirty)
        if branch and origin["kind"] == "git" and branch != origin["branch"]:
            raise InputError("corpus.workspace-identity-mismatch", "The requested branch differs from the selected checkout.")
        branch = origin.get("branch")
        if isinstance(scope, dict) and origin["kind"] == "git" and origin.get("commit") and not origin["dirty"]:
            check_committed_locations(source, roots(scope), origin["commit"])
    if repository_url is None and not binding and origin["kind"] == "git":
        try:
            remote = _git(source, "remote", "get-url", "origin").decode().strip()
            repository_url = canonical_repository_url(remote)
        except InputError:
            pass  # A Repository without an available remote retains its name.
    if repository_url is not None:
        repository_url = canonical_repository_url(repository_url) or repository_url
    repository = {"id": repository_id, "name": source.name, "title": repository_title or source.name}
    if repository_url:
        repository["url"] = repository_url
    expected_source = {"schema": schema_id("model-source"), "repository": [repository],
                       "binding": {"repository": repository_id, "scope": scope,
                                   **({"branch": branch} if branch else {}),
                                   **({"target_commit": binding["binding"]["target_commit"]}
                                      if binding and "target_commit" in binding["binding"] else {}),
                                   **({"construction_source": origin} if origin else {})}}
    expected_context = {"schema": schema_id("corpus-context"), "layout_version": layout_version, "corpus": corpus_id,
        "namespace": namespace, "system": system_id, "modeler": package.reference,
        "modeled_system": [{"id": system_id, "title": system_title or system_id, "repositories": [repository_id]}]}
    for name, expected, schema in (("context", expected_context, "corpus-context"),
                                   ("source", expected_source, "model-source")):
        failures = validate_payload(tooling, schema, expected)
        if failures:
            raise InputError("corpus.workspace-context-invalid", f"Invalid {name}: {failures}")
    if existing:
        for key in ("corpus", "namespace", "system", "modeler"):
            if existing[key] != expected_context[key]:
                raise InputError("corpus.workspace-identity-mismatch", f"Existing {key} differs; explicitly update/rebuild rather than substituting a release or identity.")
    if binding:
        for key in ("repository", "branch", "scope"):
            if key == "branch" and origin and origin["kind"] != "git":
                continue
            actual = binding["binding"].get(key)
            if key == "scope" and isinstance(actual, dict):
                actual = named_scope(actual, tooling)
                if not extend(actual, {"areas": areas(scope)})[1]:
                    scope = actual
                    expected_source["binding"]["scope"] = actual
            if actual != expected_source["binding"].get(key):
                raise InputError("corpus.workspace-identity-mismatch", f"Existing source {key} differs; select the intended source/model explicitly.")
        repositories = [r for r in binding["repository"] if r["id"] == repository_id]
        declared_url = repositories[0].get("url") if len(repositories) == 1 else None
        if (len(repositories) != 1 or repository_url is not None
                and (canonical_repository_url(declared_url) or declared_url) != repository_url):
            raise InputError("corpus.workspace-identity-mismatch", "The selected Repository declaration disagrees with the supplied binding.")
    try:
        context = load_lifecycle_metadata(reader, tooling, defaults={
            "model/corpus-context.yaml": yaml.safe_dump(expected_context).encode(),
            "model/source.yaml": yaml.safe_dump(expected_source).encode(),
        })
    except InputError as exc:
        if exc.code == "lifecycle.metadata-symlink":
            raise
        raise InputError("corpus.workspace-context-invalid", str(exc)) from exc
    if git_clone:
        check_source_identity(source, context)
    created = []
    if existing is None or binding is None:
        try:
            with owned(open_directory(root)) as root_fd, ExitStack() as handles:
                if not os.path.samestat(os.fstat(root_fd), root_identity):
                    raise OSError("The selected model directory changed during preparation.")
                try:
                    parent = handles.enter_context(owned(descend(root_fd, ("model",))))
                except FileNotFoundError:
                    parent = None
                if parent is not None:
                    with scan_directory(parent) as entries:
                        if any(e.name not in {"corpus-context.yaml", "source.yaml"} and not e.name.startswith(".#") for e in entries):
                            raise InputError("corpus.workspace-context-invalid", "Preserve the model and supply its missing metadata explicitly; preparation does not guess existing content's binding.")
                try:
                    entry_stat(root_fd, "state.yaml")
                except FileNotFoundError:
                    pass
                else:
                    raise InputError("lifecycle.update-required", "An established model lost metadata; investigate or explicitly rebuild before preparation.")
                if parent is None:
                    parent = handles.enter_context(owned(ensure_child_directory(root_fd, "model", exist_ok=False)))
                    created.append("model")
                for path, value, previous in ((source_path, expected_source, binding),
                                              (context_path, expected_context, existing)):
                    if previous is None:
                        write_context(parent, path, yaml.safe_dump(value, sort_keys=False).encode(),
                                      created=created, label=path.relative_to(root).as_posix())
        except OSError as exc:
            raise _write_failure(exc, metadata, created) from exc
    return {"operation": "workspace.prepare", "outcome": "ready", "source": {"repository": repository_id,
        "repository_path": str(source), "root": scope},
        "model_root": str(root), "context_path": str(context_path), "modeler": package.reference,
        "modeler_root": str(package.root), "area_root": str(package.area_root), "corpus": corpus_id,
        "namespace": namespace, "system": system_id, "created": created}
