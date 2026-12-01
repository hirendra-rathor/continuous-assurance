"""End-to-end tests of the public authoring command on clean and dirty Git checkouts.

Subprocesses use copied runtime resources and report the revision and scope read.
"""

import json

from continuous_assurance.contract_validation.schemas import validate_payload
from continuous_assurance.diagnostics import canonical_json
from tests.integration.corpus_cli.authoring_support import (
    area_options, authoring_inputs, command, make_repository,
)


def test_dirty_corpus_cli_rejects_without_changing_files(authoring_inputs):
    root, git, resources = authoring_inputs
    (root / "draft.md").write_text("Untracked.\n")
    before = git("status", "--porcelain")
    result = command(root, *area_options(resources), "--format", "json", resources=resources)
    assert result.returncode == 2
    assert result.stdout == ""
    assert "corpus.source-changed" in result.stderr
    assert git("status", "--porcelain") == before


def test_corpus_cli_is_repeatable_and_reads_one_commit(
    authoring_inputs, tooling_root, tmp_path
):
    root, git, resources = authoring_inputs
    revision = git("rev-parse", "HEAD")
    before = git("status", "--porcelain")
    result = command(
        root, *area_options(resources), "--format", "json", resources=resources, cwd=tmp_path
    )
    assert result.returncode == 0, result.stdout + result.stderr
    report = json.loads(result.stdout)
    assert validate_payload(tooling_root, "validation-result", report) == []
    assert report["inputs"]["repositories"] == [
        {"id": "repo:corpus", "revision": revision},
        {"id": "repo:modeler", "source": "local-files"},
        {"id": "repo:semantic-areas", "source": "local-files"},
        {"id": "repo:tooling", "source": "local-files"},
    ]
    assert report["inputs"]["systems"] == [
        {"repository": "repo:corpus", "path": "corpus-context.yaml"}
    ]
    assert len(report["scope"]["files"]) == 3
    assert report["scope"]["perspectives"] == [
        "queue-system:architecture",
        "queue-system:domain",
    ]
    assert (
        report["coverage"] == "partial"
        and report["outcome"] == "incomplete"
        and report["phases"] == []
    )
    assert report["diagnostics"] == []
    assert (
        result.stdout
        == canonical_json(report)
        == command(
            root, *area_options(resources), "--format", "json", resources=resources
        ).stdout
    )
    assert git("status", "--porcelain") == before
    text = command(root, *area_options(resources), resources=resources)
    assert (
        revision in text.stdout
        and "Semantic Area policies, compilation, and graph checks were not run"
        in text.stdout
    )
