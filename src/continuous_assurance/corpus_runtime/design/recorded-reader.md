# Reading a model with recorded validation

`read_workspace` prepares the graph for one [workspace selection](../workspace.py) and verifies
the evidence associated with the returned snapshot. It captures and compiles once. Authoring
validation runs separately.

The reader verifies the recorded attempt, passing
validation, candidate, and semantic record receipts, then requires independent
local provenance outside the selected model. It checks the source, storage, and
governing resources for current applicability. If an unchanged model previously qualified and
its source, resources, or storage have drifted, Design Explorer can supply a stale warning. The reader
uses the same prepared graph and verifies stable inputs before returning. The
[exchange contract](../../../../contracts/continuous-assurance/corpus-interfaces.md#lifecycle-qualification)
defines the accompanying evidence.

The strict reader observes the source checkout, model storage, and governing resources without
writing to them. It performs no fetch, cleanup, commit, or record repair. Callers must keep
inputs stable during capture. Git checks at the beginning and end can miss a change that is
undone between them. The [reader diagram](recorded-reader.mmd) shows the checks and the admission and inspection outcomes.

## Imported claims and local provenance

A self-consistent passing record without private local provenance remains an
author-reported claim. Strict admission rejects it with
`lifecycle.local-validation-unverified`. Design Explorer and MCP can compile readable
scopes for inspection, retain the claim as `reported_validation`, and return no
qualification. An unsafe or unavailable local store likewise withholds qualification
while preserving readable content and its storage warning. Their current
inspection report is incomplete; an imported pass
cannot appear as a locally verified pass. The operator establishes provenance
through explicit `lifecycle verify-local`, never through a reader side effect.
A replacement without local qualification cannot displace a retained locally
qualified snapshot.

The protected local receipt is an operator runtime input. Bounded capture may
read it without granting model content access to arbitrary external paths.
Readers do not create its directory, acquire a write lock, or repair its contents.
Local provenance and current applicability are separate: a locally verified
historical result may still carry a stale-resource warning.

## Assistant graph inspection

A verified source commit remains applicable when the checkout attaches to or
detaches from a branch at that commit. Review preserves the model's recorded
binding. Maintenance records a new target when it advances the modeled commit.

The MCP process and Agent Tools use `capture_selected` for an explicitly
authorized source/model pair. The operation pins authorized directory identities,
checks source association when comparable local metadata is available, and reads
through descriptor-relative no-follow opens. It requests inspection with
`check_current=False`, preserving locally verified, internally consistent historical qualification
without running Git or fresh producer validation. Current checkout freshness
remains unverified. Other consumers retain the strict reader's default current
source and storage checks.

An editable installation also reads the running core and Agent Tools package
bytes that participate in lifecycle receipts. Their imported package locations
are trusted runtime inputs; model metadata cannot add trusted code directories.

The reader reuses its single preparation when current recorded validation is unavailable.
Admission failures retain diagnostic codes in both modes. A strict read raises the
failure; inspection returns diagnostics without a snapshot when traversal or a
changed selection prevents a usable capture. Symlinked lifecycle metadata is a
member failure and does not imply that the declared layout needs migration.
It can expose a compiled Perspective only when the Perspective and its
dependencies are readable. It checks snapshot structure and reading spans
before indexing. Empty or incompatible content supplies diagnostics without
a query handle. This path does not execute policy evaluation or write model
records. Captured progress stays fixed. MCP status reports the limitations of
that capture; opening again obtains a separate snapshot without replacing its
predecessor.
