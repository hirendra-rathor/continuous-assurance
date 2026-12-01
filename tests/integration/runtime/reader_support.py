"""Shared recorded-reader fixtures and policy guards for runtime and Design Explorer.

Integration and browser suites store real prior validation with a conforming
lifecycle qualification, then forbid validation during reads. Fixtures arrange disposable
Git storage and record validation once after the source binding is established.
These fixtures seed current authority records after real policy validation.
Producer workflow mechanics are qualified by the lifecycle suites.
"""

import json
import subprocess
from uuid import uuid4

import pytest
import yaml

from continuous_assurance.corpus_runtime.workspace import WorkspaceSelection
from continuous_assurance.model_workspace import associate_model
from continuous_assurance.corpus_snapshots import build_corpus
from continuous_assurance.corpus_snapshots import build, availability
from continuous_assurance import integrity_engine
from .workspace_support import repository, compilation_inputs, validation_inputs, prepare_workspace_inputs


def forbid_validation(monkeypatch):
    """Fail if a reader invokes authoring validation or an integrity policy."""
    def forbidden(*args, **kwargs):
        pytest.fail("Readers must not run full validation or integrity policies")
    for module, names in (
        (build, ("build_corpus", "build_loaded_sources", "prepare_policies", "evaluate_source", "evaluate_graph")),
        (integrity_engine, ("prepare_policies", "evaluate_source", "evaluate_graph")),
        (availability, ("scope_availability", "evaluate_graph")),
    ):
        for name in names:
            monkeypatch.setattr(module, name, forbidden)
    from continuous_assurance.contract_validation import policy_runtime
    monkeypatch.setattr(policy_runtime, "run_policy", forbidden)
    monkeypatch.setenv("OPA", "/missing/opa")


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True).stdout.strip()


def commit(root):
    git(root, "add", "-A")
    git(root, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
        "commit", "-qm", "Fixture state", "--allow-empty")
    return git(root, "rev-parse", "HEAD")


@pytest.fixture
def recorded_workspace(validation_inputs, tmp_path, request):
    inputs = prepare_workspace_inputs(validation_inputs)
    source = inputs.corpus
    (source / "source.py").write_text("print('committed source')\n")
    (source / ".gitignore").write_text("ignored.py\n")
    source_commit = commit(source)
    arrangement = getattr(request, "param", "local")
    model = inputs.model_root
    external = None
    if arrangement != "local":
        external = tmp_path / "external"
        external.mkdir()
        git(external, "init", "-q")
        commit(external)
        target = external / "selected" if arrangement == "directory" else external
        if target == external:
            for path in model.iterdir():
                path.rename(target / path.name)
            model.rmdir()
        else:
            model.rename(target)
        model = target
        associate_model(source, model, tooling_root=inputs.tooling)
    source_path = model / "model/source.yaml"
    source_metadata = yaml.safe_load(source_path.read_text())
    source_metadata["binding"].pop("construction_source", None)
    source_metadata["binding"].update(target_commit=source_commit, branch=git(source, "branch", "--show-current"))
    source_path.write_text(yaml.safe_dump(source_metadata))
    workspace = WorkspaceSelection.load(source, tooling_root=inputs.tooling, model_directory=model.resolve() if external else None)
    health, report = record_validation(workspace)
    assert report["outcome"] == "pass", report
    if external is not None:
        commit(external)
    return workspace, health, report, external


def record_validation(workspace):
    """Seed current reader evidence after real policy validation.

    These adapter fixtures supply a conforming completed decision directly;
    Agent Tools suites own the workflow that produces it. The reader still
    verifies every receipt, the schema, the source commit, and model storage.
    """
    from copy import deepcopy
    from hashlib import sha256
    from continuous_assurance.model_lifecycle import LifecycleWorkspace
    from continuous_assurance.model_lifecycle.authority import exchange
    from continuous_assurance.model_lifecycle.receipts import candidate_receipt, records_receipt, resources_receipt
    from types import SimpleNamespace
    from continuous_assurance.corpus_compiler import compilation_selection
    from continuous_assurance.corpus_sources import load_sources
    from continuous_assurance.corpus_snapshots.build import build_loaded_sources
    from continuous_assurance.integrity_engine import integrity_selection
    from continuous_assurance.contract_validation.schema_uris import schema_id
    from continuous_assurance.contract_validation.schemas import validate_payload
    from continuous_assurance.repository_files import software_release

    model = LifecycleWorkspace.load(workspace.source_root, tooling=workspace.tooling_root,
                                    modeler_root=workspace.modeler_root, model_directory=workspace.model_root)
    loaded = load_sources(compilation_selection(integrity_selection(workspace.capture(()))),
                          tooling_root=workspace.tooling_root)
    previous = build_loaded_sources(loaded, tooling_root=workspace.tooling_root)
    report = previous.validation_result
    observation, _ = model.observe()
    preparation = SimpleNamespace(prepared=SimpleNamespace(loaded=loaded))
    record = "construction/architecture/handoff.md"
    target = model.root / record
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("# Reader fixture\n\nBounded example evidence checked for this adapter scenario.\n")
    basis = {"candidate": candidate_receipt(model), "records": records_receipt(model),
             "resources": resources_receipt(model, preparation.prepared.loaded)}
    passed = {"outcome": "pass", "coverage": "complete", "skipped": [], "diagnostics": []}
    checks = {"source": deepcopy(passed), "records": deepcopy(passed), "model": {
        "outcome": report["outcome"], "coverage": report["coverage"], "skipped": [],
        "diagnostics": [{"code": item["code"], "detail": item["message"], "severity": item["severity"]}
                        for item in report["diagnostics"]]}}
    attempt = uuid4().hex
    validation = {"schema": schema_id("model-lifecycle-validation"), "attempt": attempt,
                  "basis": basis, "software_release": software_release(), "checks": checks}
    qualification = {"corpus": model.context["corpus"], "attempt": attempt, "status": "complete",
        "outcome": "pass", "coverage": "complete", "source_revision": {
            "repository": model.binding["repository"], "commit": model.binding["target_commit"]},
        "model_storage": observation["model_storage"], "software_release": software_release(),
        "basis": basis, "scope": sorted(p["id"] for p in model.context.get("perspective", [])), "entry": observation}
    complete = report["outcome"] == "pass" and report["coverage"] == "complete"
    if complete:
        validation["current_qualification"] = qualification
    raw = json.dumps(validation).encode()
    (model.root / "validation.yaml").write_bytes(raw)
    receipt = {"basis": basis, "entry": observation, "checks": checks, "validation_digest": sha256(raw).hexdigest()}
    producer, method = {"id": "reader-fixture"}, {"id": "fixture"}
    decision = {"outcome": "complete", "producer": producer, "method": method,
                "self_review": "pass", "action": "Read the qualified fixture."}
    current = {"id": attempt, "operation": "architecture", "scope": model.binding["scope"], "record": record,
        "outcome": "complete" if complete else "failed", "entry": observation, "checkpoint": basis,
        "action": "Read the fixture.", "producer": producer, "method": method, "groups": ["architecture"],
        "authors": [producer["id"]], "target_commit": model.binding["target_commit"]}
    state = {"schema": schema_id("model-lifecycle-state"), "attempt": current, "phases": {},
             "last_invocation": {"operation": "fixture", "outcome": current["outcome"], "diagnostics": []}}
    if complete:
        current["completion"] = receipt
        state["phases"]["architecture"] = {"decision": decision, "scope": model.binding["scope"], "record": record,
            "receipt": receipt, "applicability": "current", "record_digest": sha256(target.read_bytes()).hexdigest(),
            "groups": ["architecture"], "authors": [producer["id"]]}
    (model.root / "state.yaml").write_text(json.dumps(state))
    assert not validate_payload(workspace.tooling_root, "model-lifecycle-state", state)
    assert not validate_payload(workspace.tooling_root, "model-lifecycle-validation", validation)
    if complete:
        from continuous_assurance.model_lifecycle.local_validation import qualification_record, remember_validation
        remember_validation(model, "qualification", qualification_record(state, raw))
    return (qualification, exchange(validation, preparation)) if complete else (None, report)
