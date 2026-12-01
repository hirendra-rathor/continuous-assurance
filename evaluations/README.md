# Evaluations

Evaluations provide evidence for decisions about execution efficiency
and model quality. Organize evaluation definitions by the capability being
examined so qualification, baseline collection, and later comparisons can use
the same package. Each baseline or optimization attempt is an independently
recorded execution; operators can select runs for a comparison after they finish.

## Available evaluations

| Capability | Evaluation package |
| --- | --- |
| System modeling | [Quality criteria](system-model/criteria.md), [workflow comparison](system-model/comparison.md), and [offline measurement](system-model/measurement.md) |

Add another package when its evaluation work begins. Keep its experiment inputs,
prerequisite rules, and interpretation criteria with that capability's evaluation.
Extract shared tooling or contracts when an additional consumer establishes
which behavior is reusable. The system-model evaluation package currently owns
its schema; its implementation and tests remain under
`tools/construction_measurement/` and the `scope_measurement` suites in the
[shared test directory](../tests/README.md).

The evaluated workflow owns instructions that its executor must follow, such
as optional activity reporting. Evaluation preparation, collection, and comparison
guidance belongs in these evaluation packages; ordinary workflow execution does
not require reading it.

## Runs and comparisons

A run executes one concrete plan and may contain several workflow invocations.
Record each run independently, whether or not a comparison is planned. Use a
separate evidence location outside the engine and source checkouts:

```text
<evaluation-evidence>/
  <workflow-name>/
    runs/
      <run-id>/
        run.yaml
        <invocation>/
          ...
    comparisons/
      <comparison-id>/
        ...
```

The operator can later select runs by workflow, source identity, mode, scope,
runtime settings, and outcome. A comparison records its question, participating
run IDs, assessment basis, and changed conditions. Identify the baseline when
selected and distinguish qualification trials from runs admitted to a comparison.
One run may participate in several comparisons without moving or rewriting it.
Use the evaluation procedure for the selected capability to collect and compare runs.

Each run preserves its resolved configuration, immutable repository revisions,
raw evidence, and initial analysis. Create a new run ID and destination for each
attempt. Store later analyses and comparisons separately, identifying their
input run IDs, analysis tooling revision, and assessment basis so they do not
overwrite the evidence used by an earlier decision. Record changed comparison
conditions explicitly. A baseline identifies the selected run and revision
basis; preserve existing Git tags instead of moving them to newer results.

Keep source-specific execution records, logs, and comparisons outside this engine
repository with access appropriate to their source content. Generated models
and their construction or reconciliation handoffs belong in the prepared model
workspace, including `.assurance` within each source worktree; link those outputs
from the run evidence. Reusable evaluation procedures and source-independent
lessons belong here.

Identify each assessed model by a Git commit that includes its files or by a
content-hash manifest. A source commit alone does not identify an untracked
`.assurance` directory. Retain the actual model files alongside that identity;
before modifying or removing their worktree, preserve the assessed files in
external run evidence. Local `.assurance` directories remain supported and do
not require a separate model repository.
