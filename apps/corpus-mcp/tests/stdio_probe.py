"""Capture real stdio snapshots and count preparation for the process smoke suite.

Qualified and inspection captures share this probe; no reader is substituted.
"""
import atexit
import json
import os
from pathlib import Path
import sys

from continuous_assurance.corpus_runtime import reader
from continuous_assurance.corpus_snapshots import preparation, build, availability
from continuous_assurance import integrity_engine
from continuous_assurance.graph_access.cache import QueryCache
from continuous_assurance.source_markdown import parser
from corpus_mcp import workspace
from continuous_assurance.corpus_runtime import selected

counts = {"reads": 0, "loads": 0, "compiles": 0}
evidence = Path(os.environ["CA_TEST_EVIDENCE"])

def forbidden(*args, **kwargs):
    raise AssertionError("No validation or repeated preparation in a consuming process")

for module, names in (
    (build, ("build_corpus", "build_loaded_sources", "prepare_policies", "evaluate_source", "evaluate_graph")),
    (integrity_engine, ("prepare_policies", "evaluate_source", "evaluate_graph")),
    (availability, ("scope_availability", "evaluate_graph")),
):
    for name in names:
        setattr(module, name, forbidden)

for name, key in (("load_sources", "loads"), ("compile_sources", "compiles")):
    original = getattr(preparation, name)
    def counted(*args, _original=original, _key=key, **kwargs):
        counts[_key] += 1
        assert counts[_key] == 1
        return _original(*args, **kwargs)
    setattr(preparation, name, counted)

original_read = selected.read_workspace

def observed_read(selection, **options):
    counts["reads"] += 1
    assert counts["reads"] == 1
    print("preparation stdout probe", flush=True)
    result = original_read(selection, **options)
    assert result.snapshot is not None
    evidence.write_text(json.dumps(result.snapshot.to_payload()), encoding="utf-8")
    for name in ("load_sources", "parse_sources", "prepare_corpus", "compile_sources"):
        setattr(preparation, name, forbidden)
    parser.MarkdownIt.parse = forbidden
    return result

selected.read_workspace = observed_read
original_graph = workspace.GraphAccess

def graph(*args, **kwargs):
    result = original_graph(*args, **kwargs)
    result._results = QueryCache(max_entries=0)
    return result
workspace.GraphAccess = graph
original_status = workspace.WorkspaceService.status

def status(self):
    print("handler stdout probe", flush=True)
    os.write(1, b"handler descriptor probe\n")
    return original_status(self)
workspace.WorkspaceService.status = status
atexit.register(lambda: evidence.with_suffix(".counts.json").write_text(json.dumps(counts), encoding="utf-8"))
from continuous_assurance.cli import main
raise SystemExit(main(["mcp", "serve", *sys.argv[1:]]))
