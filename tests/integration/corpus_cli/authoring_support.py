"""Provide committed inputs and CLI invocation helpers for authoring API and command tests."""

import os
import subprocess
import sys
import shutil

import pytest

from tests.toolchain_test_support import copy_toolchain


@pytest.fixture
def make_repository(tmp_path):
    def create(name, files):
        root = tmp_path / name
        root.mkdir()

        def git(*args):
            return (
                subprocess.check_output(
                    ["git", "-C", str(root), "-c", "commit.gpgsign=false", *args],
                    stderr=subprocess.PIPE,
                )
                .decode()
                .strip()
            )

        git("init", "-b", "main")
        git("config", "user.name", "Authoring Test")
        git("config", "user.email", "authoring@example.invalid")
        for path, content in files.items():
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(
                content.encode() if isinstance(content, str) else content
            )
        git("add", ".")
        git("commit", "-m", "Fixture")
        return root, git

    return create


@pytest.fixture
def authoring_inputs(make_repository, tooling_root, tmp_path):
    examples = (
        tooling_root / "contracts/continuous-assurance/examples/corpus/semantic-areas"
    )
    assets = {}
    documents = {}
    for area in ("domain", "architecture"):
        area_root = examples / area
        for path in area_root.rglob("*"):
            if path.is_file():
                assets[
                    f"modelers/compact/semantic-areas/{area}/{path.relative_to(area_root).as_posix()}"
                ] = path.read_bytes()
        placements = {
            "subsystem-record.template.md": "architecture/subsystem/queue.md",
            "decision-record.template.md": "architecture/decision/queue-capacity.md",
            "lifecycle.template.md": "domain/lifecycle/work-retry.md",
        }
        for path in (area_root / "representation-profile").glob("*.template.md"):
            documents[placements[path.name]] = (examples.parent / "model" / placements[path.name]).read_bytes()
    for name in ("corpus-context.yaml", "source.yaml", "source-references.yaml"):
        documents[name] = (examples.parent / name).read_bytes()
    assets["modelers/compact/semantic-areas/example-fields.profile.md"] = (examples / "example-fields.profile.md").read_bytes()
    assets["modelers/compact/modeler.yaml"] = "schema: https://hirendra-rathor.github.io/continuous-assurance/schema/modeler\nid: compact\nrevision: 1\n"
    # A tool repository is not automatically selected as corpus Markdown.
    assets["development-notes.md"] = "This is not a corpus document.\n"
    corpus, corpus_git = make_repository("corpus", documents)
    resources = tmp_path / "tooling"
    copy_toolchain(tooling_root, resources)
    schemas = "contracts/continuous-assurance/schemas"
    shutil.copytree(tooling_root / schemas, resources / schemas)
    for path, content in assets.items():
        target = resources / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content.encode() if isinstance(content, str) else content)
    return corpus, corpus_git, resources


def command(root, *args, cwd=None, resources=None):
    env = os.environ.copy()
    if resources:
        env["PYTHONPATH"] = os.pathsep.join((str(resources / "src"), str(resources)))
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "continuous_assurance",
            "check",
            "--corpus-root",
            str(root),
            *args,
        ],
        text=True,
        capture_output=True,
        cwd=cwd,
        env=env,
        timeout=30,
    )


def area_options(resources):
    return ["--area-root", str(resources / "modelers/compact/semantic-areas")]
