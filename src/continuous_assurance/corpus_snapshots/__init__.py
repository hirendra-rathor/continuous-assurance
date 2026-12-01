"""Captured corpus snapshots and evidence from one shared compilation run."""

from importlib import import_module

from .models import CorpusBuildResult, CorpusSnapshot, SnapshotQualificationError

# Reading an immutable snapshot does not require the compiler or policy engine.
_PROVIDERS = {
    "build_corpus": ".build",
    "build_loaded_sources": ".build",
    "validate_snapshot": ".validation",
    "validate_build_result": ".validation",
    "ScopeAvailability": ".availability",
    "GraphPreparation": ".preparation",
    "prepare_graph": ".preparation",
    "prepare_loaded_graph": ".preparation",
}

__all__ = [
    "SnapshotQualificationError", "CorpusBuildResult", "CorpusSnapshot", *_PROVIDERS,
]


def __getattr__(name):
    if name not in _PROVIDERS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(import_module(_PROVIDERS[name], __name__), name)
    globals()[name] = value
    return value


def __dir__():
    return sorted(set(globals()) | set(__all__))
