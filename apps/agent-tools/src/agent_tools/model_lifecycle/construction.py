"""Admit the first construction group and prepare its selected workspace."""

from pathlib import Path

from continuous_assurance.model_lifecycle.progress import construction_not_started
from continuous_assurance.model_lifecycle.workspace import GROUPS
from continuous_assurance.model_workspace import prepare_workspace
from continuous_assurance.model_workspace.clone import find_clone
from continuous_assurance.model_workspace.checkout import admit_source, observe_checkout
from continuous_assurance.repository_files import InputError

from ..errors import ToolError
from .lifecycle import Lifecycle


def begin_construction(
    source_directory: Path, *, producer: str, exclusive: bool,
    source_scope: str | dict, modeler: str, corpus_id: str, namespace: str,
    system_id: str, repository_id: str, tooling_root: Path,
    modeler_root: Path | None = None,
    model_directory: Path | None = None,
    system_title: str | None = None, repository_title: str | None = None,
    repository_url: str | None = None, branch: str | None = None,
    accept_dirty: bool = False,
) -> dict:
    """Use one checkout observation for consent, setup, and the first attempt."""
    if not exclusive:
        raise InputError("lifecycle.exclusive-access-required", "Declare single-writer operation with --exclusive before beginning construction.")
    source = source_directory.resolve(strict=True)
    clone = find_clone(source, require_root=True)
    source = clone.source if clone else source
    checkout = observe_checkout(source)
    admit_source(checkout, accept_dirty=accept_dirty)
    result = prepare_workspace(
        source, source_scope=source_scope, modeler=modeler, modeler_root=modeler_root, model_directory=model_directory,
        corpus_id=corpus_id, namespace=namespace, system_id=system_id, repository_id=repository_id,
        tooling_root=tooling_root, system_title=system_title, repository_title=repository_title,
        repository_url=repository_url, branch=branch, checkout=checkout, accept_dirty=accept_dirty,
    )
    operation = GROUPS[0]
    selected_modeler = result["modeler"]
    try:
        lifecycle = Lifecycle(source, exclusive=True, tooling=tooling_root, modeler_root=modeler_root,
                              model_directory=Path(result["model_root"]))
        if not construction_not_started(lifecycle.state):
            raise InputError("lifecycle.unfinished-operation", "Inspect the existing state and continue its owning operation.")
        result["started"] = lifecycle.begin(
            operation, producer={"id": producer},
            method={"id": f"{selected_modeler['id']}/{operation}"},
            checkout=checkout, accept_dirty=accept_dirty,
        )
    except ToolError as exc:
        raise InputError(exc.code, exc.detail) from exc
    return result
