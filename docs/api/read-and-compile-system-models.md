# Read and compile system models with Python

## Contents

1. **[Choose an entry point](#1-choose-an-entry-point)**
2. **[Read a registered system model](#2-read-a-registered-system-model)**
3. **[Select a committed model](#3-select-a-committed-model)**
   - [3.1. Use the queue example](#31-use-the-queue-example)
4. **[Compile graph facts for inspection](#4-compile-graph-facts-for-inspection)**
5. **[Validate a selection](#5-validate-a-selection)**
   - [5.1. Request a validation report](#51-request-a-validation-report)
   - [5.2. Build a snapshot for queries](#52-build-a-snapshot-for-queries)
6. **[Reuse a capture in a custom pipeline](#6-reuse-a-capture-in-a-custom-pipeline)**

## 1. Choose an entry point

To query a **Design Graph**, open a registered **system model** or build
a snapshot from committed files. If you only need graph facts or a
validation report, you can request either one separately.

Before running the examples, activate the toolkit environment on
[macOS or Linux](../user/install-toolkit-on-macos-and-linux.md#activate-the-toolkit-environment)
or [Windows](../user/install-toolkit-on-windows.md#activate-the-toolkit-environment).

| Goal | Entry point |
| --- | --- |
| Query a registered system model using its recorded validation | [`read_workspace`](#read-a-registered-system-model) |
| Compile a committed model for inspection without running policies | [`compile_corpus`](#compile-a-committed-system-model) |
| Run the current policies and return a report, optionally with a snapshot | [`validate_corpus` or `build_corpus`](#validate-a-selection) |

<a name="read-a-registered-system-model"></a>

## 2. Read a registered system model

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

<a name="select-a-committed-model"></a>

## 3. Select a committed model

For compilation or validation, start with a clean Git checkout of the
**model files**. Use the same Python session for the selection and your
chosen operation. Replace the example path and `repo:corpus` with the
checkout root and the repository ID for your model.

The context path is relative to the checkout root. Each context selects
a modeler and Semantic Areas, with Perspective IDs local to that model.
Use a separate call for each context. To select a different installation
of the same modeler, pass `modeler_root` to `SourceSelection`.

```python
from pathlib import Path

from continuous_assurance.corpus_sources import RepositorySelection, SourceSelection
from continuous_assurance.source_models import FileSelection
from continuous_assurance.runtime_resources import runtime_root

tooling_root = runtime_root()
selection = SourceSelection(
    repositories=(RepositorySelection("repo:corpus", Path("/path/to/corpus")),),
    systems=(FileSelection("repo:corpus", "model/corpus-context.yaml"),),
)
```

- **Select one revision.** `RepositorySelection` defaults to `HEAD`. An explicit
  `revision` must resolve to that checked-out commit. Use a tuple of relative
  Markdown paths in `files` for a narrower selection.
- **Keep the checkout stable.** The loader reads tracked files from disk and
  excludes ignored, untracked files. It checks all tracked paths at acquisition
  and completion, even for a focused query. Avoid filters, encoding or line-ending
  conversion, identifier expansion and index flags that hide changes. A changed
  commit or status raises `SourceChangedError` (`corpus.source-changed`).
  Edits reversed between checks can go undetected.

You can now [compile graph facts](#compile-a-committed-system-model)
or [validate the selection](#validate-a-selection). Validation handles
compilation itself.

<a name="use-the-queue-example"></a>

### 3.1. Use the queue example

To follow the [graph query examples](query-a-design-graph.md), prepare
the [queue model layout](../../contracts/continuous-assurance/examples/corpus/semantic-areas/README.md#example-layout)
in a separate repository and commit it. Point the selection above at
that repository and keep `repo:corpus`. The example uses its own
[modeler package](../../contracts/continuous-assurance/examples/corpus/README.md).
Set its location to the directory containing the example’s `modeler.yaml`.

```python
from dataclasses import replace

selection = replace(
    selection,
    modeler_root=Path("/path/to/continuous-assurance/contracts/continuous-assurance/examples/corpus"),
)
```

[Build a snapshot](#build-a-snapshot) to obtain `graph` for the queries.

<a name="compile-a-committed-system-model"></a>

## 4. Compile graph facts for inspection

Use `compile_corpus` with the [committed selection](#select-a-committed-model)
to inspect graph facts without running validation policies. The compiler
writes no files. The example saves an optional copy, so run it from a
directory outside the checkout.

```python
from continuous_assurance.corpus_compiler import compile_corpus
from continuous_assurance.diagnostics import canonical_json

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

**Tooling failures.** Diagnostics supply codes, messages and available
locations or JSON Pointers. `SchemaConfigurationError` indicates unusable
schemas. `ToolingConfigurationError` can indicate unavailable Git. After
changing tooling resources, restart the process or hosting server to reload
prepared validators.

<a name="validate-a-selection"></a>

## 5. Validate a selection

Start with the [committed selection](#select-a-committed-model) and its
`tooling_root`. Review the [policy execution limits](validate-a-committed-system-model.md#policy-execution-limits)
before evaluating an external package. Choose one of the following calls
according to the result you need.

### 5.1. Request a validation report

Use `validate_corpus` when your application only needs the report.

```python
from continuous_assurance.corpus_validation import validate_corpus

report = validate_corpus(selection, tooling_root=tooling_root)
print(report["outcome"], report["coverage"])
```

Check the [scope, blocked checks and diagnostics](../../contracts/continuous-assurance/corpus-interfaces.md#policy-inputs-and-validation-results)
before relying on the result.

<a name="build-a-snapshot"></a>

### 5.2. Build a snapshot for queries

Use `build_corpus` to get a report and snapshot from the same capture.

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

Keep `graph` and `tooling_root` together to [query the snapshot](query-a-design-graph.md).
A partial build can still expose individually available Perspectives.
A serialized build must pass through
`CorpusBuildResult.from_payload` to check schemas, bytes, locations and
association with the report before constructing `GraphAccess`.

<a name="reuse-a-capture-in-a-custom-pipeline"></a>

## 6. Reuse a capture in a custom pipeline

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
