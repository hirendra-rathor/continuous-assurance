"""Bind a lifecycle check to its model files, governing releases, and semantic records.

Readers and producers use the same canonical form. Each phase retains the
basis its producer checked, including content evidence for mutable inputs.
"""

from hashlib import sha256
from importlib.util import find_spec
from pathlib import Path

from ..repository_files import TOOLING_REPOSITORY, LocalFiles, InputError, CaptureBudget
from ..runtime_resources import wheel_resource_root
from ..source_layouts.selection import layout_path
from ..source_models import CapturedFile, FileSelection
from ..diagnostics import canonical_json
from .workspace import RECORDS, model_ignored_basenames
from .receipt_capture import capture_member, digest_captures, tree_captures


def candidate_receipt(workspace):
    return digest_captures(tree_captures(workspace.root, workspace.binding["repository"], "model",
                                        ignore_basenames=model_ignored_basenames(workspace)))


def records_receipt(workspace, *, paths=None):
    """The default binds the current bounded set; authority envelopes are excluded."""
    selected = tuple(paths) if paths is not None else (*RECORDS, "source-inventory.yaml")
    if len(set(selected)) != len(selected) or any(path not in (*RECORDS, "source-inventory.yaml") for path in selected):
        raise InputError("lifecycle.invalid-record-set", "Receipts may bind only the fixed semantic records and shared inventory.")
    captures = []
    reader = LocalFiles(workspace.binding["repository"], workspace.root)
    for path in selected:
        if paths is None and not (workspace.root / path).exists():
            continue
        resolved, content, links = reader.read(path)
        if links:
            raise InputError("lifecycle.capture-incomplete", f"Record links are not supported: {path}")
        captures.append(CapturedFile(FileSelection(reader.identity, resolved), content))
    return {"paths": [item.source.path for item in captures], "digest": digest_captures(captures)}


def matches_recorded_selection(resources, context):
    """Check the receipt format and the model's declared governing releases."""
    if (not isinstance(resources, dict) or resources["corpus_layout"] != context.get("layout_version")
            or resources["modeler"] != context.get("modeler")):
        return False
    releases = {area["id"]: area["version"] for area in resources["areas"]}
    return len(releases) == len(resources["areas"]) and all(
        releases.get(p["semantic_area"]) == p["version"] for p in context.get("perspective", ())
    )


def resource_key(resources):
    """Return the compact reference used in inventory, maintenance, and Markdown review records."""
    return sha256(canonical_json(resources).encode()).hexdigest()


def development_code_roots():
    """Name the running development packages whose bytes participate in receipts."""
    if wheel_resource_root() is not None:
        return ()
    return ((Path(__file__).resolve().parents[1], "repo:lifecycle-validator"),
            (Path(find_spec("agent_tools.paths").origin).resolve().parent, "repo:lifecycle-agent-tools"))


def resources_receipt(workspace, loaded):
    """Record contract releases once per basis. Capture bytes only for mutable supplies."""
    budget = CaptureBudget()
    layout = workspace.context["layout_version"]
    selection = {
        "corpus_layout": layout,
        "modeler": workspace.modeler.reference,
        "areas": [
            {"id": area.id, "version": area.version, "layout_version": area.definition["layout_version"]}
            for area in sorted(loaded.areas, key=lambda item: item.id)
        ],
    }
    bundled = wheel_resource_root()
    if bundled is None or workspace.tooling.resolve() != bundled:
        captures = []
        for relative in ("contracts/continuous-assurance/schemas", "contracts/agent-tools/schemas",
                         "contracts/continuous-assurance/validation-policy", "modelers/shared"):
            captures.extend(tree_captures(workspace.tooling, "repo:lifecycle-resources", relative, budget=budget))
        layouts = {(definition["id"], definition["version"]) for _, definition in loaded.layouts}
        layouts.update((area.layout["id"], area.layout["version"]) for area in loaded.areas if area.layout)
        paths = {layout_path(workspace.tooling, family).relative_to(workspace.tooling).as_posix()
                 for family, _ in layouts}
        paths.update(c.source.path for c in loaded.files if c.source.repository == TOOLING_REPOSITORY)
        reader = LocalFiles("repo:lifecycle-resources", workspace.tooling, budget=budget)
        for path in sorted(paths - {c.source.path for c in captures}):
            captures.extend(capture_member(reader, path))
        selection["local_tooling"] = digest_captures(captures)
    if bundled is None:
        code = [capture for root, identity in development_code_roots()
                for capture in tree_captures(root, identity, suffix=".py", budget=budget)]
        selection["development_code"] = digest_captures(code)
    if bundled is None or workspace.modeler.root.resolve() != bundled / "modelers" / workspace.modeler.id:
        reader = LocalFiles("repo:lifecycle-method", workspace.modeler.root, budget=budget)
        captures = list(capture_member(reader, "modeler.yaml"))
        for name in reader.directory_entries("."):
            if name.endswith(".md") and not name.startswith("."):
                captures.extend(capture_member(reader, name))
        for relative in ("semantic-areas", "methodology", "workflows"):
            if (workspace.modeler.root / relative).is_dir():
                captures.extend(tree_captures(workspace.modeler.root, "repo:lifecycle-method", relative, budget=budget))
        selection["local_modeler"] = digest_captures(captures)
    return selection
