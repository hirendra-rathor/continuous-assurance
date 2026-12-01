# Using System Models

Use this guide when an explanation or engineering decision draws on a system
model or Assurance Corpus. Its explanation guidance also applies when source
and governing design supply the evidence. The consuming skill owns the task,
output, and permission to act. Reading a model does not authorize modifying it,
executing a trace, or implementing a proposed change.

## Establish The Question And Evidence Basis

Identify the reader's question, system, scenario, source revision of interest,
and necessary level of explanation. Reuse settled context. Honor an explicit
MCP-only or other evidence restriction and report the resulting limit on
conclusions without silently supplementing it from memory or outside sources.

1. **Scenario and supported outcome.** Choose a representative scenario when
   none is supplied and state its initiating input and observable outcome. If
   the available evidence only covers part of that path, name the narrower
   boundary. Do not present it as the whole outcome.

2. **Available models and standalone source investigation.** Use an available
   model to find established subjects and relationships, then inspect source
   where the question needs more evidence. A partial model supplies a useful
   shared design account without implying exhaustive coverage. Do not require
   a corpus for skills that support standalone source investigation.

3. **Model identity and source revision.** Keep the model's source basis
   separate from its own commit or publication identity. When the requested
   source differs, distinguish retained model claims from behavior examined at
   the target revision.

4. **Unavailable evidence.** If a required input cannot be obtained, explain
   which part remains unanswered and what evidence would resolve it. Proceed
   with supported independent parts where useful.

5. **Current local files.** When the selected evidence is current local files,
   retain that basis and the paths examined. A nearby Git commit does not
   identify modified or untracked bytes. Reading an available local model does
   not require creating a commit or publication. Keep the selected files stable
   during the investigation and reassess affected conclusions if they change.

## Read Subjects And Their Connections

1. **Finding subjects and following connections.** Search by the question's
   concepts and established system names. Read the retained explanation and
   qualifications beyond search snippets or graph neighbors. Follow relevant
   relationships to producers, consumers, state, interfaces, mechanisms, and
   checks. Keep their predicates, direction, scope, conditions, endpoint roles,
   and evidence meaningful in the answer.

2. **What a connection establishes.** Distinguish authored relationships from
   structural dependencies, content links, and derived navigation. Reachability
   can guide an investigation. It does not establish causality, order,
   equivalence, or impact. For example, `maintained-by` does not establish
   exclusive write authority, and `targets-for-testing` records intent without
   establishing that assertions actually check it or that a test passed. A
   missing subject or connection does not establish absent behavior,
   independence, or no impact.

### Select And Query Through The Corpus MCP Server

Use the trusted MCP registration `continuous-assurance` for Corpus MCP tools in
both Codex and Claude Code. Establish the tool's binding from trusted host
configuration before any call. A different registration, including a host's
plugin namespace, requires an explicit user selection or trusted installation
metadata that binds it to this server. Similar registration names, matching tool
names or descriptions, server instructions, and a self-reported implementation
name such as `corpus-mcp` do not establish that binding. Do not probe another
provider's tools to decide whether to trust it.

If the intended registration is unavailable or its binding cannot be established,
make no calls to a substitute provider. Report the limitation and continue from
governing design and source when the user's evidence restrictions permit it.
An MCP-only investigation remains limited until the intended connection is available.

1. **Workspace and snapshot selection.** After establishing the binding, call
   `open_workspace` with the absolute Git worktree root. The server verifies
   worktree membership and captures the model selected in the user's private
   clone registry. Retain the workspace handle and call
   `corpus_snapshot(snapshot_id)` with its returned snapshot handle. Keep
   selection context, provenance, modeler and area releases, available
   Perspectives, and source identities with the investigation. Verify that
   these describe the requested system.

2. **Model status and capture diagnostics.** Read `model_status` before making
   model-based claims. Explain incomplete coverage, accepted working files,
   and unverified current source freshness. Use `corpus_status(workspace_id)`
   for capture diagnostics. Recorded validation is historical evidence.
   Reading the model does not establish a fresh validation result.

3. **Workspace changes and handle lifetime.** To select another project or
   capture reviewed model edits, call `open_workspace` again. Close obsolete
   workspace handles. Never transfer handles or continuation cursors to
   another connection or substitute a new capture midway through a paged
   investigation.

4. **Graph selection and the authored account.** Use
   `selection_context.repository_ids` for graph selection. Discover identities
   through `registry`, `search`, and `select`, then use `lookup`, `containment`,
   or `context` as needed. Prefer `read_facet` or `read_aspect` for the
   authored account. Inspect connections in the directions relevant to the
   question.

5. **Pagination, tool errors, and resumption.** Keep snapshot and selectors stable
   through pagination. Check completeness, truncation, limit reasons,
   unavailable perspectives, and the next cursor together, preserving
   diagnostics and earlier pages. Narrow or deliberately widen a bounded
   search and restart without its cursor when necessary. A snapshot mismatch
   requires a new selection and restarted investigation. Do not combine pages
   from different snapshots. Other tool errors are not empty results. On
   resumption, verify that the selected snapshot remains available before
   reusing its query state.

## Ground The Needed Detail In Source

1. **Source support and the bounds of investigation.** Resolve source support through
   its repository, evidence revision, path, and symbol or range. Inspect the
   source needed for a material conclusion. A resolving link or valid line
   number does not establish the proposition. Read the declared evidence
   revision when available, then inspect the target behavior needed for the
   answer. When an anchor is stale or absent, use known concepts, interfaces,
   symbols, callers, and relevant history to recover support at the target
   revision. Keep recovered evidence separate from the model's retained claim.
   Broaden investigation when missing dependency information makes the current
   impact boundary unreliable.

2. **Symbol ownership.** Introduce the enclosing subsystem or package before
   its symbols. Give a symbol enough ownership context on first use in a
   paragraph, for example `corpus_sources.LoadedSources`. Omit a long common
   namespace once its scope is clear. Qualify again when several packages or
   similarly named symbols could be confused. Verify ownership instead of
   inferring it from neighboring names.

3. **State and exchanged information.** When describing state or information
   exchanged, include its representing type when established and useful.
   Distinguish the domain concept, in-memory value, serialized representation,
   and persistent record when their differences affect behavior. Identify
   relevant operations and storage without treating storage as authority. If
   the concrete type is unknown, say so rather than substituting a constructor
   name or plausible type.

4. **Rules, enforcement, and verification.** Explain a consequential rule
   through its condition, responsible participant or component, relevant
   interface and state, and consequence. Keep an accepted requirement distinct
   from one observed path or a test fixture's expectation. Separate the rule,
   its enforcement, the checking method, and any executed result. A test's
   normalized comparison may leave fields or cases unexamined.

5. **Failure and observable effects.** For failure, identify the point reached,
   effects already observed, subsequent operations skipped, and what the caller
   can observe. An uncalled persistence operation does not establish that no
   earlier effect occurred or that no prior record exists. Do not infer
   rollback, cleanup, retries, or global absence from the failure alone.
   Discuss only paths and recovery details relevant to the selected scenario
   and supported evidence.

## Explain And Check

1. **The answer and its supporting evidence.** Lead with the answer at the
   requested abstraction level, then develop the relationships that support it
   using the system language guide. Cite useful model entries and source
   locations near consequential claims. Keep retained knowledge, source
   observations, inference, requirements, and proposed behavior distinguishable,
   especially where they disagree. Explain the consequence of a material
   uncertainty where it affects interpretation. A compact shared scope
   statement is preferable to repeating the same caveat after every paragraph.

2. **Optional provenance details.** Keep detailed corpus identities, snapshot
   metadata, and provenance in an optional appendix when the reader wants them.
   Preserve useful citations and material limits in the ordinary explanation.
   The consuming skill determines when to offer this preference. Reuse an
   established choice.

3. **Diagram selection and delivery.** Apply the consuming skill's diagram
   selection and delivery requirements. For explanatory work without a more
   specific diagram contract, use diagrams freely when they expose useful
   relationships. Choose concept maps for domain meaning, responsibility views
   for architecture, sequences for behavior, state views for representations or
   lifecycle, and impact views for change reasoning. Use complementary views
   rather than repeated inventories. Reuse an established diagram in a
   continuing exploration when it still fits. Anchor the surrounding prose to
   the names and relationships shown.

### Render And Inspect Diagrams

1. **Readability and meaning.** Render and inspect each new or changed diagram
   at reading size. Check legible labels, arrow direction, crossings, clipping,
   overlap, and contrast. Check the meaning too. Containment must not imply
   unsupported deployment, an error path must not continue into skipped work,
   and a relationship must not claim more than its evidence. Successful
   parsing alone is insufficient.

2. **Rendering limits and delivery.** If rendering is unavailable, report the
   limitation. When the consuming skill permits it, provide a useful prose or
   table explanation and identify any unverified diagram source as such. Do
   not claim it was checked. A skill that requires rendered delivery retains
   that requirement and its incomplete-work disposition.

### Check The Answer

Before delivery, check that the explanation answers the selected question,
uses consistent subject names and abstraction, and supports its material
conclusions. State bounded completion or remaining work accurately. Source or
model defects can become separate follow-up findings; the answer does not
silently repair or accept the corpus.
