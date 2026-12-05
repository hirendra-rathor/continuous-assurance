"""Qualify retained locator safety and current lifecycle record checks.

Component tests use real Markdown parsing, source-reference schemas and temporary
files. They isolate record diagnostics from lifecycle authority and model policies,
which the integration suites exercise separately.
"""
from copy import deepcopy
from hashlib import sha256
from types import SimpleNamespace

import pytest

from agent_tools.construction.references import source_reference
from agent_tools.construction.context import TOOLING
from agent_tools.errors import ToolError
from agent_tools.model_lifecycle import records
from continuous_assurance.repository_files import InputError


@pytest.fixture
def evidence(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "main.py").write_bytes(b"first\rpart\nsecond\xffpart")
    model = source / ".assurance"
    (model / "model").mkdir(parents=True)
    value = SimpleNamespace(repository=source, source=source, root=model, corpus=model,
        local_source=True, values={"source": {"repository": "repo:source", "revision": "a" * 40}},
        context={"source_reference": [], "repository": [], "layout_version": "0.9.0"}, binding={}, tooling=TOOLING,
        require_source_file=lambda target: None,
        excludes_source=lambda target: ".git" in target.relative_to(source).parts or target.is_relative_to(model))
    reference = {"id": "source:main", "title": "main.py", "source": "local-files", "repository": "repo:source",
                 "path": "main.py", "lines": {"start": 1, "end": 2}}
    repositories = [{"id": "repo:source", "url": "https://github.com/example/source"}]
    members = {"main.py": {"path": "main.py", "selection": "included"}}
    return value, reference, repositories, members


def test_local_evidence_checks_current_byte_lines_without_inventing_commit_identity(evidence):
    value, reference, repositories, members = evidence
    assert source_reference(value, reference, repositories, members) == "resolved"
    assert "revision" not in reference
    with pytest.raises(ToolError, match="source-line-out-of-range"):
        source_reference(value, {**reference, "lines": {"start": 1, "end": 3}}, repositories, members)


@pytest.mark.parametrize("fault", [None, "pending", "prior-attempt", "old-path", "prose", "fenced", "quoted", "wrong-section"])
def test_added_coverage_requires_current_explicit_examination(tmp_path, fault):
    attempt = {"id": "current", "maintenance_basis": {"scope_additions": {"areas": [
        {"responsibility": "Run | jobs", "paths": ["src/new"]}]}}}
    content = "### Scope additions\n\n| Attempt | Responsibility | Path | Status |\n| --- | --- | --- | --- |\n"
    content += "| current | Run \\| jobs | src/new | examined |\n"
    if fault == "pending":
        content = content.replace("examined", "pending")
    elif fault == "prior-attempt":
        content = content.replace("current", "previous")
    elif fault == "old-path":
        content = content.replace("src/new", "src/old")
    elif fault == "prose":
        content = "Run | jobs was previously examined in src/old. Run | jobs is pending in src/new.\n"
    elif fault == "fenced":
        content = "```markdown\n" + content + "```\n"
    elif fault == "quoted":
        content = "\n".join("> " + line for line in content.splitlines())
    elif fault == "wrong-section":
        content = content.replace("Scope additions", "Prior work")
    path = tmp_path / "maintenance.md"
    path.write_text("## Coverage\n\n" + content)
    if fault:
        with pytest.raises(ToolError, match="lifecycle.scope-examination-missing"):
            records.check_scope_examination(path, attempt)
    else:
        records.check_scope_examination(path, attempt)


@pytest.mark.parametrize("change,code", [
    ({"repository": "repo:other"}, "source-repository-mismatch"),
    ({"path": "../escape"}, "invalid-source-reference"),
    ({"path": "/absolute"}, "invalid-source-reference"),
    ({"path": "missing.py"}, "source-not-included"),
    ({"lines": {"start": 2, "end": 1}}, "source-line-out-of-range"),
    ({"lines": {"start": True, "end": 2}}, "invalid-source-reference"),
    ({"revision": "a" * 40}, "invalid-source-reference"),
])
def test_local_evidence_rejects_wrong_identity_paths_and_ranges(evidence, change, code):
    value, reference, repositories, members = evidence
    with pytest.raises(ToolError, match=code):
        source_reference(value, {**reference, **change}, repositories, members)


@pytest.mark.parametrize("kind,code", [("excluded", "source-not-included"),
    ("symlink", "symlink-path"), ("metadata", "source-excluded"),
    ("scope", "source-outside-boundary"), ("repository", "source-repository-mismatch")])
def test_source_boundary_checks_survive_writer_retirement(evidence, kind, code):
    value, reference, repositories, members = evidence
    if kind == "excluded":
        members["main.py"]["selection"] = "excluded"
    elif kind == "symlink":
        (value.source / "alias.py").symlink_to("main.py")
        reference["path"] = "alias.py"
    elif kind == "metadata":
        (value.source / ".git").mkdir()
        (value.source / ".git/config").write_text("metadata")
        reference["path"] = ".git/config"
    elif kind == "scope":
        value.source = value.repository / "narrow"
        value.source.mkdir()
    else:
        repositories = []
    with pytest.raises(ToolError, match=code):
        source_reference(value, reference, repositories, members)


@pytest.mark.parametrize("repository_url", ["https://github.com/example/source", "https://github.com/example/source.git/",
                                          "git@github.com:/example/source.git"])
def test_immutable_references_require_the_selected_revision_and_supported_host(evidence, repository_url):
    value, _, repositories, members = evidence
    repositories[0]["url"] = repository_url
    reference = {"id": "source:main", "revision": "a" * 40,
                 "uri": "https://github.com/example/source/blob/" + "a" * 40 + "/main.py#L1-L2"}
    assert source_reference(value, reference, repositories, members) == "unsupported-immutable-source-verification"
    value.local_source = False
    assert source_reference(value, reference, repositories, members) == "resolved"
    with pytest.raises(ToolError, match="source-revision-mismatch"):
        source_reference(value, {**reference, "revision": "b" * 40}, repositories, members)
    with pytest.raises(ToolError, match="source-url-revision-mismatch"):
        source_reference(value, {**reference, "uri": reference["uri"].replace("a" * 40, "b" * 40)}, repositories, members)
    assert source_reference(value, {**reference, "uri": "https://other.example/main.py"}, repositories, members) == "unsupported-source-locator"


def record_fixture(evidence):
    value, _, _, members = evidence
    record = "reconciliation.md"
    path = value.root / record
    path.write_text("# Assessment\n\n" + "\n".join("## " + h + "\n\nDetails.\n" for h in records.HEADINGS))
    state = {"phases": {}, "attempt": {"record": record}}
    expansion = {"files": list(members.values()), "diagnostics": [],
                 "enumeration_complete": True, "enumeration_verified": True}
    return value, state, {"architecture": expansion}, path


def test_current_record_resolves_source_links_and_aggregates_independent_faults(evidence):
    value, state, expansions, path = record_fixture(evidence)
    path.write_text(path.read_text() + "\n[Entry](main.py#L1-L2) [Own finding](#unresolved-findings)\n")
    assert records.check(value, state, expansions, operation="reconciliation")["outcome"] == "pass"
    path.write_text(path.read_text().replace("main.py#L1-L2", "main.py#L1-L3") + "[Missing](absent.py)\n")
    expansions["architecture"]["enumeration_complete"] = False
    result = records.check(value, state, expansions, operation="reconciliation")
    assert result["outcome"] == "fail"
    assert {"source-line-out-of-range", "missing-source-locator", "inventory-incomplete"} <= {d["code"] for d in result["diagnostics"]}
    # A fatal record prerequisite does not suppress independent inventory faults.
    path.unlink()
    result = records.check(value, state, expansions, operation="reconciliation")
    assert result["coverage"] == "partial" and result["skipped"] == ["record:reconciliation.md"]
    assert "inventory-incomplete" in {d["code"] for d in result["diagnostics"]}
    # An unusable handoff also leaves independent Facet evidence checks active.
    reference = deepcopy(evidence[1])
    reference["lines"]["end"] = 3
    value.binding["repository"] = "repo:source"
    value.context.update(source_reference=[reference], repository=evidence[2])
    facet = value.root / "model/architecture/context.md"
    facet.parent.mkdir()
    facet.write_text("[support](corpus:source:main)\n")
    before = deepcopy((state, expansions, value.context))
    result = records.check(value, state, expansions, operation="reconciliation")
    assert result["skipped"] == ["record:reconciliation.md"]
    assert {"inventory-incomplete", "source-line-out-of-range"} <= {d["code"] for d in result["diagnostics"]}
    assert (state, expansions, value.context) == before


@pytest.mark.parametrize("ending,bom", [("\n", ""), ("\r\n", ""), ("\r\n", "\ufeff")])
def test_completed_record_keeps_its_original_source_basis(evidence, ending, bom):
    value, state, expansions, path = record_fixture(evidence)
    path.write_text(path.read_text() + "[Original entry point](renamed.py)\n")
    path.write_bytes((bom + path.read_text().replace("\n", ending)).encode("utf-8"))
    state["phases"]["reconciliation"] = {"record": path.name, "record_digest": sha256(path.read_bytes()).hexdigest()}
    current = value.root / "maintenance.md"
    current.write_text(path.read_text().replace("renamed.py", "main.py"))
    state["attempt"]["record"] = current.name
    assert records.check(value, state, expansions, operation="maintenance")["outcome"] == "pass"


def test_large_source_without_lines_opens_without_reading(evidence, monkeypatch):
    from agent_tools.construction import references
    from continuous_assurance import repository_files

    value, reference, repositories, members = evidence
    reference = {key: item for key, item in reference.items() if key != "lines"}
    monkeypatch.setattr(repository_files, "DEFAULT_CAPTURE_LIMITS", repository_files.CaptureLimits(file_bytes=1))
    acquire = references.open_file
    opened = []

    def observe(path):
        opened.append(path)
        return acquire(path)

    monkeypatch.setattr(references, "open_file", observe)
    monkeypatch.setattr(references, "bounded_file_read", lambda stream: pytest.fail("A bare source link reads no bytes"))
    assert source_reference(value, reference, repositories, members) == "resolved"
    assert records.source_locator(value, "main.py", {"architecture": {"files": list(members.values())}}) == "resolved"
    assert opened == [value.source / "main.py"] * 2


@pytest.mark.parametrize("grows", [False, True])
def test_line_range_over_input_limit_remains_unverified(evidence, monkeypatch, grows):
    from agent_tools.construction import references

    value, reference, repositories, members = evidence
    value, state, expansions, record = record_fixture(evidence)
    value.binding = {"repository": "repo:source", "scope": "."}
    source = value.source / "main.py"
    source.write_bytes(b"x" if grows else b"x" * 65)
    record.write_text(record.read_text() + "[Entry](main.py#L1)\n")
    value.context.update(repository=repositories, source_reference=[reference])
    facet = value.root / "model/architecture/context.md"
    facet.parent.mkdir()
    facet.write_text("[source](corpus:source:main)\n")
    # Isolate the source budget from the independently bounded Markdown reader.
    bounded = references.bounded_file_read
    reads = []
    acquire = references.open_file

    class Stream:
        def __init__(self, path):
            self.stream = acquire(path)
        def __enter__(self):
            return self
        def __exit__(self, *exc):
            self.stream.close()
        def fileno(self):
            return self.stream.fileno()
        def read(self, size):
            reads.append(size)
            return b"x" * size

    monkeypatch.setattr(references, "open_file", Stream)
    monkeypatch.setattr(references, "bounded_file_read", lambda stream: bounded(stream, limit=64))
    result = records.check(value, state, expansions, operation="reconciliation")
    assert result["outcome"] == "incomplete" and result["coverage"] == "partial"
    assert set(result["skipped"]) == {"entry-point:main.py#L1", "source:source:main"}
    assert {d["code"] for d in result["diagnostics"]} == {"corpus.input-limit-exceeded"}
    assert all(d["severity"] == "warning" for d in result["diagnostics"])
    assert reads == ([65, 65] if grows else [])


@pytest.mark.parametrize("locator,code", [("/absolute", "invalid-source-locator"),
    ("../outside", "outside-root"), ("main.py?query=x", "invalid-source-locator"),
    (".assurance", "source-excluded")])
def test_current_entry_points_are_contained_and_relative(evidence, locator, code):
    value, _, expansions, _ = record_fixture(evidence)
    with pytest.raises(ToolError, match=code):
        records.source_locator(value, locator, expansions)


def test_current_record_uses_its_own_group_eligibility(evidence):
    value, state, expansions, path = record_fixture(evidence)
    path.write_text(path.read_text() + "[Entry point](main.py)\n")
    expansions["verification"] = deepcopy(expansions["architecture"])
    expansions["architecture"]["files"][0]["selection"] = "excluded"
    assert records.check(value, state, expansions, operation="verification")["outcome"] == "pass"
    result = records.check(value, state, expansions, operation="architecture")
    assert {d["code"] for d in result["diagnostics"]} == {"source-not-included"}


def test_lifecycle_entrypoints_load_without_an_earlier_corpus_loader_import():
    import subprocess
    import sys
    for name in ("agent_tools.model_lifecycle.records", "agent_tools.model_lifecycle.command",
                 "continuous_assurance.model_workspace.lifecycle"):
        result = subprocess.run([sys.executable, "-c", "import " + name], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr


def test_unreadable_current_entry_point_leaves_partial_record_coverage(evidence, monkeypatch):
    value, state, expansions, path = record_fixture(evidence)
    path.write_text(path.read_text() + "[Entry point](main.py)\n")
    from agent_tools.construction import references
    original = references.open_file
    def denied(path, *args, **kwargs):
        if path == value.source / "main.py":
            raise PermissionError("source is unreadable")
        return original(path, *args, **kwargs)
    monkeypatch.setattr(references, "open_file", denied)
    result = records.check(value, state, expansions, operation="reconciliation")
    assert result["outcome"] == "fail" and result["coverage"] == "partial"
    assert result["skipped"] == ["entry-point:main.py"]


@pytest.mark.parametrize("source_path", ["config/input.yaml", "validation/rules.py", "model/source.yaml", "construction/build.py"])
def test_source_entry_point_names_never_select_lifecycle(evidence, source_path):
    value, state, expansions, record = record_fixture(evidence)
    source = value.source / source_path
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_text("source\n")
    expansions["architecture"]["files"].append({"path": source_path, "selection": "included"})
    record.write_text(record.read_text() + f"[entry]({source_path})\n")
    assert records.check(value, state, expansions, operation="reconciliation")["outcome"] == "pass"


def test_future_record_mentions_are_prose_but_explicit_links_require_existing_targets(evidence):
    value, state, expansions, record = record_fixture(evidence)
    mentions = "Next: `reconciliation.md`, `review.md`, `maintenance.md`, and `model/input.yaml`.\n"
    record.write_text(record.read_text() + mentions + "[checks](.assurance/validation.yaml)\n")
    assert records.check(value, state, expansions, operation="reconciliation")["outcome"] == "pass"
    record.write_text(record.read_text() + "[missing](.assurance/review.md)\n")
    result = records.check(value, state, expansions, operation="reconciliation")
    assert {d["code"] for d in result["diagnostics"]} == {"missing-record-locator"}


@pytest.mark.parametrize("failure", [
    None, ToolError("source-unavailable", "Fixture lookup failed."),
    InputError("source-unavailable", "Fixture lookup failed."),
    OSError("Fixture lookup failed."), ValueError("Fixture lookup failed."),
], ids=["success", "tool-error", "input-error", "os-error", "value-error"])
def test_repeated_local_citations_share_one_tracked_file_query(evidence, monkeypatch, failure):
    value, reference, repositories, _ = evidence
    value, state, expansions, record = record_fixture(evidence)
    value.binding = {"repository": "repo:source", "target_commit": "a" * 40, "scope": "."}
    value.context.update(repository=repositories, source_reference=[reference])
    area = value.root / "model/architecture"
    area.mkdir()
    for name in ("one.md", "two.md"):
        (area / name).write_text("[evidence](corpus:source:main) [again](corpus:source:main)\n")
    record.write_text(record.read_text() + "[entry point](main.py#L1)\n")
    calls = []
    def tracked(*args):
        calls.append(args)
        if failure is not None:
            raise failure
        return frozenset({"main.py"})
    monkeypatch.setattr(records, "committed_files", tracked)
    result = records.check(value, state, expansions, operation="reconciliation")
    if failure is None:
        assert result["outcome"] == "pass"
    else:
        assert result["outcome"] == "fail"
        assert {d["code"] for d in result["diagnostics"]} == {getattr(failure, "code", "source-check-unavailable")}
        assert {d["path"] for d in result["diagnostics"]} == {
            "reconciliation.md", "model/architecture/one.md", "model/architecture/two.md"}
    assert len(calls) == 1
    monkeypatch.setattr(records, "committed_files", lambda *args: frozenset({"other.py"}))
    result = records.check(value, state, expansions, operation="reconciliation")
    assert {d["code"] for d in result["diagnostics"]} == {"uncommitted-source-evidence"}
    monkeypatch.setattr(records, "committed_files", lambda *args: frozenset({"main.py"}))
    assert records.check(value, state, expansions, operation="reconciliation")["outcome"] == "pass"


@pytest.mark.parametrize("repository_url", ["https://github.com/example/source.git/", "git@github.com:/example/source.git"])
def test_record_citations_share_repository_url_normalization(evidence, monkeypatch, repository_url):
    _, _, repositories, _ = evidence
    value, state, expansions, _ = record_fixture(evidence)
    repositories[0]["url"] = repository_url
    reference = {"id": "source:main", "revision": "a" * 40,
                 "uri": "https://github.com/example/source/blob/" + "a" * 40 + "/main.py#L1-L2"}
    value.binding = {"repository": "repo:source", "target_commit": "a" * 40, "scope": "."}
    value.context.update(repository=repositories, source_reference=[reference])
    area = value.root / "model/architecture"
    area.mkdir()
    (area / "entry.md").write_text("[evidence](corpus:source:main)\n")
    monkeypatch.setattr(records, "committed_files", lambda *args: frozenset({"main.py"}))
    assert records.check(value, state, expansions, operation="reconciliation")["outcome"] == "pass"
    reference["uri"] = reference["uri"].replace("example/source", "example/other")
    result = records.check(value, state, expansions, operation="reconciliation")
    assert result["skipped"] == ["source:source:main"]
    assert {d["code"] for d in result["diagnostics"]} == {"unsupported-immutable-source-verification"}


@pytest.mark.parametrize("locator", ["main.py#L1", "other/.config#L1"])
def test_entry_points_require_committed_files_even_if_inventory_was_forged(evidence, monkeypatch, locator):
    value, state, expansions, path = record_fixture(evidence)
    relative = locator.split("#")[0]
    target = value.source / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("source\n")
    expansions["architecture"]["files"].append({"path": relative, "selection": "included"})
    path.write_text(path.read_text() + f"\n[Entry]({locator})\n")
    value.binding = {"repository": "repo:source", "target_commit": "a" * 40}
    monkeypatch.setattr(records, "committed_files", lambda *args: frozenset({relative}))
    assert records.check(value, state, expansions, operation="reconciliation")["outcome"] == "pass"
    monkeypatch.setattr(records, "committed_files", lambda *args: frozenset())
    rejected = records.check(value, state, expansions, operation="reconciliation")
    assert {d["code"] for d in rejected["diagnostics"]} == {"uncommitted-source-evidence"}


@pytest.mark.parametrize("locator", ["other/.assurance/real.py#L1", ".factory/output.py#L1", "other/.factory"])
def test_hidden_directory_evidence_is_rejected_even_if_inventory_was_forged(evidence, locator):
    value, state, expansions, path = record_fixture(evidence)
    relative = locator.split("#")[0]
    target = value.source / relative
    if "#" in locator:
        target.parent.mkdir(parents=True)
        target.write_text("source\n")
    else:
        target.mkdir(parents=True)
        relative += "/file.py"
        (target / "file.py").write_text("source\n")
    expansions["architecture"]["files"].append({"path": relative, "selection": "included"})
    path.write_text(path.read_text() + f"\n[Entry]({locator})\n")
    result = records.check(value, state, expansions, operation="reconciliation")
    assert {d["code"] for d in result["diagnostics"]} == {"source-excluded"}


@pytest.mark.parametrize("source_path,excluded", [
    (".factory/output.py", True), ("other/.assurance/real.py", True),
    ("other/.factory/output.py", True), ("other/.config", False)])
@pytest.mark.parametrize("local", [True, False])
def test_source_reference_hard_boundaries_ignore_forged_membership(evidence, monkeypatch, source_path, excluded, local):
    value, reference, repositories, _ = evidence
    value, state, expansions, _ = record_fixture(evidence)
    target = value.source / source_path
    target.parent.mkdir(parents=True)
    target.write_text("source\n")
    value.binding = {"repository": "repo:source", "target_commit": "a" * 40}
    if local:
        reference = {**reference, "path": source_path, "lines": {"start": 1, "end": 1}}
    else:
        reference = {"id": reference["id"], "revision": "a" * 40,
                     "uri": repositories[0]["url"] + "/blob/" + "a" * 40 + "/" + source_path + "#L1"}
    value.context.update(repository=repositories, source_reference=[reference])
    area = value.root / "model/architecture"
    area.mkdir()
    (area / "context.md").write_text("[evidence](corpus:source:main)\n")
    expansions["architecture"]["files"].append({"path": source_path, "selection": "included"})
    monkeypatch.setattr(records, "committed_files", lambda *args: frozenset({source_path}))
    result = records.check(value, state, expansions, operation="reconciliation")
    assert result["outcome"] == ("fail" if excluded else "pass")
    assert {d["code"] for d in result["diagnostics"]} == ({"source-excluded"} if excluded else set())


@pytest.mark.parametrize("source_column,valid", [("Supporting source", True),
    ("Notes", False)])
def test_construction_subject_table_requires_supporting_source(evidence, source_column, valid):
    value, state, expansions, original = record_fixture(evidence)
    record = value.root / "construction/architecture/handoff.md"
    record.parent.mkdir(parents=True)
    table = ("### Declared subject scope\n\n"
             f"| Required subject | Area and kind | {source_column} | Required question | Disposition |\n"
             "| --- | --- | --- | --- | --- |\n"
             "| Main | Architecture/runtime | main.py | What executes? | Pending |\n\n"
             "### Examined behavior and limits\n\nNo examination complete.\n")
    record.write_text(original.read_text().replace("## Coverage\n", "## Coverage\n\n" + table))
    state["attempt"]["record"] = record.relative_to(value.root).as_posix()
    result = records.check(value, state, expansions, operation="architecture")
    assert result["outcome"] == ("pass" if valid else "fail")
    assert {d["code"] for d in result["diagnostics"]} == (set() if valid else {"missing-declared-subject-table"})


def test_repeated_record_anchors_share_parsing_and_keep_plain_diagnostic_details(evidence, monkeypatch):
    from agent_tools.construction import references

    value, state, expansions, record = record_fixture(evidence)
    target = value.root / "review.md"
    target.write_text("# Review\n\n## First\nOne\n\n## Second\nTwo\n")
    record.write_text(record.read_text() +
        "[one](.assurance/review.md#first) [two](.assurance/review.md#second) "
        "[missing](.assurance/review.md#absent)\n")
    original = references.markdown
    reads = []

    def observed(path):
        reads.append(path)
        return original(path)

    monkeypatch.setattr(references, "markdown", observed)
    result = records.check(value, state, expansions, operation="reconciliation")
    assert reads == [target]
    assert result["outcome"] == "fail"
    assert result["diagnostics"] == [{"code": "missing-record-anchor", "path": record.name,
                                      "detail": "review.md#absent"}]
