# Reading a model with recorded validation

1. **Prepare once.** Capture and compile one [workspace selection](../workspace.py)
   without authoring validation. Check the [recorded evidence](../../../../contracts/continuous-assurance/corpus-interfaces.md#lifecycle-qualification)
   in [admission order](../../model_lifecycle/design.md). Reuse that graph
   and verify input stability before returning.
2. **Check current applicability.** Strict reads check the source checkout,
   model storage and governing resources without fetching, writing or
   repairing. Design Explorer may warn about drift on a previously qualified,
   unchanged model. Callers must keep inputs stable because Git checks
   cannot detect changes undone between observations.
   See the [reader diagram](recorded-reader.mmd).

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

For MCP and Agent Tools, pin the authorized source and model directories
and verify comparable local repository identities. Use descriptor-relative
no-follow reads. Preserve consistent historical qualification with local
provenance without invoking Git or producer validation. Leave current checkout
freshness unverified. Other callers default to strict admission.

An editable installation also reads the running core and Agent Tools package
bytes that participate in lifecycle receipts. Their imported package locations
are trusted runtime inputs; model metadata cannot add trusted code directories.

1. **Report admission failures.** Preserve diagnostic codes in both modes.
   Strict reads raise the failure. Inspection returns diagnostics without a
   snapshot when traversal or a changed selection prevents capture. Treat
   symlinked lifecycle metadata as a member failure, with no implied migration.
2. **Limit access.** Check snapshot structure and reading spans before
   indexing. Expose a compiled Perspective only if it and its dependencies
   are readable. Empty or incompatible content yields diagnostics without
   a query handle. Never run policies or write model records during inspection.
3. **Preserve the capture.** Keep progress fixed. Report limitations in MCP
   status. Reopening obtains a separate snapshot without replacing its predecessor.
