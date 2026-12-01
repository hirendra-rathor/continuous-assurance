"""Checks for committed Git changes, baseline text, commands and subprocess bounds.

Real disposable repositories qualify endpoint/history semantics and preservation.
The e2e case exercises public commands; baseline cases qualify batched old reads.
Marked unit cases isolate budgets, request validation, parsing, and schema shapes;
no model, workflow cleanliness checker, or semantic judgment is substituted.
"""

from pathlib import Path
import subprocess
import sys

import pytest

from agent_tools.errors import ToolError
from agent_tools.files import encoded
from agent_tools.git_changes import Comparison, URI, analyze
from agent_tools.git_process import GitReader, Limits
from continuous_assurance.contract_validation.schemas import schema_validator_uri
from git_support import Repository


ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def repo(tmp_path):
    return Repository(tmp_path / "source")


def test_native_git_reads_committed_bytes_with_isolated_configuration(tmp_path, monkeypatch):
    # Exercise real Git for Windows with native paths, stdin and null-device
    # configuration. The same probe guards the POSIX invocation.
    repo = Repository(tmp_path / "source ü & space")
    repo.git("config", "core.autocrlf", "false")
    name = "naïve & report.bin"
    data = b"raw\x00committed\r\n"
    (repo.root / name).write_bytes(data)
    commit = repo.commit()
    (tmp_path / ".gitconfig").write_text("[probe]\n  value = ambient\n")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "absent"))
    reader = GitReader(repo.root, Limits())
    assert reader.run("config", "--get", "probe.value", allowed=(1,)) == (b"", 1)
    response = reader.read("cat-file", "--batch", data=f"{commit}:{name}\n".encode("utf-8"))
    header, payload = response.split(b"\n", 1)
    assert header.split()[1:] == [b"blob", str(len(data)).encode()]
    assert payload == data + b"\n"
    assert not reader.warnings


def test_backported_fetch_guard_supports_change_and_baseline_reads(repo, tmp_path, monkeypatch):
    from continuous_assurance import repository_git

    repo.write("code.py", "old\n")
    baseline = repo.commit()
    repo.write("code.py", "new\n")
    target = repo.commit()
    before = repo.snapshot()
    executable = tmp_path / "backported-git"
    executable.touch()
    installed = repository_git.git_executable()
    native = repository_git.run_bounded
    probes = []

    def backported(command, **options):
        if "-C" in command:
            assert "--no-lazy-fetch" not in command
            assert not any(arg.startswith("--attr-source") for arg in command)
            assert options["env"]["GIT_NO_LAZY_FETCH"] == "1"
            assert options["env"]["GIT_ALLOW_PROTOCOL"] == ""
            return native([installed, *command[1:]], **options)
        probes.append(command[1:])
        if "--version" in command:
            return subprocess.CompletedProcess(command, 129, b"", b"unknown option")
        if "cat-file" in command:
            return subprocess.CompletedProcess(command, 0, options["input"].strip() + b" missing\n",
                                               b"warning: lazy fetching disabled; some objects may not be available\n")
        return subprocess.CompletedProcess(command, 0, b"", b"")

    monkeypatch.setattr(repository_git, "git_executable", lambda **_: str(executable))
    monkeypatch.setattr(repository_git, "run_bounded", backported)
    request = repo.request(baseline, target)
    assert checked(request)["entries"][0]["kind"] == "modified"
    assert checked_before({**request, "paths": ["code.py"]})["entries"][0]["text"] == "old\n"
    assert len(probes) == 3
    assert repo.snapshot() == before


def checked(request):
    result = analyze(**request)
    schema_validator_uri(ROOT, URI).validate(result)
    return result


@pytest.mark.parametrize("object_format", ["sha1", "sha256"])
def test_endpoints_bind_changes_and_preserve_repo(tmp_path, object_format):
    repo = Repository(tmp_path / "source", object_format)
    repo.write("edit.py", "old\n"); repo.write("remove.py", "remove\n")
    repo.write("move.py", "".join(f"line {i}\n" for i in range(40)))
    b = repo.commit()
    repo.write("edit.py", "intermediate\n"); repo.commit()
    repo.write("edit.py", "final\n"); repo.write("new.py", "new\n")
    (repo.root / "remove.py").unlink()
    (repo.root / "move.py").rename(repo.root / "moved.py")
    with (repo.root / "moved.py").open("a") as stream: stream.write("edit after move\n")
    t = repo.commit()
    before = repo.snapshot()
    result = checked(repo.request(b, t))
    assert result["relationship"] == "ancestor" and result["analysis_complete"]
    assert result["source"]["repository_path"] == str(repo.root)
    assert result["baseline"] == b and result["target"] == t
    assert {e["kind"] for e in result["entries"]} == {"added", "deleted", "modified", "renamed"}
    rename = next(e for e in result["entries"] if e["kind"] == "renamed")
    assert rename["before"]["path"] == "move.py" and rename["after"]["path"] == "moved.py"
    assert 50 <= rename["similarity"] <= 100
    assert all(e["before"] is None or e["before"]["commit"] == b for e in result["entries"])
    assert repo.snapshot() == before


def test_reversions_and_equal_endpoints_do_not_trigger_history(repo, monkeypatch):
    repo.write("code.py", "base\n"); b = repo.commit()
    repo.write("code.py", "temporary\n"); repo.commit()
    repo.write("code.py", "base\n"); t = repo.commit()
    real = GitReader.run
    commands = []
    def record(self, *args, **kwargs):
        commands.append(args)
        return real(self, *args, **kwargs)
    monkeypatch.setattr(GitReader, "run", record)
    assert checked(repo.request(b, t))["entries"] == []
    assert not any(args[0] == "rev-list" for args in commands)
    equal = checked(repo.request(b, b))
    assert equal["entries"] == [] and equal["relationship"] == "same-commit"
    history = checked(repo.request(b, t, view="history", paths=["code.py"], reason="Resolve an apparent replacement"))
    assert len(history["entries"]) == 2
    assert history["entries"][0]["commit"] == t
    assert sum(args[0] == "rev-list" for args in commands) == 1
    assert sum(args[:2] == ("diff-tree", "--stdin") for args in commands) == 1


def test_history_retains_all_merge_parents_and_older_branch_work(repo):
    repo.write("root.py", "root\n"); fork = repo.commit()
    repo.git("switch", "-qc", "side")
    repo.write("side.py", "branch\n"); side = repo.commit()
    repo.git("switch", "-q", "main")
    repo.write("main.py", "base\n"); b = repo.commit()
    repo.git("merge", "--no-ff", "-qm", "merge", "side")
    t = repo.git("rev-parse", "HEAD").decode().strip()
    result = checked(repo.request(b, t, view="history", paths=["side.py", "main.py"], reason="Resolve merged implementation origin"))
    assert {e["parent"] for e in result["entries"] if e["commit"] == t} == {b, side}
    assert any(e["commit"] == side and e["parent"] == fork for e in result["entries"])
    assert result["analysis_complete"]
    assert {e["after"]["path"] for e in checked(repo.request(b, t))["entries"]} == {"side.py"}


def test_history_handles_empty_commits_and_hash_shaped_paths(repo):
    path = "a" * 40
    repo.write(path, "base\n"); b = repo.commit()
    repo.commit("empty")
    repo.write(path, "new\n"); t = repo.commit()
    result = checked(repo.request(b, t, view="history", paths=[path], reason="Inspect replacement"))
    assert len(result["entries"]) == 1


def test_scope_uses_both_paths_and_explicit_exclusions(repo):
    repo.write("src/a.py", "content\n"); repo.write("other/.assurance/source.py", "old\n"); b = repo.commit()
    (repo.root / "src/a.py").rename(repo.root / "outside.py")
    repo.write("other/.assurance/source.py", "new\n"); repo.write("managed/output", "model\n"); t = repo.commit()
    result = checked(repo.request(b, t, root="src"))
    assert result["entries"][0]["before"]["in_scope"] is True
    assert result["entries"][0]["after"]["in_scope"] is False
    result = checked(repo.request(b, t, excludes=["managed"]))
    assert any(e["after"] and e["after"]["path"] == "other/.assurance/source.py" for e in result["entries"])
    assert not any(e["after"] and e["after"]["path"] == "managed/output" for e in result["entries"])


def test_dirty_content_attributes_and_git_environment_never_supply_evidence(repo, monkeypatch):
    repo.write("code.py", "base\n"); b = repo.commit()
    repo.write("code.py", "target\n"); t = repo.commit()
    expected = checked(repo.request(b, t))
    repo.write("code.py", "staged\n"); repo.git("add", ".")
    repo.write("code.py", "unstaged\n"); repo.write("untracked.py", "untracked\n")
    repo.write(".gitattributes", "* diff=hostile filter=hostile\n")
    repo.git("config", "diff.hostile.command", "false")
    repo.git("config", "filter.hostile.clean", "false")
    repo.git("config", "diff.external", "false")
    monkeypatch.setenv("GIT_DIR", "/missing/ambient/repository")
    before = repo.snapshot()
    assert checked(repo.request(b, t)) == expected
    assert repo.snapshot() == before


@pytest.mark.parametrize("object_format", ["sha1", "sha256"])
def test_rename_evidence_ignores_dirty_and_committed_attributes(tmp_path, object_format):
    repo = Repository(tmp_path / "source", object_format)
    content = "".join(f"row{i}\r\n" for i in range(200))
    (repo.root / "old").write_bytes(content.encode())
    b = repo.commit()
    (repo.root / "old").unlink()
    repo.write("new", content.replace("\r\n", "\n") + "extra\n")
    repo.write(".gitattributes", "* diff=custom\n")
    t = repo.commit()
    expected = checked(repo.request(b, t))
    assert any(entry["kind"] == "renamed" for entry in expected["entries"])
    repo.git("config", "diff.custom.binary", "true")
    repo.git("config", "diff.default.binary", "true")
    repo.write(".gitattributes", "* -diff\n")
    repo.git("add", ".gitattributes")
    before = repo.snapshot()
    assert checked(repo.request(b, t)) == expected
    assert repo.snapshot() == before
    attributes = repo.root / ".git/info/attributes"
    attributes.parent.mkdir(exist_ok=True)
    attributes.write_text("* -diff\n")
    before = repo.snapshot()
    assert checked(repo.request(b, b))["entries"] == []
    with pytest.raises(ToolError, match="unsupported-git-attributes"):
        analyze(**repo.request(b, t))
    assert repo.snapshot() == before


def test_modes_links_submodules_are_metadata_without_recursion(repo):
    repo.write("run", "code\n"); b = repo.commit()
    (repo.root / "run").chmod(0o755)
    (repo.root / "link").symlink_to("/outside/never-read")
    repo.git("update-index", "--add", "--cacheinfo", f"160000,{b},nested")
    repo.git("add", "run", "link"); repo.git("commit", "-qm", "kinds")
    t = repo.git("rev-parse", "HEAD").decode().strip()
    result = checked(repo.request(b, t))
    assert {e["after"]["mode"] for e in result["entries"]} == {"100755", "120000", "160000"}


def test_type_change_and_replacement_objects_use_real_commits(repo):
    repo.write("code.py", "base\n"); b = repo.commit()
    (repo.root / "code.py").unlink()
    (repo.root / "code.py").symlink_to("elsewhere")
    t = repo.commit()
    expected = checked(repo.request(b, t))
    repo.git("replace", t, b)
    before = repo.snapshot()
    assert checked(repo.request(b, t)) == expected
    assert expected["entries"][0]["kind"] == "type-changed"
    assert repo.snapshot() == before


def test_rename_limit_preserves_explicit_qualification(repo):
    for i in range(4): repo.write(f"old-{i}", "".join(f"{i} row {j}\n" for j in range(30)))
    b = repo.commit()
    for i in range(4):
        (repo.root / f"old-{i}").unlink()
        repo.write(f"new-{i}", "".join(f"{i} row {j}\n" for j in range(29)) + "changed\n")
    t = repo.commit()
    result = checked(repo.request(b, t, limits=Limits(rename_candidates=1)))
    assert result["complete"] and not result["analysis_complete"]
    assert any(q["code"] == "git-warning" for q in result["qualifications"])


def test_deterministic_pages_and_analysis_limits_are_distinct(repo):
    b = repo.commit()
    for i in range(8): repo.write(f"file-{i}.py", f"{i}\n")
    t = repo.commit()
    request = repo.request(b, t, limit=2, max_bytes=2500)
    found, cursor = [], None
    while True:
        page = checked({**request, "cursor": cursor})
        assert len((encoded(page) + "\n").encode()) <= 2500
        assert page["analysis_complete"]
        found.extend(page["entries"])
        if page["complete"]: break
        cursor = page["next_cursor"]
    assert len(found) == 8
    with pytest.raises(ToolError, match="invalid-cursor"):
        analyze(**{**request, "cursor": cursor, "root": "different"})
    bounded = checked(repo.request(b, t, limits=Limits(max_records=2)))
    assert bounded["complete"] and not bounded["analysis_complete"]
    assert bounded["qualifications"][0]["code"] == "change-record-limit"
    repo.write("file-0.py", "more\n"); t2 = repo.commit()
    history = checked(repo.request(b, t2, view="history", paths=["file-0.py"], reason="Inspect origin", limits=Limits(max_history=1)))
    assert not history["analysis_complete"] and history["qualifications"][0]["code"] == "history-commit-limit"


@pytest.mark.parametrize("case,code", [
    ("short", "invalid-git-revision"), ("missing", "git-revision-unavailable"),
    ("tree", "git-revision-unavailable"), ("nonancestor", "git-not-ancestor"),
    ("nested", "invalid-git-binding"), ("missing-root", "invalid-git-binding"),
    ("nonrepository", "invalid-git-binding"),
    ("identity", "invalid-git-binding"), ("shallow", "unsupported-git-history"),
    ("grafts", "unsupported-git-history"), ("path", "unsupported-git-path"),
    ("history-purpose", "history-purpose-required"), ("view", "invalid-git-view"),
    ("files-path", "invalid-git-view"), ("outside", "outside-git-scope"),
])
def test_request_and_history_rejections(repo, case, code):
    repo.write("src/code.py", "base\n"); b = repo.commit()
    repo.write("src/code.py", "target\n"); t = repo.commit()
    request = repo.request(b, t)
    if case == "short": request["baseline"] = b[:8]
    elif case == "missing": request["baseline"] = "f" * 40
    elif case == "tree": request["baseline"] = repo.git("rev-parse", f"{b}^{{tree}}").decode().strip()
    elif case == "nonancestor": request.update(baseline=t, target=b)
    elif case == "nested": request["repository_path"] = repo.root / "src"
    elif case == "missing-root": request["repository_path"] = repo.root / "missing"
    elif case == "nonrepository":
        request["repository_path"] = repo.root.parent / "plain"
        request["repository_path"].mkdir()
    elif case == "identity": request["repository"] = ""
    elif case == "shallow": (repo.root / ".git/shallow").write_text(b + "\n")
    elif case == "grafts":
        grafts = repo.root / ".git/info/grafts"
        grafts.parent.mkdir(exist_ok=True)
        grafts.write_text(t + "\n")
    elif case == "path": request["root"] = "../outside"
    elif case == "history-purpose": request["view"] = "history"
    elif case == "view": request["view"] = "unknown"
    elif case == "files-path": request["paths"] = ["src/code.py"]
    elif case == "outside": request.update(root="src", view="history", paths=["outside.py"], reason="Question")
    with pytest.raises(ToolError, match=code): analyze(**request)


def test_unrepresentable_git_name_is_explicit(repo):
    b = repo.commit(); repo.write("bad\nname", "code\n"); t = repo.commit()
    with pytest.raises(ToolError, match="unsupported-git-path") as error:
        analyze(**repo.request(b, t))
    assert "Committed name 'bad\\nname'" in error.value.detail and t in error.value.detail


@pytest.mark.parametrize("selection,extra,code", [
    (["src/pkg"], {}, "invalid-history-selection"),
    (["src/a.py", "lib/b.py"], {}, "outside-git-scope"),
    (["src/a.py", "src/pkg/file.py"], {"excludes": ["src/pkg"]}, "outside-git-scope"),
])
def test_history_refuses_directory_and_partially_outside_selections(repo, selection, extra, code):
    for name in ("src/pkg/file.py", "src/a.py", "lib/b.py"):
        repo.write(name, "base\n")
    b = repo.commit()
    (repo.root / "src/pkg/file.py").unlink()
    (repo.root / "src/pkg").rmdir()
    repo.write("src/pkg", "now a file\n")
    t = repo.commit()
    with pytest.raises(ToolError, match=code):
        analyze(**repo.request(b, t, root="src", view="history", paths=selection,
                               reason="Inspect intermediate changes", **extra))


def test_history_discards_unselected_nonportable_names_before_validation(repo):
    repo.write("src/code.py", "base\n")
    b = repo.commit()
    repo.write("src/tmp\nname", "temporary\n")
    repo.commit()
    (repo.root / "src/tmp\nname").unlink()
    repo.write("src/code.py", "target\n")
    t = repo.commit()
    result = checked(repo.request(b, t, root="src", view="history", paths=["src/code.py"],
                                  reason="Inspect code origin"))
    assert result["analysis_complete"] and len(result["entries"]) == 1


def test_decomposed_committed_names_survive_git_argument_precomposition(repo):
    from agent_tools.model_lifecycle.maintenance import committed_entries

    # Construct exact tree bytes independently of the host filesystem and index.
    name = "cafe\u0301"
    blob = repo.git("hash-object", "-w", "--stdin", data=b"source\n").strip()
    child = repo.git("mktree", "-z", data=b"100644 blob " + blob + b"\tfile.py\0").strip()
    tree = repo.git("mktree", "-z", data=(b"100644 blob " + blob + b"\t" + (name + ".py").encode() + b"\0"
                    + b"040000 tree " + child + b"\t" + name.encode() + b"\0")).strip().decode()
    commit = repo.git("commit-tree", tree, "-m", "Exact names").strip().decode()
    repo.git("update-ref", "HEAD", commit)
    repo.git("config", "core.precomposeUnicode", "true")
    snapshot = repo.snapshot()
    paths = [name + ".py", name + "/file.py"]
    result = checked_before(repo.request(commit, commit, paths=paths))
    assert result["content_complete"] and {e["path"] for e in result["entries"]} == set(paths)
    comparison = Comparison.bind(**repo.request(commit, commit))
    assert {e["path"] for e in committed_entries(comparison, {"prune": []})} == set(paths)
    assert repo.snapshot() == snapshot


def test_git_root_accepts_case_aliases(repo):
    b = repo.commit()
    alias = repo.root.with_name(repo.root.name.upper())
    if not alias.exists():
        pytest.skip("Requires case-insensitive filesystem")
    result = checked({**repo.request(b, b), "repository_path": alias})
    assert result["analysis_complete"] and result["entries"] == []


def test_binding_preserves_git_configuration_failure(repo):
    b = repo.commit()
    (repo.root / ".git/config").write_text("[malformed\n")
    with pytest.raises(ToolError, match="invalid-git-binding") as error:
        analyze(**repo.request(b, b))
    assert "bad config line" in error.value.detail


def test_binding_reports_dubious_ownership_without_trusting_global_safe_directory(repo, tmp_path, monkeypatch):
    from continuous_assurance import repository_git

    b = repo.commit()
    native = repository_git.run_bounded

    def changed_owner(command, **options):
        if "-C" in command:
            options["env"]["GIT_TEST_ASSUME_DIFFERENT_OWNER"] = "1"
        return native(command, **options)

    monkeypatch.setattr(repository_git, "run_bounded", changed_owner)
    configuration = tmp_path / "global-git-config"
    configuration.write_text(f"[safe]\n\tdirectory = {repo.root}\n")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(configuration))
    with pytest.raises(ToolError, match="invalid-git-binding") as error:
        analyze(**repo.request(b, b))
    assert "dubious ownership" in error.value.detail


@pytest.mark.parametrize("name", ["odd\nname", "odd\\name"])
def test_unrepresentable_names_outside_scope_do_not_block_changes(repo, name):
    repo.write("src/code.py", "base\n")
    b = repo.commit()
    repo.write("src/code.py", "target\n")
    repo.write("outside/" + name, "outside\n")
    repo.write("src/ignored/" + name, "excluded\n")
    t = repo.commit()
    snapshot = repo.snapshot()
    request = repo.request(b, t, root="src", excludes=["src/ignored"])
    result = checked(request)
    assert result["analysis_complete"] and len(result["entries"]) == 1
    assert result["entries"][0]["after"]["path"] == "src/code.py"
    history = checked({**request, "view": "history", "paths": ["src/code.py"],
                       "reason": "Resolve the implementation change"})
    assert history["analysis_complete"] and len(history["entries"]) == 1
    with pytest.raises(ToolError, match="unsupported-git-path"):
        analyze(**repo.request(b, t))
    assert repo.snapshot() == snapshot


@pytest.mark.unit
def test_raw_byte_scope_filter_preserves_required_rename_locators(tmp_path):
    comparison = Comparison(GitReader(tmp_path, Limits()), "repo:x", "src",
                            ("src/ignored",), "a" * 40, "b" * 40)
    header = f":000000 100644 {'0' * 40} {'c' * 40} A".encode()
    records = b"".join(header + b"\0" + path + b"\0"
                       for path in (b"outside/\xff", b"src/ignored/\xff", b"src/code.py"))
    entries = comparison.changes(records, comparison.baseline, comparison.target)
    assert [entry["after"]["path"] for entry in entries] == ["src/code.py"]
    with pytest.raises(ToolError, match="unsupported-git-path"):
        comparison.changes(header + b"\0src/\xff\0", comparison.baseline, comparison.target)
    renamed = (f":100644 100644 {'c' * 40} {'c' * 40} R100".encode()
               + b"\0outside/\xff\0src/code.py\0")
    with pytest.raises(ToolError, match="unsupported-git-path"):
        comparison.changes(renamed, comparison.baseline, comparison.target)


@pytest.mark.unit
def test_limits_and_process_failures_are_bounded(tmp_path, monkeypatch):
    import agent_tools.git_process as process_module
    with pytest.raises(ToolError, match="invalid-git-limit"): Limits(max_records=0)
    from continuous_assurance.process_execution import run_bounded

    def with_script(script):
        def run(root, command, **kwargs):
            return run_bounded([sys.executable, "-I", "-c", script], **kwargs)
        monkeypatch.setattr(process_module, "run_checkout_git", run)

    with_script("import sys; sys.stdout.write('x'*400); sys.stderr.write('y'*400)")
    reader = GitReader(tmp_path, Limits(git_bytes=1000))
    assert reader.read("probe") == b"x" * 400 and reader.remaining == 200
    with pytest.raises(ToolError, match="git-work-limit"):
        reader.read("probe")
    assert reader.remaining == 0
    with_script("import sys; sys.stdout.write('x'*600); sys.stderr.write('y'*600)")
    with pytest.raises(ToolError, match="git-work-limit"):
        GitReader(tmp_path, Limits(git_bytes=1000)).read("probe")

    with_script("import time; time.sleep(5)")
    with pytest.raises(ToolError, match="git-work-limit"):
        GitReader(tmp_path, Limits(seconds=1)).read("probe")
    with_script("import sys; sys.stderr.write('broken\\x1b'+'x'*500+'\\nignored'); sys.exit(129)")
    with pytest.raises(ToolError, match="git-read-failed") as error:
        GitReader(tmp_path, Limits()).read("unsupported-control")
    assert "broken " in error.value.detail and "ignored" not in error.value.detail
    assert len(error.value.detail) < 350 and "\x1b" not in error.value.detail

    def missing(*args, **kwargs):
        raise FileNotFoundError()
    monkeypatch.setattr(process_module, "run_checkout_git", missing)
    with pytest.raises(ToolError, match="git-unavailable"):
        GitReader(tmp_path, Limits()).read("probe")


@pytest.mark.unit
def test_raw_parser_and_warning_qualification(tmp_path):
    comparison = Comparison(GitReader(tmp_path, Limits()), "repo:x", ".", (), "a"*40, "b"*40)
    for raw in (b"partial", b":bad\0file\0", b":100644 100644 a b X\0file\0"):
        with pytest.raises(ToolError, match="invalid-git-output"):
            comparison.changes(raw, comparison.baseline, comparison.target)
    comparison.git.warnings = ["rename matching was limited"]
    assert comparison.warnings() == [{"code": "git-warning", "detail": "rename matching was limited"}]

# Baseline and CLI cases extend the same committed-source contract exercised above.

def checked_before(request):
    from agent_tools.git_before import read_before
    result = read_before(**request)
    schema_validator_uri(ROOT, URI).validate(result)
    return result


def test_baseline_reads_batch_verbatim_content_and_preserve_dirty_state(repo, monkeypatch):
    texts = {"src/code.py": "λ\r\n" * 500 + "end", "deleted.py": "deleted\n",
             "moved.py": "old name\n", "literal*name": "literal\n", "empty": ""}
    for path, text in texts.items():
        (repo.root / path).parent.mkdir(parents=True, exist_ok=True)
        (repo.root / path).write_bytes(text.encode())
    b = repo.commit()
    repo.write("src/code.py", "target\n")
    (repo.root / "deleted.py").unlink()
    (repo.root / "moved.py").rename(repo.root / "renamed.py")
    t = repo.commit()
    repo.write("src/code.py", "dirty\n")
    repo.git("add", "src/code.py")
    repo.write(".gitattributes", "* filter=hostile diff=hostile\n")
    repo.git("config", "filter.hostile.smudge", "false")
    commands, real = [], GitReader.run
    def record(self, *args, **kwargs):
        commands.append(args)
        return real(self, *args, **kwargs)
    monkeypatch.setattr(GitReader, "run", record)
    snapshot = repo.snapshot()
    request = repo.request(b, t, paths=list(texts), max_bytes=8000, limit=3)
    reconstructed = {path: "" for path in texts}
    cursor, pages = None, 0
    while True:
        page = checked_before({**request, "cursor": cursor})
        pages += 1
        assert page["content_complete"] and len((encoded(page) + "\n").encode()) <= 8000
        for entry in page["entries"]:
            assert entry["commit"] == b and entry["state"] == "text"
            existing = reconstructed[entry["path"]]
            assert entry["start_line"] == existing.count("\n") + 1
            assert entry["start_column"] == len(existing) - existing.rfind("\n")
            reconstructed[entry["path"]] += entry["text"]
        if page["complete"]:
            break
        cursor = page["next_cursor"]
    assert reconstructed == texts
    assert sum(args[:2] == ("cat-file", "--batch") for args in commands) == pages
    assert sum(args[0] == "ls-tree" for args in commands) == pages
    from agent_tools.files import read_files
    count = len(commands)
    assert read_files(["src/code.py"], root=repo.root)["segments"][0]["text"] == "dirty\n"
    assert len(commands) == count  # Ordinary target reading does not invoke Git.
    assert repo.snapshot() == snapshot


def test_baseline_unavailable_kinds_and_content_are_explicit(repo):
    repo.write("good", "fine\n")
    repo.write("large", "x" * 100)
    repo.write("binary", "\x00data")
    (repo.root / "non-utf8").write_bytes(b"\xff\xfe")
    repo.write("lost", "missing object\n")
    repo.write("directory/child", "child\n")
    (repo.root / "link").symlink_to("/outside/never-read")
    b = repo.commit()
    repo.git("update-index", "--add", "--cacheinfo", f"160000,{b},nested")
    repo.git("commit", "-qm", "submodule metadata")
    b = repo.git("rev-parse", "HEAD").decode().strip()
    oid = repo.git("rev-parse", f"{b}:lost").decode().strip()
    (repo.root / ".git/objects" / oid[:2] / oid[2:]).unlink()
    repo.git("config", "remote.origin.promisor", "true")
    repo.git("config", "remote.origin.url", "/unavailable/no-fetch")
    snapshot = repo.snapshot()
    result = checked_before(repo.request(b, b, paths=["good", "large", "binary", "non-utf8", "lost",
                                                     "directory", "link", "nested", "absent"],
                                         limits=Limits(max_blob_bytes=64)))
    assert {e["path"]: e["state"] for e in result["entries"]} == {
        "good": "text", "large": "oversized", "binary": "binary", "non-utf8": "non-utf8",
        "lost": "unavailable", "directory": "directory", "link": "symlink",
        "nested": "submodule", "absent": "absent"}
    assert not result["content_complete"] and result["complete"]
    assert repo.snapshot() == snapshot


def test_baseline_directory_and_descendant_selection_does_not_expand_siblings(repo, monkeypatch):
    for index in range(100):
        repo.write(f"large/file-{index:03}", "data\n")
    repo.write("large/odd\nname", "unselected\n")
    repo.write("nested/deep/file", "nested\n")
    repo.write("plain", "plain\n")
    b = repo.commit()
    commands, real = [], GitReader.run
    def record(self, *args, **kwargs):
        commands.append(args)
        return real(self, *args, **kwargs)
    monkeypatch.setattr(GitReader, "run", record)
    snapshot = repo.snapshot()
    result = checked_before(repo.request(
        b, b, paths=["large", "large/file-000", "nested", "nested/deep/file",
                     "plain", "plain/absent", "missing", "missing/child"],
        limits=Limits(git_bytes=2048)))
    assert {entry["path"]: entry["state"] for entry in result["entries"]} == {
        "large": "directory", "large/file-000": "text", "nested": "directory",
        "nested/deep/file": "text", "plain": "text", "plain/absent": "absent",
        "missing": "absent", "missing/child": "absent"}
    assert result["complete"] and not result["content_complete"]
    assert not result["qualifications"]
    assert sum(args[0] == "ls-tree" for args in commands) <= 2
    assert repo.snapshot() == snapshot


def test_baseline_limits_and_cursor_binding(repo):
    from agent_tools.git_before import read_before
    repo.write("text", "x" * 1400)
    repo.write("other", "other\n")
    b = repo.commit()
    request = repo.request(b, b, paths=["text"])
    limited = checked_before({**request, "limits": Limits(max_records=1)})
    assert limited["complete"] and not limited["content_complete"]
    assert limited["qualifications"][0]["code"] == "change-record-limit"
    page = checked_before({**request, "limit": 1})
    with pytest.raises(ToolError, match="invalid-cursor"):
        read_before(**{**request, "paths": ["other"], "cursor": page["next_cursor"]})
    with pytest.raises(ToolError, match="git-work-limit"):
        read_before(**{**request, "limits": Limits(git_bytes=1000)})
    with pytest.raises(ToolError, match="response-budget-too-small"):
        read_before(**{**request, "max_bytes": 1024})


def test_baseline_cursor_rejects_changed_availability_with_same_overall_status(repo):
    from agent_tools.git_before import read_before
    repo.write("lost", "x" * 1500)
    repo.write("oversized", "y" * 5000)
    b = repo.commit()
    oid = repo.git("rev-parse", f"{b}:lost").decode().strip()
    object_path = repo.root / ".git/objects" / oid[:2] / oid[2:]
    saved = object_path.read_bytes()
    object_path.unlink()
    request = repo.request(b, b, paths=["lost", "oversized"], limits=Limits(max_blob_bytes=2048), limit=1)
    page = checked_before(request)
    assert not page["content_complete"] and not page["complete"]
    object_path.write_bytes(saved)
    # The oversized file still makes content_complete false, but the lost file
    # now contributes several segments, so the old positional cursor is unsafe.
    with pytest.raises(ToolError, match="invalid-cursor"):
        read_before(**{**request, "cursor": page["next_cursor"]})


@pytest.mark.parametrize("selection,extra,code", [
    ([], {}, "invalid-before-selection"),
    ([f"path-{i}" for i in range(101)], {}, "invalid-before-selection"),
    (["../outside"], {}, "unsupported-git-path"),
    (["text"], {"root": "elsewhere"}, "outside-git-scope"),
    (["text"], {"excludes": ["text"]}, "outside-git-scope"),
])
def test_baseline_selection_rejections(repo, selection, extra, code):
    from agent_tools.git_before import read_before
    repo.write("text", "base\n")
    b = repo.commit()
    with pytest.raises(ToolError, match=code):
        read_before(**repo.request(b, b, paths=selection, **extra))


@pytest.mark.e2e
def test_git_cli_endpoint_history_and_baseline_journey(repo):
    import json
    import subprocess
    repo.write("code.py", "old\n")
    b = repo.commit()
    repo.write("code.py", "new\n")
    repo.write("added.py", "added\n")
    t = repo.commit()
    snapshot = repo.snapshot()
    common = ["--repository-path", str(repo.root), "--repository", "repo:fixture",
              "--baseline", b, "--target", t]
    def invoke(operation, *args):
        result = subprocess.run([sys.executable, "-m", "agent_tools", "git", operation, *common, *args],
                                capture_output=True, text=True, timeout=30)
        if result.stdout:
            payload = json.loads(result.stdout)
            schema_validator_uri(ROOT, URI).validate(payload)
            assert len(result.stdout.encode()) <= 12000
        else:
            payload = json.loads(result.stderr)
        return result.returncode, payload
    code, result = invoke("changes")
    assert code == 0 and result["view"] == "files" and result["analysis_complete"]
    code, result = invoke("changes", "--view", "history", "--path", "code.py",
                          "--reason", "Resolve implementation origin")
    assert code == 0 and result["investigation"]["paths"] == ["code.py"]
    code, result = invoke("changes", "--view", "history")
    assert code == 2 and result["error"]["code"] == "history-purpose-required"
    code, result = invoke("changes", "--max-records", "1")
    assert code == 2 and not result["analysis_complete"]
    code, result = invoke("before", "code.py")
    assert code == 0 and result["entries"][0]["text"] == "old\n"
    code, result = invoke("before", "added.py")
    assert code == 2 and result["entries"][0]["state"] == "absent"
    assert repo.snapshot() == snapshot


def test_git_evidence_supports_linked_worktrees(repo, tmp_path):
    repo.write("code.py", "base\n")
    b = repo.commit()
    repo.write("code.py", "target\n")
    t = repo.commit()
    linked = tmp_path / "linked"
    repo.git("worktree", "add", "--detach", str(linked), t)
    common_state = repo.snapshot()
    linked_state = {p.relative_to(linked).as_posix(): p.read_bytes()
                    for p in linked.rglob("*") if p.is_file()}
    request = {**repo.request(b, t), "repository_path": linked}
    assert checked(request)["entries"][0]["kind"] == "modified"
    assert checked_before({**request, "paths": ["code.py"]})["entries"][0]["text"] == "base\n"
    assert repo.snapshot() == common_state
    assert {p.relative_to(linked).as_posix(): p.read_bytes()
            for p in linked.rglob("*") if p.is_file()} == linked_state


def test_history_can_qualify_a_merged_root_commit(repo):
    repo.write("main.py", "base\n")
    b = repo.commit()
    repo.git("switch", "--orphan", "independent")
    repo.write("side.py", "side\n")
    root = repo.commit()
    repo.git("switch", "main")
    repo.git("merge", "--allow-unrelated-histories", "--no-ff", "-qm", "merge", "independent")
    t = repo.git("rev-parse", "HEAD").decode().strip()
    result = checked(repo.request(b, t, view="history", paths=["side.py"], reason="Resolve the merged file's origin"))
    origin = next(entry for entry in result["entries"] if entry["commit"] == root)
    assert origin["parent"] is None and origin["parents"] == [] and origin["before"] is None


def test_git_limits_agree_with_schema_and_operating_guide():
    from dataclasses import fields
    import re
    from agent_tools.construction.context import TOOLING
    from continuous_assurance.yaml_loader import load_yaml

    schema = load_yaml(TOOLING / "contracts/agent-tools/schemas/git-changes.schema.yaml")["$defs"]["limits"]
    guide = (TOOLING / "apps/agent-tools/operations.md").read_text()
    rows = {name.replace("-", "_"): (int(default.replace(",", "")), int(maximum.replace(",", "")))
            for name, default, maximum in re.findall(r"\| `--([a-z-]+)` \| ([\d,]+)[^|]*\| ([\d,]+) \|", guide)}
    limits = Limits()
    assert {field.name for field in fields(Limits)} == set(schema["properties"]) == set(schema["required"])
    assert set(rows) == set(schema["properties"])
    for field in fields(Limits):
        maximum = schema["properties"][field.name]["maximum"]
        assert field.metadata["maximum"] == maximum
        assert rows[field.name] == (getattr(limits, field.name), maximum)
        assert getattr(Limits(**{field.name: maximum}), field.name) == maximum
        for rejected in (0, maximum + 1, True, 1.5):
            with pytest.raises(ToolError) as failure:
                Limits(**{field.name: rejected})
            assert failure.value.code == "invalid-git-limit"
            assert failure.value.detail == f"{field.name} must be between 1 and {maximum}"
