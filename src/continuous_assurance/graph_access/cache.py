"""Bounded snapshot-local reuse of completed graph computations and their evidence."""

from collections import OrderedDict
from dataclasses import dataclass
from itertools import accumulate
from threading import RLock

from ..diagnostics import ordered_diagnostics


@dataclass(frozen=True)
class QueryEvaluation:
    records: tuple
    perspectives: tuple
    unavailable: tuple
    diagnostics: tuple
    reasons: tuple
    incomplete: bool
    summary_offsets: tuple = ()
    total_facets: int | None = None
    denominators: dict | None = None

    @classmethod
    def capture(cls, records, work, *, summaries=False, search=False, denominators=None):
        diagnostics = ordered_diagnostics([
            *[d for values in work.diagnostics.values() for d in values],
            *[d for p in work.scopes | work.unavailable
              for d in work.index.availability.get(p, {}).get("diagnostics", [])],
        ])
        offsets = tuple(accumulate(
            (len(r["supports"]) if r["category"] == "derived" else 1 for r in records), initial=0,
        )) if summaries else ()
        incomplete = bool(work.reasons or work.unavailable or work.diagnostics)
        # Count the complete bounded discovery once, before any page is selected.
        total_facets = None
        if search and not incomplete:
            total_facets = len({facet for record in records
                                if (facet := work.index.facet(record["identity"])) is not None})
        return cls(tuple(records), tuple(sorted(work.scopes)), tuple(sorted(work.unavailable)),
                   tuple(diagnostics), tuple(sorted(work.reasons)),
                   incomplete, offsets, total_facets,
                   {key: None if incomplete else value for key, value in denominators.items()}
                   if denominators is not None else None)

    @property
    def weight(self):
        # Count result containers and retained index references, not payload
        # bytes. File matches own two locator dictionaries and retain the
        # original Source Reference and support as two index references.
        return max(1, len(self.records) + len(self.diagnostics) + len(self.summary_offsets)
                   + len(self.perspectives) + len(self.unavailable) + len(self.reasons)
                   + len(self.denominators or {})
                   + sum(len(r.get("supports", ())) + len(r.get("connections", ()))
                         + len(r.get("nodes", ())) + (4 if r["category"] == "file-evidence" else 0)
                         for r in self.records))


class QueryCache:
    """Eviction changes cost, never the meaning or validity of a continuation."""

    def __init__(self, *, max_entries=8, max_weight=50000):
        self.max_entries, self.max_weight = max_entries, max_weight
        self._entries, self._weight, self._lock = OrderedDict(), 0, RLock()

    def get(self, key):
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return None
            self._entries.move_to_end(key)
            return entry[0]

    def put(self, key, evaluation):
        weight = evaluation.weight
        if weight > self.max_weight or self.max_entries < 1:
            return
        with self._lock:
            previous = self._entries.pop(key, None)
            if previous is not None:
                self._weight -= previous[1]
            self._entries[key] = evaluation, weight
            self._weight += weight
            while len(self._entries) > self.max_entries or self._weight > self.max_weight:
                _, (_, removed_weight) = self._entries.popitem(last=False)
                self._weight -= removed_weight
