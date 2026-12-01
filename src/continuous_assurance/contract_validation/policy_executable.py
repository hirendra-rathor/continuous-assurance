"""Select the OPA belonging to a wheel or the evaluator configured for development."""

import csv
from importlib import metadata
import io
import os
from pathlib import Path

from ..process_executable import find_executable


class PolicyEvaluatorError(RuntimeError):
    """The selected OPA executable cannot run a policy check."""


def _wheel_opa() -> Path | None:
    """Identify the executable recorded by the distribution owning this code."""
    package = Path(__file__).resolve().parents[1]
    try:
        distribution = metadata.distribution("continuous-assurance")
    except metadata.PackageNotFoundError:
        return None
    # Editable installs and copied source trees can coexist with other wheel
    # metadata. Only the distribution containing this imported code owns OPA.
    if Path(distribution.locate_file("continuous_assurance/__init__.py")).resolve() != package / "__init__.py":
        return None
    record = distribution.read_text("RECORD")
    if not record:
        # Source .egg-info can own the imported files without being a wheel.
        if distribution.read_text("WHEEL") is None:
            return None
        raise PolicyEvaluatorError("Continuous Assurance wheel RECORD is unavailable. Reinstall the platform wheel.")
    # A missing executable still belongs to the wheel that recorded it.
    for row in csv.reader(io.StringIO(record)):
        if row and row[0] in {"continuous_assurance/_bin/opa", "continuous_assurance/_bin/opa.exe"}:
            return Path(distribution.locate_file(row[0]))
    return None


def opa_executable(scoped: str | None = None) -> str:
    # Only the profiling API supplies an explicit evaluator for a single run.
    executable = _wheel_opa() if scoped is None else None
    if executable is not None:
        if executable.is_file() and os.access(executable, os.X_OK):
            return str(executable)
        raise PolicyEvaluatorError(f"Bundled OPA is unavailable at {executable}. Reinstall the platform wheel.")
    executable = find_executable(scoped or os.environ.get("OPA") or "opa")
    if executable is None:
        raise PolicyEvaluatorError("OPA 1.8+ is required for source development. Run .codex/setup.sh or set OPA.")
    return executable
