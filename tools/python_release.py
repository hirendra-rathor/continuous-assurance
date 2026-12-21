"""Check retained native wheels and select files for publication to a package index.

Validation is fail-fast: no inventory or upload selection is written until all
wheel, provenance, and existing-release checks pass. This tool never uploads.
"""

import argparse
from email.parser import BytesParser
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tomllib
from urllib.error import HTTPError
from urllib.request import urlopen
from zipfile import BadZipFile, ZipFile

from packaging.tags import parse_tag
from packaging.utils import canonicalize_name, parse_wheel_filename
from packaging.version import Version

from . import wheel_artifacts


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ".github/workflows/release-python-package.yml"
REPOSITORY = "hirendra-rathor/continuous-assurance"
INDEX_HOSTS = {"testpypi": "test.pypi.org", "pypi": "pypi.org"}
SEMVER_NUMBER = r"(?:0|[1-9][0-9]*)"
PUBLIC_RELEASE = re.compile(rf"{SEMVER_NUMBER}\.{SEMVER_NUMBER}\.{SEMVER_NUMBER}(?:-(?:alpha|beta|rc|RC)\.{SEMVER_NUMBER})?")


def public_package_version(declaration):
    """Return the Python version for a public SemVer release declaration."""
    if not isinstance(declaration, str) or not PUBLIC_RELEASE.fullmatch(declaration):
        raise ValueError("public-version: use MAJOR.MINOR.PATCH with an optional -alpha.N, -beta.N, or -rc.N suffix.")
    return str(Version(declaration))


def wheel_inventory(directory, originals, attempt, root=ROOT):
    """Require one wheel per declared OPA target, all at the project version."""
    project = tomllib.loads((root / "pyproject.toml").read_text())["project"]
    release = json.loads((root / "distribution/opa/release.json").read_text())
    version = public_package_version(project["version"])
    wheels = wheel_artifacts.verify_download(directory, originals, attempt, root)
    inventory = []
    for target_name, original in sorted(wheels.items(), key=lambda item: item[1]["filename"]):
        if original["version"] != version:
            raise ValueError(f"wheel-version: expected project version {version}, found {original['version']}")
        path = directory / original["filename"]
        _, _, _, tags = parse_wheel_filename(path.name)
        info = f"continuous_assurance-{version}.dist-info/"
        with ZipFile(path) as archive:
            names = archive.namelist()
            if len(names) != len(set(names)) or archive.testzip() is not None:
                raise ValueError(f"wheel-archive: duplicate or corrupt member in {path.name}")
            if {name for name in names if name.endswith(".dist-info/METADATA")} != {info + "METADATA"}:
                raise ValueError(f"wheel-metadata: unexpected distribution metadata in {path.name}")
            metadata = BytesParser().parsebytes(archive.read(info + "METADATA"))
            wheel = BytesParser().parsebytes(archive.read(info + "WHEEL"))
            recorded_tags = set().union(*(parse_tag(tag) for tag in wheel.get_all("Tag", [])))
            if (
                canonicalize_name(metadata.get("Name", "")) != project["name"]
                or metadata.get("Version") != version
                or wheel.get("Root-Is-Purelib") != "false"
                or recorded_tags != tags
            ):
                raise ValueError(f"wheel-metadata: name, version, or tags disagree in {path.name}")
            target = release["targets"][target_name]
            member = "continuous_assurance/_bin/" + target.get("executable", "opa")
            if member not in names or hashlib.sha256(archive.read(member)).hexdigest() != target["sha256"]:
                raise ValueError(f"wheel-opa: bundled binary does not match target in {path.name}")
        inventory.append({"filename": path.name, "sha256": original["sha256"]})
    return {"package": project["name"], "version": version, "expected_artifacts": inventory}


def source_identity(revision, run_id, attempt):
    if not re.fullmatch(r"[0-9a-f]{40}", revision) or run_id < 1 or attempt < 1:
        raise ValueError("source-identity: require a commit SHA and positive run/attempt numbers")
    return {"repository": REPOSITORY, "workflow": WORKFLOW, "ref": "refs/heads/main",
            "revision": revision, "run_id": run_id, "run_attempt": attempt}


def check_run(run, run_id, attempt, main_comparison, job_pages):
    """A failed upload can follow a fully verified candidate in the same run."""
    expected = {
        "id": run_id, "run_attempt": attempt,
        "event": "workflow_dispatch", "head_branch": "main",
        "status": "completed",
    }
    if (
        any(run.get(key) != value for key, value in expected.items())
        or run.get("path") not in {WORKFLOW, WORKFLOW + "@main", WORKFLOW + "@refs/heads/main"}
        or run.get("repository", {}).get("full_name") != REPOSITORY
    ):
        raise ValueError("build-run: require a completed manual main run of this workflow and attempt")
    source = source_identity(run["head_sha"], run_id, attempt)
    candidates = [job for page in job_pages for job in page["jobs"]
                  if job["name"] == "Check and retain the complete candidate"]
    if len(candidates) != 1 or any(candidates[0].get(key) != value for key, value in {
        "run_id": run_id, "head_sha": source["revision"], "status": "completed", "conclusion": "success",
    }.items()):
        raise ValueError("candidate-job: require one successful candidate job in the selected attempt")
    if (
        main_comparison.get("status") not in {"identical", "ahead"}
        or main_comparison.get("base_commit", {}).get("sha") != source["revision"]
        or main_comparison.get("merge_base_commit", {}).get("sha") != source["revision"]
    ):
        raise ValueError("build-main-history: build commit must belong to the publishing main revision's history")
    return source


def candidate_record(candidate, source, originals, root=ROOT):
    inventory = wheel_inventory(candidate / "dist", originals, source["run_attempt"], root)
    return {**inventory, "source": dict(source), "wheels": dict(sorted(originals["wheels"].items()))}


def qualification_inventory(record):
    # Filenames are generated from the checked version and platform declarations.
    lines = ["expected_artifacts:"]
    for artifact in record["expected_artifacts"]:
        lines.extend([f"  - filename: {artifact['filename']}", f"    sha256: {artifact['sha256']}"])
    return "\n".join(lines) + "\n"


def write_candidate(candidate, source, originals, root=ROOT):
    record = candidate_record(candidate, source, originals, root)
    (candidate / "candidate.json").write_text(json.dumps(record, indent=2) + "\n")
    (candidate / "expected-artifacts.yaml").write_text(qualification_inventory(record))
    return record


def verify_candidate(candidate, source, originals, root=ROOT):
    record = candidate_record(candidate, source, originals, root)
    if json.loads((candidate / "candidate.json").read_text()) != record:
        raise ValueError("candidate-mismatch: retained hashes or build identity disagree")
    if (candidate / "expected-artifacts.yaml").read_text() != qualification_inventory(record):
        raise ValueError("candidate-mismatch: qualification inventory disagrees")
    return record


def published_release(version, *, index):
    url = f"https://{INDEX_HOSTS[index]}/pypi/continuous-assurance/{version}/json"
    try:
        with urlopen(url, timeout=30) as response:
            return json.load(response)
    except HTTPError as exc:
        if exc.code == 404:
            return {"urls": []}
        raise


def missing_artifacts(record, published, *, index):
    """Allow retries only when every existing file has the reviewed digest."""
    expected = {item["filename"]: item["sha256"] for item in record["expected_artifacts"]}
    seen = set()
    for item in published["urls"]:
        filename = item["filename"]
        if (
            filename in seen or filename not in expected
            or item["digests"]["sha256"] != expected[filename] or item.get("yanked", False)
        ):
            raise ValueError(f"published-conflict: {index} file differs, is unexpected, duplicated or yanked: {filename}")
        seen.add(filename)
    return sorted(set(expected) - seen)


def prepare_upload(candidate, record, published, output, *, index):
    missing = missing_artifacts(record, published, index=index)
    output.mkdir()  # A fresh directory prevents stale upload files from surviving.
    for filename in missing:
        shutil.copyfile(candidate / "dist" / filename, output / filename)
    return missing


def summary(record, missing=None, *, index="testpypi", verified_testpypi=False):
    source = record["source"]
    lines = [
        f"## Release candidate for {record['package']} {record['version']}", "",
        f"Source revision: `{source['revision']}`.",
        f"Build: https://github.com/{source['repository']}/actions/runs/{source['run_id']}/attempts/{source['run_attempt']}.",
        f"Candidate artifact: `python-release-candidate-{source['run_id']}-{source['run_attempt']}`.", "",
        f"To reuse these wheels, enter `{source['run_id']}/{source['run_attempt']}` in the optional build field.", "",
        "| Filename | SHA-256 |", "| --- | --- |",
    ]
    lines.extend(f"| `{item['filename']}` | `{item['sha256']}` |" for item in record["expected_artifacts"])
    lines.extend(["", "Download the candidate artifact for wheels, candidate.json, and expected-artifacts.yaml."])
    if missing is not None:
        total = len(record["expected_artifacts"])
        lines.extend(["", f"**Destination** `{index}` already has {total - len(missing)} of the {total} verified wheels."])
        if verified_testpypi:
            lines.append("All reviewed filenames and SHA-256 hashes matched the release on TestPyPI.")
        if missing:
            lines.extend(["", "Wheels to upload", ""])
            lines.extend(f"- `{filename}`" for filename in missing)
    return "\n".join(lines) + "\n"


def main(argv=None, *, root=ROOT):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("operation", choices=["inventory", "prepare"])
    parser.add_argument("--originals", type=Path, required=True, help="Builder inventory from the selected run and attempt")
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--run-id", type=int, required=True)
    parser.add_argument("--attempt", type=int, required=True)
    parser.add_argument("--index", choices=INDEX_HOSTS, default="testpypi", help="Index to publish to")
    parser.add_argument("--verify-testpypi", action="store_true",
                        help="Require the complete reviewed release on TestPyPI before publishing to PyPI")
    parser.add_argument("--revision")
    parser.add_argument("--run-metadata", type=Path)
    parser.add_argument("--jobs", type=Path)
    parser.add_argument("--main-comparison", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    if args.verify_testpypi and (args.operation != "prepare" or args.index != "pypi"):
        parser.error("--verify-testpypi applies only to prepare --index pypi")
    try:
        originals = json.loads(args.originals.read_text(encoding="utf-8"))
        missing = None
        if args.operation == "inventory":
            if not args.revision:
                parser.error("inventory requires --revision")
            source = source_identity(args.revision, args.run_id, args.attempt)
            record = write_candidate(args.candidate, source, originals, root)
        else:
            retained = (args.run_metadata, args.main_comparison, args.jobs)
            if not args.output:
                parser.error("prepare requires --output")
            if args.revision and not any(retained) and not args.verify_testpypi:
                # The workflow permits this path only after its own candidate job succeeds.
                source = source_identity(args.revision, args.run_id, args.attempt)
            elif not args.revision and all(retained):
                source = check_run(json.loads(args.run_metadata.read_text()), args.run_id, args.attempt,
                                   json.loads(args.main_comparison.read_text()), json.loads(args.jobs.read_text()))
            else:
                parser.error("prepare requires either the current --revision or a retained run, comparison and jobs")
            record = verify_candidate(args.candidate, source, originals, root)
            if args.verify_testpypi:
                staged = published_release(record["version"], index="testpypi")
                unstaged = missing_artifacts(record, staged, index="testpypi")
                if unstaged:
                    raise ValueError(f"staging-incomplete: TestPyPI is missing {', '.join(unstaged)}")
            published = published_release(record["version"], index=args.index)
            missing = prepare_upload(args.candidate, record, published, args.output, index=args.index)
            if output_path := os.environ.get("GITHUB_OUTPUT"):
                with open(output_path, "a") as stream:
                    stream.write(f"has-files={'true' if missing else 'false'}\n")
        report = summary(record, missing, index=args.index, verified_testpypi=args.verify_testpypi)
        print(report)
        if summary_path := os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(summary_path, "a") as stream:
                stream.write(report)
    except (ValueError, OSError, KeyError, TypeError, BadZipFile) as exc:
        print(f"Package release {args.operation} failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
