"""Exercise TestPyPI candidate checks with tiny native-wheel substitutes.

Component tests cover complete wheel sets, retained provenance, and upload retry
selection without contacting GitHub or an index. Native installation runs separately.
"""

from copy import deepcopy
import hashlib
import json
import shutil
from pathlib import Path
from urllib.error import HTTPError, URLError
from zipfile import ZipFile

import pytest
import yaml

from tools import install_manifest, testpypi, wheel_artifacts


ROOT = Path(__file__).resolve().parents[3]
SOURCE = testpypi.source_identity("a" * 40, 123, 1)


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


def test_managed_manifest_preserves_builder_identities_and_exports_only_runtime_wheels(candidate):
    directory, root, originals = candidate
    record = testpypi.write_candidate(directory, SOURCE, originals, root)
    package = {"name": "example", "version": "1.0", "marker": "sys_platform == 'win32'",
               "index": "https://pypi.org/simple", "sdist": {"hashes": {"sha256": "c" * 64}},
               "wheels": [{"url": "https://files.pythonhosted.org/packages/example-1.0-py3-none-any.whl",
                           "hashes": {"sha256": "d" * 64}}]}
    lock = {"lock-version": "1.0", "packages": [package]}
    result = install_manifest.install_manifest(record, lock)
    assert result["wheels"] == originals["wheels"] and result["source"] == SOURCE
    assert result["dependencies"] == [{"name": "example", "version": "1.0", "marker": package["marker"],
                                      "wheels": {"example-1.0-py3-none-any.whl": "d" * 64}}]
    package["wheels"][0]["hashes"]["sha256"] = "missing"
    with pytest.raises(ValueError, match="identity or hash"):
        install_manifest.install_manifest(record, lock)
    package["wheels"] = []
    with pytest.raises(ValueError, match="No dependency wheel hashes"):
        install_manifest.install_manifest(record, lock)


def test_candidate_roundtrip_and_qualification_inventory(candidate):
    directory, root, originals = candidate
    record = testpypi.write_candidate(directory, SOURCE, originals, root)
    assert len(record["expected_artifacts"]) == 5
    assert record["version"] == "0.10.0rc1"
    assert record["source"] == SOURCE
    assert SOURCE["repository"] == "hirendra-rathor/continuous-assurance"
    assert SOURCE["workflow"] == ".github/workflows/publish-testpypi.yml"
    assert record["wheels"] == originals["wheels"]
    for wheel in record["wheels"].values():
        assert wheel["version"] == record["version"]
        assert wheel["filename"].endswith(wheel["platform"] + ".whl")
        assert wheel["artifact_id"] > 0
    assert testpypi.verify_candidate(directory, SOURCE, originals, root) == record
    assert yaml.safe_load((directory / "expected-artifacts.yaml").read_text()) == {
        "expected_artifacts": record["expected_artifacts"]
    }
    assert "attempts/1" in testpypi.summary(record)


@pytest.mark.parametrize(("declared", "normalized"), [
    ("0.2.0-alpha.0", "0.2.0a0"), ("0.2.0-beta.2", "0.2.0b2"),
    ("0.3.0-rc.1", "0.3.0rc1"), ("0.2.0-RC.10", "0.2.0rc10"), ("0.2.0", "0.2.0"),
])
def test_public_release_normalizes_to_its_python_version(declared, normalized):
    assert testpypi.public_package_version(declared) == normalized


@pytest.mark.parametrize("declared", ["0.2.0-rc.1+ci.7", "0.2.0-dev.1", "0.2.0rc1", "0.02.0", "0.2.0-rc.01"])
def test_candidate_refuses_nonpublic_version_declarations(candidate, declared):
    directory, root, originals = candidate
    project = root / "pyproject.toml"
    project.write_text(project.read_text().replace("0.10.0-rc.1", declared))
    with pytest.raises(ValueError, match="public-version:"):
        testpypi.write_candidate(directory, SOURCE, originals, root)
    assert not (directory / "candidate.json").exists()


def test_rejects_lock_version_that_disagrees_with_source_declaration(candidate):
    directory, root, originals = candidate
    project = root / "pyproject.toml"
    project.write_text(project.read_text().replace("0.10.0-rc.1", "0.10.0-rc.2"))
    with pytest.raises(ValueError, match="wheel-version: expected project version 0.10.0rc2, found 0.10.0rc1"):
        testpypi.write_candidate(directory, SOURCE, originals, root)
    assert not (directory / "candidate.json").exists()


def test_publish_rejects_retained_wheels_after_project_and_lock_advance(candidate, tmp_path):
    directory, root, originals = candidate
    testpypi.write_candidate(directory, SOURCE, originals, root)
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
        testpypi.verify_candidate(directory, SOURCE, recovered, root)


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
        testpypi.write_candidate(directory, SOURCE, originals, root)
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
        testpypi.wheel_inventory(directory / "dist", originals, 1, root)


def test_duplicate_archive_members_are_rejected(candidate):
    directory, root, originals = candidate
    path = next((directory / "dist").glob("*-win_amd64.whl"))
    with pytest.warns(UserWarning, match="Duplicate name"), ZipFile(path, "a") as archive:
        archive.writestr("continuous_assurance/_bin/opa.exe", b"extra")
    originals["wheels"]["Windows-x86_64"]["sha256"] = wheel_artifacts.digest(path)
    with pytest.raises(ValueError, match="wheel-archive"):
        testpypi.wheel_inventory(directory / "dist", originals, 1, root)


@pytest.mark.parametrize("fault", ["wheel-bytes", "hash", "artifact-id", "revision", "attempt", "qualification"])
def test_retained_candidate_must_match_its_bytes_and_source(candidate, fault):
    directory, root, originals = candidate
    testpypi.write_candidate(directory, SOURCE, originals, root)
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
        testpypi.verify_candidate(directory, testpypi.source_identity("a" * 40, 123, 1), originals, root)


def successful_run():
    return {"id": 123, "run_attempt": 1, "path": testpypi.WORKFLOW,
            "event": "workflow_dispatch", "head_branch": "main", "status": "completed",
            "conclusion": "success", "head_sha": "a" * 40,
            "repository": {"full_name": testpypi.REPOSITORY}}


def main_comparison(status="ahead"):
    return {"status": status, "base_commit": {"sha": "a" * 40},
            "merge_base_commit": {"sha": "a" * 40}}


@pytest.mark.parametrize(("field", "value"), [
    ("id", 456), ("run_attempt", 2), ("path", ".github/workflows/platform-wheels.yml"),
    ("event", "pull_request"), ("head_branch", "feature"), ("status", "in_progress"),
    ("conclusion", "failure"), ("conclusion", "cancelled"),
    ("repository", {"full_name": "example/continuous-assurance"}),
])
def test_requires_successful_main_workflow_attempt(field, value):
    run = successful_run()
    assert testpypi.check_run(run, 123, 1, main_comparison()) == testpypi.source_identity("a" * 40, 123, 1)
    run[field] = value
    with pytest.raises(ValueError, match="build-run"):
        testpypi.check_run(run, 123, 1, main_comparison())


@pytest.mark.parametrize("status", ["identical", "ahead"])
def test_build_commit_must_be_the_publishing_main_revision_or_its_ancestor(status):
    assert testpypi.check_run(successful_run(), 123, 1, main_comparison(status)) == SOURCE


@pytest.mark.parametrize("comparison", [
    main_comparison("behind"), main_comparison("diverged"), {},
    {**main_comparison(), "base_commit": {"sha": "b" * 40}},
    {**main_comparison(), "merge_base_commit": {"sha": "b" * 40}},
])
def test_main_branch_name_cannot_replace_build_commit_ancestry(comparison):
    with pytest.raises(ValueError, match="build-main-history"):
        testpypi.check_run(successful_run(), 123, 1, comparison)


@pytest.mark.parametrize(("revision", "run_id", "attempt"), [("main", 1, 1), ("a" * 40, 0, 1), ("a" * 40, 1, 0)])
def test_source_identity_is_bounded(revision, run_id, attempt):
    with pytest.raises(ValueError, match="source-identity"):
        testpypi.source_identity(revision, run_id, attempt)


def published(record, count):
    return {"urls": [{"filename": item["filename"], "digests": {"sha256": item["sha256"]}, "yanked": False}
                     for item in record["expected_artifacts"][:count]]}


@pytest.mark.parametrize("count", [0, 2, 5])
def test_upload_selection_keeps_reviewed_bytes_and_omits_matching_files(candidate, tmp_path, count):
    directory, root, originals = candidate
    record = testpypi.write_candidate(directory, SOURCE, originals, root)
    output = tmp_path / "upload"
    selected = testpypi.prepare_upload(directory, record, published(record, count), output)
    assert len(selected) == 5 - count
    assert {path.name for path in output.iterdir()} == set(selected)
    for name in selected:
        assert (output / name).read_bytes() == (directory / "dist" / name).read_bytes()
    with pytest.raises(FileExistsError):
        testpypi.prepare_upload(directory, record, published(record, count), output)


@pytest.mark.parametrize("fault", ["hash", "unexpected", "yanked", "duplicate"])
def test_existing_release_conflicts_prevent_any_upload_selection(candidate, tmp_path, fault):
    directory, root, originals = candidate
    record = testpypi.write_candidate(directory, SOURCE, originals, root)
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
    with pytest.raises(ValueError, match="published-conflict"):
        testpypi.prepare_upload(directory, record, state, output)
    assert not output.exists()


@pytest.mark.parametrize("status", [404, 403, 500, None])
def test_only_index_404_means_no_existing_release(monkeypatch, status):
    def fail(url, timeout):
        assert url == "https://test.pypi.org/pypi/continuous-assurance/0.10.0rc1/json"
        assert timeout == 30
        raise HTTPError(url, status, "failed", {}, None) if status else URLError("offline")
    monkeypatch.setattr(testpypi, "urlopen", fail)
    if status == 404:
        assert testpypi.published_release("0.10.0rc1") == {"urls": []}
    else:
        with pytest.raises(OSError):
            testpypi.published_release("0.10.0rc1")


@pytest.mark.parametrize("existing", [0, 5])
def test_cli_records_candidate_and_prepares_only_missing_files(candidate, tmp_path, monkeypatch, existing):
    directory, root, originals = candidate
    output = tmp_path / "github-output"
    report = tmp_path / "github-summary"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(report))
    common = ["--originals", str(tmp_path / "originals.json"), "--candidate", str(directory), "--run-id", "123", "--attempt", "1"]
    assert testpypi.main(["inventory", *common, "--revision", "a" * 40], root=root) == 0
    record = json.loads((directory / "candidate.json").read_text())
    run = tmp_path / "run.json"
    run.write_text(json.dumps(successful_run()))
    comparison = tmp_path / "comparison.json"
    comparison.write_text(json.dumps(main_comparison()))
    monkeypatch.setattr(testpypi, "published_release", lambda _: published(record, existing))
    assert testpypi.main(["prepare", *common, "--run-metadata", str(run),
                          "--main-comparison", str(comparison),
                          "--output", str(tmp_path / "upload")], root=root) == 0
    assert output.read_text() == f"has-files={'true' if existing == 0 else 'false'}\n"
    assert len(list((tmp_path / "upload").iterdir())) == 5 - existing
    assert "testpypi-candidate-123-1" in report.read_text()


def test_cli_failure_has_no_publish_output(candidate, tmp_path, monkeypatch, capsys):
    directory, root, originals = candidate
    output = tmp_path / "github-output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    run = tmp_path / "run.json"
    run.write_text(json.dumps({**successful_run(), "conclusion": "failure"}))
    comparison = tmp_path / "comparison.json"
    comparison.write_text(json.dumps(main_comparison()))
    assert testpypi.main(["prepare", "--originals", str(tmp_path / "originals.json"), "--candidate", str(directory), "--run-id", "123", "--attempt", "1",
                          "--main-comparison", str(comparison),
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
    assert testpypi.write_candidate(directory, SOURCE, originals, root)["wheels"][target] == wheel
    shutil.copyfile(copy / wheel["filename"], candidate_wheel)
    with pytest.raises(ValueError, match="builder-digest"):
        testpypi.verify_candidate(directory, SOURCE, originals, root)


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
        testpypi.write_candidate(directory, SOURCE, originals, root)
    assert not (directory / "candidate.json").exists()


def test_builder_job_outputs_and_run_listing_recover_the_same_immutable_ids(candidate, tmp_path, monkeypatch, capsys):
    directory, root, originals = candidate
    outputs = {}
    for target, wheel in originals["wheels"].items():
        wheel_artifacts.main(["name", target, "1", str(tmp_path / "builders" / target)], root=root)
        name = capsys.readouterr().out.strip()
        outputs[target] = json.dumps({"name": name, "id": wheel["artifact_id"]})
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
