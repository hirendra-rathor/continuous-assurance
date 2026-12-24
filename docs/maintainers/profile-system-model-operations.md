# Profile system model operations

## Contents

1. **[Prepare the timing run](#1-prepare-the-timing-run)**
2. **[Measure a baseline batch](#2-measure-a-baseline-batch)**
3. **[Interpret the measurements](#3-interpret-the-measurements)**
4. **[Measure the graph and snapshot stages](#4-measure-the-graph-and-snapshot-stages)**
5. **[Investigate a slow stage](#5-investigate-a-slow-stage)**

<a name="measure-a-batch"></a>

## 1. Prepare the timing run

The timing driver measures how long it takes to read, compile and validate a
registered **system model** and prepare its **Design Graph**. It reads the
current files and runs the production authoring policies without changing
the model or its validation records.

1. **Identify the code and resources.** Run the driver in a [prepared
   development checkout](../../DEVELOPMENT.md#prepare-the-environment) on
   macOS or Linux. The installed package supplies the code. The directory
   specified by `--tooling-root` supplies schemas and resources. Use
   `--modeler-root` for another installation of the declared modeler.
   A missing or mismatched package stops the run.
2. **Start the driver.** Keep the model, source binding and resources
   unchanged. The model needs no publication, catalog or recorded
   qualification. The driver uses an alarm for deadlines, so run it in
   its own process without another alarm handler. Choose private output
   storage outside any repository.

   ```sh
   uv run --locked python -m tools.corpus_timing \
     --source-root /path/to/source-checkout \
     --tooling-root /path/to/tooling \
     --opa /path/to/opa --output /tmp/corpus-timing.jsonl
   ```

## 2. Measure a baseline batch

Confirm the package path, software version and OPA version in the
environment record. Enter the stages on standard
input in dependency order. The driver does not run missing prerequisites
automatically. This batch allows 20 seconds per stage and 120 seconds
overall. The first error or deadline ends the batch.

```text
batch 20 120 workspace capture parse policies prepare compile
```

Keep the driver running while you read the results. You can use the same
session to [measure later stages](#measure-later-stages) or [investigate a slow stage](#investigate-a-slow-stage).

<a name="interpret-measurements"></a>

## 3. Interpret the measurements

The driver writes a JSONL record at each start, finish, error and result
summary, flushing each record immediately. Begin with the summary. A stage
can finish with blocked checks or diagnostics, so completion alone does
not establish a pass.

Design Explorer and the MCP server normally reuse recorded validation.
The driver includes work those readers can skip, so its total time measures
more than the cost of opening an existing graph.

- **Compare elapsed time.** `seconds` measures wall time. A stage includes its
  policy bundles, each of which includes its OPA process. Use `parent` to
  avoid adding nested times. Process time includes startup, input transfer,
  compilation, evaluation and output. The bundle also includes Python schema
  checks, serialization, module creation and diagnostic handling.
- **Account for failure.** OPA failures and nonzero-exit output are recorded
  before diagnostic truncation. Production resource limits still apply.
  The driver stops the active Git or OPA subprocess when its deadline expires.
- **Compare repeat runs.** A single process reuses warm validation caches.
  Starting a new process leaves OS disk caches intact. Import and setup happen
  before measurement. Command totals include summary and replay writes outside
  the stage intervals.

<a name="measure-later-stages"></a>

## 4. Measure the graph and snapshot stages

Continue in dependency order and check each summary before proceeding.

```text
run source 20
run graph 35
run availability 20
run snapshot 20
run access 20
```

The `graph` stage measures the Python checks and all eligible graph policies
within its deadline. If a global check fails, `availability` measures the
extra evaluations needed to determine which Perspectives remain usable.

The `snapshot` stage reuses the preceding evidence for production
qualification. Finally, `access` builds Graph Access and associates the
workspace metadata with it.

<a name="investigate-a-slow-stage"></a>

## 5. Investigate a slow stage

Rerunning a stage invalidates its dependent results, even if the new run
fails or stops early. Earlier prerequisites remain available. For example,
`run prepare 35` retries preparation with a 35-second deadline while reusing
the captured files and parsed content. After retrying preparation, rerun
compilation before probing a policy.

- **Profile Python.** Enter `profile prepare 10 /tmp/prepare.pstats`. The profile
  and text table survive timeout. Use them to locate expensive work. Keep
  uninstrumented measurements as the baseline.
- **Narrow a selection.** At startup repeat `--file` for model-relative paths,
  or use `--file-list` with one path per line. Retain the governing context.
  Missing references can reflect the smaller selection.
- **Probe one policy.** After compilation, enter
  `policy data.corpus.integrity.relationships.diagnostics 35`. This includes
  evaluator setup. The 35-second outer deadline can interrupt the production
  OPA timeout. Raise it as needed. Append a Perspective ID to include that
  Perspective and its dependencies. A probe cannot establish full validation.
- **Export for replay.** Enter
  `export data.corpus.integrity.relationships.diagnostics /tmp/relationship-replay`
  with a new private destination. The input, modules, capabilities and
  `replay.json` argument array may contain private model data. Export reuses
  compilation and falls outside the policy interval.

When you finish measuring, enter `quit` to close the driver.
