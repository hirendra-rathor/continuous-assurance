"""Prepare a graph from captured inputs without running integrity policies."""

from dataclasses import dataclass
from pathlib import Path

from ..contract_validation.schemas import payload_validation_scope
from ..corpus_compiler import CompilationResult, compilation_selection, compile_sources
from ..corpus_markdown import parse_sources
from ..corpus_preparation import PreparedCorpus, prepare_corpus
from ..corpus_sources import LoadedSources, SourceSelection, load_sources
from ..repository_files import TOOLING_REPOSITORY, ToolingConfigurationError


@dataclass(frozen=True)
class GraphPreparation:
    """Build-local preparation and compilation, without validation or qualification.

    Treat nested values as read-only, like PreparedCorpus and CompilationResult.
    The captured bytes and definitions support later validation or snapshot
    qualification without reacquiring inputs or compiling a second time.
    """

    prepared: PreparedCorpus
    compiled: CompilationResult


@payload_validation_scope()
def prepare_graph(
    selection: SourceSelection, *, tooling_root: Path, on_stage=None,
) -> GraphPreparation:
    """Capture and compile one selection without requiring or invoking OPA.

    Compilation completeness does not establish model health or query
    availability. Committed selections retain their final checkout guard;
    current-file selections retain the caller's stability assumption.
    Unavailable tooling, or Git required by a committed selection, raises
    ToolingConfigurationError; unusable governing schemas raise
    SchemaConfigurationError. A changed committed checkout raises
    SourceChangedError instead of returning a result.
    """
    request = compilation_selection(selection)
    if on_stage is not None:
        on_stage("loading")
    loaded = load_sources(request, tooling_root=tooling_root)
    if on_stage is not None:
        on_stage("compiling")
    result = prepare_loaded_graph(loaded, tooling_root=tooling_root)
    loaded.verify_unchanged()
    return result


@payload_validation_scope()
def prepare_loaded_graph(loaded: LoadedSources, *, tooling_root: Path) -> GraphPreparation:
    """Prepare and compile supplied captures without reacquiring their sources.

    The capturing caller owns the final verify_unchanged check after completing
    its operation, including any authoring validation and qualification.
    Unavailable tooling raises; input faults retain the compiler's partial or
    unavailable projection and diagnostics.
    """
    unavailable = [
        d for d in loaded.diagnostics
        if d["code"] == "corpus.source-unavailable"
        and d.get("location", {}).get("repository") == TOOLING_REPOSITORY
    ]
    if unavailable:
        raise ToolingConfigurationError("\n".join(d["message"] for d in unavailable))
    facts, diagnostics = parse_sources(loaded)
    prepared = prepare_corpus(loaded, facts, tooling_root=tooling_root, diagnostics=diagnostics)
    compiled = compile_sources(prepared, tooling_root=tooling_root)
    return GraphPreparation(prepared, compiled)
