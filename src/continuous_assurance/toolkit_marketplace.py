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


def wheel_owns_catalog(distribution, path):
    """Verify the installed catalog's location and bytes against its wheel RECORD."""
    for entry in distribution.files or ():
        if entry.name != CATALOG.name or Path(os.path.abspath(entry.locate())) != path:
            continue
        trusted_file(path)
        actual = base64.urlsafe_b64encode(hashlib.sha256(path.read_bytes()).digest()).decode().rstrip("=")
        return bool(entry.hash and entry.hash.mode == "sha256" and actual == entry.hash.value)
    return False


def marketplace_root():
    path = Path(sysconfig.get_path("data")).absolute() / CATALOG
    if wheel_owns_catalog(metadata.distribution("continuous-assurance"), path):
        return path.parent.parent
    raise InstallationError(f"setup.catalog: Reinstall the wheel. Its RECORD must verify the catalog at {path}.")


def other_wheel_owns_marketplace(market):
    """Identify a replacement toolkit environment without launching its Python."""
    relative = CATALOG.parents[1]
    if len(market.parts) <= len(relative.parts):
        return False
    prefix = market.parents[len(relative.parts) - 1]
    if prefix / relative != market:
        return False
    try:
        trusted_file(prefix / "pyvenv.cfg")
        if not (prefix / "pyvenv.cfg").is_file():
            return False
        sites = ([prefix / "Lib/site-packages"] if os.name == "nt" else
                 [site for lib in ("lib", "lib64") for site in (prefix / lib).glob("python*/site-packages")])
        # Some environments link lib64 to lib. Count the physical wheel once.
        records = {info.resolve() / "RECORD" for site in sites for info in site.glob("continuous_assurance-*.dist-info")}
        if len(records) != 1:
            return False
        record, = records
        if not record.is_relative_to(prefix):
            return False
        trusted_file(record)
        distribution = metadata.Distribution.at(record.parent)
        return record.is_file() and wheel_owns_catalog(distribution, prefix / CATALOG)
    except (OSError, ValueError, RuntimeError):
        # Unreadable records and looping links leave the old profile pending inspection.
        return False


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
