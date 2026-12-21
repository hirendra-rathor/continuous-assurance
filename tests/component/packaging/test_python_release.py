"""Exercise Python releases and post-publication checks with tiny native-wheel substitutes.

Component tests cover complete wheel sets, index delays, retained provenance,
qualification inputs, upgrade baselines and upload retry selection without
contacting GitHub or an index. Workflow tests cover permissions, build selection
and the GitHub environment settings required for production.
"""

from copy import deepcopy
import hashlib
from http.client import IncompleteRead, RemoteDisconnected
from inspect import Parameter, signature
from io import BytesIO
import json
import os
import shutil
import subprocess
from pathlib import Path
from urllib.error import HTTPError, URLError
from zipfile import ZipFile

import pytest
import yaml
from packaging.tags import Tag

from tools import python_release, qualification_inputs, verify_python_release, wheel_artifacts
from tools.release_qualification.hosted_cli import check_build_platforms, dispatch_request
from tools.release_qualification.plan import make_plan


ROOT = Path(__file__).resolve().parents[3]
SOURCE = python_release.source_identity("a" * 40, 123, 1)


@pytest.fixture
def candidate(tmp_path):
    root = tmp_path / "source"
    (root / "distribution/opa").mkdir(parents=True)
    (root / "pyproject.toml").write_text('[project]\nname = "continuous-assurance"\nversion = "0.10.0-rc.1"\n')
    (root / "uv.lock").write_text(
        '[[package]]\nname = "continuous-assurance"\nversion = "0.10.0rc1"\nsource = { editable = "." }\n')
    release = json.loads((ROOT / "distribution/opa/release.json").read_text())
    directory = tmp_path / "candidate"
    (directory / "dist").mkdir(parents=True)
    for target in release["targets"].values():
        binary = target["asset"].encode()
        target["sha256"] = hashlib.sha256(binary).hexdigest()
        name = f"continuous_assurance-0.10.0rc1-py3-none-{target['platform']}.whl"
        info = "continuous_assurance-0.10.0rc1.dist-info/"
        with ZipFile(directory / "dist" / name, "w") as archive:
            archive.writestr(info + "METADATA", "Metadata-Version: 2.4\nName: continuous-assurance\nVersion: 0.10.0rc1\n")
            archive.writestr(info + "WHEEL", "Wheel-Version: 1.0\nRoot-Is-Purelib: false\n" + "".join(
                f"Tag: py3-none-{tag}\n" for tag in target["platform"].split(".")
            ))
            executable = "opa.exe" if target["platform"] == "win_amd64" else "opa"
            archive.writestr("continuous_assurance/_bin/" + executable, binary)
    (root / "distribution/opa/release.json").write_text(json.dumps(release))
    listing = []
    for index, (key, wheel) in enumerate(wheel_artifacts.declared_wheels(root).items(), 100):
        builder = tmp_path / "builders" / key
        builder.mkdir(parents=True)
        shutil.copy2(directory / "dist" / wheel["filename"], builder)
        name = wheel_artifacts.original_name(key, 1, builder, root)
        listing.append({"name": name, "id": index, "expired": False})
    pages = [{"artifacts": listing[:2]}, {"artifacts": listing[2:]}]
    originals = wheel_artifacts.original_inventory([item for page in pages for item in page["artifacts"]], 1, root)
    (tmp_path / "originals.json").write_text(json.dumps(originals))
    (tmp_path / "listing.json").write_text(json.dumps(pages))
    return directory, root, originals


def rewrite_wheel(path, member, change):
    with ZipFile(path) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    files[member] = change(files[member])
    with ZipFile(path, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)


def test_candidate_roundtrip_and_qualification_inventory(candidate):
    directory, root, originals = candidate
    record = python_release.write_candidate(directory, SOURCE, originals, root)
    assert {path.name for path in directory.iterdir()} == {"dist", "candidate.json", "expected-artifacts.yaml"}
    assert len(record["expected_artifacts"]) == 5
    assert record["version"] == "0.10.0rc1"
    assert record["source"] == SOURCE
    assert SOURCE["repository"] == "hirendra-rathor/continuous-assurance"
    assert SOURCE["workflow"] == ".github/workflows/release-python-package.yml"
    assert record["wheels"] == originals["wheels"]
    for wheel in record["wheels"].values():
        assert wheel["version"] == record["version"]
        assert wheel["filename"].endswith(wheel["platform"] + ".whl")
        assert wheel["artifact_id"] > 0
    assert python_release.verify_candidate(directory, SOURCE, originals, root) == record
    assert yaml.safe_load((directory / "expected-artifacts.yaml").read_text()) == {
        "expected_artifacts": record["expected_artifacts"]
    }
    assert "attempts/1" in python_release.summary(record)


@pytest.mark.parametrize(("declared", "normalized"), [
    ("0.2.0-alpha.0", "0.2.0a0"), ("0.2.0-beta.2", "0.2.0b2"),
    ("0.3.0-rc.1", "0.3.0rc1"), ("0.2.0-RC.10", "0.2.0rc10"), ("0.2.0", "0.2.0"),
])
def test_public_release_normalizes_to_its_python_version(declared, normalized):
    assert python_release.public_package_version(declared) == normalized


@pytest.mark.parametrize("declared", ["0.2.0-rc.1+ci.7", "0.2.0-dev.1", "0.2.0rc1", "0.02.0", "0.2.0-rc.01"])
def test_candidate_refuses_nonpublic_version_declarations(candidate, declared):
    directory, root, originals = candidate
    project = root / "pyproject.toml"
    project.write_text(project.read_text().replace("0.10.0-rc.1", declared))
    with pytest.raises(ValueError, match="public-version:"):
        python_release.write_candidate(directory, SOURCE, originals, root)
    assert not (directory / "candidate.json").exists()


def test_rejects_lock_version_that_disagrees_with_source_declaration(candidate):
    directory, root, originals = candidate
    project = root / "pyproject.toml"
    project.write_text(project.read_text().replace("0.10.0-rc.1", "0.10.0-rc.2"))
    with pytest.raises(ValueError, match="wheel-version: expected project version 0.10.0rc2, found 0.10.0rc1"):
        python_release.write_candidate(directory, SOURCE, originals, root)
    assert not (directory / "candidate.json").exists()


def test_publish_rejects_retained_wheels_after_project_and_lock_advance(candidate, tmp_path):
    directory, root, originals = candidate
    python_release.write_candidate(directory, SOURCE, originals, root)
    project = root / "pyproject.toml"
    project.write_text(project.read_text().replace("0.10.0-rc.1", "0.10.0-rc.2"))
    lock = root / "uv.lock"
    lock.write_text(lock.read_text().replace("0.10.0rc1", "0.10.0rc2"))

    # Publication recovers the original artifact IDs from GitHub's listing
    # and derives the expected filenames from the publishing checkout.
    pages = json.loads((tmp_path / "listing.json").read_text())
    artifacts = [item for page in pages for item in page["artifacts"]]
    recovered = wheel_artifacts.original_inventory(artifacts, 1, root)
    with pytest.raises(ValueError, match="wheel-set: downloaded filenames differ from the selected platform set"):
        python_release.verify_candidate(directory, SOURCE, recovered, root)


@pytest.mark.parametrize(("sources", "count"), [
    ([], 0), (['virtual = "."'], 0), (['editable = "."', 'editable = "."'], 2),
])
def test_wheel_inventory_requires_one_editable_root_in_lock(tmp_path, sources, count):
    lock = tmp_path / "uv.lock"
    lock.write_text("".join(f"[[package]]\nsource = {{ {source} }}\n" for source in sources))
    with pytest.raises(ValueError) as failure:
        wheel_artifacts.declared_wheels(tmp_path)
    assert str(failure.value) == (
        f'wheel-lock: uv.lock must contain exactly one package with source = {{ editable = "." }} (found {count}).')


@pytest.mark.parametrize("fault", ["missing", "version", "unexpected", "duplicate-platform", "symlink"])
def test_refuses_incomplete_or_unintended_wheel_set(candidate, fault):
    directory, root, originals = candidate
    path = next((directory / "dist").iterdir())
    if fault == "missing":
        path.unlink()
    elif fault == "version":
        path.rename(path.with_name(path.name.replace("0.10.0rc1", "0.10.0")))
    elif fault == "unexpected":
        (directory / "dist" / "source.tar.gz").write_bytes(b"unexpected")
    elif fault == "duplicate-platform":
        path.with_name(path.name.replace("-py3-", "-1-py3-")).write_bytes(path.read_bytes())
    else:
        outside = directory / "outside.whl"
        path.rename(outside)
        path.symlink_to(outside)
    with pytest.raises(ValueError, match="wheel-set"):
        python_release.write_candidate(directory, SOURCE, originals, root)
    assert not (directory / "candidate.json").exists()


@pytest.mark.parametrize(("member", "old", "new", "code"), [
    ("METADATA", b"Name: continuous-assurance", b"Name: another-package", "wheel-metadata"),
    ("METADATA", b"Version: 0.10.0rc1", b"Version: 0.10.0", "wheel-metadata"),
    ("WHEEL", b"Root-Is-Purelib: false", b"Root-Is-Purelib: true", "wheel-metadata"),
    ("WHEEL", b"Tag: py3-none-", b"Tag: cp311-none-", "wheel-metadata"),
    ("opa", b"opa_", b"wrong_", "wheel-opa"),
])
def test_rejects_disagreeing_metadata_or_bundled_binary(candidate, member, old, new, code):
    directory, root, originals = candidate
    path = next((directory / "dist").glob("*-win_amd64.whl"))
    member = "continuous_assurance/_bin/opa.exe" if member == "opa" else f"continuous_assurance-0.10.0rc1.dist-info/{member}"
    rewrite_wheel(path, member, lambda data: data.replace(old, new))
    # The builder produced these bytes. Its digest passes, so check archive contents.
    originals["wheels"]["Windows-x86_64"]["sha256"] = wheel_artifacts.digest(path)
    with pytest.raises(ValueError, match=code):
        python_release.wheel_inventory(directory / "dist", originals, 1, root)


def test_duplicate_archive_members_are_rejected(candidate):
    directory, root, originals = candidate
    path = next((directory / "dist").glob("*-win_amd64.whl"))
    with pytest.warns(UserWarning, match="Duplicate name"), ZipFile(path, "a") as archive:
        archive.writestr("continuous_assurance/_bin/opa.exe", b"extra")
    originals["wheels"]["Windows-x86_64"]["sha256"] = wheel_artifacts.digest(path)
    with pytest.raises(ValueError, match="wheel-archive"):
        python_release.wheel_inventory(directory / "dist", originals, 1, root)


@pytest.mark.parametrize("fault", ["wheel-bytes", "hash", "artifact-id", "revision", "attempt", "qualification"])
def test_retained_candidate_must_match_its_bytes_and_source(candidate, fault):
    directory, root, originals = candidate
    python_release.write_candidate(directory, SOURCE, originals, root)
    record = json.loads((directory / "candidate.json").read_text())
    if fault == "wheel-bytes":
        with next((directory / "dist").iterdir()).open("ab") as stream:
            stream.write(b"changed archive bytes")
    elif fault == "qualification":
        (directory / "expected-artifacts.yaml").write_text("expected_artifacts: []\n")
    else:
        if fault == "hash":
            record["expected_artifacts"][0]["sha256"] = "0" * 64
        elif fault == "artifact-id":
            record["wheels"]["Windows-x86_64"]["artifact_id"] += 1
        elif fault == "revision":
            record["source"]["revision"] = "b" * 40
        else:
            record["source"]["run_attempt"] = 2
        (directory / "candidate.json").write_text(json.dumps(record))
    with pytest.raises(ValueError, match="builder-digest" if fault == "wheel-bytes" else "candidate-mismatch"):
        python_release.verify_candidate(directory, python_release.source_identity("a" * 40, 123, 1), originals, root)


def successful_run():
    return {"id": 123, "run_attempt": 1, "path": python_release.WORKFLOW,
            "event": "workflow_dispatch", "head_branch": "main", "status": "completed",
            "conclusion": "success", "head_sha": "a" * 40,
            "repository": {"full_name": python_release.REPOSITORY}}


def candidate_jobs(**changes):
    return [{"jobs": []}, {"jobs": [{
        "name": "Check and retain the complete candidate", "status": "completed", "conclusion": "success",
        "head_sha": SOURCE["revision"], "run_id": 123, **changes,
    }]}]


def main_comparison(status="ahead"):
    return {"status": status, "base_commit": {"sha": "a" * 40},
            "merge_base_commit": {"sha": "a" * 40}}


@pytest.mark.parametrize(("field", "value"), [
    ("id", 456), ("run_attempt", 2), ("path", ".github/workflows/build-and-test-wheels.yml"),
    ("event", "pull_request"), ("head_branch", "feature"), ("status", "in_progress"),
    ("path", python_release.WORKFLOW + "@feature"),
    ("repository", {"full_name": "example/continuous-assurance"}),
])
def test_requires_completed_main_workflow_attempt(field, value):
    run = successful_run()
    assert python_release.check_run(run, 123, 1, main_comparison(), candidate_jobs()) == python_release.source_identity("a" * 40, 123, 1)
    run[field] = value
    with pytest.raises(ValueError, match="build-run"):
        python_release.check_run(run, 123, 1, main_comparison(), candidate_jobs())


@pytest.mark.parametrize("conclusion", ["failure", "cancelled"])
def test_recover_verified_candidate_after_interruption(conclusion):
    run = {**successful_run(), "path": python_release.WORKFLOW + "@main", "conclusion": conclusion}
    assert python_release.check_run(run, 123, 1, main_comparison(), candidate_jobs()) == SOURCE


@pytest.mark.parametrize("pages", [
    [], candidate_jobs() * 2, candidate_jobs(name="Other job"), candidate_jobs(status="queued"),
    candidate_jobs(conclusion="skipped"), candidate_jobs(conclusion="failure"),
    candidate_jobs(head_sha="b" * 40), candidate_jobs(run_id=456),
])
def test_only_a_successful_candidate_job_permits_reuse(pages):
    with pytest.raises(ValueError, match="candidate-job"):
        python_release.check_run(successful_run(), 123, 1, main_comparison(), pages)


@pytest.mark.parametrize("status", ["identical", "ahead"])
def test_build_commit_must_be_the_publishing_main_revision_or_its_ancestor(status):
    assert python_release.check_run(successful_run(), 123, 1, main_comparison(status), candidate_jobs()) == SOURCE


@pytest.mark.parametrize("comparison", [
    main_comparison("behind"), main_comparison("diverged"), {},
    {**main_comparison(), "base_commit": {"sha": "b" * 40}},
    {**main_comparison(), "merge_base_commit": {"sha": "b" * 40}},
])
def test_main_branch_name_cannot_replace_build_commit_ancestry(comparison):
    with pytest.raises(ValueError, match="build-main-history"):
        python_release.check_run(successful_run(), 123, 1, comparison, candidate_jobs())


@pytest.mark.parametrize(("revision", "run_id", "attempt"), [("main", 1, 1), ("a" * 40, 0, 1), ("a" * 40, 1, 0)])
def test_source_identity_is_bounded(revision, run_id, attempt):
    with pytest.raises(ValueError, match="source-identity"):
        python_release.source_identity(revision, run_id, attempt)


def published(record, count):
    return {"urls": [{"filename": item["filename"], "digests": {"sha256": item["sha256"]}, "yanked": False}
                     for item in record["expected_artifacts"][:count]]}


@pytest.mark.parametrize("helper", [python_release.published_release, python_release.missing_artifacts, python_release.prepare_upload])
def test_publication_helpers_require_a_named_index(helper):
    index = signature(helper).parameters["index"]
    assert index.kind is Parameter.KEYWORD_ONLY and index.default is Parameter.empty


@pytest.mark.parametrize("count", [0, 2, 5])
def test_upload_selection_keeps_reviewed_bytes_and_omits_matching_files(candidate, tmp_path, count):
    directory, root, originals = candidate
    record = python_release.write_candidate(directory, SOURCE, originals, root)
    output = tmp_path / "upload"
    selected = python_release.prepare_upload(directory, record, published(record, count), output, index="testpypi")
    assert len(selected) == 5 - count
    assert {path.name for path in output.iterdir()} == set(selected)
    for name in selected:
        assert (output / name).read_bytes() == (directory / "dist" / name).read_bytes()
    with pytest.raises(FileExistsError):
        python_release.prepare_upload(directory, record, published(record, count), output, index="testpypi")


@pytest.mark.parametrize(("index", "fault"), [
    ("pypi", "hash"), ("testpypi", "unexpected"), ("pypi", "yanked"), ("testpypi", "duplicate"),
])
def test_existing_release_conflicts_prevent_any_upload_selection(candidate, tmp_path, index, fault):
    directory, root, originals = candidate
    record = python_release.write_candidate(directory, SOURCE, originals, root)
    state = published(record, 1)
    item = state["urls"][0]
    if fault == "hash":
        item["digests"]["sha256"] = "0" * 64
    elif fault == "unexpected":
        item["filename"] = "unreviewed.whl"
    elif fault == "yanked":
        item["yanked"] = True
    else:
        state["urls"].append(deepcopy(item))
    output = tmp_path / "upload"
    with pytest.raises(ValueError, match=f"published-conflict: {index}"):
        python_release.prepare_upload(directory, record, state, output, index=index)
    assert not output.exists()


@pytest.mark.parametrize(("index", "host", "status"), [
    ("testpypi", "test.pypi.org", 404), ("pypi", "pypi.org", 404),
    ("testpypi", "test.pypi.org", 403), ("pypi", "pypi.org", 500), ("pypi", "pypi.org", None),
])
def test_only_selected_index_404_means_no_existing_release(monkeypatch, index, host, status):
    def fail(url, timeout):
        assert url == f"https://{host}/pypi/continuous-assurance/0.10.0rc1/json"
        assert timeout == 30
        raise HTTPError(url, status, "failed", {}, None) if status else URLError("offline")
    monkeypatch.setattr(python_release, "urlopen", fail)
    if status == 404:
        assert python_release.published_release("0.10.0rc1", index=index) == {"urls": []}
    else:
        with pytest.raises(OSError):
            python_release.published_release("0.10.0rc1", index=index)


def test_workflow_keeps_manual_publication_and_credentials_separate():
    workflow = yaml.load((ROOT / python_release.WORKFLOW).read_text(), Loader=yaml.BaseLoader)
    assert set(workflow["on"]) == {"workflow_dispatch"}
    inputs = workflow["on"]["workflow_dispatch"]["inputs"]
    assert set(inputs) == {"mode", "reuse"}
    assert inputs["mode"]["default"] == "Build and test only"
    assert inputs["mode"]["options"] == [
        "Build and test only", "Build, test and publish to PyPI", "Build, test and publish to TestPyPI",
    ]
    jobs = workflow["jobs"]
    assert jobs["build"]["uses"] == "./.github/workflows/build-and-test-wheels.yml"
    assert jobs["build"]["with"]["linux_only"] == "false"
    assert jobs["candidate"]["needs"] == "build"
    assert jobs["build"]["needs"] == "select" and jobs["build"]["if"] == "inputs.reuse == ''"
    assert jobs["prepare"]["needs"] == ["select", "build", "candidate"]
    condition = jobs["prepare"]["if"]
    assert "needs.select.result == 'success'" in condition and "needs.select.outputs.index != 'none'" in condition
    assert "inputs.reuse == '' && needs.build.result == 'success' && needs.candidate.result == 'success'" in condition
    assert "inputs.reuse != '' && needs.build.result == 'skipped' && needs.candidate.result == 'skipped'" in condition
    for name in ("select", "publish-testpypi", "publish-pypi"):
        assert f"github.repository == '{python_release.REPOSITORY}'" in jobs[name]["if"]
        assert "github.ref == 'refs/heads/main'" in jobs[name]["if"]
        assert "github.event_name == 'workflow_dispatch'" in jobs[name]["if"]
    assert "id-token" not in workflow["permissions"]
    assert {name for name, job in jobs.items() if "id-token" in job.get("permissions", {})} == {
        "publish-testpypi", "publish-pypi",
    }
    assert jobs["publish-testpypi"]["needs"] == "prepare"
    production = jobs["publish-pypi"]
    assert production["needs"] == ["select", "prepare", "verify-staged"]
    assert "(needs.select.outputs.promote == 'true' && needs.verify-staged.result == 'success')" in production["if"]
    assert "(needs.select.outputs.promote == '' && needs.verify-staged.result == 'skipped')" in production["if"]
    for index in ("testpypi", "pypi"):
        job = jobs[f"publish-{index}"]
        assert job["runs-on"].startswith("ubuntu-")
        assert job["permissions"] == {"id-token": "write"} and job["environment"]["name"] == index
        assert "needs.prepare.result == 'success'" in job["if"] and f"needs.prepare.outputs.index == '{index}'" in job["if"]
        assert "needs.prepare.outputs.has-files == 'true'" in job["if"]
        download, upload = job["steps"]
        assert download["uses"].startswith("actions/download-artifact@")
        assert download["with"]["artifact-ids"] == "${{ needs.prepare.outputs.artifact-id }}"
        assert upload["uses"].startswith("pypa/gh-action-pypi-publish@") and upload["with"]["skip-existing"] == "false"
        assert download["with"]["path"] == upload["with"]["packages-dir"].rstrip("/")
    staging = jobs["publish-testpypi"]["steps"][1]["with"]
    assert staging["repository-url"] == "https://test.pypi.org/legacy/" and staging["attestations"] == "false"
    assert "repository-url" not in jobs["publish-pypi"]["steps"][1]["with"]  # PyPA's default is production.
    read_run = next(step["run"] for step in jobs["prepare"]["steps"]
                    if step.get("name") == "Read the selected build attempt")
    assert 'bash .github/scripts/read-python-build.sh "$CANDIDATE_RUN_ID/$CANDIDATE_ATTEMPT"' in read_run
    prepare = next(step for step in jobs["prepare"]["steps"] if step.get("id") == "prepare")
    assert '--main-comparison "$RUNNER_TEMP/build-main-comparison.json"' in prepare["run"]
    assert jobs["prepare"]["env"]["PACKAGE_INDEX"] == "${{ needs.select.outputs.index }}"
    assert '--index "$PACKAGE_INDEX"' in prepare["run"]
    assert prepare["env"]["PROMOTE"] == "${{ needs.select.outputs.promote }}"
    assert "--verify-testpypi" in prepare["run"]
    verify = jobs["verify"]
    staged = jobs["verify-staged"]
    assert staged["needs"] == ["select", "prepare"]
    assert "needs.prepare.result == 'success'" in staged["if"]
    assert "needs.select.outputs.promote == 'true' && needs.prepare.outputs.has-files == 'true'" in staged["if"]
    assert staged["env"]["PACKAGE_INDEX"] == "testpypi"
    assert staged["steps"] == verify["steps"] and "environment" not in staged
    assert verify["needs"] == ["prepare", "publish-pypi", "publish-testpypi"]
    assert "needs.prepare.result == 'success'" in verify["if"]
    assert "needs.prepare.outputs.has-files == 'false'" in verify["if"]
    assert all(f"needs.publish-{index}.result == 'success'" in verify["if"] for index in ["pypi", "testpypi"])
    assert "environment" not in verify
    check = next(step for step in verify["steps"] if "tools.verify_python_release" in step.get("run", ""))
    assert check["env"]["RELEASE_REQUEST"] == "${{ needs.prepare.outputs.request }}"
    assert verify["env"]["PACKAGE_INDEX"] == "${{ needs.prepare.outputs.index }}"
    assert '--index "$PACKAGE_INDEX"' in check["run"]
    assert any(step.get("if") == "failure()" and "was published" in step.get("run", "") for step in verify["steps"])


@pytest.fixture
def run_production_guard(tmp_path):
    jobs = yaml.safe_load((ROOT / python_release.WORKFLOW).read_text())["jobs"]
    steps = jobs["prepare"]["steps"]
    guard = next(step for step in steps if "environments/pypi" in step.get("run", ""))
    assert guard["if"] == "env.PACKAGE_INDEX == 'pypi' && steps.prepare.outputs.has-files == 'true'"
    assert steps.index(guard) < next(i for i, step in enumerate(steps) if step.get("id") == "upload")
    gh = tmp_path / "gh"
    gh.write_text("""#!/bin/sh
case "$*" in
  "api repos/$GITHUB_REPOSITORY/environments/pypi")
    echo "$ENV_RESPONSE"
    test "$UNREADABLE" != environment ;;
  "api repos/$GITHUB_REPOSITORY/environments/pypi/deployment-branch-policies?per_page=1")
    echo "$POLICY_RESPONSE"
    test "$UNREADABLE" != policies ;;
  *) exit 2 ;;
esac
""")
    gh.chmod(0o755)

    def run(*, settings=None, policies=None, unreadable=""):
        environment = {
            "can_admins_bypass": False,
            "protection_rules": [{"type": "required_reviewers", "reviewers": [{"type": "User", "reviewer": {"id": 123}}]}],
            "deployment_branch_policy": {"protected_branches": False, "custom_branch_policies": True},
            **(settings or {}),
        }
        if policies is None:
            policies = {"total_count": 1, "branch_policies": [{"name": "main", "type": "branch"}]}
        return subprocess.run(["bash", "-eo", "pipefail", "-c", guard["run"]], capture_output=True, text=True,
                              env={**os.environ, "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
                                   "GITHUB_REPOSITORY": python_release.REPOSITORY, "ENV_RESPONSE": json.dumps(environment),
                                   "POLICY_RESPONSE": json.dumps(policies), "UNREADABLE": unreadable})

    return run


def test_production_handoff_accepts_main_with_required_approval_and_no_bypass(run_production_guard):
    result = run_production_guard()
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(("settings", "error"), [
    ({"protection_rules": []}, "Configure required reviewers"),
    ({"protection_rules": [{"type": "required_reviewers", "reviewers": []}]}, "Configure required reviewers"),
    ({"can_admins_bypass": True}, "Configure required reviewers"),
    ({"deployment_branch_policy": None}, "Choose Selected branches and tags"),
    ({"deployment_branch_policy": {"protected_branches": True, "custom_branch_policies": False}},
     "Choose Selected branches and tags"),
])
def test_production_handoff_rejects_insufficient_environment_settings(run_production_guard, settings, error):
    result = run_production_guard(settings=settings)
    assert result.returncode != 0 and f"::error::{error}" in result.stdout


@pytest.mark.parametrize(("total", "first_page"), [
    (0, []),
    (1, [{"name": "*", "type": "branch"}]),
    (1, [{"name": "main", "type": "tag"}]),
    (2, [{"name": "main", "type": "branch"}]),
])
def test_production_handoff_requires_exactly_the_main_branch(run_production_guard, total, first_page):
    result = run_production_guard(policies={"total_count": total, "branch_policies": first_page})
    assert result.returncode != 0 and "::error::Allow only the main branch" in result.stdout


@pytest.mark.parametrize(("unreadable", "resource"), [("environment", "environment"), ("policies", "deployment branch rules")])
def test_production_handoff_identifies_the_failed_api_read(run_production_guard, unreadable, resource):
    result = run_production_guard(unreadable=unreadable)
    assert result.returncode != 0 and f"::error::Could not read the pypi {resource} from GitHub" in result.stdout


def test_workflow_binds_artifacts_and_concurrency_to_the_operator_selection():
    workflow = yaml.load((ROOT / python_release.WORKFLOW).read_text(), Loader=yaml.BaseLoader)
    inputs = workflow["on"]["workflow_dispatch"]["inputs"]
    assert inputs["reuse"]["default"] == ""
    assert workflow["concurrency"] == {
        "group": "python-release-${{ github.ref }}-${{ inputs.mode }}",
        "cancel-in-progress": "false",
    }
    jobs = workflow["jobs"]
    candidate_download = next(step["with"] for step in jobs["candidate"]["steps"]
                              if step.get("uses", "").startswith("actions/download-artifact@"))
    assert candidate_download["artifact-ids"] == "${{ needs.build.outputs.artifact-ids }}"
    candidate_upload = next(step["with"] for step in jobs["candidate"]["steps"]
                            if step.get("uses", "").startswith("actions/upload-artifact@"))
    wheels = yaml.load((ROOT / ".github/workflows/build-and-test-wheels.yml").read_text(), Loader=yaml.BaseLoader)
    original_upload = next(step["with"] for step in wheels["jobs"]["build"]["steps"] if step.get("id") == "upload")
    assert jobs["build"]["with"]["original_retention_days"] == candidate_upload["retention-days"] == "30"
    assert original_upload["retention-days"] == "${{ inputs.original_retention_days }}"
    assert wheels["on"]["workflow_call"]["inputs"]["original_retention_days"]["default"] == "7"
    inputs = next(s for s in jobs["candidate"]["steps"] if "BUILDER_ORIGINALS" in s.get("env", {}))
    assert inputs["env"]["BUILDER_ORIGINALS"] == "${{ needs.build.outputs.originals }}"
    assert "tools.python_release inventory" in inputs["run"]
    assert "uv export" not in inputs["run"]
    assert "--originals" in inputs["run"]
    assert "twine" not in inputs["run"]
    for job in ("candidate", "prepare"):
        setup = next(s for s in jobs[job]["steps"] if "setup-uv@" in s.get("uses", ""))
        assert setup["with"]["enable-cache"] == "false"
    selected_download = next(step["with"] for step in jobs["prepare"]["steps"]
                             if step.get("uses", "").startswith("actions/download-artifact@"))
    assert selected_download["name"] == "python-release-candidate-${{ env.CANDIDATE_RUN_ID }}-${{ env.CANDIDATE_ATTEMPT }}"
    assert selected_download["run-id"] == "${{ env.CANDIDATE_RUN_ID }}"
    assert jobs["prepare"]["env"]["CANDIDATE_RUN_ID"] == "${{ needs.select.outputs.run-id || github.run_id }}"
    assert jobs["prepare"]["env"]["CANDIDATE_ATTEMPT"] == "${{ needs.select.outputs.attempt || needs.candidate.outputs.attempt }}"
    read_run = next(step for step in jobs["prepare"]["steps"] if step.get("name") == "Read the selected build attempt")
    assert read_run["if"] == "inputs.reuse != ''"
    assert 'tools/wheel_artifacts.py inventory' in read_run["run"]


@pytest.mark.parametrize("option,reuse,expected", [
    (0, "", "index=none"), (1, "", "index=pypi"), (2, "", "index=testpypi"),
    (1, "123/2", "index=pypi\nrun-id=123\nattempt=2"),
    (2, "123/2", "index=testpypi\nrun-id=123\nattempt=2"),
    (1, "testpypi:123/2", "index=pypi\nrun-id=123\nattempt=2\npromote=true"),
    (2, "testpypi:123/2", "Promotion from TestPyPI"), (None, "", "Unknown release operation"),
    (0, "123/2", "Reuse requires"), (1, "123/0", "Reuse requires"), (1, "/2", "Reuse requires"),
    (1, "123", "Reuse requires"), (1, "123/2/1", "Reuse requires"), (1, "123/2\nindex=pypi", "Reuse requires"),
])
def test_release_selection(tmp_path, option, reuse, expected):
    workflow = yaml.safe_load((ROOT / python_release.WORKFLOW).read_text())
    choices = workflow["on"]["workflow_dispatch"]["inputs"]["mode"]["options"]
    mode = "unknown" if option is None else choices[option]
    script = workflow["jobs"]["select"]["steps"][0]["run"]
    output = tmp_path / "output"
    result = subprocess.run(["bash", "-e", "-c", script], env={**os.environ,
        "MODE": mode, "REUSE": reuse, "GITHUB_OUTPUT": str(output),
    }, capture_output=True, text=True)
    if expected.startswith("index="):
        assert result.returncode == 0 and output.read_text().strip() == expected
    else:
        assert result.returncode != 0 and "::error::" + expected in result.stdout


@pytest.fixture
def reviewed_build(candidate, tmp_path, monkeypatch):
    directory, root, _ = candidate
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "github-output"))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "github-summary"))
    common = ["--originals", str(tmp_path / "originals.json"), "--candidate", str(directory), "--run-id", "123", "--attempt", "1"]
    assert python_release.main(["inventory", *common, "--revision", "a" * 40], root=root) == 0
    record = json.loads((directory / "candidate.json").read_text())
    run = tmp_path / "run.json"
    run.write_text(json.dumps(successful_run()))
    comparison = tmp_path / "comparison.json"
    comparison.write_text(json.dumps(main_comparison()))
    jobs = tmp_path / "jobs.json"
    jobs.write_text(json.dumps(candidate_jobs()))
    args = ["prepare", *common, "--jobs", str(jobs), "--run-metadata", str(run), "--main-comparison", str(comparison),
            "--output", str(tmp_path / "upload")]
    return root, record, args


@pytest.mark.parametrize(("flags", "indexes"), [
    ([], {"testpypi": 0}), (["--index", "testpypi"], {"testpypi": 5}),
    (["--index", "pypi"], {"pypi": 2}), (["--index", "pypi"], {"pypi": 5}),
    (["--index", "pypi", "--verify-testpypi"], {"testpypi": 5, "pypi": 0}),
    (["--index", "pypi", "--verify-testpypi"], {"testpypi": 5, "pypi": 2}),
])
def test_publication_reads_only_requested_indexes_and_uploads_original_bytes(
    reviewed_build, tmp_path, monkeypatch, flags, indexes
):
    root, record, args = reviewed_build
    lookups = []

    def lookup(version, *, index):
        assert version == record["version"]
        lookups.append(index)
        return published(record, indexes[index])

    monkeypatch.setattr(python_release, "published_release", lookup)
    assert python_release.main([*args, *flags], root=root) == 0
    assert lookups == list(indexes)
    destination = lookups[-1]
    missing = {wheel["filename"]: wheel["sha256"] for wheel in record["expected_artifacts"][indexes[destination]:]}
    assert {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (tmp_path / "upload").iterdir()} == missing
    assert (tmp_path / "github-output").read_text() == f"has-files={'true' if missing else 'false'}\n"
    report = (tmp_path / "github-summary").read_text()
    assert "python-release-candidate-123-1" in report and f"**Destination** `{destination}`" in report
    assert ("matched the release on TestPyPI" in report) == ("--verify-testpypi" in flags)


@pytest.mark.parametrize(("count", "bad_hash", "error"), [
    (0, False, "staging-incomplete"), (4, False, "staging-incomplete"), (5, True, "published-conflict: testpypi"),
])
def test_staged_promotion_stops_before_production_on_incomplete_or_conflicting_files(
    reviewed_build, tmp_path, monkeypatch, capsys, count, bad_hash, error
):
    root, record, args = reviewed_build

    def lookup(version, *, index):
        assert index == "testpypi" and version == record["version"]
        release = published(record, count)
        if bad_hash:
            release["urls"][0]["digests"]["sha256"] = "0" * 64
        return release

    monkeypatch.setattr(python_release, "published_release", lookup)
    assert python_release.main([*args, "--index", "pypi", "--verify-testpypi"], root=root) == 1
    assert error in capsys.readouterr().err
    assert not (tmp_path / "github-output").exists() and not (tmp_path / "upload").exists()


@pytest.mark.parametrize(("flags", "error"), [
    (["--verify-testpypi"], "--verify-testpypi applies only to prepare --index pypi"),
    (["--index", "https://example.com"], "invalid choice"),
])
def test_invalid_publication_selection_fails_before_preparation(reviewed_build, tmp_path, capsys, flags, error):
    root, _, args = reviewed_build
    with pytest.raises(SystemExit) as stopped:
        python_release.main([*args, *flags], root=root)
    assert stopped.value.code == 2 and error in capsys.readouterr().err
    assert not (tmp_path / "upload").exists()


def test_cli_failure_has_no_publish_output(candidate, tmp_path, monkeypatch, capsys):
    directory, root, originals = candidate
    output = tmp_path / "github-output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    run = tmp_path / "run.json"
    run.write_text(json.dumps({**successful_run(), "head_branch": "feature"}))
    jobs = tmp_path / "jobs.json"
    jobs.write_text(json.dumps(candidate_jobs()))
    comparison = tmp_path / "comparison.json"
    comparison.write_text(json.dumps(main_comparison()))
    assert python_release.main(["prepare", "--originals", str(tmp_path / "originals.json"), "--candidate", str(directory), "--run-id", "123", "--attempt", "1",
                          "--jobs", str(jobs), "--main-comparison", str(comparison),
                          "--run-metadata", str(run), "--output", str(tmp_path / "upload")], root=root) == 1
    assert "build-run" in capsys.readouterr().err
    assert not output.exists() and not (tmp_path / "upload").exists()


@pytest.mark.parametrize(("fault", "code"), [
    ("missing", "builder-set"), ("previous-attempt", "builder-set"), ("duplicate-target", "builder-artifact"),
    ("duplicate-id", "builder-artifact"), ("expired", "builder-artifact"),
    ("digest", "builder-artifact"), ("unknown-target", "builder-artifact"),
])
def test_list_of_build_artifacts_must_identify_one_original_per_platform(candidate, tmp_path, fault, code):
    _, root, _ = candidate
    pages = json.loads((tmp_path / "listing.json").read_text())
    records = pages[0]["artifacts"]
    first = records[0]
    if fault == "missing":
        records.pop()
    elif fault == "previous-attempt":
        first["name"] = first["name"].replace("wheel-1-", "wheel-2-")
    elif fault == "duplicate-target":
        records.append({**first, "id": 9999})
    elif fault == "duplicate-id":
        first["id"] = records[1]["id"]
    elif fault == "expired":
        first["expired"] = True
    elif fault == "digest":
        first["name"] += "X"
    else:
        first["name"] = first["name"].replace("Darwin-arm64", "Other")
    with pytest.raises(ValueError, match=code):
        wheel_artifacts.original_inventory([item for page in pages for item in page["artifacts"]], 1, root)


def test_changed_verification_copy_cannot_replace_the_builder_original(candidate, tmp_path):
    directory, root, originals = candidate
    target = "Windows-x86_64"
    builder = tmp_path / "builders" / target
    copy = tmp_path / "verification"
    shutil.copytree(builder, copy)
    wheel = originals["wheels"][target]
    wheel_artifacts.verify_download(copy, originals, 1, root, target=target)
    (copy / wheel["filename"]).write_bytes(b"independent verification fixture")
    with pytest.raises(ValueError, match="builder-digest"):
        wheel_artifacts.verify_download(copy, originals, 1, root, target=target)
    candidate_wheel = directory / "dist" / wheel["filename"]
    shutil.copyfile(builder / wheel["filename"], candidate_wheel)
    assert python_release.write_candidate(directory, SOURCE, originals, root)["wheels"][target] == wheel
    shutil.copyfile(copy / wheel["filename"], candidate_wheel)
    with pytest.raises(ValueError, match="builder-digest"):
        python_release.verify_candidate(directory, SOURCE, originals, root)


@pytest.mark.parametrize(("fault", "code"), [
    ("attempt", "builder-attempt"), ("missing", "builder-set"), ("filename", "builder-artifact"),
    ("version", "builder-artifact"), ("platform", "builder-artifact"), ("id", "builder-artifact"),
])
def test_candidate_rejects_an_unrelated_builder_inventory(candidate, fault, code):
    directory, root, originals = candidate
    if fault == "attempt":
        originals["run_attempt"] += 1
    elif fault == "missing":
        del originals["wheels"]["Windows-x86_64"]
    elif fault == "id":
        originals["wheels"]["Windows-x86_64"]["artifact_id"] = originals["wheels"]["Linux-x86_64"]["artifact_id"]
    else:
        originals["wheels"]["Windows-x86_64"][fault] = "disagrees"
    with pytest.raises(ValueError, match=code):
        python_release.write_candidate(directory, SOURCE, originals, root)
    assert not (directory / "candidate.json").exists()


def test_builder_job_outputs_and_run_listing_recover_the_same_immutable_ids(candidate, tmp_path, monkeypatch, capsys):
    directory, root, originals = candidate
    job = yaml.safe_load((ROOT / ".github/workflows/build-and-test-wheels.yml").read_text())["jobs"]["build"]
    script = next(step["run"] for step in job["steps"] if step.get("id") == "receipt")
    output = tmp_path / "job-output"
    for target, wheel in originals["wheels"].items():
        wheel_artifacts.main(["name", target, "1", str(tmp_path / "builders" / target)], root=root)
        name = capsys.readouterr().out.strip()
        subprocess.run(["bash", "-eu", "-c", script], check=True, env={**os.environ,
            "CA_WHEEL_TARGET": target, "ARTIFACT_ID": str(wheel["artifact_id"]), "ORIGINAL_NAME": name,
            "GITHUB_OUTPUT": str(output)})
    outputs = dict(line.split("=", 1) for line in output.read_text().splitlines())
    monkeypatch.setenv("BUILD_OUTPUTS", json.dumps(outputs))
    wheel_artifacts.main(["builders", "1"], root=root)
    sealed = capsys.readouterr().out.strip()
    assert json.loads(sealed) == originals
    wheel_artifacts.main(["inventory", str(tmp_path / "listing.json"), "1"], root=root)
    assert capsys.readouterr().out.strip() == sealed
    monkeypatch.setenv("BUILDER_ORIGINALS", sealed)
    wheel_artifacts.main(["verify", "1", str(directory / "dist")], root=root)
    with pytest.raises(ValueError, match="builder-set"):
        wheel_artifacts.main(["builders", "2"], root=root)


@pytest.mark.parametrize("destination", ["testpypi", "pypi"])
def test_prepare_same_run_requires_the_verified_candidate(candidate, monkeypatch, tmp_path, destination, capsys):
    directory, root, originals = candidate
    record = python_release.write_candidate(directory, SOURCE, originals, root)
    lookups = []

    def lookup(version, *, index):
        lookups.append((version, index))
        return published(record, 0)

    monkeypatch.setattr(python_release, "published_release", lookup)
    output = tmp_path / "upload"
    args = ["prepare", "--originals", str(tmp_path / "originals.json"), "--candidate", str(directory),
            "--run-id", "123", "--attempt", "1", "--index", destination, "--output", str(output), "--revision"]
    assert python_release.main([*args, "b" * 40], root=root) == 1
    assert "candidate-mismatch" in capsys.readouterr().err and not lookups and not output.exists()
    assert python_release.main([*args, SOURCE["revision"]], root=root) == 0
    assert lookups == [(record["version"], destination)]
    assert {path.name for path in output.iterdir()} == {item["filename"] for item in record["expected_artifacts"]}


@pytest.mark.parametrize("fault,error", [
    ("mixed", "either the current --revision or a retained run"),
    ("missing-jobs", "either the current --revision or a retained run"),
    ("output", "prepare requires --output"),
])
def test_reject_ambiguous_or_incomplete_provenance(reviewed_build, fault, error, capsys):
    root, _, args = reviewed_build
    if fault == "mixed":
        args.extend(["--revision", SOURCE["revision"]])
    else:
        offset = args.index("--jobs" if fault == "missing-jobs" else "--output")
        del args[offset:offset + 2]
    with pytest.raises(SystemExit) as stopped:
        python_release.main(args, root=root)
    assert stopped.value.code == 2 and error in capsys.readouterr().err


@pytest.mark.parametrize("destination", ["pypi", "testpypi"])
def test_verification_waits_for_index_then_installs_one_checked_wheel(
    reviewed_build, tmp_path, monkeypatch, destination
):
    _, record, _ = reviewed_build
    lookups = []
    delays = []

    def lookup(version, *, index):
        lookups.append((version, index))
        if len(lookups) == 1:
            raise HTTPError("offline", 503, "retry", {}, None)
        return published(record, 4 if len(lookups) == 2 else 5)

    def install(request, case, output, *, retries):
        assert retries == 4
        assert request["expected_artifacts"] == record["expected_artifacts"]
        assert request["index"] == destination and case["id"] == "Linux-x86_64-native-py3.11"
        assert output == tmp_path
        return record["wheels"]["Linux-x86_64"]["filename"]

    monkeypatch.setenv("RELEASE_REQUEST", json.dumps(record))
    monkeypatch.setattr(verify_python_release, "published_release", lookup)
    monkeypatch.setattr(verify_python_release, "sleep", delays.append)
    monkeypatch.setattr(verify_python_release, "check_installation", install)
    assert verify_python_release.main(["--index", destination, "--output", str(tmp_path)]) == 0
    assert lookups == [(record["version"], destination)] * 3 and delays == [15, 15]
    report = (tmp_path / "github-summary").read_text()
    assert f"Verified continuous-assurance {record['version']} on {destination}" in report
    assert "All 5 published wheel filenames" in report and "ca --version" in report


@pytest.mark.parametrize("error", [
    RemoteDisconnected("connection closed"), IncompleteRead(b"partial"), TimeoutError("read timeout"),
    HTTPError("offline", 429, "retry", {}, None),
])
def test_verification_recovers_from_a_transient_read_failure(reviewed_build, monkeypatch, error):
    _, record, _ = reviewed_build
    delays = []

    def lookup(version, *, index):
        if not delays:
            raise error
        return published(record, 5)

    monkeypatch.setattr(verify_python_release, "published_release", lookup)
    monkeypatch.setattr(verify_python_release, "sleep", delays.append)
    assert verify_python_release.wait_for_wheels({**record, "index": "testpypi"}) == 5
    assert delays == [15]


@pytest.mark.parametrize("fault,reads,message", [
    ("missing", 7, "publication-incomplete"), ("hash", 1, "published-conflict"),
    ("truncated", 7, "IncompleteRead"),
    ("unavailable", 7, "offline"), ("denied", 1, "403"), ("install", 1, "failed installation"),
])
def test_verification_fails_without_republishing(reviewed_build, tmp_path, monkeypatch, capsys, fault, reads, message):
    _, record, _ = reviewed_build
    calls = []

    def lookup(version, *, index):
        calls.append(index)
        if fault == "denied":
            raise HTTPError("offline", 403, "refused", {}, None)
        if fault == "unavailable":
            raise URLError("offline")
        if fault == "truncated":
            raise IncompleteRead(b"partial")
        response = published(record, 4 if fault == "missing" else 5)
        if fault == "hash":
            response["urls"][0]["digests"]["sha256"] = "a" * 64
        return response

    def install(*args, **kwargs):
        assert fault == "install"
        raise ValueError("failed installation")

    monkeypatch.setenv("RELEASE_REQUEST", json.dumps(record))
    monkeypatch.setattr(verify_python_release, "published_release", lookup)
    monkeypatch.setattr(verify_python_release, "sleep", lambda _: None)
    monkeypatch.setattr(verify_python_release, "check_installation", install)
    assert verify_python_release.main(["--index", "pypi", "--output", str(tmp_path)]) == 1
    diagnostic = capsys.readouterr().err
    assert calls == ["pypi"] * reads and message in diagnostic
    assert diagnostic.startswith("Post-publication verification failed:")
    assert "## Verified" not in (tmp_path / "github-summary").read_text()
    assert not (tmp_path / "upload").exists()


@pytest.fixture
def qualification_build(reviewed_build, tmp_path, monkeypatch):
    _, record, _ = reviewed_build
    for source, target in (("run", "build-run"), ("comparison", "build-main-comparison"), ("listing", "artifacts")):
        (tmp_path / f"{source}.json").rename(tmp_path / f"{target}.json")
    monkeypatch.setattr(qualification_inputs, "urlopen", lambda *_a, **_kw: pytest.fail("unexpected baseline lookup"))
    return record


def test_build_only_dispatch_pins_earlier_release_and_original_hashes(qualification_build, tmp_path, monkeypatch):
    workflow = yaml.safe_load((ROOT / ".github/workflows/verify-python-release.yml").read_text())
    fields = workflow["on"]["workflow_dispatch"]["inputs"]
    inputs = {key: spec.get("default", "") for key, spec in fields.items()}
    inputs["build"] = "123/1"
    wheel = "continuous_assurance-{}-py3-none-manylinux_2_17_x86_64.whl"
    files = [
        {"filename": wheel.format("0.9.9")},
        {"filename": wheel.format("0.10.0rc0"), "yanked": False},
        # This newer wheel runs on the host but lacks a declared journey platform tag.
        {"filename": "continuous_assurance-0.10.0rc0.post1-py3-none-manylinux_2_28_x86_64.whl"},
        {"filename": wheel.format("0.10.0b8")},
        {"filename": wheel.format("0.10.0rc1")},
        {"filename": wheel.format("0.10.0")},
        {"filename": "continuous_assurance-0.10.0.tar.gz"},
    ]

    def listing(request, timeout):
        assert request.full_url == "https://pypi.org/simple/continuous-assurance/"
        assert request.get_header("Accept") == "application/vnd.pypi.simple.v1+json"
        assert timeout > 0
        return BytesIO(json.dumps({"files": files}).encode())

    monkeypatch.setattr(qualification_inputs, "urlopen", listing)
    monkeypatch.setattr(qualification_inputs, "sys_tags", lambda: [
        Tag("py3", "none", "manylinux_2_28_x86_64"), Tag("py3", "none", "manylinux_2_17_x86_64")])
    resolved = qualification_inputs.resolve(inputs, tmp_path)
    assert resolved["previous_version"] == "0.10.0rc0"
    assert resolved["index"] == resolved["previous_index"] == "pypi"
    assert resolved["version"] == qualification_build["version"]
    assert json.loads(resolved["expected_artifacts"]) == qualification_build["expected_artifacts"]
    plan = make_plan(dispatch_request(resolved))
    check_build_platforms(plan)
    assert plan["request"]["previous"] == {"index": "pypi", "version": "0.10.0rc0"}
    assert {route["id"] for route in plan["journeys"]["routes"] if route["disposition"] == "run"} == {
        "manual", "installer-default", "installer-custom", "manual-upgrade", "automatic-upgrade",
    }


@pytest.mark.parametrize("options", [
    {"upgrade": "previous-release", "previous_version": "0.8.9", "previous_index": "testpypi"},
    {"upgrade": "first-release"},
    {"windows_smoke_only": True, "upgrade": "previous-release"},
])
def test_explicit_baselines_and_rehearsals_need_no_index_lookup(qualification_build, tmp_path, options):
    resolved = qualification_inputs.resolve({"build": "123/1", "index": "testpypi", **options}, tmp_path)
    assert options.items() <= resolved.items()
    assert resolved.get("previous_version") == options.get("previous_version")
    assert json.loads(resolved["expected_artifacts"]) == qualification_build["expected_artifacts"]


@pytest.mark.parametrize("fault,code", [
    ("attempt", "build-run"), ("job", "candidate-job"), ("expired", "builder-artifact"),
    ("candidate", "candidate-mismatch"), ("bytes", "builder-digest"),
])
def test_qualification_refuses_unverified_builds(qualification_build, tmp_path, fault, code):
    build = "123/1"
    if fault == "attempt":
        build = "123/2"
    elif fault == "job":
        (tmp_path / "jobs.json").write_text(json.dumps(candidate_jobs(conclusion="skipped")))
    elif fault == "expired":
        listing = tmp_path / "artifacts.json"
        pages = json.loads(listing.read_text())
        pages[0]["artifacts"][0]["expired"] = True
        listing.write_text(json.dumps(pages))
    elif fault == "candidate":
        qualification_build["expected_artifacts"].pop()
        (tmp_path / "candidate/candidate.json").write_text(json.dumps(qualification_build))
    else:
        next((tmp_path / "candidate/dist").glob("*.whl")).write_bytes(b"changed")
    with pytest.raises(ValueError, match=code):
        qualification_inputs.resolve({"build": build, "upgrade": "previous-release"}, tmp_path)


def test_no_eligible_predecessor_cannot_silently_exempt_upgrade(monkeypatch):
    file = {"filename": "continuous_assurance-0.9-py3-none-manylinux_2_17_x86_64.whl"}
    files = [{**file, "yanked": ""}, {**file, "yanked": True}, {**file, "requires-python": ">=4"},
             {"filename": "continuous_assurance-0.9-py3-none-win_amd64.whl"},
             {"filename": "continuous_assurance-0.9-py3-none-any.whl"},
             {"filename": "other-0.9-py3-none-manylinux_2_17_x86_64.whl"}]
    monkeypatch.setattr(qualification_inputs, "sys_tags", lambda: [
        Tag("py3", "none", "manylinux_2_17_x86_64"), Tag("py3", "none", "any")])
    monkeypatch.setattr(qualification_inputs, "urlopen", lambda *_a, **_kw: BytesIO(json.dumps({"files": files}).encode()))
    with pytest.raises(ValueError, match="upgrade-baseline: no eligible release before 1.0 on testpypi") as error:
        qualification_inputs.previous_version("testpypi", "1.0")
    diagnostic = str(error.value)
    assert "non-yanked" in diagnostic and "Linux x64 Python 3.11" in diagnostic
    assert "declared platform tag" in diagnostic and "manylinux_2_17_x86_64" in diagnostic
    assert "first-release only if no predecessor exists" in diagnostic


@pytest.mark.parametrize("response", [
    HTTPError("offline", 404, "missing project", {}, None), URLError("offline"), IncompleteRead(b"partial"),
    b"invalid JSON", b'{}', b'{"files": {}}', b'{"files": [null]}',
    b'{"files": [{"filename": "continuous_assurance-0.9-py3-none-any.whl", "requires-python": []}]}',
    b'{"files": [{"filename": "continuous_assurance-0.9-py3-none-any.whl", "yanked": 1}]}',
])
def test_failed_baseline_lookup_identifies_predecessor_index_and_recovery(
        qualification_build, tmp_path, monkeypatch, response):
    def lookup(request, timeout):
        assert request.full_url == "https://test.pypi.org/simple/continuous-assurance/"
        if isinstance(response, Exception):
            raise response
        return BytesIO(response)

    monkeypatch.setattr(qualification_inputs, "urlopen", lookup)
    inputs = {"build": "123/1", "index": "pypi", "upgrade": "previous-release", "previous_index": "testpypi"}
    with pytest.raises(ValueError, match="upgrade-baseline-lookup: .*on testpypi") as error:
        qualification_inputs.resolve(inputs, tmp_path)
    diagnostic = str(error.value)
    assert "previous_index" in diagnostic and "previous_version" in diagnostic
    assert "first-release" not in diagnostic
