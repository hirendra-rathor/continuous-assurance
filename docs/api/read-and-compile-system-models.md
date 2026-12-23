# Read and compile system models with Python

Run these examples in the [installed toolkit environment](../user/install-toolkit.md).
Choose a starting point based on the evidence the caller needs.

| Goal | Entry point |
| --- | --- |
| Query a registered system model using its recorded validation | [`read_workspace`](#read-a-registered-system-model) |
| Compile a committed model for inspection without running policies | [`compile_corpus`](#compile-a-committed-system-model) |
| Run current policies and return the report, optionally with a snapshot | [`validate_corpus` or `build_corpus`](#validate-a-selection) |

## Read a registered system model

Supply the absolute source worktree root, with its [model association](../user/manage-system-model-workspaces.md)
and matching modeler package. Keep the source, model and resources stable.
The reader checks recorded evidence and prepares the graph without rerunning
authoring policies.

```python
from pathlib import Path

from continuous_assurance.corpus_runtime import read_workspace
from continuous_assurance.corpus_runtime.workspace import WorkspaceSelection
from continuous_assurance.graph_access import GraphAccess
from continuous_assurance.runtime_resources import runtime_root

tooling_root = runtime_root()
workspace = WorkspaceSelection.load(Path("/path/to/source"), tooling_root=tooling_root)
result = read_workspace(workspace)
print(result.qualification)
if result.snapshot is None:
    raise SystemExit("Check preparation diagnostics before querying the model.")
graph = GraphAccess(result.snapshot, tooling_root=tooling_root)
print(graph.describe())
```

Read the recorded validation and the current preparation diagnostics separately.
Source, storage or receipt errors can stop the read before it returns a result.
Correct the reported prerequisite and repeat the read. For imported records,
[verify the model locally](../user/manage-system-model-workspaces.md#verify-a-shared-system-model).
Keep `graph` and `tooling_root` together to [query this Design Graph](query-a-design-graph.md).
The [reader design](../../src/continuous_assurance/corpus_runtime/design/recorded-reader.md)
describes the evidence checked.

## Compile a committed system model

Use a clean Git checkout of the **model files**. Replace `repo:example`
with the declared repository ID and supply one context relative to the
checkout root. The context selects the modeler and Semantic Areas. To use
a different installation of that package, supply `modeler_root` in
`SourceSelection`.

```python
from pathlib import Path

from continuous_assurance.corpus_compiler import compile_corpus
from continuous_assurance.corpus_sources import RepositorySelection, SourceSelection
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

Write the optional inspection file outside the checkout. The compiler itself
publishes no files. Check the diagnostics even when projection finishes.

| Result | Interpretation |
| --- | --- |
| `graph_facts is None` | A prerequisite or exchange boundary was unusable. Read the diagnostics, correct the input or tooling setup, and rerun. |
| `graph_facts["complete"] is False` | The graph is available for diagnosis. Missing declarations or targets, ambiguous identities, or unusable registries prevent complete projection. |
| `graph_facts["complete"] is True` | Projection finished. Source and graph policy evaluation are still required to establish validity. |

- **Select one revision.** `RepositorySelection` defaults to `HEAD`. An explicit
  `revision` must resolve to that checked-out commit. Use a tuple of relative
  Markdown paths in `files` for a narrower selection. Perspective IDs are local
  to the model. Use a separate call for each context.
- **Keep the checkout stable.** The loader reads tracked files from disk and
  excludes ignored, untracked files. It checks all tracked paths at acquisition
  and completion, even for a focused query. Avoid filters, encoding or line-ending
  conversion, identifier expansion and index flags that hide changes. A changed
  commit or status raises `SourceChangedError` (`corpus.source-changed`).
  Edits reversed between checks can go undetected.
- **Check tooling failures.** Diagnostics supply codes, messages and available
  locations or JSON Pointers. `SchemaConfigurationError` indicates unusable
  schemas. `ToolingConfigurationError` can indicate unavailable Git. After
  changing tooling resources, restart the process or hosting server to reload
  prepared validators.

## Validate a selection

Use the `selection` and `tooling_root` above. Check the
[policy execution limits](../user/validate-a-system-model.md#policy-execution-limits)
before evaluating an external package. For just the integrated report, call
`continuous_assurance.corpus_validation.validate_corpus(selection, tooling_root=tooling_root)`.
When the caller also needs the graph, use one build so the report and snapshot
describe the same capture.

```python
from continuous_assurance.corpus_snapshots import build_corpus
from continuous_assurance.graph_access import GraphAccess

build = build_corpus(selection, tooling_root=tooling_root)
print(build.validation_result["outcome"], build.validation_result["coverage"])
if build.snapshot is None:
    raise SystemExit(build.validation_result["diagnostics"])
graph = GraphAccess(build.snapshot, tooling_root=tooling_root)
print(graph.describe())
```

Check the [report’s scope, blocked checks and evidence](../../contracts/continuous-assurance/corpus-interfaces.md#policy-inputs-and-validation-results)
before relying on the results. A partial build can still expose individually
available Perspectives. A serialized build must pass through
`CorpusBuildResult.from_payload` to check schemas, bytes, locations and
association with the report before constructing `GraphAccess`.

## Reuse a capture in a custom pipeline

- **Retain declarations and definitions.** Use `corpus_snapshots.prepare_graph`
  with the selection or `prepare_loaded_graph` with an existing capture and
  the same `tooling_root`. Both require available tooling and return
  `GraphPreparation` without policy evaluation. Inspect completeness and diagnostics.
- **Control individual stages.** Pass `compilation_selection(selection)` to
  `load_sources`, run `parse_sources`, then call
  `compile_sources(loaded, source_facts, tooling_root=tooling_root, diagnostics=errors)`.
  This keeps a single capture and parse for compilation and later validation.
- **Verify stability.** Call `loaded.verify_unchanged()` after the final stage,
  before accepting the result. `compile_corpus` and the snapshot builder perform
  that check for their complete operations. Individual stages leave it to the caller.
