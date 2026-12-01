"""Stage distribution inputs before setuptools discovers modules, data and metadata."""

from contextlib import chdir, contextmanager
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from setuptools import build_meta
from setuptools.command.sdist import sdist


# Editable installs intentionally map the live checkout.
build_editable = build_meta.build_editable
get_requires_for_build_editable = build_meta.get_requires_for_build_editable
prepare_metadata_for_build_editable = build_meta.prepare_metadata_for_build_editable

SDIST_FILES = "ca-sdist-files.json"


class SourceArchive(sdist):
    def make_release_tree(self, base_dir, files):
        super().make_release_tree(base_dir, files)
        # Preserve the selected source files in the archive. Setuptools can
        # regenerate egg-info/SOURCES.txt during a later editable installation.
        sources = sorted({Path(name).as_posix() for name in files
                          if not any(part.endswith(".egg-info") for part in Path(name).parts)})
        (Path(base_dir) / SDIST_FILES).write_text(json.dumps(sources, indent=2) + "\n", encoding="utf-8")


def source_files(root):
    if (root / ".git").exists():
        paths = subprocess.check_output(["git", "ls-files", "--cached", "-z"], cwd=root)
        return {Path(os.fsdecode(name)) for name in paths.split(b"\0") if name}
    if (root / "PKG-INFO").is_file() and (root / SDIST_FILES).is_file():
        return {Path(name) for name in json.loads((root / SDIST_FILES).read_text(encoding="utf-8"))}
    raise ValueError("Build from the Git checkout or an unpacked Continuous Assurance source distribution.")


@contextmanager
def staged_sources():
    root = Path.cwd()
    paths = source_files(root)
    with TemporaryDirectory(prefix="ca-package-") as temporary:
        stage = Path(temporary)
        for relative in paths:
            if relative.anchor or ".." in relative.parts or ".git" in relative.parts:
                raise ValueError(f"Invalid distribution source path: {relative}")
            source = root / relative
            if not os.path.lexists(source):  # A tracked file may have been removed locally.
                continue
            if not source.is_file():
                raise ValueError(f"Distribution source is not a regular file: {relative}")
            resolved = source.resolve()
            if not resolved.is_relative_to(root) or resolved.relative_to(root) not in paths:
                raise ValueError(f"Distribution source links outside the selected files: {relative}")
            destination = stage / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(resolved, destination)
        with chdir(stage):
            yield


def build_wheel(wheel_directory, config_settings=None, metadata_directory=None):
    output = os.path.abspath(wheel_directory)
    metadata = os.path.abspath(metadata_directory) if metadata_directory else None
    # Resolve external OPA inputs from the caller's directory before staging.
    inputs = {name: os.environ.get(name) for name in ("CA_OPA_ASSET_DIR", "OPA")}
    local_opa = shutil.which(inputs["OPA"] or "opa")
    try:
        if inputs["CA_OPA_ASSET_DIR"]:
            os.environ["CA_OPA_ASSET_DIR"] = os.path.abspath(inputs["CA_OPA_ASSET_DIR"])
        if local_opa:
            os.environ["OPA"] = os.path.abspath(local_opa)
        with staged_sources():
            return build_meta.build_wheel(output, config_settings, metadata)
    finally:
        for name, value in inputs.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def build_sdist(sdist_directory, config_settings=None):
    output = os.path.abspath(sdist_directory)
    with staged_sources():
        return build_meta.build_sdist(output, config_settings)


def prepare_metadata_for_build_wheel(metadata_directory, config_settings=None):
    output = os.path.abspath(metadata_directory)
    with staged_sources():
        return build_meta.prepare_metadata_for_build_wheel(output, config_settings)
