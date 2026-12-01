"""Stage a checksum-verified upstream OPA executable only when building a distributable wheel."""

import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from setuptools.command.bdist_wheel import bdist_wheel


RELEASE_FILES = Path(__file__).resolve().parents[1] / "distribution" / "opa"


def select_target(release, name):
    if name == "Linux-arm64":
        name = "Linux-aarch64"
    elif name == "Windows-AMD64":
        name = "Windows-x86_64"
    try:
        return release["targets"][name]
    except KeyError:
        supported = ", ".join(release["targets"])
        raise ValueError(f"Unsupported OPA wheel target {name!r}. Choose one of {supported}.") from None


def asset_digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def stage_asset(destination, release, target):
    """Copy verified bytes from a prepared release directory, host tool, or GitHub."""
    asset = target["asset"]
    prepared = os.environ.get("CA_OPA_ASSET_DIR")
    local = shutil.which(os.environ.get("OPA") or "opa")
    if prepared:
        shutil.copyfile(Path(prepared) / asset, destination)
    elif local and asset_digest(Path(local)) == target["sha256"]:
        shutil.copyfile(local, destination)
    else:
        if os.environ.get("UV_OFFLINE", "").lower() in {"1", "true", "yes", "on"}:
            raise ValueError(f"Offline wheel build needs {asset} in CA_OPA_ASSET_DIR.")
        url = f"https://github.com/open-policy-agent/opa/releases/download/v{release['version']}/{asset}"
        try:
            with urlopen(url, timeout=90) as source, destination.open("wb") as output:
                shutil.copyfileobj(source, output)
        except OSError as exc:
            raise ValueError(
                f"Cannot download OPA {release['version']} asset {asset}. "
                "Prepare the verified upstream file in CA_OPA_ASSET_DIR and retry."
            ) from exc
    if asset_digest(destination) != target["sha256"]:
        raise ValueError(f"SHA-256 mismatch for {asset}.")
    destination.chmod(0o755)


class OpaWheel(bdist_wheel):
    """Use the upstream asset's platform tag independently of the build interpreter's ABI."""

    target = None

    def run(self):
        release = json.loads((RELEASE_FILES / "release.json").read_text())
        name = os.environ.get("CA_WHEEL_TARGET") or f"{platform.system()}-{platform.machine()}"
        self.target = select_target(release, name)
        with TemporaryDirectory(prefix="ca-wheel-opa-") as temporary:
            self.asset = Path(temporary) / self.target.get("executable", "opa")
            stage_asset(self.asset, release, self.target)
            super().run()

    def get_tag(self):
        if self.target is None:  # Editable wheels have no bundled binary.
            return super().get_tag()
        return "py3", "none", self.target["platform"]

    def write_wheelfile(self, wheelfile_base, **kwargs):
        if self.target is not None:
            # Setuptools has staged the Python packages at the archive root. Install
            # that entire root into platlib so the executable stays beside its caller.
            destination = Path(wheelfile_base).parent / "continuous_assurance" / "_bin" / self.asset.name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(self.asset, destination)
            self.root_is_pure = False
        super().write_wheelfile(wheelfile_base, **kwargs)
