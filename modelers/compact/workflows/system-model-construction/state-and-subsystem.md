# State and Subsystem construction

During State and Subsystem construction, record the required
[subject scope](handoff.template.md#declared-subject-scope) before examining
capabilities one at a time. One investigation can then answer questions about
several subjects. Follow the [construction procedure](main.md#procedure) for
scope changes, relationship examination, and completion.

## Initial source survey

Use the classified inventory to locate major responsibilities before examining
any one capability. When the Human has supplied the complete subject scope,
navigate directly to those subjects. When discovery is delegated, survey the
eligible regions as follows.

1. **Responsibilities within each region.**
   Visit every eligible region at the level of its modules, packages, executable
   entry points, and directory structure. Where a region contains several jobs,
   use its immediate structure or composition points to distinguish them. Propose
   separate components when the jobs differ in responsibility, scope, or the
   need to reference them independently.

2. **Depth of source inspection.**
   Use listings, bounded searches, and short reads of declarations, imports,
   registrations, composition points, stores, and interfaces. Follow a reference
   only far enough to locate a responsibility, its owner, or its implementation.
   Carry an unclear responsibility into subject examination as a question.
   Keep subjects pending in the handoff when the only source reads were for this
   survey.

3. **Candidates across the three areas.**
   Apply the three areas' local methods to recognize meaningful state, local
   responsibilities and their dependencies, offered operations, configuration
   controls, interfaces, and exchanges. Distinct resource families, registrations,
   lifecycle activities, or shared work can reveal candidates. Include internal
   responsibilities alongside public entry points. Judge each by the work it
   does, independently of directory size, symbol count, or visibility.

4. **Entries in the declared subject table.**
   As you visit each region, enter candidates, supporting locations, and questions
   for their areas and Facet kinds in the handoff's declared subject table.
   Group occurrences that answer the same question and separate distinct
   responsibilities or outcomes. Keep candidates pending until examined and keep
   working survey notes transient. Later evidence may refine the recorded scope.

If the budget expires, the operator stops the run, or source is unavailable,
preserve the partial table. Name the remaining or inaccessible regions in the
handoff's limits or findings, use the applicable incomplete or blocked outcome,
and resume from those regions.

## Capability traversal

1. **Choosing a capability.**
   A traversal capability is a bounded piece of behavior that can answer an open
   subject question. Choose one from the survey or declared scope and identify its
   trigger or input, source location, and the result to establish. That result may be
   local work or a handoff. Public interfaces, internal operations, callbacks,
   lifecycle work, and eligible declarations can all supply starting points.
   Group variants when they explain the same work and connections. The declared
   scope and local methods determine whether the work also warrants a
   `local-capabilities` Facet.

2. **Paths and variants within a capability.**
   Follow one capability through the responsibilities, state uses, configuration
   bindings, and subsystem crossings that reveal its subjects and connections.
   Inspect entry points, direct collaborators, and relevant readers, writers, or
   handlers. Skim alternative paths for a different participant, state operation,
   exchange, or condition on a connection. If an error handler only rewords an
   internal diagnostic, its formatting logic needs no further inspection. If the
   handler submits failed work to a retry queue, follow the handoff far enough
   to identify the recipient and exchange.

3. **Evidence at an excluded dependency.**
   At a call into an excluded dependency, inspect the eligible caller or adapter
   for what it sends or receives. A queue client's acknowledgment can establish
   submission. Delivery or completion needs separate eligible evidence. If that
   evidence is required and unavailable, retain the gap.

4. **Traversal progress and outstanding questions.**
   Reuse evidence across the subjects it supports. Move to the next capability
   once the current inquiry establishes the subject identities, meanings,
   implementation locations, and connections it set out to investigate. Keep
   subject dispositions, justified scope changes, and outstanding questions in
   the handoff as work progresses. Before completion, revisit every outstanding
   required subject or connection through the relevant paths. Keep any traversal
   notes transient.

**Optional measurement during traversal.**
When measurement is enabled, use the method's existing activity markers with a
stable `batch` for each capability's investigation and initial authoring. Give a
bounded follow-up path its own batch when it is outside those capabilities. For
initial authoring that combines several inquiries, use a separate batch. Keep a
compact mapping of batch identifiers to the subject or question in the existing
examined-behavior section, without a traversal narrative. Retain the identifiers
across subject or turn changes and context recovery. Emit a fresh marker before
starting or resuming a capability, follow-up path, or authoring batch, including
when only `batch` changes. Keep `subject` tied to the current question and
change `purpose` when the work changes. Repairs retain the method's separate
repair batches and attribution. Source support and subject dispositions
establish what was examined under each label.
