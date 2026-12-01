# Corpus Snapshot Replacement Requirements

These detailed-design requirements govern replacement of retained corpus
snapshots in the shared Corpus Runtime. They specialize the
[Graph Access architecture](../../../../product/design/architecture-specification.md#preparation-and-consumption)
and apply to Design Explorer. Stdio MCP retains each fixed capture until its workspace is closed or its client disconnects. The runtime's
[`SnapshotStore`](../store.py) implements this responsibility.

A workspace selection identifies the caller's source directory and the model
directory returned by the shared workspace resolver.
A generation groups that selection with its pending load, retained build result,
and query resources. Replacement makes the prepared snapshot and its resources
available together without changing corpus files.

A workspace selection requires a supported declared layout and a matching modeler package. Its canonical
source and model directories, corpus and system identities, source repository
binding, and modeler reference remain fixed for the process. Reload rejects a
changed binding or identity and requires restart. The same filesystem loader handles personal and
shared models. Modified and untracked files
participate in capture; no Git state or enclosing catalog is required. The caller
keeps inputs stable during acquisition, as required by filesystem capture.
Current-file attempts have no authoritative corpus commit; their build identity
and captured local-file inputs distinguish their evidence.

The separate [recorded model reader](recorded-reader.md) checks the qualification evidence
required by the selected layout. Applications may use that reader to prepare candidates;
the store's default builder continues to run full validation. A specialization
overrides `_build_candidate` to prepare and verify a result from the selection
source. The store still owns pending loads, preparation failures, retained
evidence, and replacement. Supplemental metadata is observed before candidate
preparation and retained with that result.
Applications may specialize failure reporting to add diagnostic codes and log
unexpected causes before the store retains a failure message. This changes
presentation only; pending work, interruption, and replacement remain store-owned.

## Prepare A Candidate Without Blocking Readers

The runtime MUST refresh the active workspace selection and recapture current
files after checking the fixed binding and identity. Source capture and build qualification follow the
[source-loading requirements](../../../../product/design/architecture-specification.md#corpus-source-loader).
An unsuccessful capture or qualification cannot supply an accepted replacement.

The runtime MUST rebuild the previously loaded workspace. It must wait for pending loads before deciding which available
Perspectives a replacement must preserve, and account for a load started
while candidate preparation was running. Building a snapshot or waiting for
another load MUST occur outside the store lock so existing readers and the
loads being awaited can progress.

When an application requires prepared query access before accepting a snapshot,
the candidate MUST include a usable Graph Access instance and its matching
selection context before replacement. The application chooses whether this
preparation is required before snapshot loading completes.

## Accept Or Reject The Replacement

The runtime MUST apply these conditions before switching generations:

- Every retained selection in the candidate preserves each Perspective that
  was available in that selection's previous snapshot. Loss of an available
  Perspective rejects the whole replacement.
- The candidate still belongs to the latest reload request and the active
  workspace. A later reload supersedes earlier
  candidate work, which cannot replace the newer generation or its status.

The runtime MUST switch the workspace generation, retained snapshots, and prepared query
resources together. Previously issued snapshot identities then cease to resolve
through the active store. A query that already acquired a handle may finish
against that handle; the runtime must not substitute a new snapshot into it.
This preserves one capture throughout an investigation step.
An application that combines build evidence, supplemental metadata, reload state,
and a reader MUST acquire them from one generation. `load_capture` acquires its
optional application resource outside the lock, then checks the owning generation
and captures metadata and status together. Retirement during acquisition returns
no capture, allowing the application to report a retryable request failure instead
of incomplete context. An acquired capture remains usable after replacement.

## Retain Failure Evidence Without Replacing Active Evidence

On rejection, the runtime MUST satisfy the domain's
[snapshot preservation and failure-reporting requirements](../../../../product/design/domain-specification.md#snapshot-replacement).
Retain the most recent failed replacement attempt's build results, when
available, with their build identities. A build history is not required. If workspace capture failed before a build existed,
report that failure without inventing build evidence.

Every reload exit, including interruption, MUST leave an observable completion
or failure state. Failure from a superseded reload must not overwrite the active
generation or the newer reload's status. Retained validation evidence must
remain associated with the snapshot or attempted build that produced it. An
application’s source-status observation belongs to that same build and generation;
a rejected replacement must not overwrite the active build’s observation.

## Coordinate Loads Across Replacement

Requests for the same selection MUST share pending load work. A failed load
remains visible until an explicit reload allows another attempt. An interrupted
load releases its waiters with an ordinary request error, permits a fresh
attempt, and propagates the interrupt in its owning thread.

A load that finishes after its generation has been replaced MUST NOT enter the
new generation's cache. It retries once against the current generation; repeated
replacement returns a retryable request failure rather than starting unbounded
builds. These rules also apply while a reload waits for pending selections.

## Verification Obligations

Qualification MUST establish successful replacement, rejection that preserves
active snapshots, superseded attempts, and loads that overlap replacement. Check active and failed
evidence separately, including failures before a candidate build exists.

The shared [store tests](../../../../tests/integration/runtime/test_store.py) and
[query-resource tests](../../../../tests/component/runtime/test_resources.py) exercise
these conditions. Application tests must additionally establish their external
status, stale-request, and recovery behavior without duplicating shared
compiler-rule coverage.
