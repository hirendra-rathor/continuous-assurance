"""Exercise the model lifecycle through Job Runner construction and maintenance.

This end-to-end exercise uses authored semantic fixtures, real Git, schemas,
OPA, source checking, graph impact, and runtime admission. Synthetic reviewer
identities exercise provenance, not independent LLM judgment. The fixture begins
and finishes each phase through the isolated product CLI. It inspects the records
with fresh Lifecycle instances. Maintenance cases cover same-target repetition, new behavior in an existing file, explicit
rename/deletion repair, and completion after retained or missing planning work.
"""
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from time import monotonic
from unittest.mock import patch

import pytest

from continuous_assurance.model_lifecycle.receipts import resource_key
from agent_tools.construction.context import TOOLING
from agent_tools.model_lifecycle.lifecycle import Lifecycle
from agent_tools.model_lifecycle import inventory, maintenance, references, review
from agent_tools.model_lifecycle.maintenance import plan
from agent_tools.git_before import read_before
from agent_tools.errors import ToolError
from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.corpus_runtime import read_workspace
from continuous_assurance.corpus_runtime.workspace import WorkspaceSelection
from continuous_assurance.graph_access import GraphAccess, GraphQuery
from continuous_assurance.graph_access.models import EvidenceFileSelection
from continuous_assurance.model_lifecycle.workspace import GROUPS, RECORDS
from continuous_assurance.repository_files import InputError
from tests.lifecycle_test_support import git, write
from continuous_assurance.yaml_loader import load_yaml

FIXTURE = Path(__file__).resolve().parents[3] / "tests/integration/modeling_deployment_fixture/fixtures"
AREAS = {"state-and-subsystem": ("state-management", "subsystem-design", "subsystem-interfaces"),
         **{name: (name,) for name in GROUPS[1:]}}
SUBJECTS = {
    "state-and-subsystem": [
        ("Stored job", "state-management/state-elements/job.md", "service.py; store.py", "What scopes identity and which state forms/transitions survive a command?"),
        ("Service, storage, CLI and operations", "subsystem-design/components/job-service.md", "service.py; store.py; __main__.py; sum_integers.py; __init__.py", "Which implementation units own admission, persistence, execution and diagnostics?"),
        ("Admit, show and run", "subsystem-design/local-capabilities/operations.md", "service.py; sum_integers.py", "Which preconditions, results, rejected paths and interrupted states occur?"),
        ("Store selection", "subsystem-design/configuration-controls/store-path.md", "__main__.py; store.py", "How does configuration select identity and persistence boundaries?"),
        ("Command boundary", "subsystem-interfaces/interfaces/cli.md", "__main__.py", "Which roles supply arguments and consume results?"),
        ("Command/result exchange", "subsystem-interfaces/exchanges/command-result.md", "__main__.py; service.py", "How do job/error JSON and exit status distinguish failure, execution and inspection?"),
    ],
    "architecture": [
        ("System boundary", "architecture/system-context/job-runner.md", "__main__.py; service.py; store.py", "Where is the system boundary and what external setting is actually supported?"),
        ("Command processing", "architecture/architectural-participants/command-processing.md", "__main__.py; service.py", "Which logical responsibilities collaborate?"),
        ("Process and persistence", "architecture/runtime-units/command-process.md", "__main__.py; store.py", "Which execution placement is observed, and what crash/concurrency claims are absent?"),
    ],
    "domain": [
        ("Purpose and scope", "domain/purpose-and-scope/jobs.md", "__main__.py; service.py", "What useful work is inferred and what lies outside it?"),
        ("Job concept", "domain/domain-concepts/job.md", "service.py; store.py", "What identifies one requested job?"),
        ("Caller", "domain/domain-participants/caller.md", "__main__.py", "What contribution is observed without inventing authority?"),
        ("Job capability", "domain/required-capabilities/manage-job.md", "service.py", "What outcomes can a caller obtain under which conditions?"),
        ("Preservation intent", "domain/intentions/preserve-outcome.md", "service.py; test_job_runner.py", "What intent is inferred without claiming a human commitment or exactly-once guarantee?"),
        ("Admission and execution rules", "domain/domain-rules/admission-execution.md", "service.py; store.py", "Which restrictions and exceptions govern admission and execution?"),
    ],
    "verification": [
        ("Command tests", "verification/tests/command-tests.md", "test_job_runner.py", "What kind of tests do these command scenarios define, which subjects do they target, and where are the tests?"),
    ],
}


def handoff(group, *, examined):
    rows = []
    for subject, facet, entries, question in SUBJECTS[group]:
        disposition = f"Examined: [retained account](.assurance/model/{facet})" if examined else "pending"
        rows.append(f"| {subject} | {facet.split('/')[0]}/{facet.split('/')[1]} | {entries} | {question} | {disposition} |")
    inquiry = ("1. Submit: followed ID/operation/input guards, load, duplicate check, queued creation and save.\n"
               "2. Show: followed missing-ID rejection and read-only return, including failed jobs.\n"
               "3. Run: followed queued guard, running save, operation dispatch, JobError failure and terminal save.\n"
               "4. Persistence follow-up: checked missing/invalid/read-failed stores, temporary replacement and write errors.\n"
               "5. Boundary follow-up: checked CLI JSON/exit distinctions, integer parsing and interrupted running records.\n"
               "These paths finish the six declared subjects. Detailed loop traces, concurrent writers and fsync durability are outside the examination."
               if group == "state-and-subsystem" else
               "Examined each declared question against its supporting source; retained conditions preserve the meaning of the account and distinguish available checking from execution.")
    return f"""# Job Runner: {group}

## Outcome

{'Author-complete within the declared questions; continue downstream.' if examined else 'Discovery complete; examination remains pending for every declared subject.'}

## Basis

Read [source binding](.assurance/model/source.yaml), [selected releases](.assurance/model/corpus-context.yaml)
and [shared eligibility](.assurance/source-inventory.yaml). All paths are repository-relative;
entry filenames below locate the fixtures/job_runner/job_runner package, except
test_job_runner.py at the repository root. State owns executor and check receipts.

## Coverage

### Declared subject scope

The bounded source is the Job Runner package and its command tests. Descriptive
README prose is excluded; no generated source, migration or deployment definition
was found within the selected fixture. Required subjects were declared before traversal.

| Required subject | Area and kind | Supporting source | Required question | Disposition |
| --- | --- | --- | --- | --- |
{chr(10).join(rows)}

### Examined behavior and limits

{inquiry if examined else 'No examination is complete. The next executor follows the table, including negative paths, before assigning dispositions.'}

### Deferred connections

{'Reconciliation must connect stored-job meaning to the inferred domain concept and verify cross-group support. Later groups are not yet constructed by this handoff.' if group == 'state-and-subsystem' else 'Reconciliation owns cross-group identity, support, and dependency closure; this handoff does not rewrite earlier discovery.'}

## Validation

{'Bounded self-review checked every declared question, source-supported limits and deferred ownership.' if examined else 'Discovery has no author-completion or conformance claim.'}
Current diagnostics belong to validation.yaml; this phase receipt belongs to state.yaml.

## Unresolved Findings

<a id="running-recovery"></a>
Running-job recovery remains outside the source capability. The state and runtime
Facets preserve this limit; no workflow may infer retry from persistence alone.
"""


def assessment(kind, coverage, *, pending=None):
    return f"""# Job Runner {kind}

## Outcome

{'Complete within the declared fixture scope and retained qualifications.' if pending is None else 'Incomplete; resume the retained examination before completion.'}

## Basis

Use model/source.yaml, model/corpus-context.yaml and state.yaml for normalized
source, release, executor and receipt values. Construction handoffs retain discovery.

## Coverage

{coverage}

## Validation

{'Bounded self-review checked support, explicit dependencies, pending obligations, and the distinction between test availability and execution.' if pending is None else 'Author self-review remains pending until the retained examination is complete.'}
validation.yaml holds current diagnostics; state.yaml retains completion evidence.

## Unresolved Findings

{'No unowned required examination remains in this fixture scope.' if pending is None else 'Pending: ' + pending}
Interrupted running jobs, concurrent writers and fsync durability remain explicit
system limitations.
"""


def lifecycle(source, operation, *args):
    return subprocess.run([sys.executable, "-I", "-m", "continuous_assurance", "modeler", "lifecycle",
                           operation, "--source-root", str(source), "--exclusive", *args],
                          cwd=source, capture_output=True, text=True, timeout=120)


def begin(source, operation, *, producer="fixture-author", error=None, **options):
    args = ["--operation", operation, "--producer", producer]
    if operation == "review":
        args.extend(["--independence", "Synthetic isolated review identity for protocol qualification; no LLM review claim."])
    for key, value in options.items():
        args.extend(["--" + key.replace("_", "-"), value])
    result = lifecycle(source, "begin", *args)
    if error:
        assert result.returncode == 2 and not result.stdout, result
        assert json.loads(result.stderr)["error"]["code"] == error, result.stderr
        return
    assert result.returncode == 0, result.stderr
    return Lifecycle(source, exclusive=True), json.loads(result.stdout)["attempt"]


def finish(tool, attempt, *, expected="complete", **options):
    args = ["--attempt", attempt, "--self-review", "pass", "--action", "Continue with the retained semantic obligations."]
    for key, value in options.items():
        args.extend(["--" + key.replace("_", "-"), value])
    result = lifecycle(tool.workspace.source, "finish", *args)
    assert result.returncode == (0 if expected == "complete" else 2), result.stderr
    assert json.loads(result.stdout)["outcome"] == expected, load_yaml(tool.workspace.root / "validation.yaml")
    return Lifecycle(tool.workspace.source, exclusive=True)


def dependencies(root, area, targets):
    path = root / "model/corpus-context.yaml"
    value = load_yaml(path)
    for perspective in value["perspective"]:
        if perspective["semantic_area"] == "area:" + area:
            perspective["depends_on"] = [{"target": "job-runner:" + t} for t in targets]
    write(path, value)


def commit(source, *paths):
    git(source, "add", *paths)
    git(source, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "Fixture change")
    return git(source, "rev-parse", "HEAD")


def test_job_runner_phase_boundaries_repeated_maintenance_and_resume(tmp_path):
    exercise_job_runner(tmp_path)


def exercise_job_runner(tmp_path, *, after_reconciliation=None):
    """Run the shared fixture. An installed-wheel caller can inspect the first baseline."""
    started = monotonic()
    source = tmp_path / "source"
    shutil.copytree(FIXTURE / "job_runner", source / "fixtures/job_runner")
    shutil.copy2(FIXTURE.parent / "test_job_runner.py", source / "test_job_runner.py")
    git(source, "init", "-qb", "main")
    git(source, "config", "core.autocrlf", "false")
    initial = commit(source, ".")
    prepared = subprocess.run([sys.executable, "-I", "-m", "continuous_assurance", "modeler", "workspace", "prepare",
                               "--source-directory", str(source), "--source-scope", ".", "--modeler", "compact",
                               "--corpus-id", "corpus:job-runner", "--namespace", "job-runner",
                               "--system-id", "job-runner:system", "--repository-id", "repo:job-runner"],
                              cwd=source, text=True, capture_output=True, timeout=30, check=True)
    root = Path(json.loads(prepared.stdout)["model_root"])
    assert not root.is_relative_to(source)
    policy = {"schema": inventory.SCHEMA, "enumeration_complete": False, "boundaries": [], "file_groups": [
        {"globs": ["**/*.py"], "kind": "regular-file", "category": "production-source", "classification_basis": "Executable fixture and tests",
         "selection": "included", "selection_reason": "All source-derived support in this scope"},
        {"globs": ["**/*.md"], "kind": "regular-file", "category": "other", "classification_basis": "Descriptive fixture prose",
         "selection": "excluded", "selection_reason": "Executable-source profile"}]}
    measurements, previous = [], {}
    export_directory = os.getenv("LIFECYCLE_QUALIFICATION_DIR")
    export = Path(export_directory) if export_directory else None

    def boundary(name, expected):
        paths = [root / p for p in ("model/corpus-context.yaml", "model/source.yaml", "model/source-references.yaml",
                  "source-inventory.yaml", "state.yaml", "validation.yaml", *RECORDS) if (root / p).is_file()]
        current = {p.relative_to(root).as_posix(): sha256(p.read_bytes()).hexdigest() for p in paths}
        assert len(current) == expected
        assert all(p.relative_to(root).as_posix() in current
                   or p.is_relative_to(root / "model") and p.suffix == ".md"
                   for p in root.rglob("*") if p.is_file())
        assert not (root / "validation").exists()
        assert not list(root.rglob(".#model-lifecycle-*"))
        measurements.append({"boundary": name, "managed_files": len(current), "managed_bytes": sum(p.stat().st_size for p in paths),
            "changed_files": sum(previous.get(p) != digest for p, digest in current.items()), "elapsed_seconds": round(monotonic() - started, 3)})
        previous.clear(); previous.update(current)
        if export:
            destination = export / name / ".assurance"
            shutil.copytree(root, destination, dirs_exist_ok=True)

    tool, attempt = begin(source, GROUPS[0])
    tool.write_semantic_record(attempt, handoff(GROUPS[0], examined=False))
    tool.refresh_inventory(attempt, policy)
    tool.checkpoint(attempt, action="Examine the six declared subject questions and their negative paths.")
    boundary("00-discovery", 5)
    tool, resumed = begin(source, GROUPS[0], producer="fixture-second-executor", resume=attempt)
    assert resumed == attempt and "| Stored job |" in (root / tool.state["attempt"]["record"]).read_text()
    anchors = {"service": "service.py", "store": "store.py", "cli": "__main__.py", "sum": "sum_integers.py", "errors": "__init__.py"}
    for name, filename in anchors.items():
        references.update(tool, attempt, path="fixtures/job_runner/job_runner/" + filename, identity="job-runner:" + name)
    references.update(tool, attempt, path="test_job_runner.py", identity="job-runner:checks")
    references.update(tool, attempt, path="fixtures/job_runner/job_runner/service.py", start=38, end=55, identity="job-runner:service-transition")
    for group in GROUPS:
        if group != GROUPS[0]:
            tool, attempt = begin(source, group)
            tool.write_semantic_record(attempt, handoff(group, examined=False))
            tool.checkpoint(attempt, action="Examine this group's declared questions.")
        for area in AREAS[group]:
            shutil.copytree(FIXTURE / "job_runner_model/model" / area, root / "model" / area)
        if group == GROUPS[0]:
            dependencies(root, "subsystem-design", ["state-management"])
        if group == "verification":
            dependencies(root, "verification", ["domain", "subsystem-design", "subsystem-interfaces"])
        tool.write_semantic_record(attempt, handoff(group, examined=True))
        tool.refresh_inventory(attempt, policy)
        tool = finish(tool, attempt)
        if group == GROUPS[0]:
            boundary("01-state-and-subsystem", 7)
            assert set(tool.state["phases"]) == {GROUPS[0]}
    boundary("02-construction", 10)
    original_handoff = (root / "construction/state-and-subsystem/handoff.md").read_bytes()
    tool, attempt = begin(source, "reconciliation")
    state_path = root / "model/state-management/state-elements/job.md"
    state_path.write_text(state_path.read_text() + """

## relationships

| Key | Source | Predicate | Target | Context | Conditions | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| represents-job | [State](corpus:/state-management/state-elements/job.md#state-definition) | state-management:represents-concept | [Concept](corpus:/domain/domain-concepts/job.md#concept-definition) | The stored occurrence retains one requested job and its outcome, scoped to the selected store. | None. | [Service](corpus:job-runner:service) |
""")
    dependencies(root, "state-management", ["domain"])
    tool.write_semantic_record(attempt, assessment("reconciliation", "Connected stored-job meaning to the inferred job concept. Checked the shared ID/store boundary, command results, running interruption limit, relationship evidence and explicit dependencies. Construction discovery remains unchanged; its deferred connection is now resolved here."))
    tool = finish(tool, attempt)
    assert tool.state["last_success"]["source_revision"]["commit"] == initial
    baseline_release = load_yaml(root / "validation.yaml")["software_release"]
    assert tool.state["last_success"]["software_release"] == baseline_release
    missing = deepcopy(tool.state)
    del missing["last_success"]["software_release"]
    faults = validate_payload(TOOLING, "model-lifecycle-state", missing)
    assert [(item["code"], item["pointer"]) for item in faults] == [("corpus.schema-invalid", "/last_success")]
    assert (root / "construction/state-and-subsystem/handoff.md").read_bytes() == original_handoff
    boundary("03-reconciliation", 11)
    if after_reconciliation is not None:
        after_reconciliation(source)
    original_handoffs = {path: (root / path).read_bytes() for path in RECORDS if path.startswith("construction/")}
    original_facets = {p.relative_to(root): p.read_bytes() for p in (root / "model").rglob("*.md")}

    def run_review(identity, supersedes=None):
        tool, attempt = begin(source, "review", producer=identity)
        current = tool.state["attempt"]
        rows = current.get("prior_review") or [dict(zip(review.COLUMNS, ("bounded-support", identity,
            current["checkpoint"]["candidate"], review.scope_label(current), resource_key(current["checkpoint"]["resources"]), current["producer"]["independence"],
            "current", "Fixture account preserves admitted scope, evidence and limits; synthetic protocol assessment.")))]
        if supersedes:
            rows = [{**r, "Disposition": "reused", "Current judgment": "Rechecked current candidate support and retained origin; no changed semantic conclusion."} for r in rows]
        table = "| " + " | ".join(review.COLUMNS) + " |\n| " + " | ".join("---" for _ in review.COLUMNS) + " |\n"
        table += "\n".join("| " + " | ".join(r[c] for c in review.COLUMNS) + " |" for r in rows)
        tool.write_semantic_record(attempt, assessment("review", f"Review identity: {identity}\nSupersedes: {supersedes or 'none'}\n\n" + table))
        tool = finish(tool, attempt, review_identity=identity, **({"supersedes": supersedes} if supersedes else {}))
        return tool

    tool = run_review("fixture-reviewer-A")
    boundary("04-review", 12)
    first_origin = review.conclusions((root / "review.md").read_text())[0]
    tool = run_review("fixture-reviewer-B", "fixture-reviewer-A")
    assert review.conclusions((root / "review.md").read_text())[0]["Origin reviewer"] == first_origin["Origin reviewer"]
    snapshot = read_workspace(WorkspaceSelection.load(source, tooling_root=TOOLING)).snapshot
    result = GraphAccess(snapshot, tooling_root=TOOLING).query(GraphQuery(snapshot.id, "file-evidence",
        source_files=(EvidenceFileSelection("repo:job-runner", "fixtures/job_runner/job_runner/service.py"),))).to_payload()
    assert {r["consumer_kind"] for r in result["records"]} >= {"aspect", "relationship-claim"}

    amendments = []
    capability = root / "model/subsystem-design/local-capabilities/operations.md"
    component = root / "model/subsystem-design/components/job-service.md"
    checking = root / "model/verification/tests/command-tests.md"
    tests = source / "test_job_runner.py"
    uppercase_case = '    ("uppercase", "Hello world", "HELLO WORLD"),\n'
    reverse_case = '    ("reverse", "AbC", "CbA"),\n'
    lowercase_case = '    ("lowercase", "HeLLo", "hello"),\n'
    reverse_work = 'Reverse returns the input in reverse order ([implementation](corpus:job-runner:reverse)). '
    operation_work = 'Available operations uppercase text or sum integers.'
    reverse_support = ' [Reverse implementation](corpus:job-runner:reverse)'
    reverse_evidence = '- [reverse implementation](corpus:job-runner:reverse)\n'
    for index in (1, 2):
        service = source / "fixtures/job_runner/job_runner/service.py"
        if index == 1:
            (source / "fixtures/job_runner/job_runner/reverse.py").write_text('def reverse(text):\n    return text[::-1]\n')
            service.write_text(service.read_text().replace('MAX_INPUT_LENGTH = 200', 'from .reverse import reverse\n\nMAX_INPUT_LENGTH = 200').replace('"uppercase": str.upper', '"reverse": reverse, "uppercase": str.upper'))
            tests.write_text(tests.read_text().replace(uppercase_case, uppercase_case + reverse_case))
            amendments.append("Added reverse: a newly eligible module and operation subject; discovery examined full-string reversal, dispatch and retained string result. Existing JobError and interrupted-running limits still apply.")
        else:
            service.write_text(service.read_text().replace('MAX_INPUT_LENGTH = 200', 'MAX_INPUT_LENGTH = 256'))
            tests = source / "test_job_runner.py"
            tests.write_text(tests.read_text().replace('"a" * 201', '"a" * 257'))
            amendments.append("Raised the input limit to 256. Rechecked admission, the local capability, the domain rule, and the new out-of-range input in the command scenario.")
        target = commit(source, "fixtures", "test_job_runner.py")
        with patch("importlib.metadata.version", return_value="9.9.9"), patch.object(
            maintenance, "qualify_recorded_graph", wraps=maintenance.qualify_recorded_graph
        ) as qualify:
            impact = plan(Lifecycle(source), target)
        assert qualify.call_args.args[1]["software_release"] == baseline_release
        assert impact["analysis_complete"] and any(e["consumers"] for e in impact["entries"])
        if index == 1:
            assert any(e["path"].endswith("reverse.py") and e["membership"] for e in impact["entries"])
        tool, attempt = begin(source, "maintenance", producer="fixture-maintainer", target=target)
        tool.write_semantic_record(attempt, assessment("maintenance", "\n\n".join(amendments)))
        tool.checkpoint(attempt, action="Examine the retained change and consumer obligations before editing Facets.")
        if index == 1:
            references.update(tool, attempt, path="fixtures/job_runner/job_runner/reverse.py", identity="job-runner:reverse")
            capability.write_text(capability.read_text().replace(operation_work, reverse_work + operation_work).replace(
                '- [sum implementation](corpus:job-runner:sum)\n', '- [sum implementation](corpus:job-runner:sum)\n' + reverse_evidence))
            component.write_text(component.read_text().replace('uppercase conversion or integer summing', 'uppercase conversion, string reversal or integer summing').replace(
                '| [Service](corpus:job-runner:service) |', '| [Service](corpus:job-runner:service)' + reverse_support + ' |'))
            checking.write_text(checking.read_text().replace('uppercase and integer execution', 'uppercase, reverse and integer execution'))
        else:
            rule = root / "model/domain/domain-rules/admission-execution.md"
            rule.write_text(rule.read_text().replace('1–200', '1–256'))
        # The relationship's selected source range is deliberately repaired after source insertions.
        start = service.read_text().splitlines().index('def run(path, job_id):') + 1
        references.update(tool, attempt, path="fixtures/job_runner/job_runner/service.py", start=start,
                          end=len(service.read_text().splitlines()), identity="job-runner:service-transition")
        tool.refresh_inventory(attempt, policy)
        tool.checkpoint(attempt, action="Complete current amendment and dependency checks.")
        tool = finish(tool, attempt)
        assert tool.state["last_success"]["source_revision"]["commit"] == target
        assert tool.state["phases"]["review"]["applicability"] == "stale"
        assert all(amendment in (root / "maintenance.md").read_text() for amendment in amendments)
        boundary(f"0{4 + index}-maintenance", 13)
        read_workspace(WorkspaceSelection.load(source, tooling_root=TOOLING))

    # Repetition records a fresh completion judgment without changing model knowledge.
    model_before = {p.relative_to(root): p.read_bytes() for p in (root / "model").rglob("*") if p.is_file()}
    prior_receipt = deepcopy(tool.state["last_success"]["receipt"])
    assert plan(Lifecycle(source), target)["entries"] == []
    tool, attempt = begin(source, "maintenance", producer="fixture-maintainer", target=target)
    tool.write_semantic_record(attempt, assessment("maintenance", "\n\n".join(amendments) +
        "\n\nRechecked all four groups at B = T: unchanged source, support and dependencies justify reuse of the retained coverage and limitations without Facet edits."))
    tool.checkpoint(attempt, action="Refresh membership and current checks for the justified no-change result.")
    tool.refresh_inventory(attempt, policy)
    tool = finish(tool, attempt)
    assert {p.relative_to(root): p.read_bytes() for p in (root / "model").rglob("*") if p.is_file()} == model_before
    assert tool.state["last_success"]["receipt"] != prior_receipt
    assert load_yaml(root / "validation.yaml")["current_qualification"]["attempt"] == attempt
    assert all(amendment in (root / "maintenance.md").read_text() for amendment in amendments)
    boundary("07-same-target", 13)

    # A new operation inside an existing file changes knowledge without adding membership.
    service.write_text(service.read_text().replace('"uppercase": str.upper', '"lowercase": str.lower, "uppercase": str.upper'))
    tests.write_text(tests.read_text().replace(uppercase_case, uppercase_case + lowercase_case))
    target = commit(source, "fixtures", "test_job_runner.py")
    impact = plan(Lifecycle(source), target)
    service_impact = next(e for e in impact["entries"] if e["path"].endswith("service.py"))
    assert "membership" not in service_impact and service_impact["discovery_required"]
    assert {c["kind"] for c in service_impact["consumers"]} >= {"aspect", "relationship-claim"}
    amendments.append("Discovered lowercase inside the existing service registry. Inspected dispatch, the text result, and the new command scenario targeting that operation.")
    tool, attempt = begin(source, "maintenance", producer="fixture-maintainer", target=target)
    tool.write_semantic_record(attempt, assessment("maintenance", "\n\n".join(amendments)))
    tool.checkpoint(attempt, action="Update offered work, implementation ownership, and intended test focus for lowercase.")
    capability.write_text(capability.read_text().replace(operation_work, 'Lowercase returns text with letters converted to lowercase. ' + operation_work))
    component.write_text(component.read_text().replace('uppercase conversion,', 'uppercase or lowercase conversion,'))
    checking.write_text(checking.read_text().replace('uppercase, reverse', 'uppercase, lowercase, reverse'))
    tool.refresh_inventory(attempt, policy)
    tool = finish(tool, attempt)
    assert 'Lowercase returns text' in capability.read_text()
    assert 'lowercase conversion' in component.read_text() and 'lowercase, reverse' in checking.read_text()
    boundary("08-existing-file-discovery", 13)

    # A rename preserves meaning only after explicit examination and anchor repair.
    old_path = "fixtures/job_runner/job_runner/reverse.py"
    moved_path = "fixtures/job_runner/job_runner/reverse_text.py"
    (source / old_path).rename(source / moved_path)
    service.write_text(service.read_text().replace('from .reverse import', 'from .reverse_text import'))
    target = commit(source, "fixtures")
    impact = plan(Lifecycle(source), target)
    moved = next(e for e in impact["entries"] if e["path"] == old_path)
    assert any(c["kind"] == "renamed" and c["after"]["path"] == moved_path for c in moved["changes"])
    assert {c["kind"] for c in moved["consumers"]} == {"aspect", "relationship-claim"}
    baseline = deepcopy(tool.state["last_success"])
    facets_before = {p.relative_to(root): p.read_bytes() for p in (root / "model").rglob("*.md")}
    tool, attempt = begin(source, "maintenance", producer="fixture-maintainer", target=target)
    amendments.append("Examined the reverse module move: its function and dispatch behavior are unchanged. Preserve the operation and relationship identities, and repair their shared evidence locator explicitly.")
    tool.write_semantic_record(attempt, assessment("maintenance", "\n\n".join(amendments)))
    tool.refresh_inventory(attempt, policy)
    tool.checkpoint(attempt, action="Repair the moved reverse evidence anchor before completion.")
    tool = finish(tool, attempt, expected="failed")
    assert load_yaml(root / "state.yaml")["last_success"] == baseline
    assert any(d["code"] == "source-not-included" for d in load_yaml(root / "validation.yaml")["checks"]["records"]["diagnostics"])
    tool, resumed = begin(source, "maintenance", producer="fixture-maintainer", resume=attempt)
    assert resumed == attempt
    references.update(tool, attempt, path=moved_path, identity="job-runner:reverse")
    tool = finish(tool, attempt)
    anchors = load_yaml(root / "model/source-references.yaml")["source_reference"]
    assert next(a for a in anchors if a["id"] == "job-runner:reverse")["path"] == moved_path
    assert {p.relative_to(root): p.read_bytes() for p in (root / "model").rglob("*.md")} == facets_before
    boundary("09-rename-repair", 13)

    # Deletion retires supported work and its evidence consumers, not unrelated identities.
    (source / moved_path).unlink()
    service.write_text(service.read_text().replace('from .reverse_text import reverse\n', '').replace('"reverse": reverse, ', ''))
    tests.write_text(tests.read_text().replace(reverse_case, ''))
    target = commit(source, "fixtures", "test_job_runner.py")
    impact = plan(Lifecycle(source), target)
    deleted = next(e for e in impact["entries"] if e["path"] == moved_path)
    assert any(c["kind"] == "deleted" for c in deleted["changes"])
    assert {c["kind"] for c in deleted["consumers"]} == {"aspect", "relationship-claim"}
    tool, attempt = begin(source, "maintenance", producer="fixture-maintainer", target=target)
    amendments = [a for a in amendments if not a.startswith(("Added reverse:", "Examined the reverse module move:"))]
    amendments[0] = amendments[0].replace(" Reverse remains available and unchanged.", "")
    amendments.append("Removed reverse after checking its capability-description and relationship evidence consumers. Retire its addition/move amendments and unused anchor. Uppercase, lowercase, integer execution and the retained service relationship remain supported; queued jobs with removed operations still fail explicitly.")
    tool.write_semantic_record(attempt, assessment("maintenance", "\n\n".join(amendments)))
    tool.checkpoint(attempt, action="Retire reverse work and evidence while preserving other supported operations.")
    capability.write_text(capability.read_text().replace(reverse_work, '').replace(reverse_support, '').replace(reverse_evidence, ''))
    component.write_text(component.read_text().replace('conversion, string reversal or', 'conversion or').replace(reverse_support, ''))
    checking.write_text(checking.read_text().replace('lowercase, reverse and', 'lowercase and'))
    start = service.read_text().splitlines().index('def run(path, job_id):') + 1
    references.update(tool, attempt, path="fixtures/job_runner/job_runner/service.py", start=start,
                      end=len(service.read_text().splitlines()), identity="job-runner:service-transition")
    tool.refresh_inventory(attempt, policy)
    assert references.update(tool, attempt, collect=True)["removed"] == ["job-runner:reverse"]
    tool = finish(tool, attempt)
    assert 'job-runner:reverse' not in capability.read_text()
    assert '| offers-local-capability |' in component.read_text() and 'Lowercase returns text' in capability.read_text()
    boundary("10-deletion-repair", 13)

    baseline = deepcopy(tool.state["last_success"])
    service.write_text(service.read_text() + "\n# Future cancellation needs discovery; no cancellation behavior is implemented.\n")
    target = commit(source, "fixtures")
    tool, attempt = begin(source, "maintenance", producer="fixture-maintainer", target=target)
    tool.write_semantic_record(attempt, assessment("maintenance", "\n\n".join(amendments),
        pending="Inspect the new cancellation comment; do not infer an implemented cancellation capability."))
    tool.checkpoint(attempt, action="Inspect changed content and retain the pending cancellation disposition.")
    tool.fail(attempt, action="Interrupted before examination and completion; resume this attempt.")
    boundary("11-interrupted", 13)
    assert tool.state["last_success"] == baseline
    with pytest.raises(InputError):
        read_workspace(WorkspaceSelection.load(source, tooling_root=TOOLING))
    begin(source, "architecture", error="lifecycle.unfinished-operation")
    resumed, identity = begin(source, "maintenance", producer="fixture-recovery-executor", resume=attempt)
    assert identity == attempt and resumed.state["last_success"] == baseline
    assert "Pending:" in (root / "maintenance.md").read_text()
    amendments.append("Re-examined the cancellation comment and affected service claims: cancellation remains unimplemented; retained that limit without adding a capability.")
    resumed.write_semantic_record(attempt, assessment("maintenance", "\n\n".join(amendments)))
    resumed.refresh_inventory(attempt, policy)
    resumed = finish(resumed, attempt)
    assert resumed.state["last_success"]["source_revision"]["commit"] == target
    read_workspace(WorkspaceSelection.load(source, tooling_root=TOOLING))
    boundary("12-completed-resume", 13)

    # The B/T receipt survives a crash, but its digests cannot recover unsaved
    # planning obligations. Re-examine committed source before a retained recovery.
    baseline = deepcopy(resumed.state["last_success"])
    service.write_text(service.read_text() + "# Scheduling also remains outside the implemented capability.\n")
    target = commit(source, "fixtures")
    assert plan(Lifecycle(source), target)["entries"]
    tool, attempt = begin(source, "maintenance", producer="fixture-maintainer", target=target)
    planned_basis = deepcopy(tool.state["attempt"]["maintenance_basis"])
    record_before = (root / "maintenance.md").read_bytes()
    interrupted = Lifecycle(source, exclusive=True)
    with pytest.raises(ToolError) as refusal:
        plan(interrupted, target)
    assert refusal.value.code == "lifecycle.unfinished-operation"
    assert (root / "maintenance.md").read_bytes() == record_before
    assert interrupted.state["last_success"] == baseline
    with pytest.raises(InputError):
        read_workspace(WorkspaceSelection.load(source, tooling_root=TOOLING))
    before = read_before(repository_path=source, repository="repo:job-runner",
        baseline=baseline["source_revision"]["commit"], target=target,
        paths=("fixtures/job_runner/job_runner/service.py",), max_bytes=128000, limit=1000)
    assert before["complete"] and before["content_complete"]
    recovery = "Planning obligations were lost before Facet edits. Re-examined committed service changes and all current service-supported claims; the scheduling comment adds no implementation. Source, model and record checks must pass again."
    amendments.append(recovery)
    interrupted.write_semantic_record(attempt, assessment("maintenance", "\n\n".join(amendments)))
    begin(source, "maintenance", producer="fixture-recovery-executor", resume=attempt, error="lifecycle.checkpoint-drift")
    begin(source, "maintenance", producer="fixture-recovery-executor", resume=attempt,
          recovery=recovery + " This additional decision has not been retained.", error="lifecycle.recovery-record-required")
    assert load_yaml(root / "state.yaml")["last_success"] == baseline
    resumed, identity = begin(source, "maintenance", producer="fixture-recovery-executor", resume=attempt, recovery=recovery)
    assert identity == attempt
    assert resumed.state["attempt"]["maintenance_basis"] == planned_basis
    assert resumed.state["attempt"]["target_commit"] == target
    resumed.refresh_inventory(attempt, policy)
    resumed = finish(resumed, attempt)
    assert resumed.state["last_success"]["source_revision"]["commit"] == target
    assert recovery in (root / "maintenance.md").read_text()
    boundary("13-reexamined-plan", 13)
    read_workspace(WorkspaceSelection.load(source, tooling_root=TOOLING))

    changed_facets = {capability.relative_to(root), component.relative_to(root), checking.relative_to(root),
        Path("model/domain/domain-rules/admission-execution.md")}
    assert {p.relative_to(root) for p in (root / "model").rglob("*.md")} == set(original_facets)
    assert all((root / p).read_bytes() == content for p, content in original_facets.items() if p not in changed_facets)
    assert all((root / p).read_bytes() == content for p, content in original_handoffs.items())
    oracle = subprocess.run([sys.executable, "-m", "pytest", str(source / "test_job_runner.py"), "-q"],
                            cwd=tmp_path, capture_output=True, text=True, timeout=120)
    assert oracle.returncode == 0, oracle.stdout + oracle.stderr
    report = {"boundaries": measurements, "elapsed_seconds": round(monotonic() - started, 3),
        "agent_token_counts": None, "token_counter_note": "No modeling-host token counter was collected.",
        "semantic_evidence": "Authored fixture and assertions; synthetic reviewer identities, not independent LLM review.",
        "oracle": oracle.stdout.strip()}
    (tmp_path / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")
    if export:
        export.mkdir(parents=True, exist_ok=True)
        (export / "qualification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))
