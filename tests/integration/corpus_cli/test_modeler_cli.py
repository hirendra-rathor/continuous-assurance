"""Verify CLI version reporting and corpus commands using installed modelers.

These integration cases use bounded areas and real shared policies; lower-level
resolver tests own package diagnostics and containment edge cases.
Report cases distinguish selected corpus inputs from local modeler resources.
Version cases read real distribution metadata in disposable directories while
substituting distribution discovery; no checkout or network supplies origin facts.
"""

from importlib.metadata import Distribution
import json
import os

import pytest

from continuous_assurance.cli import main, version
from continuous_assurance.repository_files import software_release
from tests.integration.snapshots.test_modeler_selection import packaged


@pytest.fixture
def installed_origin(tmp_path, monkeypatch):
    info = tmp_path / "continuous_assurance-0.10.0.dist-info"
    info.mkdir()
    (info / "METADATA").write_text("Name: continuous-assurance\nVersion: 0.10.0\n")
    (info / "RECORD").write_text(
        f"{info.name}/METADATA,,\n{info.name}/RECORD,,\n{info.name}/direct_url.json,,\n")
    monkeypatch.setattr(version, "distribution", lambda name: Distribution.at(info))
    return info / "direct_url.json"


def test_version_reports_installed_resources_without_a_workspace(
        validation_inputs, installed_origin, tmp_path, monkeypatch, capsys):
    inputs = validation_inputs
    packaged(inputs, revision=37)
    monkeypatch.chdir(tmp_path)
    assert main(["version"], tooling_root=inputs.tooling) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines == [
        f"Package: continuous-assurance {software_release()}",
        "Installation: Package (source not recorded)",
        "Semantic areas:",
        "  area:architecture: 0.2.1",
        "  area:domain: 0.2.1",
        "Corpus layout: 0.9.0",
        "Modeler: Compact modeler, revision 37",
    ]


@pytest.mark.parametrize("origin,expected", [
    ({"url": "https://github.com/example/ca.git", "vcs_info": {"vcs": "git", "commit_id": "a" * 40}},
     ["Installation: GitHub", "Source: https://github.com/example/ca.git", "Git commit: " + "a" * 40]),
    ({"url": "ssh://git@github.com/example/ca.git", "vcs_info": {"vcs": "git", "commit_id": "b" * 64}},
     ["Installation: GitHub", "Source: ssh://github.com/example/ca.git", "Git commit: " + "b" * 64]),
    ({"url": "https://github.com/example/ca.git", "vcs_info": {"vcs": "git", "requested_revision": "main"}},
     ["Installation: GitHub", "Source: https://github.com/example/ca.git"]),
    ({"url": "https://github.com/example/ca.git", "vcs_info": {"vcs": "git", "commit_id": ["bad"]}},
     ["Installation: GitHub", "Source: https://github.com/example/ca.git"]),
    ({"url": "https://github.com/example/ca.git", "vcs_info": {"vcs": "git", "commit_id": "main"}},
     ["Installation: GitHub", "Source: https://github.com/example/ca.git"]),
    ({"url": "file:///missing/source%20checkout", "dir_info": {}},
     ["Installation: Local directory", "Source: /missing/source checkout"]),
    ({"url": "file:///missing/source", "dir_info": {"editable": True}},
     ["Installation: Local directory (editable)", "Source: /missing/source"]),
    ({"url": "file:///tmp/ca%20release.whl", "archive_info": {}},
     ["Installation: Package (local archive)", "Source: /tmp/ca release.whl"]),
    ({"url": "https://user:secret@packages.example/ca.whl?token=secret#secret", "archive_info": {}},
     ["Installation: Package (URL)", "Source: https://packages.example/ca.whl"]),
    ({"url": "https://github.com.example/ca.git", "vcs_info": {"vcs": "git", "commit_id": "c" * 40}},
     ["Installation: Version control (git)", "Source: https://github.com.example/ca.git", "Git commit: " + "c" * 40]),
    ({"url": "file://localhost/missing/source%0A%1B", "dir_info": {}},
     ["Installation: Local directory", "Source: /missing/source\\u000a\\u001b"]),
])
def test_version_reports_recorded_installation_origin(validation_inputs, installed_origin, capsys, origin, expected):
    installed_origin.write_text(json.dumps(origin))
    packaged(validation_inputs, revision=37)
    assert main(["version"], tooling_root=validation_inputs.tooling) == 0
    output = capsys.readouterr()
    lines = output.out.splitlines()
    assert lines[0] == f"Package: continuous-assurance {software_release()}"
    assert lines[1:lines.index("Semantic areas:")] == expected
    assert lines[-1] == "Modeler: Compact modeler, revision 37"
    assert not output.err


@pytest.mark.parametrize("recorded", [
    "{", "[]", "null", "{}", '{"url": 1, "dir_info": {}}',
    '{"url": "file:///tmp/ca", "dir_info": []}',
    '{"url": "file:///tmp/ca", "dir_info": {}, "archive_info": {}}',
    '{"url": "https://example/ca", "dir_info": {}}',
    '{"url": "file:///tmp/ca", "dir_info": {"editable": "true"}}',
    '{"url": "https://example/ca", "vcs_info": {}}',
    '{"url": "relative/path", "archive_info": {}}',
    '{"url": "file:relative/path", "dir_info": {}}',
    '{"url": "https://[invalid/ca", "archive_info": {}}',
])
def test_version_preserves_resource_report_with_invalid_origin(validation_inputs, installed_origin, capsys, recorded):
    installed_origin.write_text(recorded)
    packaged(validation_inputs)
    assert main(["version"], tooling_root=validation_inputs.tooling) == 0
    output = capsys.readouterr()
    assert "Installation: Unknown (invalid direct URL metadata)\n" in output.out
    assert "Semantic areas:\n" in output.out
    assert "Modeler: Compact modeler, revision 1\n" in output.out
    assert not output.err


@pytest.mark.parametrize("failure", ["encoding", "directory", "permission"])
def test_version_preserves_report_when_origin_cannot_be_read(
        validation_inputs, installed_origin, capsys, failure):
    if failure == "encoding":
        installed_origin.write_bytes(b"\xff")
    elif failure == "directory":
        installed_origin.mkdir()
    else:
        if os.geteuid() == 0:
            pytest.skip("Root can read files despite their permission bits")
        installed_origin.write_text(json.dumps({
            "url": "https://github.com/example/ca.git",
            "vcs_info": {"vcs": "git", "commit_id": "a" * 40},
        }))
        installed_origin.chmod(0)
    try:
        packaged(validation_inputs)
        assert main(["version"], tooling_root=validation_inputs.tooling) == 0
        output = capsys.readouterr()
        assert "Installation: Unknown (installation metadata unreadable)\n" in output.out
        assert "Semantic areas:\n" in output.out
        assert "Modeler: Compact modeler, revision 1\n" in output.out
        assert not output.err
    finally:
        if failure == "permission":
            installed_origin.chmod(0o600)


@pytest.mark.parametrize("manifest", ["missing", "invalid-encoding"])
def test_version_reports_unknown_when_absence_of_origin_cannot_be_verified(installed_origin, manifest):
    record = installed_origin.parent / "RECORD"
    if manifest == "missing":
        record.unlink()
    else:
        record.write_bytes(b"\xff")
    assert version.installation_source() == ["Installation: Unknown (installation metadata unreadable)"]


def test_help_distinguishes_detailed_version_command_from_short_flag(validation_inputs, capsys):
    with pytest.raises(SystemExit) as stopped:
        main(["--help"], tooling_root=validation_inputs.tooling)
    assert stopped.value.code == 0
    output = " ".join(capsys.readouterr().out.split())
    assert "Show versions and installation source" in output
    assert "Show only the package version" in output
    assert "For installation details: ca version" in output


def test_version_reports_missing_resources_and_preserves_short_flag(validation_inputs, capsys):
    (validation_inputs.tooling / "modelers/compact/modeler.yaml").unlink()
    assert main(["version"], tooling_root=validation_inputs.tooling) == 2
    assert "Version resources unavailable:" in capsys.readouterr().err
    with pytest.raises(SystemExit) as stopped:
        main(["--version"], tooling_root=validation_inputs.tooling)
    assert stopped.value.code == 0
    assert capsys.readouterr().out == software_release() + "\n"


@pytest.mark.parametrize("command", ["check", "validate", "validate-model"])
def test_commands_use_the_named_package_from_its_selected_root(validation_inputs, tmp_path, capsys, command):
    inputs = validation_inputs
    package = packaged(inputs)
    installed = tmp_path / "installed-compact"
    package.rename(installed)
    arguments = [command, "--corpus-root", str(inputs.corpus), "--context", "corpus-context.yaml",
                 "--modeler-root", str(installed), "--format", "json"]
    assert main(arguments, tooling_root=inputs.tooling) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["outcome"] == ("incomplete" if command == "check" else "pass")
    assert report["diagnostics"] == []
    assert report["inputs"]["modeler"]["id"] == "compact"
    assert report["inputs"]["modeler"]["revision"] == 1
    manifest = installed / "modeler.yaml"
    manifest.write_text(manifest.read_text().replace("revision: 1", "revision: 2"))
    assert main(arguments, tooling_root=inputs.tooling) == 1
    rejected = json.loads(capsys.readouterr().out)
    assert "corpus.modeler-mismatch" in {item["code"] for item in rejected["diagnostics"]}




@pytest.mark.parametrize("command", ["validate", "validate-model"])
def test_reports_distinguish_modeler_resources_from_corpus_inputs(validation_inputs, capsys, command):
    inputs = validation_inputs
    packaged(inputs)
    arguments = [command, "--corpus-root", str(inputs.corpus), "--context", "corpus-context.yaml"]
    assert main([*arguments, "--format", "json"], tooling_root=inputs.tooling) == 0
    output = capsys.readouterr()
    assert output.err == ""
    report = json.loads(output.out)
    assert report["inputs"]["modeler"]["manifest"] == {"repository": "repo:modeler", "path": "modeler.yaml"}
    assert {"id": "repo:modeler", "source": "local-files"} in report["inputs"]["repositories"]

    assert main(arguments, tooling_root=inputs.tooling) == 0
    output = capsys.readouterr()
    assert output.err == ""
    assert "\n  repo:modeler\n" not in output.out
    assert "Tooling, schemas, modeler and Semantic Areas: current local files" in output.out
    if command == "validate":
        revision = inputs.git("rev-parse", "HEAD")
        assert {"id": "repo:corpus", "revision": revision} in report["inputs"]["repositories"]
        assert f"\n  repo:corpus {revision}\n" in output.out
        assert "Selected corpus filesystem inputs" not in output.out
    else:
        assert {"id": "repo:corpus", "source": "local-files"} in report["inputs"]["repositories"]
        assert "\n  repo:corpus\n" in output.out
        assert "Selected corpus commits" not in output.out
