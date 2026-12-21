# Reading a model with recorded validation

1. **Single preparation.** The reader MUST capture and compile one
   [workspace selection](../workspace.py) without authoring validation, check
   the [recorded evidence](../../../../contracts/continuous-assurance/corpus-interfaces.md#lifecycle-qualification)
   in [admission order](../../model_lifecycle/design.md), reuse that graph and
   verify input stability before returning.
2. **Current applicability.** Strict reads check the source checkout, model
   storage and governing resources without fetching, writing or repairing.
   Design Explorer may warn about drift on a previously qualified, unchanged
   model. Callers must keep inputs stable because Git checks cannot detect
   changes undone between observations. The [reader diagram](recorded-reader.mmd)
   shows the checks and their outcomes.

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

For MCP and Agent Tools, the reader MUST pin the authorized source and model
directories, verify comparable local repository identities and use
descriptor-relative no-follow reads. It MUST preserve consistent historical
qualification with local provenance without invoking Git or producer validation.
Current checkout freshness remains unverified. Other callers default
to strict admission.

An editable installation also reads the running core and Agent Tools package
bytes that participate in lifecycle receipts. Their imported package locations
are trusted runtime inputs; model metadata cannot add trusted code directories.

1. **Admission failures.** Both modes MUST preserve diagnostic codes. Strict
   reads raise the failure. Inspection returns diagnostics without a snapshot
   when traversal or a changed selection prevents capture. Symlinked lifecycle
   metadata counts as a member failure, with no implied migration.
2. **Access limits.** The reader MUST check snapshot structure and reading spans
   before indexing. A compiled Perspective is available only if it and its
   dependencies are readable. Empty or incompatible content yields diagnostics
   without a query handle. Inspection MUST NOT run policies or
   write model records.
3. **Capture lifetime.** Progress MUST remain fixed. MCP status MUST report
   limitations. Reopening obtains a separate snapshot without
   replacing its predecessor.
