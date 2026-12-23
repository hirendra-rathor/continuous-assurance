"""Integration checks for the public marketplace, directory listings, plugin ZIP, and release workflow.

The builder runs in a disposable Git checkout to verify the packaged files and reject
invalid listing fields, misplaced icons, invalid diagram assets, or divergent skill
guides. The tests check that the ZIP includes installation instructions, resolve
bundled Markdown references inside the plugin and each individual skill, and verify
that publication preserves the reviewed attempt's ZIP and links to the installation
guide in the tagged commit. They use local substitutes for GitHub Actions job
history, artifact downloads and GitHub Releases calls.
"""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace
from urllib.parse import urlsplit
from zipfile import ZipFile

from markdown_it import MarkdownIt
import pytest
import yaml

from continuous_assurance._tools.skill_packages import validate_markdown_references
from scripts import publish_plugin
from tests.contract_test_support import initialize_git_repository, run_git


ROOT = Path(__file__).resolve().parents[3]
PACKAGE = Path("plugins/continuous-assurance")
CATALOG = Path(".claude-plugin/marketplace.json")
ICON = ".claude-plugin/icon.png"


@pytest.fixture
def checkout(tmp_path):
    inputs = run_git(ROOT, "ls-files", "-z", "--", ".gitattributes", ".github/workflows/release-skills-plugin.yml",
                     "LICENSE", "Makefile", "docs/user/install-standalone-plugin-by-tag.md",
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


def assert_build_rejected(checkout, diagnostic):
    run_git(checkout, "add", "--all")
    run_git(checkout, "commit", "-m", "Change a publication input")
    result = build(checkout)
    assert result.returncode != 0
    assert diagnostic in result.stderr
    assert not (checkout / "dist").exists()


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
        claude = json.loads(archive.read(".claude-plugin/plugin.json"))
        portable = json.loads(archive.read("plugin.json"))
        listing = portable["extensions"]["com.openai"]["interface"]
        assert portable["homepage"] == claude["homepage"] == listing["websiteURL"]
        assert portable["keywords"] == claude["keywords"]
        assert claude["classification"]["work_department"] == "engineering"
        assert listing["logo"] == listing["composerIcon"] == claude["icon"] == f"./{ICON}"
        diagrams = {
            f"skills/{skill}/assets/{diagram}.svg" for skill in ("design-proposal", "explore-design")
            for diagram in ("expanded-summary", "collaboration")
        }
        assert {name for name in archive.namelist() if name.endswith((".png", ".svg"))} == diagrams | {ICON}
        assert listing["supportURL"] == claude["supportUrl"] == f"{claude['repository']}/issues"
        assert listing["privacyPolicyURL"] == claude["privacyPolicyUrl"]
        assert claude["privacyPolicyUrl"] == f"{claude['repository']}/blob/main/{PACKAGE.as_posix()}/PRIVACY.md"
        assert listing["supportURL"] in archive.read("PRIVACY.md").decode()
        assert listing["termsOfServiceURL"] == claude["termsOfServiceUrl"]
        readme = archive.read("README.md").decode()
        readme_links = (("documentationUrl", "Get started"), ("termsOfServiceUrl", "Terms of use"))
        for field, heading in readme_links:
            fragment = heading.lower().replace(" ", "-")
            assert claude[field] == f"{claude['repository']}/blob/main/{PACKAGE.as_posix()}/README.md#{fragment}"
            assert f"## {heading}" in readme.splitlines()
        assert "[MIT License](LICENSE)" in readme.split("## Terms of use\n", 1)[1]

    package = trial / entry["source"]
    validate_markdown_references(package / "PRIVACY.md", package)
    assert_bundled_instructions(package / "README.md", package, listing["supportURL"])
    for skill in (package / "skills").iterdir():
        for document in skill.rglob("*.md"):
            assert_bundled_instructions(document, skill)

    getting_started = readme.split("## Get started\n", 1)[1].split("\n## ", 1)[0]
    assert "claude plugin install continuous-assurance " in getting_started
    assert "claude plugin update continuous-assurance@" in getting_started
    assert "codex plugin marketplace upgrade continuous-assurance-plugins" in getting_started
    assert "codex plugin add continuous-assurance@" in getting_started


def assert_bundled_instructions(document, root, support_url=None):
    validate_markdown_references(document, root)
    for token in MarkdownIt("commonmark").parse(document.read_text(encoding="utf-8")):
        for child in token.children or ():
            target = child.attrGet("href") or child.attrGet("src")
            if target and target != support_url:
                url = urlsplit(target)
                assert not url.scheme and not url.netloc, f"{document} depends on {target}"


@pytest.mark.parametrize(("path", "content", "diagnostic"), [
    (CATALOG, {"name": "continuous-assurance-plugins", "plugins": [
        {"name": "continuous-assurance", "source": "./distribution"},
    ]}, "must list only continuous-assurance from ./plugins/continuous-assurance"),
    (PACKAGE / "plugin.json", {"name": "other"}, "must match the portable metadata"),
    (PACKAGE / ".mcp.json", {"mcpServers": {}}, "Unexpected file in the skills-only plugin: .mcp.json"),
    (PACKAGE / "README.md", None, "Missing plugin files: README.md"),
    (PACKAGE / "PRIVACY.md", None, "Missing plugin files: PRIVACY.md"),
    (PACKAGE / ICON, None, f"Missing plugin files: {ICON}"),
    (PACKAGE / ICON, "an image filename is insufficient", f"{ICON} must be a PNG"),
    (PACKAGE / "assets/icon.png", "old icon copy", "Unexpected file in the skills-only plugin: assets/icon.png"),
    (PACKAGE / "skills/design-proposal/assets/expanded-summary.svg", None,
     "Missing skills/design-proposal/assets/expanded-summary.svg"),
    (PACKAGE / "skills/explore-design/assets/collaboration.svg", "<svg",
     "Could not parse skills/explore-design/assets/collaboration.svg as SVG"),
    (PACKAGE / "skills/explore-design/assets/collaboration.svg", "<html/>",
     "skills/explore-design/assets/collaboration.svg must have an SVG root element"),
    (PACKAGE / "skills/explore-design/assets/collaboration.png", "obsolete rendering",
     "Unexpected PNG copy of the example diagram at skills/explore-design/assets/collaboration.png"),
    (PACKAGE / "skills/explore-design/references/diagrams.md", "Different drawing instructions",
     "The two exported copies of diagrams.md differ"),
])
def test_inconsistent_publication_fails_before_writing_outputs(checkout, path, content, diagnostic):
    if content is None:
        (checkout / path).unlink()
    else:
        (checkout / path).parent.mkdir(parents=True, exist_ok=True)
        (checkout / path).write_text(content if isinstance(content, str) else json.dumps(content))
    assert_build_rejected(checkout, diagnostic)


OPENAI = ("extensions", "com.openai")
LISTING = (*OPENAI, "interface")


@pytest.mark.parametrize(("keys", "value", "diagnostic"), [
    (("version",), "1.2.3", "must match the portable metadata"),
    (("keywords",), ["other"], "must match the portable metadata"),
    ((*OPENAI, "hooks"), "./hooks.json", 'must be under extensions["com.openai"].interface'),
    (LISTING, [], 'must be under extensions["com.openai"].interface'),
    ((*LISTING, "displayName"), "Another name", "displayName must match"),
    ((*LISTING, "shortDescription"), "x" * 31, "shortDescription must be nonblank and at most 30"),
    ((*LISTING, "longDescription"), "", "longDescription must be nonblank"),
    ((*LISTING, "developerName"), "Two\nlines", "developerName must fit on one line"),
    ((*LISTING, "category"), None, "needs a category"),
    ((*LISTING, "defaultPrompt"), ["a", "b", "c", "d"], "defaultPrompt accepts at most 3"),
    ((*LISTING, "defaultPrompt"), None, "defaultPrompt must be a string or an array of strings"),
    ((*LISTING, "defaultPrompt"), "x" * 129, "at most 128 characters"),
    ((*LISTING, "defaultPrompt"), [None], "defaultPrompt entries must be nonblank, single-line strings"),
    ((*LISTING, "capabilities"), ["a"] * 21, "capabilities accepts at most 20"),
    ((*LISTING, "capabilities"), "one label", "capabilities must be an array of strings"),
    ((*LISTING, "capabilities"), ["x" * 121], "at most 120 characters"),
    ((*LISTING, "capabilities"), ["Two\nlines"], "capabilities entries must be nonblank, single-line strings"),
    ((*LISTING, "websiteURL"), "http://example.com", "websiteURL must be an HTTPS URL"),
    ((*LISTING, "websiteURL"), "https://example.com/".ljust(1025, "x"), "websiteURL must be at most 1024"),
    ((*LISTING, "websiteURL"), "https://example.com/another-project", "websiteURL must match the plugin homepage"),
    ((*LISTING, "supportURL"), "file:///tmp/support", "supportURL must be an HTTPS URL"),
    ((*LISTING, "supportURL"), "https://user@example.com/", "without embedded credentials"),
    ((*LISTING, "privacyPolicyURL"), "", "privacyPolicyURL must be an HTTPS URL"),
    ((*LISTING, "termsOfServiceURL"), "http://example.com/terms", "termsOfServiceURL must be an HTTPS URL"),
    ((*LISTING, "composerIcon"), "./skills/other.png", "must reference the shared Claude icon"),
])
def test_invalid_portable_manifest_stops_the_build(checkout, keys, value, diagnostic):
    path = checkout / PACKAGE / "plugin.json"
    manifest = json.loads(path.read_bytes())
    parent = manifest
    for key in keys[:-1]:
        parent = parent[key]
    parent[keys[-1]] = value
    path.write_text(json.dumps(manifest))
    assert_build_rejected(checkout, diagnostic)


@pytest.mark.parametrize("optional_fields", [
    {},
    {"defaultPrompt": "p" * 128},
    {"defaultPrompt": ["a" * 128, "b" * 128, "c" * 128],
     "capabilities": [str(i).ljust(120, "x") for i in range(20)],
     "websiteURL": "https://example.com/".ljust(1024, "x")},
], ids=["omitted", "single-prompt", "inclusive-limits"])
def test_valid_optional_listing_fields_build(checkout, optional_fields):
    path = checkout / PACKAGE / "plugin.json"
    manifest = json.loads(path.read_bytes())
    listing = manifest["extensions"]["com.openai"]["interface"]
    for field in ("defaultPrompt", "capabilities", "websiteURL"):
        listing.pop(field, None)
    listing.update(optional_fields)
    if "websiteURL" in optional_fields:
        claude_path = checkout / PACKAGE / ".claude-plugin/plugin.json"
        claude = json.loads(claude_path.read_bytes())
        claude["homepage"] = manifest["homepage"] = optional_fields["websiteURL"]
        claude_path.write_text(json.dumps(claude))
    path.write_text(json.dumps(manifest))
    run_git(checkout, "commit", "-am", "Set optional listing fields")
    result = build(checkout)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(("field", "value", "counterpart"), [
    ("privacyPolicyUrl", None, "privacyPolicyURL"),
    ("supportUrl", "https://example.com/support", "supportURL"),
    ("termsOfServiceUrl", None, "termsOfServiceURL"),
    ("termsOfServiceUrl", "https://example.com/terms", "termsOfServiceURL"),
])
def test_missing_or_different_claude_listing_link_stops_the_build(checkout, field, value, counterpart):
    path = checkout / PACKAGE / ".claude-plugin/plugin.json"
    manifest = json.loads(path.read_bytes())
    if value is None:
        del manifest[field]
    else:
        manifest[field] = value
    path.write_text(json.dumps(manifest))
    assert_build_rejected(checkout, f"Claude {field} must match OpenAI {counterpart}")


@pytest.mark.parametrize(("field", "value", "diagnostic"), [
    ("icon", "./assets/icon.png", f"The Claude icon must reference ./{ICON}"),
    ("homepage", "http://example.com", "Claude homepage must be an HTTPS URL"),
    ("documentationUrl", "README.md", "Claude documentationUrl must be an HTTPS URL"),
    ("documentationUrl", "https://user@example.com/docs", "without embedded credentials"),
    ("termsOfServiceUrl", "http://example.com/terms", "Claude termsOfServiceUrl must be an HTTPS URL"),
    ("keywords", "software-design", "keywords must be a nonempty array of nonblank strings"),
    ("keywords", [], "keywords must be a nonempty array of nonblank strings"),
    ("keywords", ["software-design", "  "], "keywords must be a nonempty array of nonblank strings"),
    ("classification", {}, "classification must be a nonempty object"),
    ("classification", "engineering", "classification must be a nonempty object"),
    ("classification", {"work_departmnt": "engineering"}, "classification.work_department must be a nonblank string"),
    ("classification", {"work_department": ["engineering"]}, "classification.work_department must be a nonblank string"),
])
def test_invalid_claude_directory_fields_stop_the_build(checkout, field, value, diagnostic):
    path = checkout / PACKAGE / ".claude-plugin/plugin.json"
    manifest = json.loads(path.read_bytes())
    manifest[field] = value
    path.write_text(json.dumps(manifest))
    assert_build_rejected(checkout, diagnostic)


@pytest.mark.parametrize(("claude_terms", "diagnostic"), [
    (None, "Claude termsOfServiceUrl must be an HTTPS URL"),
    ("https://example.com/terms", "Claude termsOfServiceUrl must match OpenAI termsOfServiceURL"),
])
def test_claude_terms_with_no_openai_terms(checkout, claude_terms, diagnostic):
    plugin = checkout / PACKAGE
    claude_path = plugin / ".claude-plugin/plugin.json"
    claude = json.loads(claude_path.read_bytes())
    claude["termsOfServiceUrl"] = claude_terms
    claude_path.write_text(json.dumps(claude))
    portable_path = plugin / "plugin.json"
    portable = json.loads(portable_path.read_bytes())
    del portable["extensions"]["com.openai"]["interface"]["termsOfServiceURL"]
    portable_path.write_text(json.dumps(portable))
    assert_build_rejected(checkout, diagnostic)


def test_earlier_listing_without_optional_directory_metadata_builds(checkout):
    for filename in (".claude-plugin/plugin.json", "plugin.json"):
        path = checkout / PACKAGE / filename
        manifest = json.loads(path.read_bytes())
        del manifest["homepage"], manifest["keywords"]
        if filename == "plugin.json":
            del manifest["extensions"]["com.openai"]["interface"]["termsOfServiceURL"]
        else:
            for field in ("classification", "documentationUrl", "termsOfServiceUrl"):
                del manifest[field]
        path.write_text(json.dumps(manifest))
    run_git(checkout, "commit", "-am", "Build without optional directory metadata")
    result = build(checkout)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("fault", ["nonsquare", "undersized", "oversized-dimensions", "oversized-file"])
def test_shared_png_outside_claude_icon_guidance_stops_the_build(checkout, fault):
    path = checkout / PACKAGE / ICON
    data = bytearray(path.read_bytes())
    if fault == "nonsquare":
        data[20:24] = (800).to_bytes(4, "big")
    elif fault == "undersized":
        data[16:24] = (511).to_bytes(4, "big") * 2
    elif fault == "oversized-dimensions":
        data[16:24] = (2049).to_bytes(4, "big") * 2
    else:
        data[-12:-12] = bytes(2_000_000 - len(data))
    path.write_bytes(data)
    assert_build_rejected(checkout, "Claude's icon guidance (square, 512 to 2048 pixels, under 2 MB)")


def verification_step_name(artifact_id):
    workflow = yaml.safe_load((ROOT / ".github/workflows/release-skills-plugin.yml").read_text())
    verify = next(step for step in workflow["jobs"]["build"]["steps"] if step.get("id") == "verify")
    return verify["name"].replace("${{ steps.upload.outputs.artifact-id }}", str(artifact_id))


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
    run = {"id": 123, "run_attempt": 2, "path": ".github/workflows/release-skills-plugin.yml@main",
           "display_title": "Skills-only plugin build", "event": "workflow_dispatch", "head_branch": "main",
           "status": "completed", "conclusion": "success", "head_sha": revision,
           "repository": {"full_name": repository}}
    job = {"name": "build", "run_attempt": 2, "conclusion": "success", "steps": [
        {"name": "Set up job", "conclusion": "success"},
        {"name": verification_step_name(456), "conclusion": "success"},
    ]}
    artifact = {"id": 456, "name": archive.name, "digest": f"sha256:{digest}", "expired": False,
                "workflow_run": {"id": run["id"], "head_sha": revision}}
    trial = SimpleNamespace(archive=archive, digest=digest, tag=tag, run=run, job=job, artifact=artifact,
                            releases=[], writes=[], interrupt_after=None)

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
                       "GITHUB_RUN_ATTEMPT": "1",
                       "GITHUB_STEP_SUMMARY": str(checkout / "summary.md")}.items():
        monkeypatch.setenv(key, value)

    def record(operation):
        trial.writes.append(operation)
        if trial.interrupt_after == operation:
            raise OSError(f"Interrupted after {operation}")

    def api(endpoint, *options):
        fields = dict(option.split("=", 1) for option in options if "=" in option)
        if endpoint == "actions/runs/123/attempts/2":
            return run
        if endpoint == "actions/runs/123/attempts/2/jobs":
            return {"jobs": [job, {"name": "publish", "conclusion": "skipped"}]}
        if endpoint == "actions/artifacts/456":
            return artifact
        if endpoint == "actions/artifacts/456/zip":
            assert not options
            return archive.read_bytes()
        if endpoint == "releases?per_page=100":
            assert options == ("--paginate", "--slurp")
            return [[], trial.releases]
        if endpoint == "releases":
            assert fields["draft"] == "true" and fields["target_commitish"] == revision and fields["tag_name"] == tag
            release = {**fields, "id": 42, "draft": True, "assets": [], "html_url": f"https://example.test/{tag}"}
            trial.releases.append(release)
            record("draft")
            return release
        if endpoint == "git/refs":
            assert fields == {"ref": f"refs/tags/{tag}", "sha": revision}
            run_git(checkout, "tag", tag, revision)
            record("tag")
            return {}
        if endpoint == "releases/assets/73":
            assert options == ("--method", "DELETE")
            assets = trial.releases[0]["assets"]
            assets.remove(next(asset for asset in assets if asset["id"] == 73))
            record("delete starter")
            return None
        assert endpoint == "releases/42"
        if options:
            assert options == ("--method", "PATCH", "-F", "draft=false", "-f", "make_latest=false")
            trial.releases[0]["draft"] = False
            record("publish")
        return trial.releases[0]

    real_run = subprocess.run

    def run_command(command, **kwargs):
        if command[0] != "gh":
            return real_run(command, **kwargs)
        if command[:2] == ["gh", "api"]:
            prefix = "repos/{owner}/{repo}/"
            assert command[2].startswith(prefix)
            response = api(command[2].removeprefix(prefix), *command[3:])
            if isinstance(response, bytes):
                return subprocess.CompletedProcess(command, 0, stdout=response)
            body = b"" if response is None else json.dumps(response).encode()
            return subprocess.CompletedProcess(command, 0, stdout=body)
        assert command[:-1] == ["gh", "release", "upload", tag]
        uploaded = Path(command[-1])
        data = uploaded.read_bytes()
        assert uploaded.name == archive.name and data == archive.read_bytes()
        assets = trial.releases[0]["assets"]
        assert not assets
        if trial.interrupt_after == "starter":
            assets.append({"id": 73, "name": uploaded.name, "state": "starter", "size": 0})
            record("starter")
        else:
            assets.append({"id": 74, "name": uploaded.name, "state": "uploaded", "size": len(data),
                           "digest": "sha256:" + hashlib.sha256(data).hexdigest()})
            record("upload")
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(subprocess, "run", run_command)
    return trial


@pytest.mark.parametrize("boundary", ["draft", "upload", "tag", "publish"])
def test_publish_resumes_the_reviewed_zip_after_main_advances(checkout, publication, monkeypatch, boundary):
    operations = ["draft", "upload", "tag", "publish"]
    publication.interrupt_after = boundary
    with pytest.raises(OSError, match=f"Interrupted after {boundary}"):
        publish_plugin.main()
    release, = publication.releases
    assert release["draft"] == (boundary != "publish")
    assert publication.writes == operations[:operations.index(boundary) + 1]
    publication.interrupt_after = None
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "2")
    publish_plugin.main()
    publish_plugin.main()
    assert publication.writes == operations and not release["draft"]
    assert run_git(checkout, "rev-parse", publication.tag) == publication.run["head_sha"]
    assert publication.digest in (checkout / "summary.md").read_text()
    assert "actions/runs/123/attempts/2" in release["body"]


@pytest.fixture
def interrupted_upload(publication, monkeypatch):
    publication.interrupt_after = "starter"
    with pytest.raises(OSError, match="Interrupted after starter"):
        publish_plugin.main()
    publication.interrupt_after = None
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "2")
    assert publication.writes == ["draft", "starter"]
    return publication


@pytest.mark.parametrize("lose_delete_reply", [False, True])
def test_retry_replaces_only_the_empty_starter(interrupted_upload, lose_delete_reply):
    trial = interrupted_upload
    if lose_delete_reply:
        trial.interrupt_after = "delete starter"
        with pytest.raises(OSError, match="Interrupted after delete starter"):
            publish_plugin.main()
        trial.interrupt_after = None
    publish_plugin.main()
    assert trial.writes == ["draft", "starter", "delete starter", "upload", "tag", "publish"]
    release, = trial.releases
    asset, = release["assets"]
    assert not release["draft"] and asset["digest"] == f"sha256:{trial.digest}"


def test_retry_rechecks_the_draft_before_deleting_a_listed_starter(interrupted_upload, monkeypatch):
    trial = interrupted_upload
    api = publish_plugin.github_api

    def complete_upload_after_listing(endpoint, *options):
        response = api(endpoint, *options)
        if endpoint == "releases?per_page=100":
            asset, = trial.releases[0]["assets"]
            asset.update(state="uploaded", size=trial.archive.stat().st_size, digest=f"sha256:{trial.digest}")
        return response

    monkeypatch.setattr(publish_plugin, "github_api", complete_upload_after_listing)
    publish_plugin.main()
    assert trial.writes == ["draft", "starter", "tag", "publish"]


@pytest.mark.parametrize("change", [
    {"name": "another.zip"}, {"size": 1}, {"size": None}, {"state": "uploaded"},
    {"id": None}, {"id": 0}, {"id": "73"}, {"id": True},
])
def test_retry_preserves_ambiguous_assets(interrupted_upload, change):
    trial = interrupted_upload
    asset, = trial.releases[0]["assets"]
    asset.update(change)
    with pytest.raises(ValueError, match="Inspect the release assets"):
        publish_plugin.main()
    assert trial.releases[0]["assets"] == [asset]
    assert trial.writes == ["draft", "starter"]


@pytest.mark.parametrize("conflict,diagnostic", [
    ("extra-asset", "release assets"), ("published", "release assets"),
    ("other-build", "existing draft"), ("other-target", "existing draft"),
])
def test_starter_recovery_requires_the_same_untagged_draft(checkout, interrupted_upload, conflict, diagnostic):
    trial = interrupted_upload
    release, = trial.releases
    if conflict == "extra-asset":
        release["assets"].append({"id": 74, "name": "notes.txt", "state": "uploaded"})
    elif conflict == "published":
        release["draft"] = False
    elif conflict == "other-build":
        release["body"] = "Maintainer's draft"
    else:
        release["target_commitish"] = run_git(checkout, "rev-parse", "HEAD")
    with pytest.raises(ValueError, match=diagnostic):
        publish_plugin.main()
    assert trial.writes == ["draft", "starter"]


@pytest.mark.parametrize("keep_tag", [False, True])
def test_recreating_a_withdrawn_release_requires_a_fresh_publish_dispatch(checkout, publication, monkeypatch, keep_tag):
    publish_plugin.main()
    publication.releases.clear()
    if not keep_tag:
        run_git(checkout, "tag", "-d", publication.tag)
    publication.writes.clear()
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "2")
    with pytest.raises(ValueError, match="fresh publish dispatch"):
        publish_plugin.main()
    assert publication.writes == [] and publication.releases == []

    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "1")
    publish_plugin.main()
    assert publication.writes == (["draft", "upload", "publish"] if keep_tag else ["draft", "upload", "tag", "publish"])
    assert run_git(checkout, "rev-parse", publication.tag) == publication.run["head_sha"]


@pytest.mark.parametrize("change,existing_draft", [("modify", False), ("remove", False), ("modify", True)])
def test_workflow_permission_failure_precedes_release_writes(checkout, publication, monkeypatch, change, existing_draft):
    if existing_draft:
        publication.interrupt_after = "starter"
        with pytest.raises(OSError, match="Interrupted after starter"):
            publish_plugin.main()
        publication.interrupt_after = None
        monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "2")
    workflow = checkout / ".github/workflows/release-skills-plugin.yml"
    if change == "modify":
        workflow.write_text(workflow.read_text() + "\n# Updated on main\n")
    else:
        workflow.unlink()
    run_git(checkout, "commit", "-am", "Change the workflow after the publish dispatch")
    with pytest.raises(ValueError, match="Build from current main and review the new run"):
        publish_plugin.main()
    assert publication.writes == (["draft", "starter"] if existing_draft else [])


def test_new_workflow_only_on_main_allows_releasing_the_reviewed_commit(checkout, publication):
    workflow = checkout / ".github/workflows/new.yml"
    workflow.write_text("name: New workflow\n")
    run_git(checkout, "add", "--", ".github/workflows/new.yml")
    run_git(checkout, "commit", "-m", "Add a workflow absent from the reviewed commit")
    publish_plugin.main()
    assert publication.writes == ["draft", "upload", "tag", "publish"]
    assert run_git(checkout, "rev-parse", publication.tag) == publication.run["head_sha"]


def test_matching_published_release_remains_readable_after_a_workflow_edit(checkout, publication, monkeypatch):
    publish_plugin.main()
    workflow = checkout / ".github/workflows/release-skills-plugin.yml"
    workflow.write_text(workflow.read_text() + "\n# Updated on main\n")
    run_git(checkout, "commit", "-am", "Modify workflow after publication")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "2")
    publish_plugin.main()
    assert publication.writes == ["draft", "upload", "tag", "publish"]


def test_publish_reuses_an_annotated_tag_at_the_build_commit(checkout, publication):
    revision = publication.run["head_sha"]
    run_git(checkout, "tag", "-a", publication.tag, revision, "-m", "Reviewed plugin")
    tag_object = run_git(checkout, "rev-parse", publication.tag)
    assert tag_object != revision
    publish_plugin.main()
    assert publication.writes == ["draft", "upload", "publish"]
    assert run_git(checkout, "rev-parse", publication.tag) == tag_object
    guide = "docs/user/install-standalone-plugin-by-tag.md"
    repository = publication.run["repository"]["full_name"]
    link = f"https://github.com/{repository}/blob/{publication.tag}/{guide}"
    assert f"[Install from this tag]({link})" in publication.releases[0]["body"]
    assert run_git(checkout, "show", f"{publication.tag}:{guide}") == (ROOT / guide).read_text().strip()


def test_installation_guide_for_builds_reviewed_before_the_moves(tmp_path, monkeypatch):
    readme = tmp_path / "README.md"
    readme.write_text("# Continuous Assurance\n\n### Install from a Git tag\n")
    initialize_git_repository(tmp_path)
    reviewed = run_git(tmp_path, "rev-parse", "HEAD")
    readme.write_text("# Continuous Assurance\n")
    run_git(tmp_path, "commit", "-am", "Remove the tagged instructions")
    monkeypatch.chdir(tmp_path)

    assert publish_plugin.installation_guide(reviewed) == "README.md#install-from-a-git-tag"
    with pytest.raises(ValueError, match="no instructions for installing from a Git tag"):
        publish_plugin.installation_guide("HEAD")

    previous = Path("docs/install-skills-plugin-release.md")
    previous.parent.mkdir()
    previous.write_text("# Install from a Git tag\n")
    run_git(tmp_path, "add", str(previous))
    run_git(tmp_path, "commit", "-m", "Move tagged instructions into a guide")
    reviewed = run_git(tmp_path, "rev-parse", "HEAD")
    current = Path("docs/user/install-standalone-plugin-by-tag.md")
    current.parent.mkdir()
    run_git(tmp_path, "mv", str(previous), str(current))
    run_git(tmp_path, "commit", "-m", "Group the installation guides")
    assert publish_plugin.installation_guide(reviewed) == previous.as_posix()
    assert publish_plugin.installation_guide("HEAD") == current.as_posix()


@pytest.mark.parametrize("field,value", [
    ("id", 124), ("run_attempt", 1), ("path", ".github/workflows/release-python-package.yml"),
    ("display_title", "Skills-only plugin publish"), ("event", "pull_request"), ("head_branch", "feature"),
    ("status", "in_progress"), ("conclusion", "failure"), ("repository", {"full_name": "another/repo"}),
    ("head_sha", "main"),
])
def test_publish_rejects_other_builds_before_release_writes(publication, field, value):
    publication.run[field] = value
    with pytest.raises(ValueError, match="successful main build attempt"):
        publish_plugin.main()
    assert publication.writes == []


def test_rerun_keeps_the_original_attempts_artifact_id(monkeypatch):
    def jobs(endpoint):
        attempt = {"actions/runs/123/attempts/1/jobs": 1, "actions/runs/123/attempts/2/jobs": 2}[endpoint]
        # A later upload of the same filename can have a lower ID.
        artifact_id = {1: 789, 2: 456}[attempt]
        return {"jobs": [{"name": "build", "run_attempt": attempt, "conclusion": "success", "steps": [
            {"name": verification_step_name(artifact_id), "conclusion": "success"},
        ]}]}

    monkeypatch.setattr(publish_plugin, "github_api", jobs)
    assert publish_plugin.verified_artifact_id("123", "2") == 456
    assert publish_plugin.verified_artifact_id("123", "1") == 789


@pytest.mark.parametrize("fault", ["other-attempt", "failed-build", "failed-check", "missing", "invalid", "ambiguous"])
def test_publish_requires_one_verified_upload_from_the_reviewed_attempt(publication, fault):
    job = publication.job
    if fault == "other-attempt":
        job["run_attempt"] = 3
    elif fault == "failed-build":
        job["conclusion"] = "failure"
    elif fault == "failed-check":
        job["steps"][-1]["conclusion"] = "failure"
    elif fault == "missing":
        job["steps"].pop()
    elif fault == "invalid":
        job["steps"][-1]["name"] = verification_step_name(0)
    else:
        job["steps"].append({"name": verification_step_name(789), "conclusion": "success"})
    with pytest.raises(ValueError, match="one verified plugin artifact for this build attempt"):
        publish_plugin.main()
    assert publication.writes == []


@pytest.mark.parametrize("change", [
    {"id": 789}, {"expired": True}, {"name": "another.zip"}, {"digest": "sha256:" + "0" * 64},
    {"workflow_run": None}, {"workflow_run": {"id": 124}}, {"workflow_run": {"head_sha": "b" * 40}},
])
def test_publish_rejects_mismatched_artifact_metadata(publication, change):
    if change.get("workflow_run"):
        publication.artifact["workflow_run"].update(change["workflow_run"])
    else:
        publication.artifact.update(change)
    with pytest.raises(ValueError, match="unexpired artifact matching the reviewed build, filename and SHA-256"):
        publish_plugin.main()
    assert publication.writes == []


@pytest.mark.parametrize("fault,diagnostic", [
    ("bad-id", "run ID and attempt"), ("bad-checksum", "64-digit"), ("changed-zip", "does not match the reviewed SHA-256"),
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
