"""Admit lifecycle models through recorded qualification and one preparation."""
from ..corpus_sources.git import GitCheckout
from ..corpus_snapshots.recorded import qualify_recorded_graph
from ..diagnostics import diagnostic
from ..model_lifecycle.authority import exchange, verify_applicability, verify_recorded, verify_unchanged
from ..repository_files import InputError
from ..model_lifecycle.authority import read_record
from ..model_lifecycle.local_validation import qualification_record, require_local_validation
from .inspection import inspect_preparation


def _current_storage(model, qualification, basis, loaded):
    guard = verify_applicability(model, qualification, basis)
    external = None
    storage = {"kind": "local"}
    if guard.external_root is not None:
        external = GitCheckout("external-model", guard.external_root, guard.model_storage["base_commit"])
        storage = {"kind": "external-git", "commit": external.revision, "path": guard.model_storage["path"]}
        members = {"state.yaml", "validation.yaml", *qualification["basis"]["records"]["paths"]}
        members.update(c.source.path for c in loaded.files if c.source.repository == model.binding["repository"])
        for member in members:
            external.entry_info((model.root / member).relative_to(external.root).as_posix())
    return storage, guard, external


def read(workspace, model, prepare, *, stale_warning=None, check_current=True, author_reported=False):
    workspace.refresh()
    preparation = prepare()
    loaded = preparation.prepared.loaded
    qualification, validation, original, basis = verify_recorded(model, loaded, require_local=not author_reported)
    if author_reported:
        state, _ = read_record(model, "state.yaml", "model-lifecycle-state")
        try:
            require_local_validation(model, "qualification", qualification_record(state, original[1]))
        except InputError as error:
            if error.code not in {"lifecycle.local-validation-unverified", "lifecycle.local-authority-unavailable"}:
                raise
            result = inspect_preparation(preparation, {**diagnostic(error.code, str(error)), "severity": "warning"},
                                         tooling_root=workspace.tooling_root, reported_validation=qualification)
            loaded.verify_unchanged()
            verify_unchanged(model, loaded, original, basis)
            workspace.refresh()
            return result
    diagnostics = []
    try:
        if not check_current:
            raise InputError("corpus.checkout-unverified", "Captured model evidence was checked; current Git state was not read.")
        storage, guard, external = _current_storage(model, qualification, basis, loaded)
    except InputError as error:
        warning = (diagnostic(error.code, str(error)) if not check_current
                   else stale_warning(error) if stale_warning is not None else None)
        if warning is None:
            raise
        diagnostics.append(warning)
        storage = {"kind": "local-files", "root": str(model.root)}
        guard = external = None

    result = qualify_recorded_graph(
        preparation, qualification, exchange(validation, preparation), storage,
        tooling_root=workspace.tooling_root, method="recorded-model-lifecycle", diagnostics=diagnostics,
    )
    if guard is not None:
        guard.verify()
    if external is not None:
        external.guard.verify_unchanged()
    loaded.verify_unchanged()
    verify_unchanged(model, loaded, original, basis)
    workspace.refresh()
    return result
