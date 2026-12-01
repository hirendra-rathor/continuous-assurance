# Continuous Assurance Versioning Specification

## Authority And Scope

This document defines how Continuous Assurance identifies releases, evaluates
layout support and Semantic Area compatibility, and distinguishes contract
releases from source provenance. These product-wide rules govern
release compatibility and the provenance that authors,
operators, and consumers must be able to establish.

The software is unreleased. Pre-release changes may replace Corpus Layouts,
Semantic Area Layouts and releases, and software releases without preserving
support for their predecessors. Version checks still establish whether the
current software can interpret the supplied resources; historical support is
not a prerequisite for a change.

For supported values in this checkout, use the generated [version guide](../../VERSIONS.md).

## Questions That Versioning Must Keep Separate

A changed input does not, by itself, establish that a Corpus is invalid or
incompatible. Corpus Consumers MUST distinguish these questions:

| Question | Basis for the answer |
| --- | --- |
| Does the Perspective conform to the governing Semantic Area release? | Validation results for the Perspective against that Semantic Area release. |
| Can the software load the selected Corpus publication and Semantic Area releases? | The declared Corpus and Semantic Area Layout versions and the software's support for those contracts. |
| Can a dependent Perspective rely on the upstream Perspective's Claims, relationships, and coverage guarantees? | The consuming Semantic Area's dependency constraints, reference validation, and producer reconciliation of affected knowledge before publication. |
| Does the Perspective describe the Modeled System revision of interest? | The Perspective's declared source revisions, evidence, and applicability. |
| Does the Perspective use the Semantic Area release of interest? | The Perspective's declared governing release compared with the named target release. |
| Could the Perspective's knowledge or supporting records be improved? | Relevant workflow improvements, additional knowledge, or newer validation capabilities. |

A published result can conform to its original contract while lacking later
enhancements or describing an older system revision. A newer production result
is not necessarily more complete or more accurate. Quality claims require
measurements or reviewed findings, not a version-number comparison.

Version numbers are scoped to stable entity identities. Equal version numbers
on different Semantic Areas or Perspectives do not imply equal knowledge or
compatibility.

## Versioned Entities

The inventory distinguishes the entities whose numbering this specification
governs from versioned inputs whose identities it records.

| Entity | Version or revision reference | What the reference identifies |
| --- | --- | --- |
| Continuous Assurance software | One repository-wide software release. | The applications, libraries, schemas, and evaluator implementation released together, for installation and execution provenance. |
| Modeler package | Stable modeler identity (`compact` or `detailed`) and a monotonically increasing positive integer revision. | One immutable set of packaged Semantic Areas, workflows, and supporting instructions. |
| Corpus Layout | `MAJOR.MINOR.PATCH` | The structure of an independently loadable corpus and its context metadata. |
| Semantic Area Layout | `MAJOR.MINOR.PATCH` | The structure and interpretation of area declarations and instance Markdown, with the policy interface guaranteed by layout support. |
| Semantic Area | `MAJOR.MINOR.PATCH` | One shared release of its Semantic Model, Representation Profile, and Validation Policy. |
| Perspective | Its governing Semantic Area's version. | The contract followed by the whole Perspective. |
| Files used as input or evidence | Local-file origin and consumed paths, or the full Git commit ID of an explicitly selected committed snapshot. | The observed source basis; optional Git context does not identify uncommitted bytes or establish semantic compatibility. |

The Semantic Model, Representation Profile, and Validation Policy share their
Semantic Area's release. This specification assigns no separate version
counters to Facets, Aspects, workflows, or Design Explorer navigation data. Workflows
retain stable identities within a modeler package revision. Operational graph
projections retain their captured source basis and governing compilation inputs;
their runtime identifiers distinguish captures, not compatibility versions. Corpus
and Perspective publication counters are not part of the model contract. Storage
and publication of corpora in repositories remain future design work.

## Version Dependency Graph

Arrows point from a dependent or recording entity to the referenced entity.
Solid arrows state support or dependency constraints; dashed arrows record
selected inputs. No arrow implies an automatic version increment.

```mermaid
flowchart LR
    CORPUS["Selected corpus context"]
    M["Modeler package<br/>Identity and package revision"]
    P["Perspective A<br/>Governing area version"]
    W["Workflow<br/>Stable method identity"]
    A["Semantic Area A<br/>One shared release"]
    UP["Upstream Perspective B<br/>Governing area version"]
    UA["Upstream Semantic Area B<br/>One shared release"]
    BUILD["Continuous Assurance software<br/>One software release"]
    CL["Corpus Layout version"]
    AL["Semantic Area Layout version"]
    CORPUS -.->|declares members| P
    CORPUS -.->|locates area supply| M
    M -.->|contains releases| A
    M -.->|contains method| W
    CORPUS -.->|declares| CL
    BUILD -->|supports| CL
    BUILD -->|supports| AL
    A -.->|declares| AL
    UA -.->|declares| AL
    P -.->|mirrors governing release| A
    P -->|dependency identity| UP
    A -->|accepted range| UA
    UP -.->|governing release| UA
```

Semantic Area A governs its Perspective and may consume concepts owned by B.
The selected model context fixes the member set. Production records identify
which method and modeler package produced or revisited knowledge, together
with the source evidence and executing software. Readers do not assemble a
model by selecting independent historical Perspective versions.

## Initial Development

New Semantic Areas and source layout contracts start at `0.1.0` and MUST retain
major version zero until the Human accepts their compatibility surfaces as
stable. During `0.x` development, a new minor or patch release may change meaning,
fields, or obligations incompatibly. Consumers MUST NOT infer compatibility from
either increment. Dependencies explicitly
accept the reviewed release or range; selecting a different release still
requires the applicable validation and review.

Published releases remain immutable, and a changed released contract requires
a new version. Readers reject unsupported layout versions. Major zero relaxes
compatibility guarantees; it does not disable
version selection, conformance checks, or production provenance. Modeler
package revisions retain their independent sequences.

The stable patch, minor, and major compatibility rules below apply after an
explicit decision to adopt `1.0.0`. They do not constrain development releases
to preserve backward compatibility.

## Software Releases

All software from this repository shares one release identifier. Design Explorer,
Corpus MCP Server, the compiler, validators, schemas, shared policy libraries, and
evaluator configuration are developed and qualified together. The software
release records what was installed or executed; authored corpora and Semantic
Areas MUST NOT declare a compatibility dependency on it.

The software release MUST have one authoritative declaration in `[project].version`
in `pyproject.toml`. Use the same SemVer spelling for the declaration and the
release tag. Public releases use `MAJOR.MINOR.PATCH` with an optional
`-alpha.N`, `-beta.N`, or `-rc.N` suffix.
Wheels and the lockfile use the normalized Python version, for example
`0.3.0rc1` for the declared candidate `0.3.0-rc.1`. Applications
and libraries report the version from the installed distribution so execution
records and `ca --version` identify the package a user can install.

The skills-only Continuous Assurance plugin declares its release independently
in `plugins/continuous-assurance/.claude-plugin/plugin.json`. Its portable
`plugin.json` carries the same version for clients that read the Agent Plugins format.
The managed and portable Continuous Assurance MCP plugins use the installed Python
distribution’s release. The managed stdio launcher selects the environment’s absolute
interpreter. Both launchers check the expected release before serving.

The release has one shared declaration of supported Corpus and Semantic Area
Layout versions. The distributed definitions and shared layout selector establish
that support; applications and packages do not maintain separate support lists.
The unreleased product supports only the current Corpus Layout and Semantic Area
Layout definitions. Earlier development layouts and structured workflow registers
are not compatibility obligations; rebuild those workspaces with the current modeler.
An unsupported layout fails clearly rather than being interpreted using another
version. A software-release change alone requires no authored-source change.

Schemas still define and validate internal exchanges. Producers and consumers
released together MUST change together, without independent payload
compatibility versions or repeated software-version requirements. Git history
and the software release identify schema evolution. The policy interface used
by independently supplied Semantic Areas remains a guarantee of layout support,
and must remain valid when software internals change.

## Source Layout Contract Versions

Corpus Layout and Semantic Area Layout are independently versioned contracts
for source structure and interpretation. Their versions MUST NOT be derived
from the software release or a Semantic Area release.

A corpus and a Semantic Area MUST each declare the layout version that governs
its source. A Semantic Area's own release remains distinct from its layout
version. The declared layout must match the selected contract before its members
can be interpreted.

The model context selects the corpus layout and modeler package. Each area manifest declares its
own layout and release. The shared reader MUST reject missing or unsupported versions before
interpreting members. It verifies that the selected package supplies the declared areas and that
each Perspective names its governing release. The reader MUST NOT infer a missing version from
another version field, a filename, or the apparent structure of a file.

The layout with [authored labels](../../contracts/continuous-assurance/semantic-area-layout-labels.yaml)
requires a directed label for each predicate and permits a Facet kind to declare a display
name independently of its defining heading. Registered identifiers distinguish and validate
claims even when the displayed words are the same.

A combined load MUST use one Corpus Layout version and one Semantic Area Layout version. The two
versions are independent, and the selected areas can have different releases. The reader checks
each corpus root separately, including when multiple roots share a repository.

A published layout definition is immutable. Changes to accepted directory
structure, member metadata, file roles, Markdown grammar, structural rejection
rules, or the guaranteed policy interface MUST produce a new layout version.
Adding a Facet kind, Aspect kind, predicate, or field using existing declarations
changes the governing Semantic Area release without requiring a new layout
version or a kind-specific parser branch. An internal representation change
that preserves these guarantees changes only the software release. During
initial development, layout numbering supplies no compatibility guarantee.
Stable layouts distinguish incompatible changes, compatible additions, and
compatible corrections as major, minor, and patch changes respectively.

### Selected workspace layout

Preparation records the installed default layout and selected modeler in a new workspace. An
existing workspace keeps its declared layout. The source binding identifies the modeled
repository. Storage provenance identifies where the model was captured.

For a workspace that records governing releases, a wheel identifies its bundled resources by the
selected contracts. Mutable local resources also require content evidence. The recorded
validation result identifies the software release that performed the checks. A software update
with the same contracts can reuse the model. A corrected check requires revalidation before the
operator attributes a passing result to it.

## Modeler Package Revisions

A modeler groups Semantic Areas, workflows, and supporting instructions into a
reusable package. `compact` and `detailed` identify independently maintained
modeler identities. This release implements only the Compact modeler; the Detailed
modeler reservation has no package revision to resolve. Each published package
has a positive integer revision, starting at `1`. Within each modeler identity,
a new publication receives a revision greater than every previously published
revision. Unpublished edits do not allocate a revision.

The modeler identity and revision locate one immutable set of package contents.
A change to published contents requires a new revision. The number orders
package publications; it conveys no semantic compatibility or quality claim.
The package release record associates that identity and revision with its
distribution and source repository commit, including the contents of required
shared instructions. Editing shared guidance in an engine checkout does not
change a published package.

Bundled Semantic Areas retain their own identities and versions. Workflows
retain method identities; their contents belong to the modeler package revision.
Area release identity includes the
[modeler namespace](domain-specification.md#semantic-area-contract), so matching
local identifiers and versions in Compact and Detailed do not establish a
shared release. Copies of one modeler's area release across distributions must
match its canonical contents and provenance. Changes belong at the area's
owner and require a new area release; a package revision cannot override an
area's meanings or obligations.

A Corpus is governed by the Semantic Area releases recorded by its Perspectives.
Publishing another package revision does not change an existing Corpus or
invalidate its completion claims. The package revision identifies contents;
the bundled area versions retain their semantic compatibility meaning.

### Modeler Reference In Corpus Context

Corpus context records the modeler identity and package revision so readers can
locate the combination of Semantic Areas to use. The referenced package supplies
the complete area set, including dependencies. Each Perspective's recorded area
identity and version must match an area in that set. Design Explorer MUST
accept a supplied revision of the same modeler when the software supports the
Corpus and Semantic Area Layouts and the supplied areas match the recorded
governing releases, including their dependencies. A package revision difference
by itself does not establish reading incompatibility. Missing packages,
different modeler identities, and mismatched area releases remain errors.

The model's recorded package reference remains provenance. Reading records the
supplied package separately and MUST NOT rewrite the context or attribute its
methods to the model. Workflow execution and reuse of current validation evidence
may require the recorded package contents. Explorer may report stale qualification
while browsing an unchanged, previously qualified model; accepting another package
for reading does not establish a new validation pass.

Changing the package reference does not itself constitute a Semantic Area
upgrade or strengthen retained completion claims. A change to a governing area
release follows
[Partial Maintenance And Area Upgrades](#partial-maintenance-and-area-upgrades).
Workflow provenance continues to identify the methods that actually produced
or revisited the knowledge.

## Semantic Area Releases

A Semantic Area MUST release its Semantic Model, Representation Profile, and
Validation Policy together under one semantic version. The shared contract
covers concept meanings, Aspect Kinds and their content structures, identities,
predicates, permitted representations, graph interpretation, required
validation obligations, and declared dependencies. Its parts do not have
independently selectable versions within that release.

Releases use the `MAJOR.MINOR.PATCH` form and immutable-release rules of
[Semantic Versioning 2.0.0](https://semver.org/). Continuous Assurance applies
compatibility to a stable shared semantic contract at `1.0.0` or later, as follows:

| Increment | Contract consequence | Representative change |
| --- | --- | --- |
| Patch | Correct or clarify the implementation or explanation of the existing contract without introducing an incompatible obligation. | Clarify a term without changing its meaning, or repair a check for an existing rule. |
| Minor | Add capabilities while preserving conformance of existing conforming instances. | Add an optional representation structure or an advisory quality check. |
| Major | Change existing meaning or impose an obligation that previously conforming instances need not satisfy. | Reverse a predicate's meaning, remove a permitted representation, or require a previously optional field. |

A new check for an existing obligation may reveal a defect that earlier
validation missed. The maintainer MUST identify the affected rule and the
scope needing revalidation. That finding does not retroactively change the
contract, but a previous validation pass cannot establish correctness against
known contrary evidence. Introducing a genuinely new hard obligation is a
breaking change unless its applicability is explicitly optional.

Consumers MUST express Semantic Area compatibility requirements as accepted
semantic-version ranges. Selection compares the referenced release with those
ranges; it does not introduce a separate supported-or-unsupported status.
Backward compatibility does not imply compatibility in the reverse direction:
an instance using a new optional structure need not conform to an older area
release. Development and prerelease versions require explicit acceptance;
their numbering does not establish the stable compatibility guarantees above.

Changing any released part requires a new shared release; an unchanged part
may be carried into it. A maintainer MUST NOT edit a published release in place
or relabel an old Corpus as validated against a newer release without the
corresponding validation.

## Modeling Methods

A modeling workflow determines how the modeler discovers and interprets
knowledge, supports it with evidence, and reviews it. The Semantic Model governs
the concepts used; the Representation Profile governs their expression. A
workflow affects the content and quality of a Perspective without independently
redefining its Semantic Area contract.

A method has a stable identity within its modeler. The selected modeler package
revision identifies the supplied instructions, so methods have no separate
version counter. Git history records changes to a workflow between package
revisions. Lifecycle receipts retain the method identity and selected package
resources; resumption checks those resources before reusing work.

Improving a workflow without changing the Semantic Area contract does not
require an area release. New meanings, representation forms, or validation
obligations first require the corresponding area-contract change. A package
revision alone cannot authorize that change.

## Perspective Versions

A Perspective MUST identify one governing Semantic Area and use its release as
the Perspective's sole version. Authoring and validation use that selected
release for the whole Perspective. Correcting or extending knowledge under the
same area release leaves this version unchanged.

Knowledge may change incompatibly while its governing version remains the same.
Removing a referenced component requires reference checks and reconciliation;
changing its responsibility without removing its identity can require semantic
review. No version comparison substitutes for those checks or delegates them
to readers. Adoption of another area release follows the maintenance rules below.

## Production Provenance

Production and validation records identify the model and revisited scope, the
selected modeler package and method identity, the governing area and layout
releases, the actual source observations, and the executing software release.
Local-file observations remain distinct from committed source evidence. Source
Git commit identities and the trusted maintenance baseline and target remain
required where the lifecycle contract uses them to establish safe maintenance.

Retain the provenance of unchanged knowledge and identify the scope revisited
by a newer method. The most recent run MUST NOT be presented as the producer of
content it did not revisit. Rebuilding a graph creates a runtime capture identity;
it does not change the selected model's governing versions.

Captured context metadata MUST retain each corpus identity and its complete
member set, including member identities and governing area versions. Runtime
qualification may expose independently qualified Perspectives while reporting
unavailable members and their dependency blockers. Availability does not confer
acceptance on incomplete or invalid content.

### Partial Maintenance And Area Upgrades

Partial maintenance MUST use the same Semantic Area release that governed the
Perspective being maintained. Authors and validators use that release for the
changed content and the retained content. A newer workflow may revisit a
bounded scope when it accepts that same area release; partial maintenance
MUST NOT introduce a second area version within the Perspective.

Adopting a different Semantic Area release is a Corpus-wide review, not partial
maintenance. For any patch, minor, or major upgrade, reviewers MUST assess the
whole Corpus against the changed area wherever it applies, including every
Perspective governed by that area and any dependent knowledge affected by the
change. All content governed by the area must be accepted under the selected
release before the upgrade is published. Availability of a newer release alone
does not initiate an upgrade or change an existing publication.

Reviewers MAY compare the old and new area contracts to identify unaffected
content and reusable review and validation results. The review must account for
the whole applicable Corpus, while fresh authoring, detailed review, and checks
may be limited to affected content when the comparison justifies that limit.
Missing or uncertain impact information requires the broader review and checks.
Retained content is carried forward under the new governing release without
claiming that it was regenerated; earlier publication records remain unchanged.

## Dependency Rules

### Semantic Area To Semantic Area

Each direct version dependency MUST name the upstream Semantic Area and its
accepted semantic-version range. The owning Semantic Model defines the
consumed concepts and relationships; the version record does not duplicate
them. The dependency graph follows the acyclic ownership rule in the [Semantic
Area Contract](domain-specification.md#semantic-area-contract).

A compilation or validation result MUST record the release actually resolved
for each dependency. An accepted range expresses compatibility; a resolved
release records what was used. Availability of a newer release changes neither
the published dependency declaration nor an existing resolution.

For example, an Architecture area may accept Domain `0.1.0`.
Adopting `0.2.0` requires review and an updated declaration; its availability
alone requires no change to Architecture. A reviewed range such as
`>=0.1.0 <0.3.0` may explicitly accept both releases, but major zero supplies
no automatic compatibility guarantee between them.

### Workflow To Semantic Area

The selected modeler package supplies the workflows and Semantic Areas used by
a run. Production records retain the resolved releases. A method change belongs
to a new package revision; a changed area contract also requires its own release.
Package and area versions do not establish that a run's knowledge is adequate.

### Perspective To Semantic Area

A Perspective MUST identify exactly one Semantic Area release for
both authoring and validation of the whole Perspective. Its Semantic Model,
Representation Profile, and Validation Policy come from that release. Separate
authoring and validation releases, or different releases for different parts
of the same Perspective, are not permitted.

Currency is measured against a named target Semantic Area release. A
Perspective is behind that target when its recorded governing area version is
older. This version comparison establishes neither invalidity nor an
automatic upgrade. A newer target becoming
available does not alter a published record.

To adopt a target release, follow
[Partial Maintenance And Area Upgrades](#partial-maintenance-and-area-upgrades) and review the
whole applicable Corpus. The updated Perspective records the adopted area release as its
governing version, even when its reviewed knowledge stays the same.

Development releases may be incompatible even within a declared range.
Neither the version number alone nor a previous validation pass establishes
conformance to the new contract. Compatibility and conformance remain separate
from whether the Perspective is behind the selected area release.

### Perspective To Perspective

A direct dependency MUST identify the upstream Perspective, whose identity
resolves to its Modeled System and governing Semantic Area. Dependency metadata
contains the target identity without a version range or revision selector.
The selected model context determines its members;
production records retain the resolutions actually used. An external dependency
requires an explicitly supplied corpus with the target namespace and a declared
local-file or committed source basis.
Readers do not search historical revisions for a compatible combination.

Dependency direction and the selected upstream area release MUST satisfy the
consuming Semantic Area's declarations. Compilation and validation check
references, endpoint kinds, and authorization. Reviewers assess the effect of
changed Claims and coverage guarantees that deterministic checks cannot decide.
The producer reconciles affected dependents before publishing the combined
change; equal Perspective versions do not establish knowledge compatibility.

Consumed Aspects, relationship families, and applicability or completeness
assumptions remain authored in the Corpus and its governing Semantic Models.
Dependency metadata does not duplicate that knowledge. The direct Perspective
dependency remains an authored declaration; it is not inferred solely from
lower-level relationships. Unaffected content may be retained with justified
review and validation reuse under the publication and impact rules.

### Transitive Impact Without Version Cascades

Versions MUST NOT encode a tuple of all upstream versions or change merely
because a transitive release becomes available. The direct declarations and
recorded resolutions preserve enough information for tooling to derive the
dependency closure; authors do not maintain a flattened version matrix.

Suppose Perspective A applies Semantic Area A, which depends on Semantic Area
B. Releasing B does not alter A or the Perspective. When A adopts a new B
release, its maintainer assesses the consumed concepts and A's own contract.
Only a change to A's released contract requires an A release. When the
Perspective adopts that release, its maintainer reviews knowledge and
conformance, and mirrors A's selected release in its version. It never independently copies B's increment.

Impact review follows changed knowledge through direct consumers and stops
where a reviewer establishes that the relevant contract, Claims, and
assumptions remain unaffected. Tooling MUST still consider another direct or
transitive path that reaches the same consumer. Missing dependency information
widens the review scope; it does not justify declaring compatibility.

## Digests And Operator-Facing Identity

For committed inputs, the full Git commit ID identifies each selected Repository
snapshot. Source records retain the consumed paths within that snapshot without
another digest for each file. Reusing Git's snapshot identity avoids an
additional hashing pass over the codebase. A different commit identifies a
different repository revision; it does not by itself establish changed meaning or
incompatibility. A snapshot digest MUST NOT serve as a semantic dependency version.

The selected repository snapshots, paths, area releases, and executing software
release identify the inputs used to rebuild a projection. The original producing
software remains provenance, not a requirement to run that release when reading
the publication. Rebuilding with supported layouts and the selected area releases
records the new execution separately.

Semantic Area resources always identify captured local files without assigning
them a Git commit, whether supplied from a checkout or a deployed package.
Current model inputs and modeled-source evidence may also use local-file
origins. Construction records its actual source observations under the workspace
contract. A verified clean commit across group entries and reconciliation can
establish the first maintenance baseline. Source References retain their
local-file origin.
A version label does not prove that local bytes match a published
release. Local-file provenance may support modeling, inspection, and semantic
review, but it does not establish immutable replay or publication. Records must
not invent a commit or file digest. Optional Git commit
and tree observations are context, not identities for modified or untracked
bytes. Evidence revisions declared for immutable sources retain their separate
meaning.

Corpus review MUST present the named model, governing releases, declared scope,
and the local-file or committed source basis actually assessed. Source commit
IDs remain available for verification. Semantic versions do not prove that the
underlying system or source bytes are unchanged. A build that detects mixed or
damaged inputs must stop without classifying every downstream Perspective as
semantically incompatible.

## Contract Qualification

Implementations MUST demonstrate the following cases in addition to the
compilation and integrity criteria.

| Case | Required outcome |
| --- | --- |
| Software changes while supported layouts and selected sources remain unchanged. | Sources require no edits. Retained area policies receive the promised facts and helper behavior; execution provenance identifies the new software. |
| An area release adds named kinds or fields through the existing declaration grammar. | Readers interpret them without kind-specific code or a layout release. |
| A source omits its layout version, selects an unsupported layout, or disagrees with its explicit area binding. | Loading reports the fault before interpreting dependent members; it selects no substitute release. |
| An author selects a governing Semantic Area release for a Perspective. | The Perspective's `semantic_area` and sole `version` field identify that release. |
| Knowledge changes under an unchanged area release. | The next accepted publication contains the change and affected reconciliation; Perspective versions remain unchanged. |
| An area upgrade changes the governing contract. | The producer completes the applicable upgrade review, sets the Perspective's `version` to the adopted area release, and records the new validation basis. |
| A dependency is missing or a runtime scope cannot be qualified. | The result exposes the unavailable and blocked scopes while retaining qualified independent scopes; it cannot qualify an incomplete candidate for publication. |
| A consumer rebuilds a captured model. | Selection preserves its complete declared member set and source provenance, independently of runtime availability. |
| A workflow resumes after supplied resources change. | Resource checks reject reuse of the previous attempt even though the stable method identity is unchanged. |
