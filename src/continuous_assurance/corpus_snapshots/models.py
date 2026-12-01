"""Immutable consumer snapshots and associated preparation evidence.

Build results and checked read-only inspection captures supply snapshots. Public dictionaries are
copies; retained JSON trees and captured bytes cannot be mutated by consumers.
Build and snapshot identities distinguish individual operational captures.
"""

from base64 import b64decode, b64encode
from dataclasses import dataclass
from types import MappingProxyType

from ..source_models import CapturedFile, FileSelection

GRAPH_RECORDS = ("nodes", "claims", "structural_edges", "content_references", "registries")
AVAILABILITY_FIELDS = ("perspective", "scope", "available", "dependencies", "blocked_dependencies", "diagnostics")


def freeze(value):
    if isinstance(value, dict):
        return MappingProxyType({key: freeze(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(freeze(item) for item in value)
    return value


def thaw(value):
    if isinstance(value, MappingProxyType):
        return {key: thaw(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [thaw(item) for item in value]
    return value


def query_availability(report):
    return [{key: item[key] for key in AVAILABILITY_FIELDS}
            for item in report.get("perspectives", [])]


@dataclass(frozen=True, init=False)
class CorpusSnapshot:
    _data: object
    content: tuple[CapturedFile, ...]

    def __init__(self):
        raise TypeError("Obtain a qualified snapshot from CorpusBuildResult.")

    @classmethod
    def _capture(cls, payload):
        snapshot = object.__new__(cls)
        object.__setattr__(snapshot, "_data", freeze({k: v for k, v in payload.items() if k != "content"}))
        object.__setattr__(snapshot, "content", tuple(
            CapturedFile(FileSelection(**item["source"]), b64decode(item["bytes"], validate=True),
                         frozenset(item["roles"])) for item in payload["content"]
        ))
        return snapshot

    def __deepcopy__(self, memo):
        return self

    @property
    def id(self):
        return self._data["id"]

    @property
    def build_id(self):
        return self._data["build_id"]

    @property
    def inputs(self):
        return thaw(self._data["inputs"])

    @property
    def graph(self):
        return thaw(self._data["graph"])

    @property
    def documents(self):
        return thaw(self._data["documents"])

    @property
    def content_locations(self):
        return thaw(self._data["content_locations"])

    @property
    def definitions(self):
        return thaw(self._data["definitions"])

    @property
    def availability(self):
        return thaw(self._data["availability"])

    @property
    def qualification(self):
        return thaw(self._data.get("qualification"))

    def to_payload(self):
        return {**thaw(self._data), "content": [
            {"source": item.source.binding(), "roles": sorted(item.roles),
             "encoding": "base64", "bytes": b64encode(item.content).decode("ascii")}
            for item in self.content
        ]}


@dataclass(frozen=True, init=False)
class CorpusBuildResult:
    _data: object
    snapshot: CorpusSnapshot | None

    def __init__(self):
        raise TypeError("Use build_corpus or CorpusBuildResult.from_payload.")

    @classmethod
    def from_payload(cls, payload, *, tooling_root):
        """Validate an exchanged build and qualify its associated consumer data.

        Qualification runs once here, before retention. Graph Access accepts only
        the resulting immutable snapshot and performs no build serialization.
        """
        # Validation imports the record and availability projections above.
        # Defer this edge so importing either boundary module is safe.
        from .validation import validate_build_result
        errors = validate_build_result(payload, tooling_root=tooling_root)
        if errors:
            raise SnapshotQualificationError(errors)
        result = object.__new__(cls)
        object.__setattr__(result, "_data", freeze({k: v for k, v in payload.items() if k != "snapshot"}))
        object.__setattr__(result, "snapshot", None if payload["snapshot"] is None else CorpusSnapshot._capture(payload["snapshot"]))
        return result

    def __deepcopy__(self, memo):
        return self

    @property
    def id(self):
        return self._data["id"]

    @property
    def loading(self):
        return self._data["loading"]

    @property
    def compilation(self):
        return self._data["compilation"]

    @property
    def validation_result(self):
        return thaw(self._data["validation_result"])

    @property
    def graph_facts(self):
        return thaw(self._data["graph_facts"])

    @property
    def loading_diagnostics(self):
        return tuple(thaw(self._data["loading_diagnostics"]))

    @property
    def qualification(self):
        return thaw(self._data.get("qualification"))

    def to_payload(self):
        return {**thaw(self._data), "snapshot": self.snapshot.to_payload() if self.snapshot else None}


class SnapshotQualificationError(ValueError):
    def __init__(self, diagnostics):
        super().__init__("The build and snapshot must describe one consistent captured result. "
                         + "; ".join(d["message"] for d in diagnostics))
        self.diagnostics = diagnostics
