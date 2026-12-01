"""Expand one shared inventory policy; retain selectors and resolved boundaries only.

Expansion aggregates usable siblings and independent policy/filesystem faults.
Malformed selector policy is a prerequisite failure. No operation marks source
examined or converts eligibility into semantic completion.
"""

from collections import Counter
from copy import deepcopy
from hashlib import sha256
from pathlib import Path, PurePosixPath

from continuous_assurance.contract_validation.schemas import validate_payload_uri
from continuous_assurance.contract_validation.schema_uris import schema_id
from continuous_assurance.model_workspace.scope import child_selection, directory_root, git_roots, roots
from continuous_assurance.model_lifecycle.receipts import resource_key
from ..errors import ToolError
from continuous_assurance.repository_git import run_git
from ..files import encoded, page_entries, scan, _size, _budget
from ..paths import RepositoryNames, physical_member
from .selectors import literal, matches, select, validate_selectors

SCHEMA = schema_id("source-inventory", package="agent-tools")
FIELDS = ("kind", "category", "classification_basis", "selection", "selection_reason", "regions", "note")
POLICY_FIELDS = ("file_groups", "prune", "group_selection")
HIDDEN_DIRECTORY_REASON = "Hidden directory; excluded from source inventory."


def hidden_directory(path):
    """Recognize hidden directory components in a repository-relative path."""
    return any(part.startswith(".") for part in PurePosixPath(path).parts)


def digest(value):
    return sha256(encoded(value).encode()).hexdigest()


def policy(value):
    return {key: deepcopy(value.get(key, [])) for key in POLICY_FIELDS}


def validate(value, *, scope, tooling):
    errors = validate_payload_uri(tooling, SCHEMA, value)
    if errors:
        raise ToolError("invalid-shared-inventory", str(errors))
    for section in POLICY_FIELDS:
        for rule in value.get(section, []):
            validate_selectors(rule, scope, prune=section == "prune")
            if rule.get("category") == "mixed-source" and (not rule.get("paths") or rule.get("directories") or rule.get("globs")):
                raise ToolError("mixed-source-needs-exact-path", "Mixed-source regions require exact file selectors")


def check_scope_spelling(names, scope):
    committed = names.match(scope)
    if committed is not None and committed != scope:
        raise ToolError("source-spelling-mismatch", f"Use the committed Git scope {committed!r} instead of {scope!r}.")


def observe(value, *, repository, scope, model, tooling, committed=False, directory_names=None):
    """Capture one live traversal for all eligibility profiles in this operation."""
    validate(value, scope=scope, tooling=tooling)
    repository = Path(repository).resolve(strict=True)
    # A literal scope or policy path must never traverse a filesystem link.
    root = directory_root(scope)
    physical_member(repository, root, canonicalize=False)
    for section in POLICY_FIELDS:
        for rule in value.get(section, []):
            for name in ("paths", "directories"):
                for path in rule.get(name, []):
                    # A final symlink is classified/rejected below; ancestors cannot be followed.
                    # Link checks need no listing inside a pruned directory.
                    physical_member(repository, Path(path).parent, canonicalize=False)
    if committed:
        # Admission checks the entire checkout. Named coverage reads only its index entries.
        # Case-insensitive lookup lets the spelling check diagnose an aliased root.
        tracked, directories = {}, set()
        selected = git_roots(scope)
        pathspec = ("--", *(f":(icase,literal){p}" for p in selected)) if selected else ()
        for record in run_git("modeled-source", repository, "ls-files", "--stage", "-z", *pathspec,
                              code="corpus.source-revision-invalid").split(b"\0"):
            if record:
                metadata, raw_path = record.split(b"\t", 1)
                mode, identity, stage = metadata.decode("ascii").split()
                if stage == "0":
                    path = raw_path.decode("utf-8", "surrogateescape")
                    tracked[path] = {"mode": mode, "object": identity}
                    directories.update(str(p) for p in PurePosixPath(path).parents)
        gitlinks = {path for path, entry in tracked.items() if entry["mode"] == "160000"}
        directories.update(gitlinks)
        names = RepositoryNames(repository, tracked)
        directory_names = RepositoryNames(repository, directories)
    if directory_names is not None:
        for path in roots(scope):
            check_scope_spelling(directory_names, path)
            if committed:
                check_scope_spelling(names, path)
    pruning = value.get("prune", [])
    stopped_gitlinks = set()

    def prune(path):
        relative = path.relative_to(repository).as_posix()
        if directory_names is not None:
            relative = directory_names.match(relative) or relative
        if hidden_directory(relative):
            return HIDDEN_DIRECTORY_REASON
        reasons = sorted({rule["reason"] for rule in pruning if matches(rule, relative)})
        if reasons:
            return "; ".join(reasons)
        if committed and relative in gitlinks:
            # An uninitialized submodule has no .git marker. Its index entry
            # still establishes the same boundary before any descent.
            stopped_gitlinks.add(relative)
            return "Nested repository boundary."
        return None

    try:
        observed = scan(repository, scope=root, selected_children=child_selection(scope), exclude_names=(".git",), stop_at_repositories=True,
                        exclude_roots=(model,), prune=prune, include_stat=not committed)
        if committed:
            for entry in observed:
                relative = (Path(directory_root(scope)) / entry["path"]).as_posix()
                if entry["kind"] == "regular-file":
                    name = names.match(relative)
                elif entry["kind"] in {"directory", "unknown"}:
                    name = directory_names.match(relative) or (relative if relative in tracked else None)
                else:
                    name = relative if relative in tracked else None
                entry["committed"] = name is not None
                if name is not None:
                    entry.update(tracked.get(name, {}), committed_path=name)
                    if name in stopped_gitlinks:
                        entry["boundary"] = "repository"
                        entry.pop("detail", None)
        return observed
    except ToolError as exc:
        if exc.code != "unreadable-root":
            raise
        return [{"path": ".", "kind": "directory", "boundary": "unreadable", "detail": exc.detail}]


def expand(value, *, repository, scope, model, source_basis, resources, tooling, group=None, _observed=None):
    """Classify a fresh observation; reuse it only within the caller's operation."""
    validate(value, scope=scope, tooling=tooling)
    observed = _observed if _observed is not None else observe(
        value, repository=repository, scope=scope, model=model, tooling=tooling, committed="commit" in source_basis)
    errors = []
    files, boundaries, observation, verification_boundaries, verification_observation = [], [], [], [], []
    present = set()
    rules = value["file_groups"]
    overrides = [r for r in value.get("group_selection", []) if group in r["groups"]]
    for entry in observed:
        relative = (Path(directory_root(scope)) / entry["path"]).as_posix()
        kind, boundary = entry["kind"], entry.get("boundary")
        relative = entry.get("committed_path", relative)
        observation.append({"path": relative, "kind": kind, "boundary": boundary,
                            **{key: entry[key] for key in ("mode", "object", "stat") if key in entry}})
        # Live queries include ignored entries. Only committed entries and
        # boundaries containing tracked content belong to a durable receipt.
        durable = entry.get("committed") is not False
        if durable:
            verification_observation.append(observation[-1])
        boundary_record, diagnostics = _classify_boundary(entry, relative, scope)
        errors.extend(diagnostics)
        if boundary_record is not None:
            boundaries.append(boundary_record)
            if durable:
                verification_boundaries.append(boundary_record)
            continue
        file, diagnostics = _classify_file(entry, relative, rules, overrides)
        files.append(file)
        errors.extend(diagnostics)
        if durable:
            present.add(relative)
    errors.extend(_check_exact_selectors(value, verification_boundaries, present, committed="commit" in source_basis))
    complete = not errors and not any(e["selection"] == "unresolved" for e in files)
    tree = sorted(verification_observation, key=lambda entry: entry["path"])
    basis = {"source": source_basis, "policy": digest(policy(value)), "resources": resource_key(resources),
             "tree": digest(tree if isinstance(scope, str) else {"scope": scope, "entries": tree})}
    result = {"files": files, "boundaries": boundaries, "diagnostics": errors,
            "verification_boundaries": verification_boundaries,
            "observation_basis": digest(sorted(observation, key=lambda entry: entry["path"])),
            "enumeration_complete": complete, "enumeration_basis": basis}
    result["enumeration_verified"] = verified(value, result)
    return result


def _classify_boundary(entry, relative, scope):
    """Return an accounted boundary or leave a valid file for policy classification."""
    kind, boundary = entry["kind"], entry.get("boundary")
    durable = entry.get("committed") is not False
    try:
        literal(relative, scope, root=kind in {"directory", "unknown"})
    except ToolError as exc:
        boundary_record = {"path": relative, "disposition": "unresolved" if durable else "excluded", "reason": exc.detail}
        errors = [{"code": exc.code, "path": relative, "detail": exc.detail}] if durable else []
        return boundary_record, errors
    if kind in {"directory", "unknown"}:
        reason = entry.get("detail", {"excluded-name": "Git metadata or managed assurance content.",
            "excluded-root": "Selected model storage.", "repository": "Nested repository boundary."}.get(boundary, "Unreadable source boundary."))
        disposition = "unresolved" if boundary == "unreadable" and durable else "excluded"
        boundary_record = {"path": relative, "disposition": disposition, "reason": reason}
        errors = []
        if disposition == "unresolved":
            errors.append({"code": "unreadable-source-boundary", "path": relative, "detail": reason})
        return boundary_record, errors
    return None, []


def _classify_file(entry, relative, rules, overrides):
    """Apply policy precedence, then enforce source eligibility without changing the policy."""
    errors = []
    kind, boundary = entry["kind"], entry.get("boundary")
    durable = entry.get("committed") is not False
    chosen = select(rules, relative, FIELDS)
    if chosen is None or "category" not in chosen:
        chosen = {"kind": kind, "category": "uncertain", "classification_basis": "No unambiguous selected policy.",
                  "selection": "unresolved", "selection_reason": (chosen or {}).get("selection_reason", "No selector accounts for this path.")}
    chosen = deepcopy(chosen)
    requested_inclusion = chosen["selection"] == "included"
    if chosen["kind"] != kind and kind == "regular-file" and durable:
        errors.append({"code": "inventory-kind-mismatch", "path": relative, "detail": f"Expected {chosen['kind']}; observed {kind}."})
        chosen.update(kind=kind, selection="unresolved", selection_reason="Observed kind differs from the selected policy.")
    override = select(overrides, relative, ("selection", "selection_reason"))
    if override:
        chosen.update(override)
    if boundary or kind != "regular-file":
        if requested_inclusion and any(matches(rule, relative) == 2 for rule in rules + overrides):
            errors.append({"code": "ineligible-inclusion", "path": relative, "detail": "Hard exclusions and nonregular files cannot provide source evidence."})
        chosen = {"kind": kind, "category": "other", "classification_basis": "Observed filesystem boundary.",
                  "selection": "excluded", "selection_reason": "Hard source boundary or nonregular entry."}
    elif entry.get("committed") is False:
        if chosen["selection"] == "included" and any(matches(rule, relative) == 2 for rule in rules + overrides):
            errors.append({"code": "uncommitted-source-inclusion", "path": relative,
                           "detail": "An exact selector cannot include a file outside the verified source commit."})
        chosen.update(selection="excluded", selection_reason="File is not tracked at the verified source commit.")
    elif chosen["selection"] == "included" and chosen["category"] in {"other", "uncertain"}:
        errors.append({"code": "ineligible-inclusion", "path": relative, "detail": "Resolve source classification before inclusion."})
        chosen.update(selection="unresolved", selection_reason="Classification does not establish eligibility.")
    return {"path": relative, **chosen}, errors


def _check_exact_selectors(value, boundaries, present, *, committed):
    errors = []
    excluded = [b["path"] for b in boundaries if b["disposition"] == "excluded"]
    for section in ("file_groups", "group_selection"):
        for rule in value.get(section, []):
            for path in rule.get("paths", []):
                beneath = next((b for b in excluded if path == b or path.startswith(b + "/")), None)
                if beneath and rule["selection"] == "included":
                    errors.append({"code": "selector-under-pruned-boundary", "path": path, "detail": beneath})
                elif not beneath and path not in present:
                    errors.append({"code": "unobserved-inventory-entry", "path": path, "detail": (
                        "Exact selector has no match in the committed inventory. "
                        "Local untracked files cannot satisfy it, even when excluded. "
                        "Remove the selector or replace it with a glob or a directory-pruning rule."
                        if committed else "Exact selector does not name an observed file.")})
            for path in rule.get("directories", []):
                beneath = next((b for b in excluded if path == b or path.startswith(b + "/")), None)
                if beneath and rule["selection"] == "included":
                    errors.append({"code": "selector-under-pruned-boundary", "path": path, "detail": beneath})
    return errors


def verified(value, result):
    """Compare the saved shared receipt with the operation's complete profile result."""
    return (value.get("enumeration_basis") == result["enumeration_basis"]
            and value["boundaries"] == result["verification_boundaries"]
            and value["enumeration_complete"] == result["enumeration_complete"])


def refreshed(value, result):
    return {"schema": SCHEMA, **policy(value), "enumeration_complete": result["enumeration_complete"],
            "enumeration_basis": result["enumeration_basis"], "boundaries": result["verification_boundaries"]}


def query(result, *, view="files", group=None, selection=None, category=None, prefix=None,
          limit=25, max_bytes=12000, cursor=None):
    """Bound the rendered page, including filters and current observation in its cursor."""
    _budget(max_bytes)
    if type(limit) is not int or limit < 1:
        raise ToolError("invalid-limit", "limit must be a positive integer")
    if view not in {"files", "groups", "boundaries", "summary"}:
        raise ToolError("invalid-query", "Choose files, groups, boundaries, or summary")
    files = [e for e in result["files"] if (selection is None or e["selection"] == selection)
             and (category is None or e["category"] == category)
             and (prefix is None or e["path"].startswith(prefix))]
    basis = [result["enumeration_basis"], result["observation_basis"], group, view, selection, category, prefix]
    context = {"view": view, "enumeration_verified": result["enumeration_verified"],
               "enumeration_complete": result["enumeration_complete"], "total_files": len(files),
               "unresolved_boundaries": sum(b["disposition"] == "unresolved" for b in result["boundaries"])}
    if view == "summary":
        if cursor:
            raise ToolError("invalid-query", "Summary has no continuation")
        response = {"operation": "lifecycle.inventory.query", **context,
                    "selection": dict(Counter(e["selection"] for e in files)),
                    "boundaries": len(result["boundaries"])}
        if _size(response) > max_bytes:
            raise ToolError("response-budget-too-small", "Summary exceeds budget")
        return response
    if view == "groups":
        # Existing grouping/paging retains exact query members without persisting them.
        from .inventory_views import group_files, page_groups
        return page_groups(group_files(files), query=basis, max_bytes=max_bytes,
                           limit=limit, cursor=cursor, operation="lifecycle.inventory.query",
                           context=context)
    entries = result["boundaries"] if view == "boundaries" else files
    return page_entries(entries, query=basis, operation="lifecycle.inventory.query", context=context,
                        limit=limit, max_bytes=max_bytes, cursor=cursor)
