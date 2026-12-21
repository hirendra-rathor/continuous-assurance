# Corpus Snapshot Replacement Requirements

The [Graph Access architecture](../../../../product/design/architecture-specification.md#preparation-and-consumption)
governs Design Explorer reloads. Stdio MCP holds separate, fixed captures until
workspace or connection closure.

1. **Fixed selection.** A selection requires a supported layout and matching
   modeler. Reload MUST reject changes to the canonical source and model
   directories, corpus and system identities, repository binding or modeler
   reference. These remain fixed until restart.
2. **Current files.** Personal and shared models MUST use the same
   [filesystem capture](../../corpus_sources/design.md#direct-model-selection),
   including modified and untracked files. Neither Git state nor an enclosing
   catalog is required. Callers keep inputs stable. The build and local inputs
   identify each attempt without assigning a corpus commit.
3. **Generation.** Each generation MUST group the selection, pending load, build
   result, query resources and supplemental metadata observed before
   preparation. The store owns pending work, interruption, failure and
   replacement. Full validation is the default. Applications may use the
   [recorded reader](recorded-reader.md) and add diagnostic codes or log
   unexpected causes before failure retention.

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

The runtime MUST check both conditions before switching generations.

1. **Availability.** Loss of a previously available Perspective in any retained
   selection disqualifies the entire replacement.
2. **Request order.** Only the candidate for the latest reload of the active
   workspace is eligible. Earlier work cannot replace the newer
   generation or its status.

The runtime MUST switch the workspace generation, retained snapshots and
prepared query resources together without changing corpus files. Earlier
snapshot identities MUST cease to resolve in the active store. A query that has
acquired a handle MUST be able to finish on that handle so it uses one
capture throughout.

An application that combines build evidence, supplemental metadata, reload state
and a reader MUST acquire them from one generation. The runtime MUST acquire any
application resource outside the lock, then check the generation and capture
metadata and status together. If the generation retired during acquisition, the
runtime MUST return no capture so the application can report a retryable
failure. A completed capture remains usable after replacement.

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

The [store tests](../../../../tests/integration/runtime/test_store.py) and
[query-resource tests](../../../../tests/component/runtime/test_resources.py)
cover shared behavior. Applications must verify external status, stale requests
and recovery without repeating compiler checks.
