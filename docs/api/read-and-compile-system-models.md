# Compile A Corpus For Inspection

Use the installed Python environment with a clean corpus checkout at the commit you want to
inspect. Choose the model payload's context relative to the checkout root. The context supplies
the governing modeler and area selection.

```python
from pathlib import Path

from continuous_assurance.corpus_compiler import compile_corpus
from continuous_assurance.corpus_sources import (
    RepositorySelection, SourceSelection,
)
from continuous_assurance.source_models import FileSelection
from continuous_assurance.diagnostics import canonical_json
from continuous_assurance.runtime_resources import runtime_root

tooling_root = runtime_root()
selection = SourceSelection(
    repositories=(RepositorySelection("repo:example", Path("/path/to/corpus")),),
    systems=(FileSelection("repo:example", "model/corpus-context.yaml"),),
)
result = compile_corpus(selection, tooling_root=tooling_root)
print(canonical_json(list(result.diagnostics)), end="")
if result.graph_facts is not None:
    Path("candidate-graph.json").write_text(canonical_json(result.graph_facts), encoding="utf-8")
```

`RepositorySelection` defaults to `HEAD`; an explicit `revision` must resolve to
that checked-out commit. Set `files` to a tuple of repository-relative Markdown
paths to restrict the selection. The whole corpus checkout must be clean at
acquisition and completion. Tracked files are read through filesystem APIs;
ignored, untracked files are excluded. A changed commit or Git status raises
`SourceChangedError` (`corpus.source-changed`) and returns no accepted result.
The checkout must also preserve committed bytes: filters, identifier expansion,
encoding conversion, differing committed/worktree line endings, and index flags
that hide changes are rejected at both boundaries. These checks cover all tracked
paths in each selected corpus repository, including paths outside a focused probe.
Changes that are made and undone between checks are outside this guarantee.
Select one `corpus-context.yaml` for the operation. Its Perspectives have local IDs such as
`perspective:architecture`. To compile another model, start a separate invocation.

The compiler reads schemas from the local tooling root and reuses prepared validators across
compilations in the same process. Keep tooling resources unchanged while the process is
running. After an edit, start a new compiler process. If Design Explorer or the MCP server
hosts the compiler, restart that server.

Inspect the result before handing it to a consumer:

| Result | Operator interpretation |
| --- | --- |
| `graph_facts is None` | A prerequisite or exchange boundary was unusable. Read the diagnostics, correct the input or tooling setup, and rerun. |
| `graph_facts["complete"] is False` | The graph is available for diagnosis. Missing declarations or targets, ambiguous identities, or unusable registries prevent complete projection. |
| `graph_facts["complete"] is True` | Projection finished. Source and graph policy evaluation are still required to establish validity; inspect diagnostics even in this state. |

Diagnostics have stable codes, a message, and source locations or JSON Pointers
where available. `SchemaConfigurationError` indicates unusable governing schemas;
`ToolingConfigurationError` indicates that Git could not be executed.
The package returns no validation pass and publishes no files or corpus changes.
The JSON file in the example is a local inspection artifact. The
[integrity guide](../user/validate-a-system-model.md) describes the `validate` command and
`validate_corpus` API, which evaluate source and graph policies with compilation
over one captured selection and retain the resulting execution evidence.

To retain prepared declarations and definitions alongside the graph, use
`corpus_snapshots.prepare_graph(selection, tooling_root=...)` or
`prepare_loaded_graph(loaded, tooling_root=...)` with an existing capture. These
operations return `GraphPreparation` without policy evaluation and require
available tooling; see the
[Python interface and failure contracts](../user/validate-a-system-model.md#python-interfaces).

For direct control of the loader and front end, pass
`compilation_selection(selection)` to `load_sources`, run `parse_sources`, then
call `compile_sources(loaded, source_facts, tooling_root=..., diagnostics=errors)`.
This keeps one capture and one parse for compilation and later validation.
Call `loaded.verify_unchanged()` once after the pipeline's final stage before
accepting its result. `compile_corpus` and the snapshot builder own that final
check for their complete operations; individual stages do not repeat it.

## Read A Workspace With Recorded Validation

To consume a prepared model with recorded qualification, use its source directory, matching
modeler package, and stable model files. The reader verifies the applicable recorded evidence
and prepares the graph without running authoring policies.

```python
from pathlib import Path

from continuous_assurance.corpus_runtime import read_workspace
from continuous_assurance.corpus_runtime.workspace import WorkspaceSelection
from continuous_assurance.graph_access import GraphAccess
from continuous_assurance.runtime_resources import runtime_root

tooling = runtime_root()
workspace = WorkspaceSelection.load(Path("/path/to/source"), tooling_root=tooling)
result = read_workspace(workspace)
if result.snapshot is None:
    print(result.qualification["preparation"]["diagnostics"])
else:
    graph = GraphAccess(result.snapshot, tooling_root=tooling)
    print(graph.describe())
```

The result distinguishes recorded validation from the current preparation. When preparation
returns diagnostics, inspect them before constructing Graph Access. A source, storage, or
receipt error can reject the read before a result is returned. Correct the reported prerequisite
and repeat the read. The
[reader design](../../src/continuous_assurance/corpus_runtime/design/recorded-reader.md) describes
the evidence checked by the runtime.
