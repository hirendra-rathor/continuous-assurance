"""Integration checks for the public marketplace, plugin ZIP, and release workflow.

A disposable Git checkout supplies the installer, builder and release tag.
GitHub Actions artifact downloads and GitHub Releases calls use local substitutes.
"""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace
from zipfile import ZipFile

import pytest

from scripts import publish_plugin
from tests.contract_test_support import initialize_git_repository, run_git


ROOT = Path(__file__).resolve().parents[3]
PACKAGE = Path("plugins/continuous-assurance")
CATALOG = Path(".claude-plugin/marketplace.json")


@pytest.fixture
def checkout(tmp_path):
    inputs = run_git(ROOT, "ls-files", "-z", "--", ".gitattributes", "LICENSE", "Makefile",
                     "scripts/build_plugin.py", str(CATALOG), str(PACKAGE))
    for name in filter(None, inputs.split("\0")):
        destination = tmp_path / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, destination)
    initialize_git_repository(tmp_path)
    return tmp_path


def build(checkout):
    return subprocess.run([sys.executable, "scripts/build_plugin.py"], cwd=checkout,
                          capture_output=True, text=True, timeout=30)


def test_zip_and_local_trial_match_the_git_marketplace(checkout):
    result = build(checkout)
    assert result.returncode == 0, result.stderr
    catalog = json.loads((checkout / CATALOG).read_bytes())
    assert catalog["name"] == "continuous-assurance-plugins"
    entry, = catalog["plugins"]
    assert (entry["name"], entry["source"]) == ("continuous-assurance", "./plugins/continuous-assurance")
    plugin = checkout / entry["source"]
    version = json.loads((plugin / ".claude-plugin/plugin.json").read_bytes())["version"]
    expected = {p.relative_to(plugin).as_posix(): p.read_bytes() for p in plugin.rglob("*") if p.is_file()}
    assert {p.name for p in (plugin / "skills").iterdir()} == {"design-proposal", "explore-design"}

    trial = checkout / "dist/marketplace"
    assert (trial / CATALOG).read_bytes() == (checkout / CATALOG).read_bytes()
    with ZipFile(checkout / f"dist/continuous-assurance-plugin-{version}.zip") as archive:
        assert archive.namelist() == sorted(expected)
        for path, content in expected.items():
            assert archive.read(path) == (trial / entry["source"] / path).read_bytes() == content


@pytest.mark.parametrize(("path", "content", "diagnostic"), [
    (CATALOG, {"name": "continuous-assurance-plugins", "plugins": [
        {"name": "continuous-assurance", "source": "./distribution"},
    ]}, "must list only continuous-assurance from ./plugins/continuous-assurance"),
    (PACKAGE / "plugin.json", {"name": "other"}, "must match the portable metadata"),
    (PACKAGE / ".mcp.json", {"mcpServers": {}}, "Unexpected file in the skills-only plugin: .mcp.json"),
    (PACKAGE / "README.md", None, "Missing plugin files: README.md"),
])
def test_inconsistent_publication_fails_before_writing_outputs(checkout, path, content, diagnostic):
    if content is None:
        (checkout / path).unlink()
    else:
        (checkout / path).write_text(json.dumps(content))
    run_git(checkout, "add", "--", str(path))
    run_git(checkout, "commit", "-m", "Change a publication input")
    result = build(checkout)
    assert result.returncode != 0
    assert diagnostic in result.stderr
    assert not (checkout / "dist").exists()


@pytest.fixture
def publication(checkout, monkeypatch):
    revision = run_git(checkout, "rev-parse", "HEAD")
    result = build(checkout)
    assert result.returncode == 0, result.stderr
    archive, = (checkout / "dist").glob("*.zip")
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    version = json.loads((checkout / PACKAGE / "plugin.json").read_bytes())["version"]
    tag = f"skills-plugin-v{version}"
    repository = "hirendra-rathor/continuous-assurance"
    run = {"id": 123, "run_attempt": 2, "path": ".github/workflows/release-plugin.yml@main",
           "display_title": "Skills-only plugin build", "event": "workflow_dispatch", "head_branch": "main",
           "status": "completed", "conclusion": "success", "head_sha": revision,
           "repository": {"full_name": repository}}
    trial = SimpleNamespace(archive=archive, digest=digest, tag=tag, run=run, releases=[], writes=[], interrupt=False)

    for path in (checkout / PACKAGE / "plugin.json", checkout / PACKAGE / ".claude-plugin/plugin.json"):
        manifest = json.loads(path.read_bytes())
        manifest["version"] = "99.0.0"
        path.write_text(json.dumps(manifest))
    run_git(checkout, "commit", "-am", "Advance the plugin version after review")
    run_git(checkout, "config", "tag.gpgSign", "false")
    run_git(checkout, "remote", "add", "origin", str(checkout))
    monkeypatch.chdir(checkout)
    for key, value in {"GH_REPO": repository, "GITHUB_SHA": run_git(checkout, "rev-parse", "HEAD"),
                       "CANDIDATE_RUN_ID": "123", "CANDIDATE_ATTEMPT": "2", "ZIP_SHA256": digest,
                       "GITHUB_STEP_SUMMARY": str(checkout / "summary.md")}.items():
        monkeypatch.setenv(key, value)

    def api(endpoint, *options):
        fields = dict(option.split("=", 1) for option in options if "=" in option)
        if endpoint == "actions/runs/123/attempts/2":
            return run
        if endpoint == "releases?per_page=100":
            assert options == ("--paginate", "--slurp")
            return [[], trial.releases]
        if endpoint == "releases":
            assert fields["draft"] == "true" and fields["target_commitish"] == revision and fields["tag_name"] == tag
            release = {**fields, "id": 42, "draft": True, "assets": [], "html_url": f"https://example.test/{tag}"}
            trial.releases.append(release)
            trial.writes.append("draft")
            return release
        if endpoint == "git/refs":
            assert fields == {"ref": f"refs/tags/{tag}", "sha": revision}
            run_git(checkout, "tag", tag, revision)
            trial.writes.append("tag")
            return {}
        assert endpoint == "releases/42"
        if options:
            assert options == ("--method", "PATCH", "-F", "draft=false", "-f", "make_latest=false")
            if trial.interrupt:
                raise OSError("Publication interrupted")
            trial.releases[0]["draft"] = False
            trial.writes.append("publish")
        return trial.releases[0]

    real_run = subprocess.run

    def run_command(command, **kwargs):
        if command[0] != "gh":
            return real_run(command, **kwargs)
        if command[:3] == ["gh", "run", "download"]:
            assert command[3:-1] == ["123", "--name", "skills-plugin-123-2", "--dir"]
            shutil.copyfile(archive, Path(command[-1]) / archive.name)
        else:
            assert command[:-1] == ["gh", "release", "upload", tag]
            uploaded = Path(command[-1])
            trial.releases[0]["assets"].append({"name": uploaded.name, "state": "uploaded",
                                               "digest": "sha256:" + hashlib.sha256(uploaded.read_bytes()).hexdigest()})
            trial.writes.append("upload")
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(publish_plugin, "github_api", api)
    monkeypatch.setattr(subprocess, "run", run_command)
    return trial


def test_publish_resumes_the_reviewed_zip_after_main_advances(checkout, publication):
    publication.interrupt = True
    with pytest.raises(OSError, match="interrupted"):
        publish_plugin.main()
    release, = publication.releases
    assert release["draft"] and publication.writes == ["draft", "upload", "tag"]
    assert run_git(checkout, "rev-parse", publication.tag) == publication.run["head_sha"]
    publication.interrupt = False
    publish_plugin.main()
    publish_plugin.main()
    assert publication.writes == ["draft", "upload", "tag", "publish"] and not release["draft"]
    assert publication.digest in (checkout / "summary.md").read_text()
    assert "actions/runs/123/attempts/2" in release["body"]


def test_publish_reuses_an_annotated_tag_at_the_build_commit(checkout, publication):
    revision = publication.run["head_sha"]
    run_git(checkout, "tag", "-a", publication.tag, revision, "-m", "Reviewed plugin")
    tag_object = run_git(checkout, "rev-parse", publication.tag)
    assert tag_object != revision
    publish_plugin.main()
    assert publication.writes == ["draft", "upload", "publish"]
    assert run_git(checkout, "rev-parse", publication.tag) == tag_object
    assert f"/blob/{publication.tag}/README.md#install-from-a-git-tag" in publication.releases[0]["body"]


@pytest.mark.parametrize("field,value", [
    ("id", 124), ("run_attempt", 1), ("path", ".github/workflows/publish-testpypi.yml"),
    ("display_title", "Skills-only plugin publish"), ("event", "pull_request"), ("head_branch", "feature"),
    ("status", "in_progress"), ("conclusion", "failure"), ("repository", {"full_name": "another/repo"}),
    ("head_sha", "main"),
])
def test_publish_rejects_other_builds_before_release_writes(publication, field, value):
    publication.run[field] = value
    with pytest.raises(ValueError, match="successful main build attempt"):
        publish_plugin.main()
    assert publication.writes == []


@pytest.mark.parametrize("fault,diagnostic", [
    ("bad-id", "run ID and attempt"), ("bad-checksum", "64-digit"), ("changed-zip", "filename and SHA-256"),
    ("outside-main", "main branch's history"), ("different-tag", "points to"),
])
def test_publish_checks_the_review_selection_and_tag(checkout, publication, monkeypatch, fault, diagnostic):
    if fault == "bad-id":
        monkeypatch.setenv("CANDIDATE_ATTEMPT", "")
    elif fault == "bad-checksum":
        monkeypatch.setenv("ZIP_SHA256", "123")
    elif fault == "changed-zip":
        publication.archive.write_bytes(b"replacement")
    elif fault == "outside-main":
        publication.run["head_sha"] = run_git(checkout, "rev-parse", "HEAD")
        monkeypatch.setenv("GITHUB_SHA", run_git(checkout, "rev-parse", "HEAD^"))
    else:
        run_git(checkout, "tag", "-a", publication.tag, "-m", "Another commit")
    with pytest.raises(ValueError, match=diagnostic):
        publish_plugin.main()
    assert publication.writes == []


@pytest.mark.parametrize("fault,diagnostic", [
    ("draft", "existing draft"), ("duplicate", "multiple releases"), ("missing-tag", "missing its tag"),
    ("extra-asset", "release assets"), ("changed-digest", "release assets"), ("incomplete-upload", "release assets"),
])
def test_retry_preserves_conflicting_releases(checkout, publication, fault, diagnostic):
    publish_plugin.main()
    release, = publication.releases
    if fault == "draft":
        release.update(draft=True, body="Maintainer's draft")
    elif fault == "duplicate":
        publication.releases.append(dict(release))
    elif fault == "missing-tag":
        run_git(checkout, "tag", "-d", publication.tag)
    elif fault == "extra-asset":
        release["assets"].append({"name": "unreviewed.zip"})
    elif fault == "changed-digest":
        release["assets"][0]["digest"] = "sha256:" + "0" * 64
    else:
        release.update(draft=True)
        release["assets"][0]["state"] = "starter"
    with pytest.raises(ValueError, match=diagnostic):
        publish_plugin.main()
    assert publication.writes == ["draft", "upload", "tag", "publish"]
