"""Maintain only chosen source anchors; collect unused anchors after explicit checks."""
from hashlib import sha256
from urllib.parse import unquote

from continuous_assurance.contract_validation.schema_uris import schema_id
from continuous_assurance.model_lifecycle import LifecycleWorkspace
from continuous_assurance.model_lifecycle.workspace import RECORDS, model_markdown_paths
from continuous_assurance.model_workspace.scope import git_roots, roots
from continuous_assurance.repository_files import checked_path, path_within
from continuous_assurance.source_boundaries.tracked import committed_files
from ..errors import ToolError
from ..paths import RepositoryNames, physical_member, load_yaml, read_bytes, read_text
from .records import excludes_source


def update(tool, attempt, *, path=None, start=None, end=None, identity=None, collect=False):
    current = tool._owner(attempt)
    target = physical_member(tool.workspace.root, "model/source-references.yaml")
    value = load_yaml(target) if target.exists() else {"schema": schema_id("source-references"), "source_reference": []}
    if collect:
        from .lifecycle import validation_outcome
        validation, _ = tool.validate(attempt)
        if validation_outcome(validation["checks"], current["entry"]) == "fail":
            raise ToolError("lifecycle.collection-blocked", "Resolve current checks before removing unreferenced anchors.")
        texts = [read_text(p) for p in model_markdown_paths(tool.workspace)]
        texts += [read_text(tool.workspace.root / p) for p in RECORDS if (tool.workspace.root / p).is_file()]
        # Semantic records may reserve anchors for unfinished work without a Markdown link.
        consumed = "\n".join(texts)
        old = value["source_reference"]
        value["source_reference"] = [r for r in old if r["id"] in consumed or r["id"] in unquote(consumed)]
        removed = [r["id"] for r in old if r not in value["source_reference"]]
    else:
        if not path:
            raise ToolError("lifecycle.reference-path-required", "Choose an evidence path, not a semantic file alias.")
        checked_path(path)
        source = physical_member(tool.workspace.source, path)
        scope = tool.workspace.binding["scope"]
        if isinstance(scope, str):
            inside = path_within(source, tool.workspace.source / scope)
        else:
            selected = RepositoryNames(tool.workspace.source, roots(scope))
            relative = source.relative_to(tool.workspace.source)
            inside = any(selected.match(p.as_posix()) is not None for p in (relative, *relative.parents))
        if not inside or not source.is_file():
            raise ToolError("source-outside-boundary", path)
        if excludes_source(tool.workspace, source):
            raise ToolError("source-excluded", path)
        path = source.relative_to(tool.workspace.source).as_posix()
        if tool.workspace.binding.get("target_commit"):
            names = RepositoryNames(tool.workspace.source, committed_files({
                "repository": tool.workspace.binding["repository"], "repository_path": tool.workspace.source,
                "expected_commit": tool.workspace.binding["target_commit"], "paths": git_roots(scope)}))
            committed = names.match(path)
            if committed is None:
                raise ToolError("uncommitted-source-evidence", path + " is not regular-file evidence in the selected commit.")
            path = committed
        content = read_bytes(source)
        count = content.count(b"\n") + int(bool(content) and not content.endswith(b"\n"))
        if (start is None) != (end is None) or start is not None and not 1 <= start <= end <= count:
            raise ToolError("source-lines-invalid", "Select an inclusive existing line range.")
        selected = path + (f":{start}:{end}" if start is not None else "")
        if not identity:
            local_id = sha256(selected.encode()).hexdigest()[:16]
            # Qualified ID segments start with a letter. Preserve already valid
            # generated identities so repeated selection reuses existing anchors.
            if local_id[0].isdigit():
                local_id = "ref-" + local_id
            identity = tool.workspace.context["namespace"] + ":evidence/" + local_id
        anchor = {"id": identity, "title": selected, "source": "local-files", "repository": tool.workspace.binding["repository"], "path": path}
        if start is not None:
            anchor["lines"] = {"start": start, "end": end}
        value["source_reference"] = [r for r in value["source_reference"] if r["id"] != identity] + [anchor]
        value["source_reference"].sort(key=lambda r: r["id"])
    tool._write("model/source-references.yaml", value, "source-references")
    tool.workspace = LifecycleWorkspace.load(tool.workspace.source, tooling=tool.workspace.tooling, modeler_root=tool.workspace.modeler.root, selection=tool.workspace.selected)
    return {"operation": "lifecycle.references", **({"removed": removed} if collect else {"source_reference": identity})}
