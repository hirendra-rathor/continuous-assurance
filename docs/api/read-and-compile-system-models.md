# Read and compile system models with Python

A Python application can open the **Design Graph** of a registered
**system model** using the author’s recorded validation. It can also
compile a selection of model files or run a fresh validation. The
choice depends on whether the application needs a graph for inspection,
a validation report or both.

The examples use the [activated toolkit environment](../user/install-toolkit.md#activate-the-toolkit-environment).

| Goal | Entry point |
| --- | --- |
| Query a registered system model using its recorded validation | [`read_workspace`](#read-a-registered-system-model) |
| Compile a committed model for inspection without running policies | [`compile_corpus`](#compile-a-committed-system-model) |
| Run current policies and return the report, optionally with a snapshot | [`validate_corpus` or `build_corpus`](#validate-a-selection) |

## Read a registered system model

The workspace reader checks the recorded evidence and prepares a graph
without rerunning authoring policies. It resolves the [registered model](../user/manage-system-model-workspaces.md)
from the absolute path to the source worktree root. The corresponding modeler
package must be available, and the source, model and resources must remain
stable during the read.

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

The recorded validation describes the earlier modeling run. Preparation
diagnostics describe the current attempt to open its graph. The
[reader design](../../src/continuous_assurance/corpus_runtime/design/recorded-reader.md)
describes the evidence checked at this step.

- **If a snapshot is available**, keep `graph` and `tooling_root` together to
  [query the Design Graph](query-a-design-graph.md).
- **If preparation fails**, inspect its diagnostics. Source, storage or
  receipt errors can stop the read before it returns a result. Correct the
  reported prerequisite and retry. For imported records,
  [verify the model locally](../user/manage-system-model-workspaces.md#verify-a-shared-system-model).

## Compile a committed system model

Compilation converts the selected files into graph facts for inspection.
It does not run validation policies. Use a clean Git checkout of the
**model files** and replace `repo:example` with the declared repository ID.

The context path is relative to the checkout root. Each context selects
a modeler and Semantic Areas, with Perspective IDs local to that model.
Use a separate call for each context. To select a different installation
of the same modeler, pass `modeler_root` to `SourceSelection`.

The compiler writes no files. The example saves an optional copy of the
graph facts, so run it from a directory outside the checkout.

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

The `complete` field describes the conversion to graph facts. Review the
diagnostics even when the conversion finishes.

| Result | Interpretation |
| --- | --- |
| `graph_facts is None` | The compiler could not produce graph facts from the supplied inputs. Read the diagnostics, correct the input or tooling setup, and rerun. |
| `graph_facts["complete"] is False` | The graph is available for diagnosis. Missing declarations or targets, ambiguous identities, or unusable registries prevent complete projection. |
| `graph_facts["complete"] is True` | Projection finished. Source and graph policy evaluation are still required to establish validity. |

- **Select one revision.** `RepositorySelection` defaults to `HEAD`. An explicit
  `revision` must resolve to that checked-out commit. Use a tuple of relative
  Markdown paths in `files` for a narrower selection.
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

Validation runs the applicable policies on the inputs identified by
`selection` and `tooling_root` above. Review the
[policy execution limits](../user/validate-a-system-model.md#policy-execution-limits)
before evaluating an external package.

For a validation report alone, call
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

The standard entry points capture the files and check that they remain
unchanged. A custom pipeline can reuse a capture across stages by taking
responsibility for the final stability check.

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
