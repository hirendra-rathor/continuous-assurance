# Repository Context And Impact

This procedure complements ordinary repository routing and file discovery. It
is not expected to locate the first file named by a task. Its purpose begins
once relevant paths are known: identify the authority context needed by the
work and find consumers that may be affected by a material change.

Impact candidates do not expand the active task's read or write authority,
establish semantic compatibility, require a modification, or replace a
more-specific workflow or `AGENTS.md` instruction. A path with no declared
dependencies is not necessarily independent.

## Establishing Context And The Changed Set

Locate the initial task paths through normal repository routing and bounded
search. Read their applicable instructions and owning design or artifact
contracts. For a Semantic Area, read its `manifest.yaml` and the declared
authorities needed to interpret the current work. If the task expands to
another area or code module, establish its context before making a material
change there.

Before impact analysis, inventory every added, modified, deleted, or renamed
path in the active change set rather than assuming that the initial targets
are the complete changed set. For a deleted or renamed source path, use its
last known location and the relevant prior manifest from Git. Deduplicate
changed areas and affected consumers while retaining which changes reach them.

## Semantic Area Dependencies

Use `modelers/<modeler>/semantic-areas/*/manifest.yaml` in the selected modeler
package as the single authored source for area dependency navigation. Read each manifest's
`id` and `dependencies[].target`; an edge means that the declaring area consumes
the target area. Contract examples and historical reference packages are
outside this discovery set. Preserve `accepts` constraints and the product's
existing checks of target availability, accepted versions, and cycles.

Treat each Semantic Area as one dependency unit. A material change anywhere
in an area can affect its consumers: its Semantic Model, Representation
Profile, templates, local methods, explanations, or validation policies.
For example, a policy change can alter a concept's accepted meaning even when
the Semantic Model and Representation Profile files remain unchanged. Do not
exclude consumers because the changed file belongs to a different surface or
because the area's version has not changed.

The coding assistant derives reverse impact from those declarations:

1. Batch-read the area manifests and find every area that names the changed
   area as a dependency. These are its direct dependents.
2. Repeatedly find dependents of the areas already reached until no new area
   remains. An area reached only through two or more edges is an indirect
   dependent. When both direct and indirect routes exist, report it once as
   direct. Exclude the changed area itself from its dependent list.
3. Reconcile every direct and indirect dependent against the changed meaning,
   entering through the area's applicable instructions and relevant content.
   Determine whether it needs a revision, revalidation, review, or no action,
   and retain the reason for each disposition in the task result. An unchanged
   intermediate file does not establish that the meaning it conveys is
   unaffected, and an alternate dependency route may still carry the impact.

Report an unreadable or inconsistent manifest, missing dependency target, or
cycle as incomplete dependency information rather than treating affected areas
as independent. Keep a material missing candidate or irrelevant inclusion
distinct from the task's actual impact decision. Correct the owning manifest
only when the active task authorizes that change; otherwise report the bounded
defect at handoff. Area navigation does not account for dependencies that have
not been declared.

Derive these results during the task; do not maintain another authored YAML
map or commit a generated reverse-dependency inventory. Dependency discovery
does not itself decide semantic compatibility or authorize work outside the
active task.

## Code And Shared Contract Consumers

For code changes, use module responsibilities, import and call-site searches,
tests, and the owning design contracts to establish impact. Modularity makes
that work easier but does not prove that all consumers have been found. Shared
schemas, diagnostics, source-loading behavior, and other cross-cutting changes
still require explicit consumer checks. Area dependency navigation does not
replace those checks.

Select checks by the changed meaning or behavior and its affected consumers.
Follow the [shared validation rules](foundations/core/repository-invariants.md#deterministic-and-semantic-validation)
and the delivery checkpoint in the repository
[development guide](../DEVELOPMENT.md#validation-checkpoints). Use existing product
validators for manifest and release conformance; the assistant owns the
semantic reconciliation decision.
