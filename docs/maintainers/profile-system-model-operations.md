# Profile system model operations

Use the timing driver to locate a slow step in capture, compilation,
validation or graph preparation for a source clone’s registered system model.
It reads current files and runs production authoring policies without changing
model files or validation records. Design Explorer and MCP normally read
recorded qualification, so these timings include work those readers skip.

## Measure a batch

1. **Match the installation.** Use a [prepared development checkout](../../DEVELOPMENT.md#prepare-the-environment)
   on macOS or Linux. The installed package supplies executable code and
   `--tooling-root` supplies schemas and resources. Check the package path,
   software and OPA versions in the environment record. Use `--modeler-root`
   for a different installation of the declared package. A missing or
   mismatched package stops the run.
2. **Stabilize the inputs.** Keep the model, binding and resources unchanged.
   No publication, catalog or recorded qualification is needed. Run the driver
   in its own process without another alarm handler. Keep evidence outside
   repositories in private scratch storage.

   ```sh
   uv run --locked python -m tools.corpus_timing \
     --source-root /path/to/source-checkout \
     --tooling-root /path/to/tooling \
     --opa /path/to/opa --output /tmp/corpus-timing.jsonl
   ```

3. **Enter a batch on standard input.** This example allows 20 seconds per
   stage and 120 seconds overall. The batch stops at the first error or deadline.
   A stage never starts missing prerequisites automatically.

   ```text
   batch 20 120 workspace capture parse policies prepare compile
   ```

## Interpret measurements

- **Read the summary first.** The driver flushes JSONL records at each start,
  finish, error and result summary. A completed stage can have blocked checks
  or diagnostics. Inspect them before interpreting a result as a pass.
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

## Investigate a slow stage

Each replacement, even a failed or interrupted one, invalidates dependent
results. Unrelated prerequisites remain available. For example, `run prepare 35`
retries preparation without repeating capture and parsing.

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

## Measure later stages

Continue in dependency order and check each summary before proceeding.

```text
run source 20
run graph 35
run availability 20
run snapshot 20
run access 20
quit
```

`graph` measures Python checks and all eligible graph policies within its
deadline. `availability` covers extra evaluations after a global failure.
`snapshot` reuses the upstream evidence for production qualification.
`access` builds Graph Access and binds workspace metadata.
