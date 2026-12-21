"""Check tracked sources, package-output cleanup and OPA selection at the build boundary.

Unit cases use real temporary directories and a minimal setuptools command
substitute to isolate output ownership and source preservation. Git index cases
check staging and rejection before setuptools runs. The installed
wheel suite exercises the real build backend and seeds a retired module.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from types import ModuleType
from urllib.error import URLError

import pytest


@pytest.fixture
def backend(tmp_path, monkeypatch):
    meta = ModuleType("setuptools.build_meta")
    for hook in ("build_editable", "get_requires_for_build_editable", "prepare_metadata_for_build_editable",
                 "build_wheel", "build_sdist"):
        setattr(meta, hook, lambda *args: pytest.fail("setuptools ran before source validation"))
    package = ModuleType("setuptools")
    package.build_meta = meta
    command = ModuleType("setuptools.command.sdist")
    command.sdist = object
    monkeypatch.setitem(sys.modules, "setuptools", package)
    monkeypatch.setitem(sys.modules, command.__name__, command)
    spec = importlib.util.spec_from_file_location("isolated_package_backend", Path(__file__).parents[3] / "tools/package_backend.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    subprocess.run(["git", "init", "--quiet", str(tmp_path)], check=True)
    monkeypatch.chdir(tmp_path)
    return module


def test_git_staging_preserves_tracked_file_links_and_skips_local_deletions(backend, tmp_path):
    Path("guide.md").write_text("Tracked guide")
    Path("linked-guide.md").symlink_to("guide.md")
    Path("deleted.md").write_text("Removed working file")
    subprocess.run(["git", "add", "."], check=True)
    Path("deleted.md").unlink()
    Path("guide.md").write_text("Current working guide")
    Path("draft.md").write_text("Untracked draft")
    with backend.staged_sources():
        assert Path.cwd() != tmp_path
        assert {p.name for p in Path.cwd().iterdir()} == {"guide.md", "linked-guide.md"}
        assert Path("guide.md").read_text() == Path("linked-guide.md").read_text() == "Current working guide"
        assert not Path("linked-guide.md").is_symlink()
    assert Path.cwd() == tmp_path and Path("draft.md").exists()


@pytest.mark.parametrize("kind", ["directory-link", "broken-link", "directory", "fifo"])
@pytest.mark.parametrize("hook", ["build_wheel", "build_sdist"])
def test_git_build_rejects_existing_non_file_entries(backend, tmp_path, kind, hook):
    path = Path("tracked")
    if kind == "directory-link":
        Path("guides").mkdir()
        Path("guides/guide.md").write_text("Tracked guide")
        path.symlink_to("guides", target_is_directory=True)
    elif kind == "broken-link":
        path.symlink_to("missing")
    else:
        path.write_text("Originally a file")
    subprocess.run(["git", "add", "."], check=True)
    if kind in {"directory", "fifo"}:
        path.unlink()
        if kind == "directory":
            path.mkdir()
        else:
            os.mkfifo(path)
    with pytest.raises(ValueError, match="Distribution source is not a regular file: tracked"):
        getattr(backend, hook)(str(tmp_path / "dist"))
    assert Path.cwd() == tmp_path and not Path("dist").exists()


@pytest.mark.parametrize("setting", ["CA_OPA_ASSET_DIR", "OPA", "PATH"])
@pytest.mark.parametrize("fails", [False, True])
def test_wheel_resolves_external_opa_inputs_before_staging(backend, tmp_path, monkeypatch, setting, fails):
    for name in ("CA_OPA_ASSET_DIR", "OPA"):
        monkeypatch.delenv(name, raising=False)
    assets = tmp_path / "prepared assets"
    assets.mkdir()
    executable = assets / "opa"
    executable.write_text("#!/bin/sh\nexit 0\n")
    executable.chmod(0o755)
    if setting == "PATH":
        monkeypatch.setenv("PATH", "prepared assets" + os.pathsep + os.environ["PATH"])
    else:
        monkeypatch.setenv(setting, "prepared assets" if setting == "CA_OPA_ASSET_DIR" else "./prepared assets/opa")
    before = {name: os.environ.get(name) for name in ("CA_OPA_ASSET_DIR", "OPA")}

    def build(output, config, metadata):
        assert Path.cwd() != tmp_path and not Path("prepared assets").exists()
        key, expected = ("CA_OPA_ASSET_DIR", assets) if setting == "CA_OPA_ASSET_DIR" else ("OPA", executable)
        assert Path(os.environ[key]) == expected
        if fails:
            raise ValueError("build failed")
        return "example.whl"

    monkeypatch.setattr(backend.build_meta, "build_wheel", build)
    if fails:
        with pytest.raises(ValueError, match="build failed"):
            backend.build_wheel("dist")
    else:
        assert backend.build_wheel("dist") == "example.whl"
    assert Path.cwd() == tmp_path
    assert {name: os.environ.get(name) for name in before} == before


@pytest.fixture
def builder(tmp_path, monkeypatch):
    class CopyStep:
        def run(self):
            target = Path(self.build_lib) / "example"
            target.mkdir(parents=True, exist_ok=True)
            (target / "current.py").write_text("# Current module\n")
    for name in ("setuptools", "setuptools.command", "setuptools.command.build_py", "setuptools.command.install_lib"):
        module = ModuleType(name)
        if name.endswith("build_py"):
            module.build_py = CopyStep
        elif name.endswith("install_lib"):
            module.install_lib = object
        monkeypatch.setitem(sys.modules, name, module)
    spec = importlib.util.spec_from_file_location("isolated_package_build", Path(__file__).parents[3] / "tools/package_build.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    command = module.RuntimeResourcesBuild()
    command.build_lib = str(tmp_path / "build/lib")
    command.packages = ["example", "example.child", "continuous_assurance_resources"]
    command.get_package_dir = lambda name: str(tmp_path / "source" / name.replace(".", "/"))
    command.editable_mode = False
    return command


def test_repeated_build_removes_old_owned_files_and_preserves_unrelated_output(builder):
    output = Path(builder.build_lib)
    stale = output / "example/retired.py"
    stale.parent.mkdir(parents=True)
    stale.write_text("# Retired module\n")
    unrelated = output / "unrelated/data"
    unrelated.parent.mkdir()
    unrelated.write_text("Keep other command output")
    builder.run()
    assert not stale.exists()
    assert (output / "example/current.py").is_file()
    assert unrelated.read_text() == "Keep other command output"
    assert (output / "continuous_assurance_resources/__init__.py").is_file()


def test_build_unlinks_output_alias_without_removing_its_destination(builder, tmp_path):
    external = tmp_path / "external"
    external.mkdir()
    (external / "keep.py").write_text("Keep original bytes")
    output = Path(builder.build_lib)
    output.mkdir(parents=True)
    (output / "example").symlink_to(external, target_is_directory=True)
    builder.run()
    assert not (output / "example").is_symlink()
    assert (external / "keep.py").read_text() == "Keep original bytes"


def test_build_refuses_a_source_directory_before_cleaning_any_outputs(builder):
    output = Path(builder.build_lib)
    source = output / "example"
    source.mkdir(parents=True)
    retained = source / "keep.py"
    retained.write_text("Authored source")
    builder.get_package_dir = lambda name: str(source)
    with pytest.raises(ValueError, match="Build output overlaps package source"):
        builder.run()
    assert retained.read_text() == "Authored source"


@pytest.fixture
def opa_wheel(monkeypatch):
    # Setuptools is isolated in the build environment. Exercise the artifact
    # selection here, and leave wheel installation to the packaging journey.
    class WheelCommand:
        def run(self):
            self.write_wheelfile(self.wheelfile_base)

        def get_tag(self):
            return "py3", "none", "any"

        def write_wheelfile(self, base, **kwargs):
            self.written_tag = self.get_tag()

    command = ModuleType("setuptools.command.bdist_wheel")
    command.bdist_wheel = WheelCommand
    monkeypatch.setitem(sys.modules, command.__name__, command)
    spec = importlib.util.spec_from_file_location("isolated_opa_wheel", Path(__file__).parents[3] / "tools/opa_wheel.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_opa_build_rejects_unknown_platform(opa_wheel):
    with pytest.raises(ValueError, match="Unsupported OPA wheel target"):
        opa_wheel.select_target({"targets": {}}, "Other")


def test_opa_build_rejects_replaced_release_asset(opa_wheel, tmp_path, monkeypatch):
    monkeypatch.setenv("CA_OPA_ASSET_DIR", str(tmp_path))
    (tmp_path / "opa_asset").write_bytes(b"different upstream build")
    with pytest.raises(ValueError, match="SHA-256 mismatch for opa_asset"):
        opa_wheel.stage_asset(tmp_path / "output", {"version": "example"},
                             {"asset": "opa_asset", "sha256": "0" * 64})


@pytest.mark.parametrize("offline", ["1", "true", "yes", "on"])
def test_offline_opa_build_requires_verified_local_bytes(opa_wheel, tmp_path, monkeypatch, offline):
    monkeypatch.delenv("CA_OPA_ASSET_DIR", raising=False)
    monkeypatch.setenv("OPA", str(tmp_path / "missing"))
    monkeypatch.setenv("UV_OFFLINE", offline)
    monkeypatch.setattr(opa_wheel, "urlopen", lambda *args, **kwargs: pytest.fail("offline download"))
    with pytest.raises(ValueError, match="Offline wheel build needs opa_asset"):
        opa_wheel.stage_asset(tmp_path / "output", {"version": "example"},
                             {"asset": "opa_asset", "sha256": "0" * 64})


@pytest.mark.parametrize("name,key,tag", [
    ("Linux-arm64", "Linux-aarch64", "manylinux_2_17_aarch64.musllinux_1_2_aarch64"),
    ("Darwin-x86_64", "Darwin-x86_64", "macosx_15_0_x86_64"),
    ("Darwin-arm64", "Darwin-arm64", "macosx_15_0_arm64"),
    ("Windows-AMD64", "Windows-x86_64", "win_amd64"),
])
def test_prepared_cross_target_asset_is_private_executable_with_target_tag(opa_wheel, tmp_path, monkeypatch, name, key, tag):
    release = json.loads((opa_wheel.RELEASE_FILES / "release.json").read_text())
    target = release["targets"][key]
    payload = b"prepared upstream executable"
    (tmp_path / target["asset"]).write_bytes(payload)
    target["sha256"] = hashlib.sha256(payload).hexdigest()
    (tmp_path / "release.json").write_text(json.dumps(release))
    monkeypatch.setattr(opa_wheel, "RELEASE_FILES", tmp_path)
    monkeypatch.setenv("CA_OPA_ASSET_DIR", str(tmp_path))
    monkeypatch.setenv("CA_WHEEL_TARGET", name)
    monkeypatch.setenv("UV_OFFLINE", "true")
    monkeypatch.setattr(opa_wheel.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(opa_wheel.platform, "machine", lambda: "arm64")
    command = opa_wheel.OpaWheel()
    command.wheelfile_base = tmp_path / "wheel/example.dist-info"
    command.run()
    binary = tmp_path / "wheel/continuous_assurance/_bin" / ("opa.exe" if tag == "win_amd64" else "opa")
    assert binary.read_bytes() == payload
    assert binary.stat().st_mode & 0o777 == 0o755
    assert command.written_tag == ("py3", "none", tag)
    assert command.root_is_pure is False


def test_failed_download_explains_prepared_asset_recovery(opa_wheel, tmp_path, monkeypatch):
    monkeypatch.delenv("CA_OPA_ASSET_DIR", raising=False)
    monkeypatch.delenv("UV_OFFLINE", raising=False)
    monkeypatch.setenv("OPA", str(tmp_path / "missing"))
    def unavailable(*args, **kwargs):
        raise URLError("network unavailable")
    monkeypatch.setattr(opa_wheel, "urlopen", unavailable)
    with pytest.raises(ValueError, match="Cannot download OPA example asset opa_asset.*CA_OPA_ASSET_DIR"):
        opa_wheel.stage_asset(tmp_path / "output", {"version": "example"},
                             {"asset": "opa_asset", "sha256": "0" * 64})
