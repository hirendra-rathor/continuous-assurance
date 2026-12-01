"""Resolve workflow-owned guidance bundles and deliver bounded verbatim pages.

The workflow selects stage prerequisites. Area manifests bind resource paths
and releases; this adapter never substitutes summaries for their text.
"""

import os
from pathlib import Path

from continuous_assurance.repository_files import CaptureBudget, LocalFiles

from ..errors import ToolError
from ..files import _budget, _size, page_entries, read_files
from ..paths import physical_member
from .context import TOOLING, area_manifests, read_yaml, require_schema


CONFIG = "workflows/system-model-construction/guidance-bundles.yaml"
DEFAULT_MAX_BYTES = 24000


def _resolve(invocation, stage):
    if invocation.modeler is None or invocation.modeler.reference["id"] != "compact":
        raise ToolError("invalid-input", "Guidance requires the available compact modeler package")
    guidance_root = invocation.modeler.root
    budget = CaptureBudget()
    reader = LocalFiles("repo:modeler", guidance_root, budget=budget)
    # Guidance bundles explicitly permit bounded aliases, including in external
    # packages; this does not grant the same exception to package manifests.
    configuration = read_yaml(physical_member(guidance_root, CONFIG), trusted_resource=True, reader=reader)
    require_schema(configuration, "bundles", "guidance")
    if stage not in configuration["stages"]:
        raise ToolError("invalid-guidance-stage", str(stage))
    plans, visiting = [], set()

    def include(name):
        if name in visiting:
            raise ToolError("invalid-bundles", f"Cyclic guidance stage inclusion: {name}")
        if name not in configuration["stages"]:
            raise ToolError("invalid-bundles", f"Missing included guidance stage: {name}")
        plan = configuration["stages"][name]
        visiting.add(name)
        for dependency in plan.get("includes", []):
            include(dependency)
        visiting.remove(name)
        if plan not in plans:
            plans.append(plan)

    include(stage)
    manifests = area_manifests(invocation.area_root, budget=budget)
    required_versions = dict(getattr(invocation, "area_versions", ()))
    paths, selected, conditional, area_bindings = [], [], [], []

    for name in invocation.areas:
        identity = "area:" + name
        if identity not in manifests:
            raise ToolError("invalid-area-selection", f"Missing selected {identity} in {invocation.area_root}")
        path, manifest = manifests[identity]
        if name in required_versions and manifest["version"] != required_versions[name]:
            raise ToolError("invalid-area-selection",
                            f"{identity}: context requires {required_versions[name]}, supplied {manifest['version']}")
        selected.append({"id": identity, "version": manifest["version"], "layout_version": manifest["layout_version"],
                         "manifest": path.relative_to(invocation.area_root).as_posix()})
        area_bindings.append((path, manifest))

    def add(root, name):
        if not isinstance(name, str) or not name or Path(name).is_absolute():
            raise ToolError("invalid-guidance-resource", f"Expected a relative resource path: {name!r}")
        path = physical_member(root, name)
        if not path.is_file():
            raise ToolError("not-regular-file", str(path))
        if path not in paths:
            paths.append(path)

    if invocation.modeler is not None:
        add(guidance_root, "modeler.yaml")
    for plan in plans:
        for name in plan["tooling"]:
            add(TOOLING, name)
        for name in plan.get("modeler", []):
            add(guidance_root, name)
        for name in plan["shared_areas"]:
            add(invocation.area_root, name)
        for path, manifest in area_bindings:
            for role in plan["area_resources"]:
                if role == "manifest":
                    add(invocation.area_root, path.relative_to(invocation.area_root).as_posix())
                    continue
                bindings = manifest.get(role) if role == "templates" else [manifest.get(role)]
                if not isinstance(bindings, list) or not bindings:
                    raise ToolError("invalid-guidance-resource", f"{manifest['id']}: missing {role} bindings")
                for binding in bindings:
                    if not isinstance(binding, dict) or "path" not in binding:
                        raise ToolError("invalid-guidance-resource", f"{manifest['id']}: invalid {role} binding")
                    add(path.parent, binding["path"])
            for name in plan["package_files"]:
                add(path.parent, name)
        conditional.extend(item for item in plan.get("conditional", []) if item not in conditional)
    return paths, selected, conditional


def _metadata(invocation, stage, areas, conditional):
    result = {"stage": stage, "group": invocation.group, "tooling_root": str(TOOLING),
              "area_root": str(invocation.area_root), "areas": areas, "conditional": conditional}
    if invocation.modeler is not None:
        result.update(modeler=invocation.modeler.reference, modeler_root=str(invocation.modeler.root))
    return result


def select(invocation, *, stage, max_bytes=DEFAULT_MAX_BYTES, cursor=None):
    """List required paths without delivering their text or retaining read state."""
    _budget(max_bytes)
    paths, areas, conditional = _resolve(invocation, stage)
    context = _metadata(invocation, stage, areas, conditional)
    result = page_entries([{"path": str(path)} for path in paths],
                          query=["guidance.select", context, list(map(str, paths))],
                          operation="construction.guidance.select", context=context,
                          max_bytes=max_bytes, cursor=cursor)
    require_schema(result, "selection", "guidance")
    return result


def read(invocation, *, stage, resources=None, max_bytes=DEFAULT_MAX_BYTES, cursor=None):
    """Deliver required text, optionally limited to the caller's missing paths."""
    _budget(max_bytes)
    paths, areas, conditional = _resolve(invocation, stage)
    if resources is not None:
        allowed = set(map(str, paths))
        if (not isinstance(resources, (list, tuple)) or not resources
                or any(not isinstance(name, str) or name not in allowed for name in resources)):
            raise ToolError("invalid-guidance-selection", "Request absolute paths from this stage's selection")
        requested = set(resources)
        paths = [path for path in paths if str(path) in requested]
    guidance_root = invocation.modeler.root
    root = Path(os.path.commonpath([str(guidance_root), str(invocation.area_root),
                                   *(str(path.parent) for path in paths)]))
    names = [path.relative_to(root).as_posix() for path in paths]
    context = _metadata(invocation, stage, areas, conditional)
    result = {**context, "operation": "construction.guidance", "reading": None}
    # Replacing JSON null with the reader object adds its size minus the null
    # and the reader's own newline. Bound the entire enclosing response.
    available = max_bytes - (_size(result) - 5)
    if available < 1024:
        raise ToolError("response-budget-too-small", "Increase max-bytes to fit bundle metadata and a reader page")
    result["reading"] = read_files(names, root=root, max_bytes=available, cursor=cursor,
                                   cursor_scope=[stage, invocation.group, areas])
    require_schema(result, "response", "guidance")
    return result
