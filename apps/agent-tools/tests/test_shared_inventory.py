"""Qualify shared selector inventory and bounded queries at the tool component layer.

Real temporary files and the installed schemas cover precedence, pruning before
traversal, committed file and submodule identity, source scopes, group exceptions,
and stale enumeration/cursors. These
checks establish eligibility only, never semantic examination or completion.
"""

from copy import deepcopy
from pathlib import Path
import os

import pytest

from agent_tools import files
from agent_tools.construction.context import TOOLING
from agent_tools.errors import ToolError
from agent_tools.model_lifecycle import inventory


def rule(**values):
    return {"directories": ["src"], "kind": "regular-file", "category": "production-source",
            "classification_basis": "Explicit source policy", "selection": "included",
            "selection_reason": "Within scope", **values}


@pytest.fixture
def selection(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src/main.py").write_text("run()\n")
    model = tmp_path / ".assurance"
    model.mkdir()
    value = {"schema": inventory.SCHEMA, "enumeration_complete": False,
             "boundaries": [], "file_groups": [rule()]}
    options = {"repository": tmp_path, "scope": ".", "model": model,
               "source_basis": {"repository": "repo:fixture", "invocation": "stable-fixture"}, "resources": "a" * 64,
               "tooling": TOOLING}
    return value, options


def paths(result):
    return {item["path"]: item for item in result["files"]}


@pytest.mark.parametrize("glob,expected", [
    ("src/**", {"src", "src/top.py", "src/n/one.py", "src/n/m/two.py"}),
    ("src/**/**/???.py", {"src/top.py", "src/n/one.py", "src/n/m/two.py"}),
    ("src/*.py", {"src/top.py"}),
    ("src/n?one.py", set()),
    ("**/src", {"src"}),
])
def test_glob_component_boundaries(glob, expected):
    from agent_tools.model_lifecycle.selectors import matches

    names = ("src", "src/top.py", "src/n/one.py", "src/n/m/two.py", "src.py")
    assert {name for name in names if matches({"globs": [glob]}, name)} == expected


def test_wildcard_work_is_bounded_by_pattern_and_input_lengths():
    from agent_tools.model_lifecycle.selectors import _wildcards

    comparisons = 0

    def equal(token, item):
        nonlocal comparisons
        comparisons += 1
        return token == item

    tokens, items = "*ab*ab*ab*z", "abababababab"
    assert not _wildcards(tokens, items, "*", equal)
    assert 0 < comparisons <= len(tokens) * len(items)


def test_selector_policy_is_retained_but_membership_is_queried(selection):
    value, options = selection
    result = inventory.expand(value, **options)
    assert result["enumeration_complete"] and not result["enumeration_verified"]
    saved = inventory.refreshed(value, result)
    assert saved["file_groups"] == value["file_groups"]
    assert "files" not in saved
    assert inventory.expand(saved, **options)["enumeration_verified"]
    assert "analysis" not in paths(result)["src/main.py"]
    assert "supports" not in paths(result)["src/main.py"]


def committed_selection(selection):
    from tests.lifecycle_test_support import git

    value, options = selection
    root = options["repository"]
    git(root, "init", "-qb", "main")
    git(root, "config", "user.name", "Fixture")
    git(root, "config", "user.email", "fixture@example.invalid")
    git(root, "add", "src")
    git(root, "commit", "-qm", "Source")
    options["source_basis"] = {"repository": "repo:fixture", "branch": "main",
                               "commit": git(root, "rev-parse", "HEAD"), "clean": True}
    return value, options


def test_committed_inventory_uses_objects_and_modes_without_filesystem_metadata(selection):
    from tests.lifecycle_test_support import git

    value, options = committed_selection(selection)
    root = options["repository"]
    saved = inventory.refreshed(value, inventory.expand(value, **options))
    source = root / "src/main.py"
    original = source.read_bytes()
    source.unlink()
    source.write_bytes(original)
    os.utime(source, ns=(1, 1))
    assert inventory.expand(saved, **options)["enumeration_verified"]
    # Admission owns index/HEAD agreement. At the expansion layer a different
    # index object or mode must alter the observation even with the same inputs.
    git(root, "update-index", "--chmod=+x", "src/main.py")
    assert not inventory.expand(saved, **options)["enumeration_verified"]
    git(root, "update-index", "--chmod=-x", "src/main.py")
    source.write_text("changed()\n")
    git(root, "add", "src/main.py")
    assert not inventory.expand(saved, **options)["enumeration_verified"]


def test_committed_inventory_keeps_ignored_observations_out_of_saved_verification(selection):
    value, options = committed_selection(selection)
    root = options["repository"]
    value["prune"] = [{"directories": ["deps"], "reason": "Dependency cache"}]
    saved = inventory.refreshed(value, inventory.expand(value, **options))
    (root / "src/local.py").write_text("ignored()\n")
    (root / ".pytest_cache").mkdir()
    (root / "deps").mkdir()
    observed = inventory.expand(saved, **options)
    assert observed["enumeration_verified"]
    assert inventory.refreshed(saved, observed) == saved
    assert paths(observed)["src/local.py"]["selection"] == "excluded"
    assert {b["path"] for b in observed["boundaries"]} >= {".pytest_cache", "deps"}
    page = inventory.query(observed, limit=1)
    (root / "src/another.py").write_text("also_ignored()\n")
    current = inventory.expand(saved, **options)
    assert current["enumeration_verified"]
    with pytest.raises(ToolError, match="cursor"):
        inventory.query(current, limit=1, cursor=page["next_cursor"])


@pytest.mark.parametrize("local_path", [None, pytest.param("src/ignored\\path.py",
    marks=pytest.mark.skipif(os.name == "nt", reason="Requires a literal backslash in a filename"))])
def test_untracked_path_faults_do_not_change_committed_verification(selection, monkeypatch, local_path):
    value, options = committed_selection(selection)
    root = options["repository"]
    saved = inventory.refreshed(value, inventory.expand(value, **options))
    if local_path is not None:
        (root / local_path).write_text("Ignored local artifact\n")
    blocked = root / "cache"
    blocked.mkdir()
    original = files._directory_entries

    def scan(path, descriptor):
        if path == blocked:
            raise PermissionError("Unreadable ignored cache")
        return original(path, descriptor)

    monkeypatch.setattr(files, "_directory_entries", scan)
    result = inventory.expand(saved, **options)
    assert result["enumeration_complete"] and result["enumeration_verified"]
    assert not result["diagnostics"]
    assert inventory.refreshed(saved, result) == saved
    expected = {"cache"} | ({local_path} if local_path is not None else set())
    assert {b["path"] for b in result["boundaries"]} >= expected


@pytest.mark.parametrize("section,path", [
    ("file_groups", "src/cache.pyc"), ("file_groups", "deps/cache.pyc"),
    ("group_selection", ".cache/result"),
])
def test_exact_untracked_selectors_cannot_qualify_committed_inventory(selection, section, path):
    value, options = committed_selection(selection)
    value["prune"] = [{"directories": ["deps"], "reason": "Dependency cache"}]
    selector = {"paths": [path], "selection": "excluded", "selection_reason": "Local cache"}
    if section == "file_groups":
        value[section].append({**{k: v for k, v in rule().items() if k != "directories"}, **selector})
    else:
        value[section] = [{**selector, "groups": ["state-and-subsystem"]}]
    ignored = options["repository"] / path
    ignored.parent.mkdir(parents=True, exist_ok=True)
    ignored.write_text("Local cache\n")
    result = inventory.expand(value, **options)
    assert not result["enumeration_complete"]
    assert {e["code"] for e in result["diagnostics"]} == {"unobserved-inventory-entry"}
    detail = result["diagnostics"][0]["detail"]
    assert "no match in the committed inventory" in detail
    assert "Local untracked files cannot satisfy it, even when excluded" in detail
    assert "Remove the selector or replace it with a glob or a directory-pruning rule" in detail
    ignored.unlink()
    absent = inventory.expand(value, **options)
    assert inventory.refreshed(value, absent) == inventory.refreshed(value, result)
    assert absent["diagnostics"] == result["diagnostics"]


@pytest.mark.parametrize("location,prune", [
    ("vendor/lib", []),
    ("vendor/lib", [{"directories": ["vendor"], "reason": "Vendored source"}]),
    (".hidden/lib", []),
])
def test_gitlink_boundary_survives_deinitialization(selection, tmp_path, monkeypatch, location, prune):
    import shutil
    from continuous_assurance.model_workspace.checkout import observe_checkout
    from tests.lifecycle_test_support import commit_submodule, git

    value, options = committed_selection(selection)
    root = options["repository"]
    commit_submodule(root, tmp_path.parent / (tmp_path.name + "-library"), location)
    options["source_basis"]["commit"] = git(root, "rev-parse", "HEAD")
    value["file_groups"] = [rule(directories=["."])]
    value["prune"] = prune
    # Gitlink contents belong to another repository, even when initialized.
    scan = files._directory_entries

    def bounded(path, descriptor):
        assert not path.is_relative_to(root / location)
        return scan(path, descriptor)

    monkeypatch.setattr(files, "_directory_entries", bounded)
    saved = inventory.refreshed(value, inventory.expand(value, **options))
    assert saved["enumeration_complete"]
    git(root, "submodule", "deinit", "--force", "--all")
    assert not git(root, "status", "--porcelain", "--", ".", ":(exclude).assurance")
    assert not observe_checkout(root)["dirty"]
    assert inventory.expand(saved, **options)["enumeration_verified"]
    # Removing the directory itself is a deletion under the admission rules,
    # so it cannot supply a clean committed observation.
    shutil.rmtree((root / location).parent)
    assert observe_checkout(root)["dirty"]


@pytest.mark.parametrize("alias", ["Main.py", "caf\u00e9.py"])
def test_committed_inventory_matches_filesystem_spelling_aliases(selection, alias):
    from tests.lifecycle_test_support import git

    value, options = committed_selection(selection)
    root = options["repository"]
    if alias == "Main.py":
        original = root / "src/main.py"
        if not (root / "src/Main.py").exists():
            pytest.skip("Requires case-insensitive filesystem")
        original.rename(root / "src/Main.py")
        committed_name = "src/main.py"
    else:
        original = root / "src/cafe\u0301.py"
        original.write_text("unicode()\n")
        if not (root / "src" / alias).exists():
            pytest.skip("Requires normalization-insensitive filesystem")
        git(root, "config", "core.precomposeUnicode", "true")
        git(root, "add", "src")
        git(root, "commit", "-qm", "Unicode source")
        options["source_basis"]["commit"] = git(root, "rev-parse", "HEAD")
        committed_name = "src/caf\u00e9.py"
    result = inventory.expand(value, **options)
    assert result["enumeration_complete"]
    assert paths(result)[committed_name]["selection"] == "included"
    saved = inventory.refreshed(value, result)
    assert inventory.expand(saved, **options)["enumeration_verified"]


@pytest.mark.parametrize("operation", ["expand", "propose"])
def test_committed_pruning_matches_git_directory_spelling_before_descent(selection, monkeypatch, operation):
    from types import SimpleNamespace
    from agent_tools.inventory_proposals import proposal

    value, options = committed_selection(selection)
    root = options["repository"]
    if not (root / "SRC").exists():
        pytest.skip("Requires case-insensitive filesystem")
    (root / "src").rename(root / "SRC")
    value["file_groups"] = []
    value["prune"] = [{"directories": ["src"], "reason": "Explicit source exclusion"}]
    original = files._directory_entries

    def scan(path, descriptor):
        assert path != root / "SRC", "Pruning must precede descendant enumeration"
        return original(path, descriptor)

    monkeypatch.setattr(files, "_directory_entries", scan)
    if operation == "expand":
        result = inventory.expand(value, **options)
        assert result["enumeration_complete"]
        assert not result["files"]
        boundaries = inventory.refreshed(value, result)["boundaries"]
    else:
        tool = SimpleNamespace(workspace=SimpleNamespace(source=root, root=options["model"],
            tooling=options["tooling"], binding={"scope": ".", "repository": "repo:fixture",
                "target_commit": options["source_basis"]["commit"]}))
        result = proposal(tool, overrides=value)
        assert not result["file_groups"]
        boundaries = [b for b in result["boundaries"] if b["path"] not in {".git", ".assurance"}]
    assert boundaries == [{"path": "src", "disposition": "excluded", "reason": "Explicit source exclusion"}]


@pytest.mark.parametrize("operation", ["expand", "propose"])
def test_committed_scope_reports_its_git_spelling(selection, operation):
    from types import SimpleNamespace
    from agent_tools.inventory_proposals import proposal

    value, options = committed_selection(selection)
    if not (options["repository"] / "SRC").exists():
        pytest.skip("Requires case-insensitive filesystem")
    options["scope"] = "SRC"
    value["file_groups"] = [rule(directories=["SRC"])]
    with pytest.raises(ToolError) as rejected:
        if operation == "expand":
            inventory.expand(value, **options)
        else:
            tool = SimpleNamespace(workspace=SimpleNamespace(source=options["repository"], root=options["model"],
                tooling=options["tooling"], binding={"scope": "SRC", "repository": "repo:fixture",
                    "target_commit": options["source_basis"]["commit"]}))
            proposal(tool)
    assert rejected.value.code == "source-spelling-mismatch"
    assert "'src'" in rejected.value.detail


def test_dependency_environments_are_pruned_before_any_descendant_is_enumerated(selection, monkeypatch):
    value, options = selection
    root = options["repository"]
    for name in (".venv", "src/node_modules"):
        (root / name).mkdir()
    value["prune"] = [{"globs": ["**/.venv", "**/node_modules"], "reason": "Selected dependency environment policy"}]
    original = files._directory_entries
    entered = []

    def scan(path, descriptor):
        entered.append(path)
        if path.name in {".venv", "node_modules"}:
            pytest.fail("Traversal entered the synthetic million-entry environment")
        return original(path, descriptor)

    monkeypatch.setattr(files, "_directory_entries", scan)
    result = inventory.expand(value, **options)
    assert result["enumeration_complete"]
    assert set(paths(result)) == {"src/main.py"}
    assert {b["path"] for b in result["boundaries"]} == {".assurance", ".venv", "src/node_modules"}
    assert all("count" not in b for b in result["boundaries"])
    assert len(entered) < 8


@pytest.mark.parametrize("scope", [".", "src", "src/.factory", "src/.factory/nested"])
def test_hidden_directories_are_hard_boundaries_even_for_a_hidden_scope(selection, monkeypatch, scope):
    value, options = selection
    root = options["repository"]
    for name in (".factory", "src/.factory/nested", "src/.github/workflows"):
        (root / name).mkdir(parents=True, exist_ok=True)
        (root / name / "ignored.py").write_text("not evidence\n")
    (root / "src/.editorconfig").write_text("root = true\n")
    (root / "src/package.name").mkdir()
    (root / "src/package.name/code.py").write_text("source\n")
    options["scope"] = scope
    value["file_groups"] = [rule(directories=[scope])]
    original = files._directory_entries
    original_lstat = Path.lstat

    def lstat(path, *args, **kwargs):
        if path.name == ".git" and path.is_relative_to(root):
            assert not inventory.hidden_directory(path.relative_to(root).parent)
        return original_lstat(path, *args, **kwargs)

    monkeypatch.setattr(Path, "lstat", lstat)

    def scan(path, descriptor):
        assert not any(part.startswith(".") for part in path.relative_to(root).parts)
        return original(path, descriptor)

    monkeypatch.setattr(files, "_directory_entries", scan)
    result = inventory.expand(value, **options)
    if ".factory" in scope:
        assert not result["enumeration_complete"]
        assert {d["code"] for d in result["diagnostics"]} == {"selector-under-pruned-boundary"}
        assert not result["files"]
        assert result["boundaries"] == [{"path": scope, "disposition": "excluded",
                                         "reason": inventory.HIDDEN_DIRECTORY_REASON}]
    else:
        assert result["enumeration_complete"]
        assert set(paths(result)) == {"src/main.py", "src/.editorconfig", "src/package.name/code.py"}
        assert {b["path"] for b in result["boundaries"]} >= {"src/.factory", "src/.github"}
        exact = rule(paths=["src/.factory/nested/ignored.py"])
        del exact["directories"]
        value["file_groups"].append(exact)
        rejected = inventory.expand(value, **options)
        assert not rejected["enumeration_complete"]
        assert {d["code"] for d in rejected["diagnostics"]} == {"selector-under-pruned-boundary"}


@pytest.mark.parametrize("selector", ["empty", "glob"])
def test_fully_excluded_scope_is_accounted_without_eligible_source(selection, selector):
    value, options = selection
    scope = "src/.factory/nested"
    (options["repository"] / scope).mkdir(parents=True)
    options["scope"] = scope
    value["file_groups"] = []
    if selector == "glob":
        value["file_groups"] = [{key: item for key, item in rule(globs=[scope + "/**"]).items()
                                 if key != "directories"}]
    result = inventory.expand(value, **options)
    assert result["enumeration_complete"]
    assert result["files"] == [] and result["diagnostics"] == []
    assert result["boundaries"] == [{"path": scope, "disposition": "excluded",
                                      "reason": inventory.HIDDEN_DIRECTORY_REASON}]
    # Completeness accounts for the boundary; it supplies no source evidence.
    saved = inventory.refreshed(value, result)
    assert inventory.expand(saved, **options)["enumeration_verified"]


def test_directory_priority_exact_exception_and_equal_conflicts(selection):
    value, options = selection
    root = options["repository"]
    for name in ("src/top_test.py", "src/nested/deep_test.py", "src/generated.py"):
        (root / name).parent.mkdir(exist_ok=True)
        (root / name).write_text("test\n")
    test_policy = rule(globs=["src/**/*_test.py"], category="test-source", priority=10)
    del test_policy["directories"]
    exact = rule(paths=["src/generated.py"], category="generated", selection="excluded")
    del exact["directories"]
    value["file_groups"] += [test_policy, exact]
    result = inventory.expand(value, **options)
    assert paths(result)["src/top_test.py"]["category"] == "test-source"
    assert paths(result)["src/nested/deep_test.py"]["category"] == "test-source"
    assert paths(result)["src/generated.py"]["selection"] == "excluded"
    value["file_groups"].append({**test_policy, "selection": "excluded"})
    assert paths(inventory.expand(value, **options))["src/top_test.py"]["selection"] == "unresolved"
    value["file_groups"].append({**exact, "priority": 999, "selection": "included"})
    assert paths(inventory.expand(value, **options))["src/generated.py"]["selection"] == "unresolved"


def test_pruned_exact_inclusion_cannot_be_rescued_by_priority(selection):
    value, options = selection
    (options["repository"] / "src/vendor").mkdir()
    (options["repository"] / "src/vendor/code.py").write_text("code\n")
    value["prune"] = [{"directories": ["src/vendor"], "reason": "Explicit vendored source exclusion"}]
    value["file_groups"].append({key: item for key, item in rule(paths=["src/vendor/code.py"], priority=999).items() if key != "directories"})
    result = inventory.expand(value, **options)
    assert "selector-under-pruned-boundary" in {d["code"] for d in result["diagnostics"]}
    assert not result["enumeration_complete"]
    assert "src/vendor/code.py" not in paths(result)


def test_group_selection_does_not_become_a_shared_examination_bit(selection):
    value, options = selection
    value["file_groups"][0]["category"] = "test-source"
    value["group_selection"] = [{"groups": ["architecture"], "directories": ["src"],
                                 "selection": "excluded", "selection_reason": "Explicit restricted Architecture profile"}]
    architecture = inventory.expand(value, **options, group="architecture")
    verification = inventory.expand(value, **options, group="verification")
    assert paths(architecture)["src/main.py"]["selection"] == "excluded"
    assert paths(verification)["src/main.py"]["selection"] == "included"
    assert "analysis" not in paths(verification)["src/main.py"]


@pytest.mark.parametrize("selector", ["/outside", "../outside", "src/../outside", "src/{a,b}", "src/[ab]", "src/a**b"])
def test_unsupported_globs_and_escaping_paths_fail_before_traversal(selection, selector):
    value, options = selection
    value["file_groups"][0].pop("directories")
    value["file_groups"][0]["globs"] = [selector]
    with pytest.raises(ToolError, match="Unsupported|invalid|path"):
        inventory.expand(value, **options)


def test_scope_is_repository_relative_and_does_not_follow_links(selection):
    value, options = selection
    options["scope"] = "src"
    result = inventory.expand(value, **options)
    assert set(paths(result)) == {"src/main.py"}
    value["file_groups"][0]["directories"] = ["outside"]
    with pytest.raises(ToolError) as error:
        inventory.expand(value, **options)
    assert error.value.code == "invalid-inventory-path"
    value["file_groups"][0]["directories"] = ["src"]
    (options["repository"] / "src/alias.py").symlink_to("../../outside")
    result = inventory.expand(value, **options)
    assert paths(result)["src/alias.py"]["selection"] == "excluded"
    assert result["enumeration_complete"]
    value["file_groups"].append({key: item for key, item in rule(paths=["src/alias.py"]).items() if key != "directories"})
    result = inventory.expand(value, **options)
    assert "ineligible-inclusion" in {d["code"] for d in result["diagnostics"]}


def test_nested_repository_and_unreadable_directory_remain_boundaries(selection, monkeypatch):
    value, options = selection
    root = options["repository"]
    (root / "src/nested/.git").mkdir(parents=True)
    (root / "src/denied").mkdir()
    original = files._directory_entries

    def scan(path, descriptor):
        if path.name == "denied":
            raise PermissionError("fixture denied")
        return original(path, descriptor)

    monkeypatch.setattr(files, "_directory_entries", scan)
    result = inventory.expand(value, **options)
    assert not result["enumeration_complete"]
    boundaries = {b["path"]: b["disposition"] for b in result["boundaries"]}
    assert boundaries["src/nested"] == "excluded" and boundaries["src/denied"] == "unresolved"
    assert set(paths(result)) == {"src/main.py"}


def test_new_source_policy_and_content_invalidate_enumeration_and_cursors(selection):
    value, options = selection
    root = options["repository"]
    (root / "src/second.py").write_text("code\n")
    result = inventory.expand(value, **options)
    saved = inventory.refreshed(value, result)
    result = inventory.expand(saved, **options)
    page = inventory.query(result, limit=1)
    assert page["next_cursor"] and len(page["entries"]) == 1
    (root / "src/main.py").write_text("new_subject()\n")
    changed = inventory.expand(saved, **options)
    assert not changed["enumeration_verified"]
    with pytest.raises(ToolError) as error:
        inventory.query(changed, limit=1, cursor=page["next_cursor"])
    assert error.value.code == "invalid-cursor"
    (root / "new-kind.txt").write_text("unmatched\n")
    assert not inventory.expand(saved, **options)["enumeration_complete"]
    altered = deepcopy(saved)
    altered["file_groups"][0]["selection_reason"] = "Revised policy"
    assert not inventory.expand(altered, **options)["enumeration_verified"]


def test_mixed_source_requires_exact_regions(selection):
    value, options = selection
    value["file_groups"][0].update(category="mixed-source", regions="lines 1-2: source; remaining content excluded")
    with pytest.raises(ToolError) as error:
        inventory.expand(value, **options)
    assert error.value.code == "invalid-shared-inventory"
    value["file_groups"][0].pop("directories")
    value["file_groups"][0]["paths"] = ["src/main.py"]
    result = inventory.expand(value, **options)
    assert result["enumeration_complete"]
    assert paths(result)["src/main.py"]["regions"].startswith("lines 1-2")


def test_group_queries_preserve_every_member_with_bounded_pages(selection):
    from agent_tools.files import encoded

    value, options = selection
    root = options["repository"]
    for index in range(40):
        (root / f"src/module-{index:03}.py").write_text("run()\n")
    result = inventory.expand(value, **options)
    received, cursor, offsets = [], None, []
    for _ in range(100):
        page = inventory.query(result, view="groups", limit=3, max_bytes=1024, cursor=cursor)
        assert len((encoded(page) + "\n").encode()) <= 1024
        assert 0 < page["returned_files"] <= 3
        for entry in page["entries"]:
            assert entry["selection"] == "included" and entry["classification_basis"] == "Explicit source policy"
            assert entry["paths_total"] == 41
            offsets.append(entry["paths_offset"])
            received.extend(entry["paths"])
        if page["complete"]:
            assert page["next_cursor"] is None
            break
        assert page["next_cursor"] != cursor
        cursor = page["next_cursor"]
    else:
        pytest.fail("Grouped inventory did not finish")
    assert received == sorted(paths(result)) and offsets == sorted(set(offsets))
    first = inventory.query(result, view="groups", limit=3)
    with pytest.raises(ToolError, match="invalid-cursor"):
        inventory.query(result, view="groups", selection="included", cursor=first["next_cursor"])


@pytest.mark.parametrize("view", ["files", "groups", "boundaries", "summary"])
def test_all_inventory_views_reject_nonpositive_limits(selection, view):
    value, options = selection
    with pytest.raises(ToolError, match="invalid-limit"):
        inventory.query(inventory.expand(value, **options), view=view, limit=0)


@pytest.mark.skipif(os.name == "nt", reason="Requires filenames that Windows cannot create")
@pytest.mark.parametrize("name", ["src/odd\\name.txt", "src/control\nname.txt", "C:drive.txt"])
def test_unrepresentable_observed_names_leave_diagnostics_and_usable_siblings(selection, name):
    value, options = selection
    (options["repository"] / name).write_text("content")
    result = inventory.expand(value, **options)
    assert not result["enumeration_complete"]
    assert set(paths(result)) == {"src/main.py"}
    assert {d["code"] for d in result["diagnostics"]} == {"invalid-inventory-path"}
    boundary = next(b for b in result["boundaries"] if b["path"] == name)
    assert boundary["disposition"] == "unresolved"
    saved = inventory.refreshed(value, result)
    inventory.validate(saved, scope=options["scope"], tooling=options["tooling"])
    assert inventory.expand(saved, **options)["enumeration_verified"]


def test_group_profiles_share_one_live_observation_and_refresh_it_next_time(selection, monkeypatch):
    from types import SimpleNamespace
    from agent_tools.model_lifecycle.lifecycle import Lifecycle
    from continuous_assurance.model_lifecycle.workspace import GROUPS
    value, options = selection
    value["group_selection"] = [{"groups": [g], "directories": ["src"], "selection": "excluded",
                                 "selection_reason": "Explicit profile"} for g in GROUPS]
    tool = object.__new__(Lifecycle)
    tool.workspace = SimpleNamespace(source=options["repository"], root=options["model"], tooling=options["tooling"], binding={"scope": "."})
    source = {"outcome": "unavailable", **options["source_basis"]}
    scan = inventory.scan
    calls = []
    def counted(*args, **kwargs):
        calls.append(args)
        return scan(*args, **kwargs)
    monkeypatch.setattr(inventory, "scan", counted)
    _, first = tool.inventory_profiles(value, source, options["resources"])
    assert len(calls) == 1
    assert all(paths(e)["src/main.py"]["selection"] == "excluded" for e in first.values())
    (options["repository"] / "src/main.py").write_text("changed content\n")
    _, second = tool.inventory_profiles(value, source, options["resources"])
    assert len(calls) == 2
    assert first[GROUPS[0]]["enumeration_basis"]["tree"] != second[GROUPS[0]]["enumeration_basis"]["tree"]
