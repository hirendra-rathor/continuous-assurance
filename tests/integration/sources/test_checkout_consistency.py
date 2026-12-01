"""Integration checks for source-reader checkout guards and bounded inventories.

Disposable repositories exercise filesystem and Git symlink-alias traversal.
Real child processes verify output caps, pipe draining, and deadline cleanup.
Copied Git metadata and marker filters exercise execution preflight, including
nested submodules; an ordinary clone does not copy this malicious configuration.
These cases cover acquisition and completion boundaries without compilation;
snapshot and runtime suites cover publication and retention of previous results.
"""

import pytest
import subprocess

from continuous_assurance.corpus_sources import RepositorySelection, SourceSelection, load_sources
from continuous_assurance.corpus_sources import git as checkout_git
from continuous_assurance.corpus_sources.git import CheckoutGuard, SourceChangedError
from continuous_assurance.repository_files import InputError
from continuous_assurance.repository_git import run_git


@pytest.mark.parametrize("depth", [0, 2])
@pytest.mark.parametrize("caller", ["capture", "observe", "guard", "status", "diff"])
def test_copied_checkout_filters_never_execute(git_repository, tmp_path, depth, caller):
    import os
    import shutil
    from continuous_assurance.model_workspace.checkout import observe_checkout
    from continuous_assurance.model_workspace.source_revision import bind_source_revision

    root, _ = git_repository
    def git(path, *args):
        return subprocess.check_output(["git", "-C", str(path), *args], stderr=subprocess.PIPE)
    target = root
    for _level in range(depth):
        child = target / "nested"
        child.mkdir()
        git(child, "init", "-q")
        (child / "doc.md").write_text("# Harmless fixture\n")
        git(child, "add", ".")
        git(child, "-c", "user.name=Fixture", "-c", "user.email=f@example.invalid", "commit", "-qm", "Child")
        target = child
    (target / ".gitattributes").write_text("*.md filter=marker\n")
    for level in range(depth, -1, -1):
        path = root.joinpath(*(["nested"] * level))
        git(path, "add", ".")
        git(path, "-c", "user.name=Fixture", "-c", "user.email=f@example.invalid", "commit", "-qm", "Fixture", "--allow-empty")
    marker = tmp_path / "FILTER_RAN"
    git(target, "config", "filter.marker.clean", f"touch '{marker}'; cat")
    copied = tmp_path / "copied"
    shutil.copytree(root, copied)
    for path in copied.rglob("*.md"):
        os.utime(path, (1, 1))  # Force refresh to read bytes rather than trusting cached stat data.
    model = tmp_path / "model-output"
    model.mkdir()
    revision = git(copied, "rev-parse", "HEAD").decode().strip()
    with pytest.raises(InputError, match="filter transformations"):
        if caller == "capture":
            checkout_git.GitCheckout("repo:corpus", copied, "HEAD")
        elif caller == "observe":
            observe_checkout(copied)
        elif caller == "guard":
            bind_source_revision(copied, model, {"commit": revision}, verify_fidelity=False)
        else:
            run_git("repo:source", copied, caller, code="corpus.source-unavailable")
    assert not marker.exists()


def test_local_git_inspection_blocks_transports(git_repository, monkeypatch):
    root, _ = git_repository
    monkeypatch.setenv("GIT_ALLOW_PROTOCOL", "file")
    assert run_git("repo:source", root, "rev-parse", "--is-inside-work-tree", code="git.read").strip() == b"true"
    with pytest.raises(InputError, match="transport 'file' not allowed") as refused:
        run_git("repo:source", root, "ls-remote", str(root), config=("protocol.file.allow=always",), code="git.read")
    assert refused.value.code == "git.read"


def test_clean_and_dirty_nested_submodules_remain_observable(git_repository, tmp_path, monkeypatch):
    from continuous_assurance.model_workspace.checkout import observe_checkout

    root, git = git_repository
    child = tmp_path / "child"
    subprocess.run(["git", "clone", "--quiet", str(root), str(child)], check=True)
    git("-c", "protocol.file.allow=always", "submodule", "add", str(child), "vendor")
    git("commit", "-am", "Add submodule")
    assert not observe_checkout(root)["dirty"]
    (root / "vendor/first.md").write_text("# Dirty submodule\n")
    assert observe_checkout(root)["dirty"]
    monkeypatch.setattr("continuous_assurance.repository_git.GIT_CHECKOUT_LIMIT", 1)
    with pytest.raises(InputError, match="checkout count") as error:
        observe_checkout(root)
    assert error.value.code == "corpus.input-limit-exceeded"


def test_source_status_accepts_more_than_the_corpus_capture_member_limit(git_repository):
    from continuous_assurance.model_workspace.checkout import observe_checkout

    root, git = git_repository
    directory = root / "source"
    directory.mkdir()
    for index in range(20_001):
        (directory / f"file-{index}").touch()
    git("add", ".")
    git("commit", "-qm", "Large source index")
    assert not observe_checkout(root)["dirty"]
    (directory / "file-20000").write_text("Changed")
    assert observe_checkout(root)["dirty"]


def mutate(root, git, change):
    if change == "delete":
        (root / "first.md").unlink()
    elif change == "untracked":
        (root / "new").mkdir()
        (root / "new/addition.md").write_text("# New\n")
    elif change == "commit":
        git("commit", "--allow-empty", "-m", "Concurrent merge equivalent")
    else:
        (root / "first.md").write_text("# Changed\n")
        if change == "staged":
            git("add", "first.md")
        if change == "staged-restored-worktree":
            git("add", "first.md")
            git("restore", "--source=HEAD", "--worktree", "first.md")


@pytest.mark.parametrize("change", ["unstaged", "staged", "staged-restored-worktree", "delete", "untracked"])
def test_dirty_start_fails_without_mutating_checkout(git_repository, tooling_root, change):
    root, git = git_repository
    mutate(root, git, change)
    before = git("status", "--porcelain"), git("diff"), git("diff", "--cached")
    with pytest.raises(SourceChangedError) as error:
        load_sources(SourceSelection((RepositorySelection("repo:corpus", root),)), tooling_root=tooling_root)
    assert error.value.code == "corpus.source-changed"
    assert before == (git("status", "--porcelain"), git("diff"), git("diff", "--cached"))


@pytest.mark.parametrize("change", ["unstaged", "staged", "staged-restored-worktree", "delete", "untracked", "commit"])
def test_final_check_rejects_persistent_changes(git_repository, tooling_root, change):
    root, git = git_repository
    loaded = load_sources(SourceSelection((RepositorySelection("repo:corpus", root),)), tooling_root=tooling_root)
    mutate(root, git, change)
    with pytest.raises(SourceChangedError) as error:
        loaded.verify_unchanged()
    assert error.value.code == "corpus.source-changed"
    assert loaded.files[0].content.startswith(b"# First")
    if change == "commit":
        assert str(error.value) == (
            "Corpus checkout repo:corpus changed commit during the operation. "
            "Select the intended commit and retry the operation with a stable checkout."
        )


def test_only_boundary_git_checks_and_filesystem_reads(git_repository, tooling_root, monkeypatch):
    root, _ = git_repository
    commands = []
    run = checkout_git._run_git

    def record(identity, root, *args, **kwargs):
        commands.append(args[0])
        return run(identity, root, *args, **kwargs)

    monkeypatch.setattr(checkout_git, "_run_git", record)
    loaded = load_sources(SourceSelection((RepositorySelection("repo:corpus", root),)), tooling_root=tooling_root)
    assert loaded.complete
    assert commands.count("status") == 1
    assert "cat-file" not in commands
    loaded.verify_unchanged()
    assert commands.count("status") == 2
    assert commands.count("rev-parse") == 3  # Root, starting HEAD, final HEAD.


def test_ignored_files_are_excluded_even_when_explicitly_selected(git_repository, tooling_root):
    root, git = git_repository
    (root / ".gitignore").write_text("ignored.md\n")
    git("add", ".gitignore")
    git("commit", "-m", "Ignore non-corpus scratch file")
    (root / "ignored.md").write_text("# Ignored\n")
    request = SourceSelection((RepositorySelection("repo:corpus", root),))
    loaded = load_sources(request, tooling_root=tooling_root)
    loaded.verify_unchanged()
    assert "ignored.md" not in {f.source.path for f in loaded.files}
    explicit = load_sources(SourceSelection((RepositorySelection("repo:corpus", root, files=("ignored.md",)),)), tooling_root=tooling_root)
    assert {d["code"] for d in explicit.diagnostics} == {"corpus.source-unavailable"}


def test_restored_transient_changes_are_outside_detection_guarantee(git_repository, tooling_root):
    root, git = git_repository
    loaded = load_sources(SourceSelection((RepositorySelection("repo:corpus", root),)), tooling_root=tooling_root)
    mutate(root, git, "unstaged")
    git("restore", "first.md")
    loaded.verify_unchanged()


def test_unverifiable_final_state_rejects_the_capture(git_repository, tooling_root, monkeypatch):
    from continuous_assurance.repository_files import InputError

    root, _ = git_repository
    loaded = load_sources(SourceSelection((RepositorySelection("repo:corpus", root),)), tooling_root=tooling_root)

    def unavailable(*args, **kwargs):
        raise InputError("corpus.source-unavailable", "Git state unavailable")

    monkeypatch.setattr(CheckoutGuard, "_run", unavailable)
    with pytest.raises(SourceChangedError, match="Cannot verify"):
        loaded.verify_unchanged()


@pytest.mark.parametrize("flag", ["assume-unchanged", "skip-worktree"])
@pytest.mark.parametrize("boundary", ["acquisition", "completion"])
def test_hidden_index_edits_are_rejected(git_repository, tooling_root, flag, boundary):
    root, git = git_repository
    selection = SourceSelection((RepositorySelection("repo:corpus", root),))
    loaded = load_sources(selection, tooling_root=tooling_root) if boundary == "completion" else None
    git("update-index", f"--{flag}", "first.md")
    (root / "first.md").write_text("# Hidden edit\n")
    assert git("status", "--porcelain") == ""
    with pytest.raises(SourceChangedError, match="index flags"):
        if loaded is None:
            load_sources(selection, tooling_root=tooling_root)
        else:
            loaded.verify_unchanged()


def test_clean_crlf_conversion_cannot_claim_committed_bytes(git_repository, tooling_root):
    root, git = git_repository
    (root / ".gitattributes").write_text("second.md text eol=crlf\n")
    git("add", ".gitattributes")
    git("commit", "-m", "Convert checkout line endings")
    (root / "second.md").unlink()
    git("checkout", "--", "second.md")
    assert (root / "second.md").read_bytes() == b"# Second\r\n"
    assert git("status", "--porcelain") == ""
    with pytest.raises(SourceChangedError, match="line endings"):
        load_sources(SourceSelection((RepositorySelection("repo:corpus", root),)), tooling_root=tooling_root)


@pytest.mark.parametrize("attribute", ["filter=example", "ident", "working-tree-encoding=UTF-8"])
@pytest.mark.parametrize("boundary", ["acquisition", "completion"])
def test_checkout_transformations_are_unsupported(git_repository, tooling_root, attribute, boundary):
    root, git = git_repository
    selection = SourceSelection((RepositorySelection("repo:corpus", root),))
    loaded = load_sources(selection, tooling_root=tooling_root) if boundary == "completion" else None
    # Local attributes can change without moving HEAD or dirtying Git status.
    (root / ".git/info/attributes").write_text(f"second.md {attribute}\n")
    assert git("status", "--porcelain") == ""
    with pytest.raises(SourceChangedError, match="transformations"):
        if loaded is None:
            load_sources(selection, tooling_root=tooling_root)
        else:
            loaded.verify_unchanged()


def test_final_revision_check_follows_status(git_repository, tooling_root, monkeypatch):
    root, git = git_repository
    loaded = load_sources(SourceSelection((RepositorySelection("repo:corpus", root),)), tooling_root=tooling_root)
    run = checkout_git._run_git

    def advance_after_status(identity, root, *args, **kwargs):
        result = run(identity, root, *args, **kwargs)
        if args[0] == "status":
            git("commit", "--allow-empty", "-m", "Advance after status")
        return result

    monkeypatch.setattr(checkout_git, "_run_git", advance_after_status)
    with pytest.raises(SourceChangedError, match="changed commit"):
        loaded.verify_unchanged()


@pytest.mark.parametrize("boundary", ["acquisition", "completion"])
def test_stale_fsmonitor_cannot_hide_corpus_edits(git_repository, tooling_root, boundary):
    root, git = git_repository
    selection = SourceSelection((RepositorySelection("repo:corpus", root),))
    loaded = load_sources(selection, tooling_root=tooling_root) if boundary == "completion" else None
    marker, hook = root / ".git/hook-called", root / ".git/stale-monitor"
    hook.write_text(f"#!/bin/sh\ntouch '{marker}'\nprintf 'stale-token\\0'\n")
    hook.chmod(0o755)
    git("config", "core.fsmonitor", str(hook))
    git("config", "core.untrackedCache", "true")
    git("status", "--porcelain")
    git("update-index", "--fsmonitor-valid", "first.md")
    (root / "first.md").write_text("# Hidden edit\n")
    assert git("status", "--porcelain") == ""  # Establish a genuinely stale monitor.
    marker.unlink()
    with pytest.raises(SourceChangedError, match="first.md"):
        if loaded is None:
            load_sources(selection, tooling_root=tooling_root)
        else:
            loaded.verify_unchanged()
    assert not marker.exists()


def test_symlink_checkout_conversion_has_a_transformation_diagnostic(git_repository):
    root, git = git_repository
    (root / "link.md").symlink_to("first.md")
    git("add", "link.md")
    git("commit", "-m", "Add symbolic link")
    git("config", "core.symlinks", "false")
    (root / "link.md").unlink()
    git("checkout", "--", "link.md")
    assert not (root / "link.md").is_symlink()
    assert git("status", "--porcelain") == ""
    with pytest.raises(SourceChangedError, match="symbolic link.*link.md.*regular file"):
        checkout_git.GitCheckout("repo:corpus", root, "HEAD")


@pytest.mark.parametrize("fault,detail", [("plain", "not a git repository"), ("config", "bad config line")])
def test_git_failures_retain_actionable_stderr(tmp_path, fault, detail):
    if fault == "config":
        subprocess.run(["git", "init", str(tmp_path)], check=True, capture_output=True)
        (tmp_path / ".git/config").write_text("[broken\n")
    with pytest.raises(InputError) as refused:
        run_git("repo:corpus", tmp_path, "rev-parse", "--show-toplevel", code="corpus.repository-unavailable")
    assert refused.value.code == "corpus.repository-unavailable"
    assert detail in str(refused.value)
    assert "rev-parse" in str(refused.value) and str(tmp_path) in str(refused.value)


def test_dirty_diagnostic_identifies_a_bounded_set_of_paths(git_repository):
    root, _ = git_repository
    (root / ".DS_Store").write_text("untracked\n")
    for index in range(6):
        (root / f"new-{index}.txt").write_text("untracked\n")
    with pytest.raises(SourceChangedError) as refused:
        checkout_git.GitCheckout("repo:corpus", root, "HEAD")
    assert "'.DS_Store'" in str(refused.value) and "(and 2 more)" in str(refused.value)


@pytest.mark.parametrize("spelling", ["case", "unicode"])
def test_git_worktree_accepts_filesystem_root_aliases(git_repository, spelling):
    from pathlib import Path
    from continuous_assurance.model_workspace.checkout import observe_checkout
    from continuous_assurance.model_workspace.source_revision import bind_source_revision

    root, _ = git_repository
    if spelling == "unicode":
        actual = root.with_name("cafe\u0301")
        root.rename(actual)
        alias = root.with_name("café")
    else:
        actual, alias = root, root.with_name(root.name.upper())
    if not alias.exists():
        pytest.skip("Requires a filesystem that aliases these root spellings")
    reader = checkout_git.GitCheckout("repo:corpus", alias, "HEAD")
    reported = subprocess.check_output(["git", "-C", str(actual), "rev-parse", "--show-toplevel"]).decode().strip()
    assert reader.root == Path(reported).resolve()
    assert observe_checkout(alias)["kind"] == "git"
    model = actual.with_name("model-output")
    model.mkdir()
    guard = bind_source_revision(alias, model, {"commit": reader.revision}, verify_fidelity=True)
    assert guard.source == reader.root
    guard.verify()


@pytest.mark.parametrize("spelling", ["case", "unicode"])
def test_external_model_aliases_retain_canonical_storage_path(git_repository, tmp_path, spelling):
    from continuous_assurance.model_workspace.source_revision import bind_source_revision

    source, git = git_repository
    external = tmp_path / ("cafe\u0301" if spelling == "unicode" else "external")
    model = external / "selected"
    model.mkdir(parents=True)
    alias = external.with_name("café" if spelling == "unicode" else "EXTERNAL") / "SELECTED"
    if not alias.exists():
        pytest.skip("Requires a filesystem that aliases these storage spellings")
    subprocess.run(["git", "-C", str(external), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(external), "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                    "commit", "--allow-empty", "-qm", "External storage"], check=True)
    guard = bind_source_revision(source, alias, {"commit": git("rev-parse", "HEAD").strip()}, verify_fidelity=True)
    assert guard.model == model.resolve()
    assert guard.model_storage["path"] == "selected"
    guard.verify()



def _bounded_python(root, source, input=None):
    """Run a benign Python process through the installed Git's alias dispatcher."""
    import shlex
    import sys
    from continuous_assurance import repository_git

    alias = 'alias.fixture=!' + shlex.join([sys.executable, '-c', source])
    return repository_git._bounded_git(root, ['-c', alias, 'fixture'], input)


@pytest.mark.parametrize('stream', ['stdout', 'stderr'])
def test_git_output_caps_stop_the_process_before_retaining_excess(tmp_path, monkeypatch, stream):
    from continuous_assurance import repository_git

    monkeypatch.setattr(repository_git, 'GIT_STDOUT_BYTES', 64)
    monkeypatch.setattr(repository_git, 'GIT_STDERR_BYTES', 64)
    with pytest.raises(InputError) as fault:
        _bounded_python(tmp_path, f'import sys; sys.{stream}.write("x" * 1000000)')
    assert fault.value.code == 'corpus.input-limit-exceeded'


def test_git_process_drains_input_and_both_outputs_without_deadlock(tmp_path):
    source = 'import sys; sys.stderr.buffer.write(b"e" * 100000); sys.stderr.flush(); sys.stdout.buffer.write(sys.stdin.buffer.read())'
    result = _bounded_python(tmp_path, source, b'i' * 200000)
    assert result.returncode == 0 and result.stdout == b'i' * 200000 and result.stderr == b'e' * 100000


def test_git_process_deadline_still_applies(tmp_path, monkeypatch):
    from continuous_assurance import repository_git

    monkeypatch.setattr(repository_git, 'GIT_TIMEOUT_SECONDS', 0.05)
    with pytest.raises(subprocess.TimeoutExpired):
        _bounded_python(tmp_path, 'import time; time.sleep(10)')


@pytest.mark.parametrize("kind", ["filesystem", "git"])
def test_symlink_alias_inventories_consume_the_capture_budget(git_repository, tooling_root, kind, monkeypatch):
    from continuous_assurance.repository_files import CaptureBudget, CaptureLimits, LocalFiles
    from continuous_assurance.source_layouts import load_layout
    from continuous_assurance.source_layouts.tree import inspect_source_tree

    root, git = git_repository
    directory = root / "model/p0/k0"
    directory.mkdir(parents=True)
    for index in range(4):
        (directory / f"s{index}.md").write_text("# Subject")
    for index in range(1, 5):
        (directory.parent / f"k{index}").symlink_to("k0")
        (root / f"model/p{index}").symlink_to("p0")
    for name in ("corpus-context.yaml", "source.yaml"):
        (root / "model" / name).write_text("{}")
    git("add", ".")
    git("commit", "-m", "Aliased inventory")
    layout = load_layout(tooling_root, tooling_root / "contracts/continuous-assurance/corpus-layout-release-resources.yaml")
    reader_type = LocalFiles if kind == "filesystem" else checkout_git.GitCheckout

    def inspect(limit):
        budget = CaptureBudget(CaptureLimits(members=limit))
        args = ("r", root) if kind == "filesystem" else ("r", root, "HEAD")
        reader = reader_type(*args, budget=budget)
        visits = 0
        entry_info = reader.entry_info
        def counted(path):
            nonlocal visits
            visits += 1
            return entry_info(path)
        monkeypatch.setattr(reader, "entry_info", counted)
        return inspect_source_tree(layout, reader, "model"), budget, visits

    complete, _, _ = inspect(1000)
    assert not complete["diagnostics"]
    assert sum(entry["role"] == "facet" for entry in complete["entries"]) == 100
    limited, budget, visits = inspect(80)
    assert "layout.input-limit-exceeded" in {d["code"] for d in limited["diagnostics"]}
    assert len(limited["entries"]) < 80
    assert visits < 100
    assert budget.entries == 80


def test_submodule_worktree_redirect_is_rejected_before_recursive_status(git_repository, tmp_path):
    root, git = git_repository
    child = tmp_path / "child"
    subprocess.run(["git", "clone", "--quiet", str(root), str(child)], check=True)
    git("-c", "protocol.file.allow=always", "submodule", "add", str(child), "vendor")
    git("commit", "-am", "Add submodule")
    subprocess.run(["git", "-C", str(root / "vendor"), "config", "core.worktree", str(child)], check=True)
    with pytest.raises(InputError, match="worktree root"):
        run_git("repo:source", root, "status", "--ignore-submodules=none", code="corpus.source-unavailable")

def test_git_reads_unicode_paths_and_rejects_converted_checkout_bytes(tmp_path, monkeypatch):
    from continuous_assurance.repository_git import git_executable

    root = tmp_path / "source ü & space"
    root.mkdir()
    command = [git_executable(), "-C", str(root)]
    subprocess.run([*command, "init", "-q"], check=True)
    subprocess.run([*command, "config", "core.autocrlf", "false"], check=True)
    member = root / "café & source.md"
    (root / ".gitattributes").write_bytes(b"*.md text eol=lf\n")
    member.write_bytes(b"first\nsecond\n")
    subprocess.run([*command, "add", "."], check=True)
    subprocess.run([*command, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                    "-c", "commit.gpgsign=false", "commit", "-qm", "Unconverted bytes"], check=True)
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "unselected"))
    checkout = checkout_git.GitCheckout("repo:source", root, "HEAD")
    assert member.name in checkout.entries
    checkout.guard.verify_unchanged()
    member.write_bytes(b"first\r\nsecond\r\n")
    with pytest.raises(SourceChangedError, match="line endings"):
        checkout.guard.verify_unchanged()
