"""Exercise inventory proposals and layout boundaries with real Compact policies.

Integration tests use a disposable Parcel Desk model and current Markdown handoffs.
Lifecycle completion and independent review have their own suites.
"""
import json
from pathlib import Path

import pytest

from agent_tools.errors import ToolError
from agent_tools.model_lifecycle.lifecycle import Lifecycle
from tests.lifecycle_test_support import HANDOFF, prepare_model, write
from tools.yaml_loader import load_yaml


@pytest.fixture
def model(tmp_path):
    return prepare_model(tmp_path)


def test_inventory_draft_accepts_external_linked_parent_but_refuses_model_alias(model, tmp_path):
    from agent_tools.inventory_proposals import propose

    alias = tmp_path / "temporary"
    alias.symlink_to(tmp_path, target_is_directory=True)
    result = propose(Lifecycle(model.source), alias / "draft.yaml")
    assert Path(result["policy_path"]).samefile(tmp_path / "draft.yaml")
    model_alias = model.root.with_name(model.root.name.swapcase())
    if not model_alias.exists() or not model_alias.samefile(model.root):
        pytest.skip("Requires case-insensitive filesystem")
    with pytest.raises(ToolError, match="inventory.external-draft-required"):
        propose(Lifecycle(model.source), model_alias / "model/draft.yaml")
    assert not (model.root / "model/draft.yaml").exists()


def test_inventory_draft_preserves_unknowns_conflicts_and_reviewable_exclusions(model, tmp_path, monkeypatch):
    from agent_tools.inventory_proposals import propose
    from tools.yaml_loader import load_yaml
    (model.source / "src").mkdir()
    for name in ("src/test_support.py", "uv.lock", "unknown.xyz"):
        (model.source / name).write_text("fixture\n")
    output = tmp_path / "proposal.yaml"
    tool = Lifecycle(model.source)
    result = propose(tool, output)
    policy = load_yaml(output)
    groups = {p: g for g in policy["file_groups"] for p in g["paths"]}
    assert groups["src/test_support.py"]["category"] == "test-source"
    assert groups["unknown.xyz"]["category"] == "uncertain"
    assert groups["uv.lock"]["selection"] == "excluded"
    assert not policy["enumeration_complete"] and not result["inventory_updated"]
    assert not (model.root / "source-inventory.yaml").exists()
    with pytest.raises(ToolError, match="existing-result"):
        propose(tool, output)
    with pytest.raises(ToolError, match="inventory.external-draft-required"):
        propose(tool, model.root / "proposal.yaml")
    override = {**policy, "file_groups": [{**groups["uv.lock"], "paths": ["uv.lock"],
        "category": "production-source", "selection": "included", "selection_reason": "Required dependency question."}]}
    propose(tool, output, overrides=override, replace=True)
    accepted = load_yaml(output)
    assert next(g for g in accepted["file_groups"] if "uv.lock" in g["paths"])["selection"] == "included"
    first = propose(tool, output, replace=True, limit=1)
    from agent_tools.model_lifecycle import inventory
    monkeypatch.setattr(inventory, "observe", lambda *a, **k: pytest.fail("Draft paging must not enumerate again"))
    assert propose(tool, output, limit=1, cursor=first["next_cursor"])["entries"]


def test_inventory_overrides_preserve_grouped_drafts(model):
    from agent_tools.inventory_proposals import proposal
    from agent_tools.model_lifecycle.inventory import SCHEMA
    for n in range(30):
        (model.source / ("batch_" + str(n) + ".py")).write_text("value = 1\n")
    overrides = {"schema": SCHEMA, "enumeration_complete": False, "boundaries": [], "file_groups": [
        {"paths": ["batch_0.py"], "kind": "regular-file", "category": "test-source", "selection": "included",
         "classification_basis": "Explicit test helper", "selection_reason": "Required test evidence"}]}
    result = proposal(Lifecycle(model.source), overrides=overrides)
    assert len(result["file_groups"]) < 6
    selected = next(g for g in result["file_groups"] if "batch_0.py" in g["paths"])
    assert selected["category"] == "test-source"
    assert any(len(g["paths"]) >= 29 for g in result["file_groups"])


@pytest.mark.parametrize("scope", [".", "services/api"])
def test_inventory_default_roots_follow_source_scope_and_custom_rules_stay_repo_relative(model, scope):
    from agent_tools.inventory_proposals import proposal, rule
    from tests.lifecycle_test_support import write
    from tools.yaml_loader import load_yaml
    root = model.source if scope == "." else model.source / scope
    (root / "src").mkdir(parents=True)
    for name in ("src/test_support.py", "src/production.unknown", "unknown.xyz"):
        (root / name).write_text("fixture\n")
    source_path = model.root / "model/source.yaml"
    source = load_yaml(source_path)
    source["binding"]["scope"] = scope
    write(source_path, source)
    tool = Lifecycle(model.source)
    proposed = proposal(tool)
    prefix = "" if scope == "." else scope + "/"
    groups = {p: g for g in proposed["file_groups"] for p in g["paths"]}
    assert groups[prefix + "src/test_support.py"]["category"] == "test-source"
    assert groups[prefix + "src/production.unknown"]["category"] == "production-source"
    assert groups[prefix + "unknown.xyz"]["category"] == "uncertain"
    custom = proposal(tool, rules=[rule("operator", 10, "test-source", "included", [prefix + "src/**"], "Explicit repository-root selector.")])
    assert next(g["category"] for g in custom["file_groups"] if prefix + "src/production.unknown" in g["paths"]) == "test-source"


def test_inventory_conventions_cover_languages_build_inputs_templates_and_test_fixtures(model):
    from agent_tools.inventory_proposals import proposal
    expected = {
        "Dapper/Query.cs": "production-source", "Build.csproj": "production-source",
        "Directory.Build.props": "production-source", "project.slnx": "production-source",
        "include/format.hpp": "production-source", "Modules/entry.S": "production-source",
        "module/Main.kt": "production-source", "build.gradle": "production-source",
        "settings.gradle.kts": "production-source", "PCbuild/python.vcxproj": "production-source",
        "CMakeLists.txt": "production-source", "configure.ac": "production-source",
        "Makefile.am": "production-source", "config/cmake.pc.in": "production-source",
        "api/wire.proto": "production-source", "Grammar/python.gram": "production-source",
        "examples/templates/index.html": "production-source", "templates/layout.html.j2": "production-source",
        "public/style.css": "production-source", "components/App.vue": "production-source",
        "components/App.svelte": "production-source", "tools/build.mjs": "production-source",
        "config/client.cts": "production-source", "scripts/build.ps1": "production-source",
        "scripts/build.cmd": "production-source", "requirements.txt": "production-source",
        "META-INF/services/example.Factory": "production-source",
        "META-INF/spring/AutoConfiguration.imports": "production-source",
        "META-INF/spring.factories": "production-source", ".editorconfig": "production-source",
        "module/app.properties": "production-source", "py.typed": "production-source",
        "src/test_support.py": "test-source", "packages/runtime.test.tsx": "test-source",
        "Dapper.Tests/Query.cs": "test-source", "module/src/intTest/resources/input.custom": "test-source",
        "pkg/testdata/message.pb": "test-source", "pkg/testdata/server.crt": "test-source",
        "pkg/__tests__/fixtures/image.png": "test-source",
        "crates/module/src/snapshots/module__tests__case.snap": "test-source",
        "pkg/ConfigTests.java": "test-source", "test/README.md": "other",
        "test/LICENSE.txt": "other", "test/OWNERS": "other", "CONTRIBUTING.adoc": "other",
        "docs/logo.svg": "other", "assets/image.png": "other", "sig/release.asc": "other",
        ".gitignore": "other", ".DS_Store": "other", "mystery.custom": "uncertain",
        "License.txt": "other", "LICENSE-MIT": "other", "License-Apache": "other",
        "readme.rst": "other", ".clang-format": "production-source", ".clang-tidy": "production-source",
        ".cmake-format": "production-source", "Vagrantfile": "production-source",
        "public/robots.txt": "production-source", "public/_redirects": "production-source",
        "public/CNAME": "production-source", "template/_gitignore": "other",
        "public/module.wasm": "other", "locale/strings.po": "production-source",
        "locale/strings.mo": "other", "scripts/module.es": "production-source",
        "src/history.py": "production-source", "src/Todo.tsx": "production-source",
        "src/news-feed.ts": "production-source", "src/News.java": "production-source",
        "pkg/changes.go": "production-source", "tests/notice.py": "test-source",
        "tests/license.py": "test-source", "src/license.ts": "production-source",
        "src/license.spec.ts": "test-source", "src/LICENSE.py": "production-source",
        "src/LICENSE_1_0.txt": "other", "LICENSE.APACHE": "other", "COPYING.LESSER": "other",
        "HISTORY.txt": "other", "NEWS": "other", "TODO.adoc": "other",
        "test/fixtures/todo.txt": "test-source", "src/test/resources/sample.adoc": "test-source",
        "tests/fixtures/input.md": "test-source", "tests/fixtures/input.rst": "test-source",
        "Lib/venv/__init__.py": "production-source", "pnpm-lock.yaml": "other",
        "venv/lib/dependency.py": "other",
    }
    for path in expected:
        target = model.source / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("fixture\n")
    draft = proposal(Lifecycle(model.source))
    files = {p: g for g in draft["file_groups"] for p in g["paths"]}
    for path, category in expected.items():
        assert files[path]["category"] == category, path
        selection = "unresolved" if category == "uncertain" else "excluded" if category == "other" else "included"
        assert files[path]["selection"] == selection, path


@pytest.mark.parametrize("tracked,current_binding", [(True, True), (False, True), (False, False)])
def test_inventory_proposals_distinguish_committed_and_local_configuration(model, tracked, current_binding):
    from agent_tools.model_lifecycle import inventory
    from agent_tools.inventory_proposals import proposal
    from tests.lifecycle_test_support import git

    names = (".env", ".env.local", ".env.production", ".npmrc", ".yarnrc")
    templates = (".env.example", ".env.sample")
    for name in (*names, *templates):
        (model.source / name).write_text("PLACEHOLDER=value\n")
    (model.source / ".gitignore").write_text("\n".join(names) + "\n.assurance/\n")
    git(model.source, "add", ".gitignore", *templates)
    if tracked:
        git(model.source, "add", "-f", *names)
    git(model.source, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "Configuration fixture")
    if current_binding:
        declaration = load_yaml(model.root / "model/source.yaml")
        declaration["binding"]["target_commit"] = git(model.source, "rev-parse", "HEAD")
        write(model.root / "model/source.yaml", declaration)
    tool = Lifecycle(model.source)
    draft = proposal(tool)
    files = {p: g for g in draft["file_groups"] for p in g["paths"]}
    if tracked or not current_binding:
        assert all(files[name]["category"] == "uncertain" and files[name]["selection"] == "unresolved" for name in names)
    else:
        assert not set(names) & files.keys()
    assert all(files[name]["category"] == "production-source" and files[name]["selection"] == "included" for name in templates)
    expanded = inventory.expand(draft, repository=model.source, scope=".", model=model.root,
        source_basis={"commit": git(model.source, "rev-parse", "HEAD")}, resources="a" * 64,
        tooling=tool.workspace.tooling)
    # An advisory draft for another revision can describe local files, but it
    # cannot qualify a committed inventory using those exact local selectors.
    expected = set() if current_binding else {"unobserved-inventory-entry"}
    assert {e["code"] for e in expanded["diagnostics"]} == expected
    assert expanded["enumeration_complete"] is (current_binding and not tracked)
    selected = {entry["path"]: entry["selection"] for entry in expanded["files"]}
    assert all(selected[name] == ("unresolved" if tracked else "excluded") for name in names)


def test_inventory_preserves_custom_conflicts_and_content_rule_precedence(model):
    from agent_tools.inventory_proposals import proposal, rule
    contents = {"scripts/run": "#!/usr/bin/env python3\nprint('run')\n",
                "tests/run": "#!/bin/sh\nexit 0\n", "generated.cs": "// Code generated. DO NOT EDIT.\n",
                "tests/generated.cs": "// Code generated. DO NOT EDIT.\n",
                "unknown.format": "unrecognized\n"}
    for path, content in contents.items():
        target = model.source / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
    tool = Lifecycle(model.source)
    draft = proposal(tool)
    files = {p: g for g in draft["file_groups"] for p in g["paths"]}
    assert files["scripts/run"]["category"] == "production-source"
    assert files["tests/run"]["category"] == "test-source"
    for path in ("generated.cs", "tests/generated.cs"):
        assert files[path]["category"] == "generated"
        assert files[path]["selection"] == "excluded"
    custom = proposal(tool, rules=[
        rule("first", 10, "production-source", "included", ["**/*.format"], "First decision."),
        rule("second", 10, "test-source", "included", ["**/*.format"], "Conflicting decision.")])
    files = {p: g for g in custom["file_groups"] for p in g["paths"]}
    assert files["unknown.format"]["selection"] == "unresolved"
    assert files["unknown.format"]["classification_basis"] == "Conflicting rules: first, second"
    assert files["scripts/run"]["category"] == "uncertain"  # Custom rules do not inherit shebang defaults.


def test_inventory_read_failure_preserves_uncertainty_for_a_recognized_format(model, monkeypatch):
    from agent_tools import inventory_proposals
    from agent_tools.inventory_proposals import proposal
    target = model.source / "unreadable.cs"
    target.write_text("source\n")
    original = inventory_proposals.open_member

    def read(root, name):
        if root / name == target:
            raise PermissionError("Unavailable source")
        return original(root, name)

    monkeypatch.setattr(inventory_proposals, "open_member", read)
    draft = proposal(Lifecycle(model.source))
    group = next(g for g in draft["file_groups"] if "unreadable.cs" in g["paths"])
    assert group["category"] == "uncertain" and group["selection"] == "unresolved"


@pytest.mark.parametrize("payload", [b"[" * 2000 + b"]" * 2000, b"\xff"])
@pytest.mark.parametrize("operation,code", [("guidance", "invalid-yaml"), ("inventory", "invalid-yaml")])
def test_yaml_entry_points_report_coded_parser_failures(model, tmp_path, capsys, monkeypatch, payload, operation, code):
    from agent_tools.cli import main

    malformed = tmp_path / "malformed.yaml"
    malformed.write_bytes(payload)
    if operation == "guidance":
        args = ["construction", "guidance", "--input", str(malformed), "--stage", "discovery"]
    else:
        args = ["inventory", "propose", "--source-root", str(model.source), "--overrides", str(malformed),
                "--output", str(tmp_path / "draft.yaml")]
    assert main(args) == 2
    output = capsys.readouterr()
    assert not output.out and json.loads(output.err)["error"]["code"] == code
    assert not (tmp_path / "draft.yaml").exists()


@pytest.mark.parametrize("name", ["src/odd\\name.txt", "src/control\nname.txt", "C:drive.txt"])
def test_inventory_draft_pages_unusable_names_without_losing_usable_files(model, tmp_path, monkeypatch, name):
    from agent_tools.inventory_proposals import propose
    from agent_tools.model_lifecycle import inventory

    target = model.source / name
    target.parent.mkdir(exist_ok=True)
    target.write_text("Unusable source name\n")
    output = tmp_path / "draft.yaml"
    tool = Lifecycle(model.source)
    page = propose(tool, output, limit=1)
    draft = load_yaml(output)
    assert "desk.py" in {p for g in draft["file_groups"] for p in g.get("paths", [])}
    assert name not in {p for g in draft["file_groups"] for p in g.get("paths", [])}
    assert next(b for b in draft["boundaries"] if b["path"] == name)["disposition"] == "unresolved"
    entries = page["entries"]
    monkeypatch.setattr(inventory, "observe", lambda *a, **k: pytest.fail("Draft paging must not enumerate again"))
    while page["next_cursor"]:
        page = propose(tool, output, limit=1, cursor=page["next_cursor"])
        entries.extend(page["entries"])
    assert any(e.get("path") == name and "exception" in e for e in entries)


def test_inventory_operator_selectors_keep_priorities_and_future_matches(model, tmp_path):
    from agent_tools.inventory_proposals import propose
    from agent_tools.model_lifecycle import inventory

    for name in ("vendor_shim/a.py", "vendor_shim/b.py", "generated/a.py"):
        target = model.source / name
        target.parent.mkdir(exist_ok=True)
        target.write_text("fixture\n")
    template = {"kind": "regular-file", "category": "production-source", "selection": "included",
                "classification_basis": "Operator source classification", "selection_reason": "Required evidence"}
    overrides = {"schema": inventory.SCHEMA, "enumeration_complete": False, "boundaries": [], "file_groups": [
        {**template, "directories": ["vendor_shim"], "priority": 5},
        {**template, "globs": ["generated/**"], "priority": 8, "selection": "excluded"},
        {**template, "directories": ["future"], "priority": -1},
    ]}
    tool = Lifecycle(model.source)
    result = propose(tool, tmp_path / "draft.yaml", overrides=overrides)
    draft = load_yaml(tmp_path / "draft.yaml")
    assert draft["file_groups"][:3] == overrides["file_groups"]
    assert not any(p.startswith(("vendor_shim/", "generated/"))
                   for g in draft["file_groups"][3:] for p in g.get("paths", []))
    assert result["entries"][0]["selectors"] == {"paths": 0, "directories": 1, "globs": 0}
    for name in ("vendor_shim/c.py", "generated/b.py", "future/source.py"):
        target = model.source / name
        target.parent.mkdir(exist_ok=True)
        target.write_text("Added after the draft\n")
    expanded = inventory.expand(draft, repository=model.source, model=model.root, scope=".",
        tooling=tool.workspace.tooling, source_basis={"repository": "repo:fixture", "invocation": "local"}, resources="a" * 64)
    selected = {entry["path"]: entry["selection"] for entry in expanded["files"]}
    assert selected["vendor_shim/c.py"] == selected["future/source.py"] == "included"
    assert selected["generated/b.py"] == "excluded"


def test_inventory_operator_conflicts_remain_visible_without_replacing_rules(model, tmp_path):
    from agent_tools.inventory_proposals import propose
    from agent_tools.model_lifecycle import inventory

    template = {"directories": ["."], "kind": "regular-file", "category": "production-source",
                "classification_basis": "Operator classification", "selection_reason": "Operator boundary"}
    overrides = {"schema": inventory.SCHEMA, "enumeration_complete": False, "boundaries": [], "file_groups": [
        {**template, "selection": "included"}, {**template, "selection": "excluded"},
    ]}
    result = propose(Lifecycle(model.source), tmp_path / "draft.yaml", overrides=overrides)
    draft = load_yaml(tmp_path / "draft.yaml")
    assert draft["file_groups"] == overrides["file_groups"]
    assert any(e.get("path") == "desk.py" and "Conflicting operator selectors" in e.get("exception", "")
               for e in result["entries"])


@pytest.mark.parametrize("content", ["", "# no policy\n", "[]\n"])
def test_inventory_rejects_explicit_empty_or_nonpolicy_overrides(model, tmp_path, capsys, content):
    from agent_tools.cli import main

    overrides = tmp_path / "overrides.yaml"
    overrides.write_text(content)
    output = tmp_path / "draft.yaml"
    assert main(["inventory", "propose", "--source-root", str(model.source), "--output", str(output),
                 "--overrides", str(overrides)]) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and json.loads(captured.err)["error"]["code"] == "invalid-shared-inventory"
    assert not output.exists()


def test_inventory_proposal_pages_preserve_unicode_file_names(model, tmp_path, monkeypatch):
    from agent_tools.inventory_proposals import propose
    from agent_tools.model_lifecycle import inventory

    name = "report\x85final-é.py"
    (model.source / name).write_text("Unicode source name\n")
    output = tmp_path / "draft.yaml"
    tool = Lifecycle(model.source)
    page = propose(tool, output, limit=1)
    draft = load_yaml(output)
    assert name in {p for group in draft["file_groups"] for p in group.get("paths", [])}
    monkeypatch.setattr(inventory, "observe", lambda *a, **k: pytest.fail("Continuation reads the saved draft"))
    entries = list(page["entries"])
    while page["next_cursor"]:
        page = propose(tool, output, limit=1, cursor=page["next_cursor"])
        entries.extend(page["entries"])
    assert sum(entry.get("selectors", {}).get("paths", 0) for entry in entries) == sum(
        len(group.get("paths", [])) for group in draft["file_groups"])


def test_layout_ignored_files_do_not_block_checks_or_reserve_references(model):
    from agent_tools.model_lifecycle.references import update
    from continuous_assurance.model_lifecycle.receipts import candidate_receipt

    tool = Lifecycle(model.source, exclusive=True)
    attempt = tool.begin("state-and-subsystem", producer={"id": "author"}, method={"id": "compact"})["attempt"]
    tool.write_semantic_record(attempt, HANDOFF)
    tool.refresh_inventory(attempt, model.policy)
    update(tool, attempt, path="desk.py", identity="source:unused")
    before = candidate_receipt(tool.workspace)
    area = model.root / "model/state-management/state-elements"
    (area / ".#locked.md").symlink_to("missing-lock-target")
    (area / "._binary.md").write_bytes(b"\xff\xfe")
    (area / ".DS_Store").write_bytes(b"\xff")
    ignored = area / ".#drafts"
    ignored.mkdir()
    (ignored / "anchor.md").write_text("Reserved source:unused\n")
    (ignored / "binary.md").write_bytes(b"\xff")
    (area / ".#directory-link").symlink_to(model.source.parent, target_is_directory=True)
    assert candidate_receipt(tool.workspace) == before
    report, _ = tool.validate(attempt)
    assert report["checks"]["model"]["outcome"] == report["checks"]["records"]["outcome"] == "pass"
    original = {r["id"] for r in tool.workspace.context["source_reference"]}
    collected = update(tool, attempt, collect=True)
    assert "source:unused" in collected["removed"]
    assert {r["id"] for r in tool.workspace.context["source_reference"]} == original - set(collected["removed"])
    assert len(tool.workspace.context["source_reference"]) > 0
    # A real model member remains checked; ignoring editor names cannot hide it.
    (area / "unreadable.md").write_bytes(b"\xff")
    report, _ = tool.validate(attempt)
    assert report["checks"]["model"]["outcome"] == report["checks"]["records"]["outcome"] == "fail"

def test_inventory_proposal_preserves_a_concurrent_draft(model, tmp_path, monkeypatch):
    from agent_tools import inventory_proposals

    output = tmp_path / "draft.yaml"
    build = inventory_proposals.proposal

    def concurrent_draft(*args, **kwargs):
        draft = build(*args, **kwargs)
        output.write_bytes(b"operator draft")
        return draft

    monkeypatch.setattr(inventory_proposals, "proposal", concurrent_draft)
    with pytest.raises(ToolError, match="existing-result"):
        inventory_proposals.propose(Lifecycle(model.source), output)
    assert output.read_bytes() == b"operator draft"
