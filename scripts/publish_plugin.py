"""Publish the retained skills-only ZIP after verifying its build, tag and release asset."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from scripts.build_plugin import MANIFEST, NAME, PLUGIN


def github_bytes(endpoint, *options):
    return subprocess.check_output(["gh", "api", f"repos/{{owner}}/{{repo}}/{endpoint}", *options])


def github_api(endpoint, *options):
    response = github_bytes(endpoint, *options)
    return json.loads(response) if response.strip() else None  # Asset deletion returns HTTP 204.


def reviewed_revision(repository, run_id, attempt, main_revision):
    if not all(re.fullmatch(r"[1-9][0-9]*", value) for value in (run_id, attempt)):
        raise ValueError("Supply the run ID and attempt from the reviewed build.")
    run = github_api(f"actions/runs/{run_id}/attempts/{attempt}")
    expected = {
        "id": int(run_id), "run_attempt": int(attempt),
        "display_title": "Skills-only plugin build", "event": "workflow_dispatch", "head_branch": "main",
        "status": "completed", "conclusion": "success",
    }
    revision = run["head_sha"]
    # GitHub may qualify the workflow path with @main in run-attempt responses.
    workflow = run["path"].partition("@")[0]
    if (any(run.get(key) != value for key, value in expected.items())
            or workflow != ".github/workflows/release-skills-plugin.yml"
            or run["repository"]["full_name"] != repository or not re.fullmatch(r"[0-9a-f]{40}", revision)):
        raise ValueError("Select a successful main build attempt from the skills-only plugin workflow.")
    if subprocess.run(["git", "merge-base", "--is-ancestor", revision, main_revision]).returncode:
        raise ValueError("The reviewed build commit must belong to the publishing main branch's history.")
    return revision


def verified_artifact_id(run_id, attempt):
    """Resolve the upload from the attempt's job history because GitHub lists artifacts by run."""
    jobs = github_api(f"actions/runs/{run_id}/attempts/{attempt}/jobs")["jobs"]
    artifact_ids = []
    for job in jobs:
        if job["name"] != "build" or job["run_attempt"] != int(attempt) or job["conclusion"] != "success":
            continue
        for step in job["steps"]:
            match = re.fullmatch(r"Verify plugin artifact ([1-9][0-9]*)", step["name"])
            if match and step["conclusion"] == "success":
                artifact_ids.append(int(match[1]))
    if len(artifact_ids) != 1:
        raise ValueError("Expected one verified plugin artifact for this build attempt. Build and review a new ZIP.")
    return artifact_ids[0]


def download_reviewed_zip(run_id, attempt, revision, archive, digest):
    """Stop at the first mismatch before making any changes to a release."""
    artifact_id = verified_artifact_id(run_id, attempt)
    endpoint = f"actions/artifacts/{artifact_id}"
    artifact = github_api(endpoint)
    run = artifact.get("workflow_run") or {}
    expected = {"id": artifact_id, "name": archive.name, "digest": f"sha256:{digest}", "expired": False}
    if (run.get("id") != int(run_id) or run.get("head_sha") != revision
            or any(artifact.get(key) != value for key, value in expected.items())):
        raise ValueError("Expected an unexpired artifact matching the reviewed build, filename and SHA-256.")

    # gh run download extracts ZIPs. Keep the original bytes for the release asset.
    data = github_bytes(f"{endpoint}/zip")
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("The downloaded plugin ZIP does not match the reviewed SHA-256.")
    archive.write_bytes(data)


def check_tag(tag, revision):
    """Return whether the remote tag exists, resolving annotated tags to their commits."""
    ref = f"refs/tags/{tag}"
    peeled = f"{ref}^{{}}"
    output = subprocess.check_output(["git", "ls-remote", "origin", ref, peeled], text=True)
    refs = {name: sha for sha, name in (line.split() for line in output.splitlines())}
    target = refs.get(peeled, refs.get(ref))
    if target is not None and target != revision:
        raise ValueError(f"Tag {tag} points to {target}. The reviewed build is {revision}.")
    return target is not None


def check_asset(release, archive, digest):
    assets = release["assets"]
    expected = {"name": archive.name, "state": "uploaded", "digest": f"sha256:{digest}"}
    if len(assets) != 1 or any(assets[0].get(key) != value for key, value in expected.items()):
        raise ValueError(f"Inspect the release assets. Expected only {archive.name} with SHA-256 {digest}.")


def empty_starter_id(assets, filename):
    """Identify the single empty placeholder GitHub can leave after an upload fails."""
    if len(assets) != 1:
        return None
    asset, = assets
    asset_id = asset.get("id")
    size = asset.get("size")
    if (asset.get("name") == filename and asset.get("state") == "starter"
            and type(size) is int and size == 0 and type(asset_id) is int and asset_id > 0):
        return asset_id
    return None


def check_workflow_files(revision):
    # A rerun retains the dispatch SHA. GitHub checks release writes against the live default branch.
    subprocess.run(["git", "fetch", "--quiet", "--no-tags", "origin", "refs/heads/main"], check=True)
    # A file present only on current main counts as a deletion in the release target.
    changes = subprocess.check_output(["git", "diff", "--name-only", "--no-renames", "--diff-filter=AMT",
                                       "FETCH_HEAD", revision, "--", ".github/workflows/"])
    if changes:
        raise ValueError("The Actions token cannot publish a commit that adds or modifies workflow files "
                         "relative to current main. "
                         "Build from current main and review the new run, attempt, and ZIP checksum before publishing.")


def installation_guide(revision):
    # A pending release must link to the guide as it existed in the reviewed commit.
    for guide in ("docs/user/install-standalone-plugin-by-tag.md", "docs/install-skills-plugin-release.md"):
        if subprocess.check_output(["git", "ls-tree", "--name-only", revision, "--", guide]):
            return guide
    readme = subprocess.check_output(["git", "show", f"{revision}:README.md"])
    if b"### Install from a Git tag" in readme.splitlines():
        return "README.md#install-from-a-git-tag"
    raise ValueError("The reviewed commit has no instructions for installing from a Git tag.")


def publish(archive, version, revision, digest, build_url, repository):
    tag = f"skills-plugin-v{version}"
    tagged = check_tag(tag, revision)
    # Listing releases includes drafts and distinguishes a missing release from a failed lookup.
    pages = github_api("releases?per_page=100", "--paginate", "--slurp")
    matches = [release for page in pages for release in page if release["tag_name"] == tag]
    if len(matches) > 1:
        raise ValueError(f"Inspect the multiple releases for {tag} before publishing.")
    release = matches[0] if matches else None
    if release is not None and not release["draft"]:
        check_asset(release, archive, digest)
        if not tagged:
            raise ValueError(f"The published release is missing its tag {tag}.")
        return release["html_url"]
    if release is None and os.environ["GITHUB_RUN_ATTEMPT"] != "1":
        raise ValueError(f"Release {tag} is absent and may have been withdrawn. "
                         "Start a fresh publish dispatch to authorize creating it.")

    guide = installation_guide(revision)
    notes = ("Design Proposal and Explore Design for Codex and Claude Code.\n\n"
             f"[Install from this tag](https://github.com/{repository}/blob/{tag}/{guide}).\n\n"
             f"[Reviewed build]({build_url}) at commit `{revision}`.\n\n"
             f"SHA-256 of `{archive.name}` is `{digest}`.")
    check_workflow_files(revision)
    if release is None:
        prerelease = "-" in version.partition("+")[0]
        release = github_api("releases", "--method", "POST", "-f", f"tag_name={tag}",
                             "-f", f"target_commitish={revision}", "-f", f"name=Continuous Assurance skills {version}",
                             "-f", f"body={notes}", "-F", "draft=true", "-F", f"prerelease={str(prerelease).lower()}")

    endpoint = f"releases/{release['id']}"

    def read_draft():
        current = github_api(endpoint)
        # GitHub uses target_commitish only while the release has no tag.
        if (not current["draft"] or current["tag_name"] != tag or current["body"] != notes
                or (not tagged and current["target_commitish"] != revision)):
            raise ValueError(f"Inspect the existing draft for {tag}. It does not identify this reviewed build.")
        return current

    release = read_draft()
    starter = empty_starter_id(release["assets"], archive.name)
    if starter is not None:
        github_api(f"releases/assets/{starter}", "--method", "DELETE")
        release = read_draft()
    if not release["assets"]:
        subprocess.run(["gh", "release", "upload", tag, str(archive)], check=True)
        release = read_draft()
    check_asset(release, archive, digest)

    # Create only a missing ref. A competing creation fails without moving anyone's tag.
    if not check_tag(tag, revision):
        github_api("git/refs", "--method", "POST", "-f", f"ref=refs/tags/{tag}", "-f", f"sha={revision}")
    published = github_api(endpoint, "--method", "PATCH", "-F", "draft=false", "-f", "make_latest=false")
    return published["html_url"]


def main():
    repository = os.environ["GH_REPO"]
    run_id = os.environ["CANDIDATE_RUN_ID"].strip()
    attempt = os.environ["CANDIDATE_ATTEMPT"].strip()
    digest = os.environ["ZIP_SHA256"].strip().lower()
    if not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("Supply the 64-digit SHA-256 of the reviewed plugin ZIP.")
    revision = reviewed_revision(repository, run_id, attempt, os.environ["GITHUB_SHA"])
    manifest = subprocess.check_output(["git", "show", f"{revision}:{(PLUGIN / MANIFEST).as_posix()}"])
    version = json.loads(manifest)["version"]
    build_url = f"https://github.com/{repository}/actions/runs/{run_id}/attempts/{attempt}"
    with TemporaryDirectory() as directory:
        archive = Path(directory) / f"{NAME}-plugin-{version}.zip"
        download_reviewed_zip(run_id, attempt, revision, archive, digest)
        url = publish(archive, version, revision, digest, build_url, repository)
    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a") as summary:
        print(f"[Continuous Assurance skills {version}]({url}) · [Reviewed build]({build_url})\n\n"
              f"`{archive.name}` · SHA-256 `{digest}`", file=summary)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        sys.exit(f"Plugin publication failed: {error}")
