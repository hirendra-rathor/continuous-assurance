"""Locate the pip-installed catalog and publish its one runtime-bound plugin."""

from contextlib import contextmanager
import base64
import hashlib
from importlib import metadata
import os
from pathlib import Path
import sysconfig
from tempfile import TemporaryDirectory

from ._tools.runtime_checks import InstallationError
from .setup_transaction import Transaction, digest, trusted_directory, trusted_file
from .skill_distribution import PLUGIN, bundle_digest, export_plugin

MARKETPLACE = "continuous-assurance-toolkit"
PLUGIN_ID = f"{PLUGIN}@{MARKETPLACE}"
CATALOG = Path("share/continuous-assurance/marketplace/.claude-plugin/marketplace.json")


def marketplace_root():
    """Only register the catalog whose installed path and bytes match the wheel RECORD."""
    path = Path(sysconfig.get_path("data")).absolute() / CATALOG
    files = metadata.distribution("continuous-assurance").files or ()
    for entry in files:
        if entry.name != CATALOG.name or Path(os.path.abspath(entry.locate())) != path:
            continue
        trusted_file(path)
        actual = base64.urlsafe_b64encode(hashlib.sha256(path.read_bytes()).digest()).decode().rstrip("=")
        if entry.hash and entry.hash.mode == "sha256" and actual == entry.hash.value:
            return path.parent.parent
        break
    raise InstallationError(f"setup.catalog: Reinstall the wheel. Its RECORD must verify the catalog at {path}.")


def plugin_source(market):
    return market / "plugins" / PLUGIN


@contextmanager
def prepared_bundle(python):
    with TemporaryDirectory(prefix="ca-plugin-") as temporary:
        yield export_plugin(Path(temporary).resolve() / PLUGIN, python=python)


def publish_bundle(market, state, python):
    """Publish the source and ownership digest together under the runtime setup lock."""
    target = plugin_source(market)
    stamp = state / "plugin-bundle.sha256"
    trusted_directory(target.parent, create=True)
    trusted_file(stamp)
    transaction = Transaction(state / "plugin-publication", (target, stamp))
    transaction.recover()
    before = digest(target)
    if before is not None and not stamp.exists():
        raise InstallationError(f"setup.ownership: Move the unrecognized plugin directory before setup: {target}")
    with prepared_bundle(python) as prepared:
        wanted = bundle_digest(prepared)
        if not stamp.exists() or stamp.read_text().strip() != wanted or bundle_digest(target) != wanted:
            transaction.apply({target: prepared, stamp: (wanted + "\n").encode()}, expected={target: before})
    return wanted
