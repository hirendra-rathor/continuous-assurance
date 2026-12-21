# Continuous Assurance Product Requirements

## Source-Based Specification Reconstruction And Maintenance

### Purpose And Product Boundary

Continuous Assurance must construct and maintain an Assurance Corpus that
describes a software system from its repository source code. The Corpus must
organize that knowledge through the perspectives and ownership boundaries in
the [Software-System Specification Landscape](product-philosophy.md#software-system-specification-landscape),
retain the source basis for its conclusions, and remain maintainable as the
software changes.

This document defines the required product result and its correctness
properties. It does not prescribe an extraction algorithm, artifact schema, or
execution workflow. A bottom-up analysis that begins with source-level units
and combines their supported meanings is the initial approach, but the product
requirement is the resulting coverage, usefulness, traceability, and
maintenance behavior rather than one mandatory traversal strategy.

### Compact And Detailed Modeling

The product distinguishes two modeling approaches. **Compact modeling** is available
in this release. It presents the system’s design from Domain through Verification for
Human understanding and review. The Assistant explains that account, follows its
relationships and evidence, and investigates further detail for the Human when
needed. Retain useful intentions, rules, subjects, and supported connections; do not
pre-author exploration routes or detailed design-consistency assessments.

Compact Verification identifies the kinds of production tests that exist, their
intended focus, and source locations a reader can inspect. Supported relationships
connect those tests to subjects in Domain, Architecture, Subsystem Design, and
Subsystem Interfaces. Test declarations, scenarios, setup, and invocations must
establish those intended targets without analysis of assertions or oracles.
State Management subjects are not Verification targets. The model does not judge
whether assertions correctly examine an intention, how deeply a test checks it,
or whether the tests are complete or sufficient; the investigating Assistant
examines those questions when asked. This boundary leaves state reader/writer
discovery and configuration consumer discovery unchanged.

**Detailed modeling** is intended for a more detailed, source-backed account that
supports systematic design-consistency and behavioral-coverage analysis. It is
work in progress for a future release, with scope and priorities to be shaped by
community feedback and experience with compact modeling. No detailed implementation
or operational completion contract is supplied in this release.

Each implemented approach must be useful and loadable on its own. The approaches
are not lifecycle stages of each other; a future detailed model must not inherit
completion or acceptance merely from a compact model. The modeling approach,
governing Semantic Area releases, source scope, and coverage remain visible.
The operational requirements below govern the available compact modeler.

### Selected Model Workspace

For each user, a Git clone has one active model. A developer can ask a coding
assistant to model a fresh clone from its main worktree or a feature worktree.
Continuous Assurance creates a personal model in the user's home directory
without asking for a storage location or modifying the source checkout. The
CLI, assistant skills, and Design Explorer can then open it from any worktree
of that clone, including worktrees created later. Assistants connected under
the user’s CA profile can read its registered models from any chat. Removing the worktree where
modeling began preserves the model. A second clone of the same repository can
have its own model for an independent experiment.

A developer can instead associate the clone with an existing model in a local
checkout of a shared assurance-models repository. Teammates associate their
own clones with their own checkouts of that model. A CI job can name its
destination in the shared checkout before construction begins. If CA cannot
use the requested directory, the job must report the destination and fail.
Personal and shared models support the same modeling and reading operations.
Operators manage the shared repository and decide what to publish.

Construction uses the working files in the worktree the caller selected.
Maintenance uses a verified clean Git baseline and a selected target commit.
Opening a model from another branch must preserve its recorded source basis.

### Installed command-line access

The installed command must orient a new user without requiring knowledge of the
package internals. Help groups common tasks and gives concrete next commands.
Setup and health messages name Design Graph skills and the Continuous Assurance
MCP server consistently, summarize outcomes before technical detail, and provide
copyable recovery commands for the selected installation and assistant profile.
Automation can explicitly request structured setup and diagnostic results.

Users must be able to install the Python distribution into a persistent virtual
environment with one shell installer invocation. The installer must preserve an
existing environment, reject an occupied destination that is not a usable
environment, and explain how to activate the installed command. It must
verify that the command starts and reports the installed package version.

By default, the installer must use pip to select the latest compatible stable
release from production PyPI. It must require wheels for the distribution and
its dependencies and ignore local pip source settings. If no compatible stable
release is available, it must stop and explain how to select a version.
Installing a prerelease or downgrading a newer installed PyPI release requires
an explicit `--version` selection.

Users can switch between PyPI and GitHub `main` in the same environment.
`--dev` selects the development revision and cannot be combined with
`--version`. Both sources use the same default environment.

Every installation must include the Corpus MCP Server and its Python
dependencies so users can connect an assistant without installing another
package or selecting an extra. Assistant setup installs the four-skill Continuous Assurance MCP plugin through the
selected assistant’s native manager from a local catalog supplied by the wheel.
Users can discover, disable and remove it in that manager. Setup detects an installed
public skills-only edition before registering the local catalog. Toolkit refresh
respects native disablement and removal. The public catalog lists the skills-only edition.

The `continuous-assurance` Python distribution provides the `ca` command.
From a source checkout, `ca browse` starts Design Explorer so a reader can
follow the selected system’s design back to its implementation. The same CLI
validates the model’s current files, starts the stdio MCP reader, and installs
the MCP plugin. The skill must be able to
check its bound runtime and invoke the complete set of deterministic modeling
operations through that interface. Runtime readiness, workspace preparation,
model conformance, and semantic completion each have their own result.

Users must be able to inspect the installed package and bundled resource versions
with `ca version`, including whether the installation came from a package,
GitHub, or a local directory. The report includes a recorded source path or URL
and Git commit when available, distinguishes editable directories, and identifies
unavailable origin information without hiding the version report. It must not
infer an original package index or installed Git revision from current checkout
state. `ca --version` prints only the package release for scripts and startup
checks; command help must explain the distinction.

Users must be able to preview and apply updates with `ca upgrade` in the
virtual environment that runs `ca`. A preview must leave packages and profiles
unchanged. For a package installed by name, both operations must use that
environment’s effective pip configuration, including private indexes, without
adding a fallback index or exposing credentials. Pip must select compatible
wheels and upgrade dependencies eagerly. The command must distinguish a
dependency-only change from a toolkit update, an unchanged installation and
an unavailable package source.

By default, upgrades follow the installed package or recognized Git source.
Users can select a specific release or the development branch in the same
environment. Development upgrades follow the declared repository’s `main`
branch and replace the package even when its version is unchanged. The command
must identify the source, installed version and any selected Git commit.
It must reject system Python, editable installations and unknown origins
before changes. Normal output summarizes package and assistant outcomes.
Users can request installer details. Failed package commands must retain
a diagnostic log and explain how to retry or repair the installation.
If assistant refresh fails after a successful upgrade, users must be able
to retry the refresh without reinstalling the package.

### Coordinated Modeling

After installing the runtime and modeling skill in Codex or Claude Code, a user must be able to request system
model construction, reconciliation, or maintenance from the source project
without manually preparing the model workspace. The entry point must explain
the selected source, model location, scope, and intended work before changes.
It must preserve an existing model's selection and request only missing choices
that affect scope, storage, or authority. Authorization covers the selected
construction groups and reconciliation, including subject discovery within the
selected boundary. Workers record their derived scope and completed handoffs;
the coordinator verifies completion and starts the next authorized operation
without another Human approval. The coordinator states once that it assumes a
single writer and explains how overlapping runs can interfere. It proceeds on
that assumption in interactive and unattended runs, including resumption.
Maintenance updates the model after source changes under the baseline
requirements below.

Before construction, users must understand what each requested group contributes and why later groups wait for earlier findings. A maintenance briefing identifies the modeled scope, source comparison and affected work. Users must see when each construction group starts and ends, the actual outcome,
and occasional progress during longer operations. Interrupted or incomplete work
must retain its candidate and remaining obligations for continuation. Independent
review remains a separate request; coordinator completion cannot imply that it
occurred. Developers testing local changes must install their candidate in an isolated host profile and select its matching runtime. Users and developers invoke the same installed entry point.

For a small, cohesive source repository, construction may cover the whole repository by default. For a large repository with ambiguous scope, users must be able to choose concrete areas of responsibility or the entire repository before binding and inventory. Explicit intent should let either size proceed directly. The model retains the selected responsibilities and source locations for all groups and subsequent maintenance.

### Initial Source And Authority Boundary

The first product iteration constructs the specification from source code. It
must not use design documents to seed concepts, select facets, fill missing
intent, or support source-derived claims during construction. Before analysis,
the run must declare which repository files constitute its source-code boundary
and account for files and excluded or unreadable directory boundaries in the
current filesystem. Each enumerated file receives an inclusion or exclusion
disposition; an unreadable boundary leaves enumeration incomplete. The source
profile must explicitly classify ambiguous surfaces such as tests, schemas,
migrations, executable configuration, generated
sources, and build or deployment definitions rather than silently including or
omitting them.

Construction reads the files in a selected source directory. Users may extract an
archive first. Git supplies available checkout facts, including an attached or
detached HEAD, the commit, and whether working files are modified. A directory
outside Git needs no source-control identification. Before modeling modified
Git files, explain that Git history cannot reconstruct that starting point and
obtain the user's decision. Declining preserves the workspace. Accepting records
consent and permits a complete assurance model that requires reconstruction
for subsequent updates.

The caller keeps inputs stable. Modeling runs assume one writer per graph.
Check the whole source checkout at each construction group entry and at
reconciliation entry and finish. Ordinary checkpoints save progress. An
unfinished start preserves the phase, completed handoffs and remaining work
even after abrupt cancellation. Resume the same work on its original source.
An observed source change during unfinished work requires a fresh construction.
A reader may query available content and must disclose its coverage and the
model's relationship to the current checkout. The
[lifecycle diagram](design/assurance-model-lifecycle.mmd) shows these transitions.

Source inventories exclude dot-prefixed directories at every depth. Regular
dotfiles remain candidates. A verified Git baseline also excludes ignored
untracked files from committed evidence. The
[workspace contract](../contracts/continuous-assurance/model-workspace.md#committed-source-boundaries)
defines the source checks.

Within this boundary, source code is authoritative for the behavior and structure
realized by the files actually consumed. A source-derived model may explain
higher-level design inferred from implementation. The governing model context
establishes that source basis once. Subject prose must distinguish an inferred
purpose from an enforced condition when that distinction changes its meaning; it does
not require a repeated knowledge-state field. Source code does not by itself
establish unrealized intent, rejected alternatives, or future requirements.

Design documentation may be evaluated only in a separate comparison after the
source-based model exists. That comparison must report agreement, omission,
stale documentation, and contradiction without allowing the documentation to
rewrite the independently reconstructed account. A document may describe
intended or future design, but the comparison must keep that status distinct
from current realization and return the tension to the software maintainer.

#### Retained Intentions And Rules

A retained intention or rule must state a supported proposition: who or what
acts, the required or observed behavior or outcome, and the scope in which it
holds. Retain evidence and any condition, known exception, or authority limit
needed by that proposition. For compact navigation, choose a bounded intended
effect or constraint; do not require investigation of all failure qualifications
or enforcement paths merely to expand its account. A topic label such as
“reliable publication” or a generic statement such as “the system handles
errors” is not sufficient knowledge for review or later source investigation.

Reducing retained detail must not turn a conditional guarantee into an
unqualified one. For example, “the publisher rejects a changed base before
merge” requires evidence of the check and its applicability; observing one
successful publication supports neither that rejection rule nor a claim that
all publication races are prevented. An unsupported intention stays qualified
as an inference or gap rather than becoming an accepted requirement.

### Consumers And Minimum Sufficient Detail

The Corpus serves all six [Continuous Assurance
Personas](personas.md): every combination of the Human and Assistant actor
kinds with the Domain Modeler, Reviewer, and Implementer roles. The persona
model owns those identities and their shared information needs; this document
owns the requirement that the Corpus be sufficient for all of them.

Perspective-specific competency questions specialize what each persona must be
able to determine. This requirement applies across every populated perspective.

The Corpus must contain enough detail for each persona to perform the work
accepted for the selected approach without reconstructing its retained knowledge
from the whole codebase. For compact modeling, the accepted work is Human
orientation and stable navigation through accurately identified subjects and
complete relationships within the declared scope. Brief Aspect accounts explain
purpose, responsibility, basic meaning, and useful source correspondence. Humans
must be able to follow that graph without an Assistant inferring missing
connections. The Assistant uses those subjects, relationships, and evidence to
investigate detailed behavior for a later question. The model does not store a
second set of navigation entry points or anticipate every future investigation.
Detailed behavioral and design-conflict analysis remain outside compact
construction’s objective. The Corpus should contain no more detail than that
work, the integrity of the model, or a named maintenance need requires. A
durable semantic unit is justified when it does at least one of the following:

- answers or materially supports a persona competency question;
- defines a reusable responsibility, state meaning, interaction, constraint,
  decision, or dependency;
- preserves canonical ownership or a relationship needed to interpret another
  retained unit;
- supplies source support, realization traceability, change-impact navigation,
  or verification evidence needed by a retained claim; or
- exposes an uncertainty, contradiction, or gap that can change a persona's
  decision or action.

A source symbol does not require its own specification entry merely because it
was analyzed. Symbols that only support another retained unit may remain as
source anchors in a realization or coverage index. Detail that satisfies none
of the admission conditions should be omitted because it increases review and
maintenance cost without increasing specification utility. When a modeler
retains additional detail, the artifact must name the consumer decision,
integrity rule, or maintenance operation that requires it.

### Completeness Contract

Modeling and publication must satisfy the shared
[System Model Completion contract](../modelers/shared/system-model-completion.md).
It defines the coverage dimensions, compact investigation obligations,
reconciliation readiness, and independent-review boundary. Compact construction
must actively discover the applicable relationships within its declared subject,
target, source, and operating scope. Consumers may interpret an omitted edge as
absence only when the current relationship coverage and any view filters are
visible; unresolved examination must remain distinguishable from absence.

### Reconstruction Requirements

#### Source-Level Semantic Extraction

Compact modeling interprets enough source to support each retained subject,
intention, rule, and relationship at the strength asserted. It does not need to
retain a complete account of every lower-level behavior. It preserves ambiguity
when source evidence does not justify one interpretation and retains the source
basis of its abstractions. Omission of detail cannot supply a missing premise or strengthen a conclusion.

#### Traceable Abstraction

Every retained component-, subsystem-, facet-, and perspective-level conclusion
must be traceable to its lower-level source basis and the relationships used to
combine that basis. The product may summarize or progressively disclose the
lower-level detail, but it must not replace the trace with an unsupported
higher-level description.

Discovery and specification authority use different orders. Source analysis
may proceed from implementation units toward components, subsystems, and
architecture. The Corpus must still publish each conclusion under the
perspective that owns its meaning. Domain defines required outcomes and
behavior. Architecture assigns system owners. Subsystem Design, Subsystem
Interfaces, and State Management describe how those owners realize the behavior.
Compact Verification identifies available tests and their intended targets.
Implementation anchors record current realization. Verification sufficiency
remains outside the compact account.

#### Responsibility And State Composition

Composition must use typed relationships. A caller does not automatically own
every responsibility of the functions it calls, and an object does not
automatically own every state meaning it can reach. The analysis must
distinguish relationships such as ownership, orchestration, delegation,
authorization, invocation, observation, data access, state mutation,
representation, enforcement, and dependency.

Composition rules must account for conditional paths, callbacks, asynchronous
flows, dynamic dispatch, recursion, and mutually dependent source regions. A
higher-level responsibility or state unit may be introduced only when the
composition creates an independently useful meaning. Otherwise, the higher
level must retain a typed relationship to the responsibility or state owner.

#### Layered And Non-Tree Organization

The Corpus must make its abstraction levels explicit so that local source
behavior can be related to components, components to subsystems, and subsystems
to system architecture. It must not force every relationship into a hierarchy.
Peer, cross-cutting, cyclic, and other east-west relationships are allowed when
they describe the software more faithfully.

#### Canonical Ownership And Typed Dependencies

Each retained claim must have one canonical semantic owner. Another entry or
perspective may consume, refine, realize, support, verify, contain, or project
that claim, but it must not maintain a second definition. The Corpus must
represent those relationship kinds and their directions explicitly enough for
validation and impact analysis; prose hyperlinks alone are not a sufficient
dependency contract.

### Construction And Maintenance Modes

The product must support these operating modes through one coherent semantic and
identity model:

| Mode | Required result |
| --- | --- |
| Fresh construction | Starting without a Corpus, account for the declared source boundary under the selected approach, construct its applicable perspectives, record gaps and exclusions, and establish a maintenance baseline when a clean Git commit supports the complete model. |
| Known-delta update | Starting from a current Corpus and one known repository change, update directly affected entries, propagate semantic impact, and leave unaffected knowledge unchanged. |
| Commit-set catch-up | Starting from a verified baseline commit B, treat the aggregate B-to-T change as one semantic update, preserving changes whose meaning spans commits, including moves, renames, additions, reversions, and deletions. |

Both maintenance modes require a trustworthy baseline bound to the selected
model, scope, and governing releases. B must be an ancestor of T; B = T is a
valid no-source-change run. Missing baseline evidence is an unmet prerequisite,
not a request to establish or migrate an older model. Clean successful completion
advances the baseline automatically once semantic work, consistency checks,
deterministic validation, and the completion source check succeed. Independent
model review and Human acceptance are not prerequisites for that advancement.
Failed or incomplete runs retain their candidate and leave the prior baseline
unchanged. Publication remains a separate operator decision.

A user may add responsibilities or locations to the qualified source scope, including at the same source revision. Maintenance examines the additions and affected existing consumers, preserving earlier coverage. Removing a model claim whose support disappeared is independent of the persistent source scope.

Ordinary source maintenance should change the repository-specific model rather
than the reusable perspectives, dimensions, and artifact contracts. The
instantiated model may still gain, lose, split, merge, or reconnect semantic
units as the software changes.

### Dependency-Driven Integrity And Efficiency

The product must validate referential integrity and the consistency of its retained
model: identities, terminology, scope, source support, and relationships must agree.
Compact modeling does not require systematic detection of conflicts or inconsistency
in the modeled system’s design. Known contradictions encountered while establishing a
retained claim must still be reported or qualified. A resolvable reference is
insufficient when its target's meaning no longer supports the dependent claim. Every
dependency kind must therefore define its maintenance consequence. A changed
relationship may require no action, regeneration of a derived projection,
re-evaluation of a claim, invalidation of support, downstream reconciliation, or
Human review.

When an owning claim changes, the product must traverse the affected dependent
closure. When only a dependent claim changes, it must not reopen an unaffected
authority. Cycles must be represented and evaluated as a connected change unit
when their claims cannot be reconsidered independently.

Maintenance should analyze only the changed source and the smallest dependency
closure that can soundly determine the result. When source identity,
dependency, or prior-coverage information is missing or untrustworthy, the
product must widen the analysis boundary and explain why selective analysis was
not safe.

### Provenance, Identity, And Incremental Correctness

Every Corpus baseline must identify its selected source root and identity,
declared source boundary, analysis time, and applicable product or Contract
version. Its records identify consumed files and the limitations of their
provenance. Source revisions are verified by the invocation's boundary checks;
optional Git context on a local observation alone supplies no such proof.
Local-file evidence retains its origin and does not establish immutable replay.
Retained claims must carry direct
source anchors or inherit them through an explicit grouping rule.

Semantic identities must remain stable across source-file moves and symbol
renames when the modeled meaning remains the same. Split, merge, replacement,
and removal must be explicit so that downstream references and prior Human
decisions can be reconciled rather than discarded.

Incremental maintenance must satisfy these correctness properties:

- repeating analysis against the same source revision and accepted Corpus must
  produce no semantic change;
- analyzing the aggregate change from B to T must converge on the same
  semantic result as fresh construction at the target revision under the same
  governing area releases, modeling methods, and declared analysis scope, except for
  deliberately preserved identities, review decisions, and recorded history;
- a reverted source change must remove or restore its semantic consequences;
  and
- a failed or interrupted update must not publish a Corpus that claims the
  target revision without completing its required integrity checks.

### Controlled Product Evolution

The reusable specification structure is stable by default, not immutable. An
analysis may expose a legitimate new facet, relationship kind, or perspective
need, or reveal that the current metamodel cannot represent the source without
distortion. The product must classify that result as a metamodel decision
rather than inventing a repository-local workaround. A structural change
requires explicit compatibility, migration, validation, and Human acceptance
before ordinary maintenance adopts it.

The source-based method must be exercised against independently designed
repositories with materially different organization, languages, runtime
models, and documentation quality. Evaluation must cover omission detection,
false aggregation, persona sufficiency, unnecessary retained detail, identity
preservation, dependency impact, and fresh-versus-incremental convergence.

Published assurance artifacts must remain within the access and disclosure
boundary of their Corpus. Source analysis must not publish credentials, private
runtime evidence, restricted findings, or third-party material that the Corpus
audience is not authorized to receive.

### Open Product Decisions

The requirements leave three product decisions for subsequent work:

1. Define the default source profile, including the treatment of tests,
   schemas, migrations, executable configuration, generated code, and build or
   deployment definitions.
2. Consolidate the six personas' cross-perspective competency questions and
   establish the review used to determine minimum sufficient detail.
3. Establish measurable performance and review-burden targets for selective
   reconstruction and maintenance.
