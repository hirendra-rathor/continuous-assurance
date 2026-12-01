"""Locate the resources belonging to the imported Continuous Assurance package."""

from functools import lru_cache
from importlib import import_module, metadata
from pathlib import Path

from .repository_files import ToolingConfigurationError


def runtime_root() -> Path:
    """Return the filesystem resource root supplied by the Python installation.

    The build maps one resource namespace to the authored tree for editable
    development and includes the declared subset in wheels. Consumers use the
    same lookup in both installations; the caller's working directory is irrelevant.
    """
    try:
        package = import_module("continuous_assurance_resources")
        # Setuptools adds a virtual path-hook entry to editable namespaces.
        # Python 3.11's resource reader cannot consume that entry. Use the
        # imported package's real directories without inspecting install mode.
        roots = {Path(path).resolve() for path in package.__path__ if Path(path).is_dir()}
        if len(roots) != 1:
            raise ToolingConfigurationError("Continuous Assurance requires one filesystem resource package.")
        root = roots.pop()
        if not (root / "contracts").is_dir():
            raise ToolingConfigurationError("Continuous Assurance package contracts are unavailable.")
        return root
    except (ModuleNotFoundError, OSError) as exc:
        raise ToolingConfigurationError(
            "Continuous Assurance runtime resources are unavailable; reinstall the distribution."
        ) from exc


@lru_cache(maxsize=1)
def wheel_resource_root() -> Path | None:
    """Return bundled resources only when this wheel owns the running core."""
    try:
        distribution = metadata.distribution("continuous-assurance")
    except metadata.PackageNotFoundError:
        return None
    module = distribution.locate_file("continuous_assurance/runtime_resources.py")
    if Path(module).resolve() != Path(__file__).resolve() or distribution.read_text("WHEEL") is None:
        return None
    installed = Path(distribution.locate_file("continuous_assurance_resources")).resolve()
    return installed if installed == runtime_root() else None
