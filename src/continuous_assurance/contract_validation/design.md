# Contract Validation Requirements

These requirements constrain checks of reusable repository definitions and
modeled corpus knowledge. The shared
[exchange and policy interfaces](../../../contracts/continuous-assurance/corpus-interfaces.md#policy-inputs-and-validation-results)
govern their inputs, diagnostics, and coverage.

The shared engine checks payload shape. A conforming shape does not establish
reference resolution, semantic conformance, or complete validation. Value-set
projection checks the reusable definition; area policies check whether modeled
Aspects use its values correctly. Complete evaluation follows the
[Integrity Engine requirements](../integrity_engine/design/main.md).

## Definition And Policy Boundaries

1. **Separate package and tooling inputs.** Read schemas, layouts and shared
   policies from the tooling repository. Bind external area members, including
   a declared sibling profile, to the area-set root and `repo:semantic-areas`.
   Keep tooling identity for internal packages. Enforce filesystem spelling
   and containment for both.
2. **Check templates against captured declarations.** Inspect the shared
   profile once for validation and reading. Preserve field constraints and
   locations. Use selected sample headings and bodies in local templates.
   Index companion Facets and Aspects once at representative paths for sample
   references. Locate failures at the authored file and line.
3. **Qualify bindings consistently.** Apply the same prerequisite literal and
   native phase checks in package validation, preparation and execution.
   Check every syntactically valid decision's existence even with faulty
   metadata, unless shared compilation fails. Block execution of all bindings
   for a decision with invalid metadata because OPA combines them. Continue
   independent decisions.
4. **Isolate policy checks.** Reject malformed input before evaluation.
   Capture each bound module once. Compile and test with runtime capabilities
   and declared shared libraries only. Use bundled OPA by absolute path in
   wheels and `OPA` or `PATH` in development. Raise `PolicyEvaluatorError`
   for capability or environment failures. No individual check establishes
   graph completeness or publication readiness.

Package validation, the definition catalog, and compiler preparation use the same
model qualification. It checks the title, populated Purpose and Scope and
competency questions, inventories, and authorization of foreign predicate
endpoints by declared dependencies. Resolving a foreign kind's existence still
requires the selected definitions. Document-level headings supply model titles
and registry sections; headings inside examples do not change those selections.
The profile reader returns located template bindings once. Package template
checks consume those bindings instead of resolving their links again from disk,
so an invalid link has one definition diagnostic at its authored row.

Package inspection retains a schema-valid manifest and identifies unusable
member bindings alongside independent policy and inventory faults. Document
checks continue for each usable capture. Model and value inventories are checked
independently; either failing prevents profile binding and registry publication.
Profile binding retains usable template rows after other mapping errors, and
template syntax can be checked without a usable model. Duplicate template bindings
retain the first capture's diagnostics. Endpoint checks suppress faults dependent
on rejected declarations only when their identities remain independently readable:
a rejected Facet covers its owned Aspect kinds, while a rejected Aspect covers
only that kind. The row's entity type constrains identity evidence: an Aspect
identity cannot stand in for a rejected Facet owner. The original row fault
remains, and unrelated endpoints are still checked. Malformed or blank identities,
ambiguous headers, and unusable row alignment do not establish an identity for
suppression. Section-order checks also require a usable Facet inventory. A malformed
manifest or unusable layout stops its dependent checks.
Only usable profile mappings assign the Facet template role; supporting documents
do not acquire that grammar merely by appearing in the manifest's template list.

For evaluation of captured policies, apply the [phase binding contract](../../../contracts/continuous-assurance/corpus-interfaces.md#phase-bindings-and-shared-libraries).

1. **Preserve inputs.** Callers must supply a bundle and facts from the same
   selection. Use the repository's exchange schemas without rereading policies.
   Keep each binding's prerequisites, native requirements and manifest pointer.
2. **Distinguish execution from findings.** Retain ordered diagnostics,
   completed and blocked entrypoints and emitted prerequisite codes. A
   completed check can report invalid content. A timeout, undefined result
   or malformed response blocks that entrypoint with an error. Continue
   independent checks while budget remains.
3. **Bound diagnostics.** Decode OPA output as UTF-8. Replace filesystem paths
   with captured module identities before truncation. Use fixed descriptions
   for timeouts and malformed JSON to exclude commands and temporary paths.
   Apply the same rules to package binding checks.

### Policy Execution Limits

Capability discovery, `eval`, `check`, and `build` use one bounded process runner.
One build, integrity phase, supplied-facts evaluation, or area-package check
shares a 120-second deadline from its first evaluator launch across nested calls,
including work between launches. Independent operations and threads each receive
their own deadline, even when a thread inherits a copy of the caller's context.
Each process has at most 30 seconds or the remaining allowance, whichever is
shorter. When time runs out, the runner skips remaining policy checks. Native
checks with usable prerequisites continue. Process timeouts
and output exhaustion produce `corpus.policy-evaluation-failed` during evaluation
or `corpus.policy-binding-invalid` during package checks, never a completed
check or a passing result.

The runner delivers input while draining both output pipes. It retains up to
32 MiB of stdout and 1 MiB of stderr. When the direct child exits, the runner
stops its remaining process group on Linux and macOS or closes its Job Object
on Windows. A timeout, output overflow, or interruption also triggers cleanup.
The runner waits for the direct child before returning. Failure to launch OPA
or establish the required process controls is an evaluator configuration error.

On Linux and macOS a separate interpreter sets resource limits before executing
OPA. This avoids running a Python `preexec_fn` between fork and exec in a
multithreaded host. The interpreter disables core dumps and limits each output
file to 64 MiB. On Linux it also limits address space to 2 GiB. Stricter
inherited limits remain in force. On macOS, bounded probes failed to enforce
address-space, data, or resident-set limits, and the native memory-limit API
required privilege. A hard memory bound on macOS remains unresolved, so OPA
can exhaust memory before its deadline.

On Windows the runner assigns the suspended child to a kill-on-close Job
Object before it can create descendants. The kernel limits committed memory
across that job to 2 GiB. The job suppresses the Windows fault dialog for each
member on an unhandled exception. Administrators configure local crash dump
collection separately. The runner supplies only the system directory
environment variable (`SystemRoot`) to OPA. Windows has no corresponding
per-file size limit here. Package binding checks compile each decision and
send the unused plan archive to the Windows null device, so the archive does
not consume disk space.

Capabilities permit only explicitly reviewed builtin names. Adding an OPA
builtin, including within an already used family, grants no new authority.
JSON Schema verification and matching are excluded because their file references
can read undeclared local files. Policies retain the fixed source/graph envelopes
and shared helpers; capability restrictions do not change those inputs.

The Integrity Engine enforces the combined native-check requirements of all
bindings naming one decision before passing eligible decisions to the evaluator.
The supplied-facts convenience API qualifies those
declarations but does not run native checks or establish complete phase coverage.

The optional `PolicyBundle.origin` identifies the owning manifest or another
caller-established source for execution diagnostics. Several modules may define
one entrypoint, so a failure does not identify the first bound module as its
cause. Without an origin, runtime diagnostics omit the location. The convenience
API uses the manifest's tooling-relative path when the package is inside the
tooling repository; external packages have no inferred repository binding.

## Schema Preparation And Validation Reuse

Untrusted YAML documents, including lifecycle records and external package and
policy manifests, reject aliases before object construction. Installed schemas
and layout definitions use an explicit trusted-resource loader, which permits
their release-owned aliases. The selected modeler's `guidance-bundles.yaml` is
also an alias-bearing resource, including in caller-supplied packages: its
stages reuse prerequisite lists and conditional text. This narrow exception
does not extend to modeler or area manifests and does not establish package
trust. Both loaders reject duplicate and merge keys, enforce
the source reader's byte limit before decoding, and stop after one million YAML
nodes during composition. The trusted loader also checks expanded structure
before passing values to schema or layout consumers.
Before JSON serialization, the schema engine checks cycles and bounds expanded
values to one million nodes, 128 levels and a conservative 128 MiB character
budget (six characters per string character). Shared containers contribute their
full expanded cost; their costs are computed once without expanding aliases.
Expanded node or character limits produce `corpus.validation-size-exceeded`;
excessive nesting produces `corpus.validation-depth-exceeded`. These capacity
failures do not imply that the payload contains a non-JSON value.
These execution limits prevent disproportionate allocation and do not change
the serialized contract's uniqueness rules. The validator checks `uniqueItems`
with keys preserving JSON equality, including object key order independence,
numeric equality and the distinction between booleans and numbers. Numeric
keys use exact ratios encoded as strings, avoiding the predictable hash
collisions of attacker-selected integers.

Compilation, integrity phases, complete builds, and `evaluate_policies` open a shared
`payload_validation_scope`. Within that operation, the schema engine reuses a
successful shape check when the payload's SHA-256 fingerprint and prepared schema
validator match. Fingerprints use JSON without ASCII escaping and UTF-8 with
surrogate preservation, so lone surrogates remain distinct from Unicode scalars.
Schemas and their references are prepared on a cache miss. The process retains
up to 64 validators by resolved repository root and schema selection; cache hits
perform no file reads. Repository resources must remain unchanged while the
process runs. Failed preparations are not cached. The engine rejects non-JSON Python values before looking
up a result and validates the caller's original value on a cache miss. Callers
must not mutate that value
during validation. Failed checks retain their ordinary
diagnostics and are evaluated again. Semantic, capture, and policy checks still
run at their existing boundaries.

Nested calls share the operation's saved checks. Separate operations and threads
start independently, including when a thread inherits or copies the calling
context. Returning or raising discards the scope. Retention is limited to 64
successful checks, each holding a 32-byte fingerprint and its validator instead
of serialized payload bytes. Evicted inputs are checked again. Standalone calls to `validate_payload`
continue to validate on every invocation outside a scope.

## Review Diagram

This diagram shows the current definition and policy paths under these
requirements. Arrows carry inputs or evaluation outcomes.

```mermaid
flowchart LR
  P["Area manifest"] --> B["Check package bindings"]
  B -->|usable bindings| D["Parse model, profile and templates"]
  B -->|binding faults| O
  D --> R["Definition records or diagnostics"]
  P --> C["Capture bound policies and shared helpers"]
  F["Supplied source or graph facts"] --> S["Validate input shape"]
  S -->|usable| E["Evaluate selected entrypoints"]
  C --> E
  E --> V["Check diagnostic shape and ownership"]
  V --> O["Ordered diagnostics"]
  S -->|unusable| O
```

For a prepared lifecycle model, structural decoding composes the captured context,
source declarations, and optional evidence catalogue after separate schema checks.
It checks one combined identity set and preserves each declaration’s actual file
location. Schema-valid metadata alone does not establish a clean source binding
or a qualified current model.
