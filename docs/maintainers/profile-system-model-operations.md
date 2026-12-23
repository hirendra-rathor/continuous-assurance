# Bounded Corpus Timing

Use the development driver to measure capture, compilation, authoring validation,
and query preparation for one source clone’s registered model. It runs the
production stages without writing validation records or changing model files.
This authoring diagnostic runs full policies; the MCP and Design Explorer readers
consume recorded lifecycle qualification and do not run those validation stages.

Each command measures one stage or a bounded batch; no command implicitly
starts missing prerequisites. Completed values stay in the process so a policy
probe can reuse its graph. Run from a prepared tooling checkout on macOS or Linux:

```sh
uv run --locked python -m tools.corpus_timing \
  --source-root /path/to/source-checkout \
  --tooling-root /path/to/tooling \
  --opa /path/to/opa --output /tmp/corpus-timing.jsonl
```

The shared workspace selector resolves the clone’s registered model directory, and checks its declared modeler package. Use
`--modeler-root` to supply that package from another installation. Missing or
mismatched packages fail without fallback. Keep the selected model, its binding,
and its resources unchanged during the session. This direct authoring path reads
current files without requiring a catalog, publication, or recorded lifecycle qualification.
The installed Python package supplies executable code; `--tooling-root` supplies
schemas and other resources. Match both to the installation being investigated.
The environment record identifies the imported package path and software/OPA
versions. Keep local schemas and area files unchanged throughout the session.

Enter commands on stdin. This first batch allows 20 seconds per stage and
120 seconds for the batch, and stops at the first error or deadline:

```text
batch 20 120 workspace capture parse policies prepare compile
policy data.corpus.integrity.relationships.diagnostics 35
```

The single-policy probe includes evaluator setup and retains the OPA timeout
configured by the running software. Its independent 35-second outer budget keeps
analysis cycles short and may interrupt evaluation before the production timeout,
including releases configured for 300 seconds. Pass a larger `SECONDS` value
when a probe needs more time. A single-policy probe does not establish complete
validation evidence. Append a Perspective identity
to evaluate the graph subset containing that Perspective and its dependencies.
Export captured policy inputs for subsequent OPA metrics or profiling:

```text
export data.corpus.integrity.relationships.diagnostics /tmp/relationship-replay
```

The new directory contains input, modules, capabilities, and `replay.json` with
an argument array for reproducing the command. These files can contain private
corpus knowledge; keep them in local scratch storage outside repositories.
Export happens outside the policy timing interval. It does not rerun compilation.

Run remaining stages separately as the earlier measurements justify them:

```text
run source 20
run graph 35
run availability 20
run snapshot 20
run access 20
quit
```

`graph` measures the whole graph-validation phase, including Python checks and
all eligible policies; its outer deadline can interrupt that phase before all
policies complete. `availability` measures any additional evaluations needed
after global failure. `snapshot` reuses all completed upstream evidence with
the production assembler and runs its real qualification. `access` constructs
Graph Access and binds workspace metadata. Subset
probes do not replace required whole-corpus validation.

Each successful stage replaces its retained value and invalidates dependent
results. A failed or interrupted replacement also invalidates those results,
while preserving unrelated prerequisites. For example, `run prepare 35` can
retry a bounded preparation without acquiring or parsing sources again.
The POSIX alarm escapes production diagnostic aggregation; Python's synchronous
subprocess runner kills and reaps the active Git/OPA child before returning.
This driver is single-threaded and must run in its own process without another
alarm handler. It does not start background process trees.

## Interpreting Measurements

JSONL records flush after every start, finish, error, and result summary.
`seconds` measures elapsed wall time. Nested records identify their `parent`:
OPA process time is included in policy-bundle time, which is included in its
stage. Do not add parent and child durations. OPA process time includes startup,
input transfer, policy compilation, evaluation, and output handling; the
surrounding bundle additionally includes Python schema checks, serialization,
temporary module creation, and diagnostic handling. OPA execution failures and
nonzero-exit output are recorded before production diagnostic truncation; the
process runner's production resource limits still apply.
Stage completion means the operation returned; inspect its summary for blocked
checks and diagnostics before interpreting it as validation success.

The driver keeps the production payload-validation cache scope open across
stages. Repeated stages in one process therefore measure warm caches. Workspace
selection and capture read current files through filesystem APIs. A fresh process
supplies a process-cold comparison, but does not
flush operating-system disk caches. Output summaries and replay-file writes
are outside the stage intervals; command totals include that overhead. Import
and environment setup occur before stage measurements.

After a Python stage proves expensive, use a bounded profile:

```text
profile prepare 10 /tmp/prepare.pstats
```

The profile and a text table are retained even if the deadline interrupts the
stage. Profiling overhead changes elapsed time; use it to locate work, not as
a replacement for the uninstrumented baseline. `--file` may be repeated with
paths relative to the selected model root for a smaller diagnostic selection;
`--file-list` accepts a text file containing one such path per line. Retain
governing context and interpret missing references as partial-scope limitations.

The integration tests in `tests/integration/timing/test_corpus_timing.py`
compare the staged result with a real small production build, verify evidence
reuse and invalidation, and check deadline cleanup of a subprocess. Corpus
performance evidence remains outside the repository.
