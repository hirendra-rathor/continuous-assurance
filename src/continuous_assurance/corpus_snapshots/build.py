"""Build a graph and its validation evidence from the same captured inputs."""

from pathlib import Path
from uuid import uuid4

from continuous_assurance.contract_validation.schema_uris import schema_id

from ..contract_validation.policy_process import policy_execution_scope
from ..corpus_compiler import compilation_selection
from ..corpus_sources import LoadedSources, SourceSelection, load_sources
from ..contract_validation.schemas import payload_validation_scope
from ..diagnostics import canonical_json
from ..repository_files import software_release
from ..integrity_engine import (
    evaluate_graph,
    evaluate_source,
    integrity_selection,
    prepare_policies,
    validation_result,
)
from .models import CorpusBuildResult, query_availability
from .availability import scope_availability
from .preparation import prepare_loaded_graph
from .payload import snapshot_payload


@payload_validation_scope()
@policy_execution_scope()
def build_corpus(selection: SourceSelection, *, tooling_root: Path, on_stage=None) -> CorpusBuildResult:
    """Validate one captured selection without writing corpus or graph artifacts.

    Source loading, compilation, and policy evaluation retain their own failure
    boundaries. Independent checks still run on partial inputs. Unavailable Git for committed selections
    or tooling assets raise ToolingConfigurationError; unusable schemas and
    evaluator setup raise their existing configuration exceptions to callers.
    Completeness covers the selected systems/files, not an inferred corpus scope.
    """
    request = compilation_selection(integrity_selection(selection))
    if on_stage is not None:
        on_stage("loading")
    loaded = load_sources(request, tooling_root=tooling_root)
    if on_stage is not None:
        on_stage("validating")
    return build_loaded_sources(loaded, tooling_root=tooling_root)


@payload_validation_scope()
@policy_execution_scope()
def build_loaded_sources(loaded: LoadedSources, *, tooling_root: Path) -> CorpusBuildResult:
    """Compile and validate captured bytes without loading or compiling twice."""
    preparation = prepare_loaded_graph(loaded, tooling_root=tooling_root)
    prepared, compiled = preparation.prepared, preparation.compiled
    policies = prepare_policies(loaded, tooling_root=tooling_root)
    scope = {
        "perspectives": sorted(compiled.scope_index.perspectives),
        "files": [binding.binding() for binding in sorted(loaded.corpus_files)],
    }
    source = evaluate_source(prepared, policies, scope=scope, tooling_root=tooling_root)
    graph = evaluate_graph(
        compiled.graph_facts, policies, scope=scope, tooling_root=tooling_root,
    )
    projection = compiled.graph_facts
    report = validation_result(
        source, graph,
        compilation_complete=bool(projection and projection["complete"]),
        diagnostics=compiled.diagnostics,
    )
    report["execution"] = {
        "software_release": software_release(),
        "compiler": "continuous_assurance.corpus_compiler",
        "source": {"completed": list(source.completed), "blocked": list(source.blocked)},
        "graph": {"completed": list(graph.completed), "blocked": list(graph.blocked)},
        "policies": sorted([
            {
                "owner": bundle.owner,
                "version": bundle.version,
                "phase": bundle.phase,
                "entrypoint": binding.entrypoint,
                "source": binding.source.binding(),
                "modules": [module.source.binding() for module in bundle.modules],
            }
            for bundle in policies.bundles for binding in bundle.bindings
        ], key=lambda item: (
            item["phase"], item["owner"], item["entrypoint"], canonical_json(item["source"]),
        )),
        "projection": None if projection is None else {
            "complete": projection["complete"],
            **{name: len(projection[name]) for name in ("nodes", "claims", "structural_edges", "content_references")},
        },
    }
    report["perspectives"] = [item.to_payload() for item in scope_availability(
        compiled, source, graph, policies, report, tooling_root=tooling_root,
    )]
    build_id = str(uuid4())
    snapshot = None
    if projection is not None and any(item["available"] for item in report["perspectives"]):
        snapshot = snapshot_payload(preparation, build_id, query_availability(report))
    result = CorpusBuildResult.from_payload({
        "schema": schema_id("corpus-build-result"),
        "id": build_id,
        "snapshot": snapshot,
        "loading": "complete" if loaded.complete else "partial",
        "compilation": "unavailable" if projection is None else
            "complete" if projection["complete"] else "partial",
        "graph_facts": projection,
        "validation_result": report,
        "loading_diagnostics": list(loaded.diagnostics),
    }, tooling_root=tooling_root)
    loaded.verify_unchanged()
    return result
