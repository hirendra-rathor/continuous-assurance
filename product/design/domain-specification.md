# Continuous Assurance Corpus Domain Specification

## Authority And Scope

This specification defines the vocabulary, semantic relationships, authoring
permissions, and integrity outcomes for an Assurance Corpus. It specializes the
[product worldview](../product-philosophy.md) and
[required product outcomes](../product-requirements.md). Its requirements describe
what corpus authors, reviewers, and consumers must be able to express, determine,
and rely on, independently of the software components that realize them.

## Required Outcome

Continuous Assurance MUST preserve a software system as a body of knowledge
that Humans can read and review and Assistants can address, traverse, validate,
and maintain. Corpus authors work in Markdown because explanatory knowledge,
rationale, and local structure remain natural to produce and review there.
The authored Markdown expresses the Corpus Graph. Deterministic compilation
makes that structure available for integrity checks, impact analysis,
cross-repository navigation, and question answering.

## Domain Intents

The following identifiers provide stable references to the outcomes that this
domain model must preserve. The later sections refine these intents into
vocabulary, relationships, and enforceable rules. A revision may sharpen an
intent without reusing its identifier for a different outcome.

1. **DI-01 — Authors express corpus knowledge in Markdown.** Humans and
   Assistants MUST be able to state explanatory knowledge and explicit
   machine-readable structure in one reviewable authoring surface.
2. **DI-02 — Machine structure is derived, not co-authored.** Deterministic
   tooling MUST derive operational graph projections and any required indexes
   or manifests from authored Markdown, without making authors synchronize
   equivalent representations.
3. **DI-03 — Every projection preserves semantic authority.** Compilation,
   validation, storage, and consumption MUST preserve the meaning and ownership
   of authored claims. A derived layer or Corpus Consumer cannot silently add,
   redefine, or repair corpus knowledge.
4. **DI-04 — Modeling axes and ownership remain explicit.** Repository,
   Modeled System, and Semantic Area MUST remain independent identities; a
   Perspective applies one Semantic Area to one Modeled System, and its
   containment and canonical claim ownership remain inspectable without
   forcing all relationships into a tree.
5. **DI-05 — Semantic Areas remain reusable and evolvable.** Each Semantic Area
   MUST govern its Semantic Model, Representation Profile, Validation Policy,
   version, and dependencies so it can be applied to many Modeled Systems and
   changed without unnecessary churn in unaffected areas.
6. **DI-06 — Relationships and evidence remain typed and traceable.** Stable
   identities, registered directed predicates, explicit endpoints, provenance,
   and source locations MUST make claim interpretation, traversal, and reverse
   impact mechanically inspectable.
7. **DI-07 — Integrity remains deterministic, enforceable, and measurable.**
   The product MUST validate both normalized Markdown facts and compiled graph
   facts before publication, distinguish invalidity from quality, and report
   reproducible diagnostics and measurements with their scope.
8. **DI-08 — Maintenance follows semantic dependency impact.** A change MUST
   preserve stable identities where meaning survives, reconsider the smallest
   sound dependent closure, leave unaffected knowledge unchanged, and converge
   on the result of a full build at the same source revision under the same
   governing contract versions.
9. **DI-09 — Consumption scales independently of persistence.** Users MUST be
   able to retrieve, compare, and trace corpus knowledge across Repositories,
   Modeled Systems, and Semantic Areas with consistent meaning, regardless of
   how a Graph Projection is stored. Storage cannot become a competing source
   of semantic truth.

## Domain Vocabulary

| Term | Meaning |
| --- | --- |
| **Repository** | A versioned source and provenance container. A Repository supplies evidence for modeling but is not itself a Modeled System. |
| **Modeler** | An independently maintained grouping of Semantic Areas and modeling workflows for constructing and maintaining a Corpus. The compact modeler is available; detailed modeling is reserved for a future implementation. Modeler identity remains distinct from package availability. |
| **Modeled System** | The bounded software system whose knowledge the Corpus represents. It is the slice of the world selected for the product's current modeling work; a subsystem may be a Modeled System when it is the chosen boundary. One Repository may support several Modeled Systems, and one Modeled System may use sources from several Repositories. |
| **Semantic Area** | A coherent scope of concepts and relationships with an ownership boundary. It governs a Semantic Model, Representation Profile, and Validation Policy that can be applied to many Modeled Systems, together with its dependencies on other Semantic Areas. |
| **Semantic Model** | The explicit definition of a Semantic Area's concepts, their meanings, relationships, and constraints. It states the competency questions, boundaries, and dependencies that explain the scope of that knowledge. |
| **Perspective** | One named Semantic Area applied to one Modeled System. Use a qualified name such as **Architecture Perspective** when the Semantic Area is not already clear. |
| **Facet Kind** | A reusable category of modeled knowledge, defined by a Semantic Area. It defines the boundary of one Facet, the permitted Aspect Kinds, and their structure and multiplicity. |
| **Facet** | One bounded, independently identifiable body of knowledge within a Perspective, classified by a Facet Kind and expressed through its Aspects. |
| **Aspect** | An independently addressable part of a Facet's knowledge whose meaning, evidence, or relationships need separate review or use. It is classified by an Aspect Kind. |
| **Aspect Kind** | A coarse semantic type of Aspect, defined by a Semantic Area. It gives that type a coherent content structure, field meanings, and relationship constraints. |
| **Claim** | A reviewable assertion that the Corpus preserves about a Modeled System or its modeling context. Its canonical owner, applicability or uncertainty, and supporting provenance must be recoverable. An Aspect may carry a Claim without requiring a separate claim node. |
| **Relationship Claim** | A Claim that uses a registered predicate to connect a source corpus unit to a target corpus unit. It is typed and directed, is normally stated between Aspects, and carries the context and provenance needed to interpret it. |
| **Representation Profile** | The field declarations, constraints, templates, and authoring conventions used to express one Semantic Area in Markdown. Its declarations preserve the Semantic Model's meanings and follow the shared Corpus Markdown Convention; they are not template-specific extraction programs. |
| **Corpus Markdown Convention** | The shared rules for explicitly expressing corpus units, typed content, and Relationship Claims in Markdown so a compiler can extract them independently of the templates that produced them. Semantic Area Layout governs its grammar, and the selected area release governs named definitions and semantic obligations. |
| **Validation Policy** | The deterministic semantic and integrity rules that instances of a Semantic Area must satisfy. |
| **Corpus Graph** | The knowledge structure of identified corpus units, their content, and their relationships, expressed authoritatively in the authored Markdown. Compilation makes this structure usable for graph operations; it does not create another body of knowledge to publish. |
| **Graph Projection** | A derived, machine-operable representation of the Corpus Graph for validation, traversal, and querying. It may be held in memory or maintained in a graph database, but is not a separately published corpus artifact. |
| **Source Reference** | An addressable link from a Claim to the repository material or other permitted evidence that supports it. |
| **Corpus Consumer** | A product capability or integration, such as Design Explorer, Assistant retrieval, impact analysis, or answer-graph generation, that consumes knowledge from the Corpus Graph. |

A released Semantic Area has one semantic version shared by its Semantic
Model, Representation Profile, and Validation Policy. These parts are released
as one contract. The version is metadata, not part of the term or a separate
domain concept. The [Versioning Specification](versioning-specification.md)
defines the release and compatibility rules.

## Selected Models And Evidence

A clone association connects one user's local Git clone to one compact or
detailed model. Its main and linked worktrees share the selection. Independent
clones of the same Repository can select different models, and multiple users
can select their own checkout of the same published model. The association
authorizes assistants connected to that user’s Corpus MCP Server to read the
selected model from any chat. The model itself identifies the
Modeled System, its source Repository and evidence, its modeler, and its
Perspectives. Those declarations travel with a model shared with another user.

Authors and readers can use the current files of a personal or shared model
before publication. Selecting the model from a worktree establishes neither
that the model describes that worktree's current files nor that it passed
validation there. Those conclusions require evidence for the source and model
actually examined. A source directory outside Git can also be modeled and
inspected with an explicitly selected model directory. It has no clone
association and cannot establish a committed maintenance baseline.

The [source authority boundary](../product-requirements.md#initial-source-and-authority-boundary)
governs file eligibility, committed-source invocation checks, and the stable-input
assumption. The uncommitted model and its committed source are distinct inputs.
Source References
MUST distinguish observations of local files from immutable evidence. Recording
a repository commit alongside local observations does not make those files the
contents of that commit. Consumers retain this limitation when interpreting
support or following an evidence locator after files have changed.

A maintenance baseline identifies the last successfully completed model result
and its verified source commit for the same scope and governing releases.
Maintenance advances it only when the semantic update, consistency work,
validation, and source-boundary checks complete successfully. Independent review
and Human acceptance remain separate judgments, not conditions for advancing
that baseline. Missing baseline evidence prevents maintenance; it does not
authorize interpreting older observations as committed evidence.

Contract conformance, semantic acceptance, and operator publication are separate
results. A local model can be inspected and independently reviewed before
publication. A failed check or unresolved claim remains visible regardless of
the storage arrangement. Operators retain authority over catalog organization,
corpus acquisition, source-to-corpus branch selection, Git history, and publication.

## Semantic Organization

Within a Corpus, the domain has three independent navigation axes:

- **Repository** identifies where source and provenance originate.
- **Modeled System** identifies the bounded system being modeled.
- **Semantic Area**, together with its version, identifies the reusable kind of
  knowledge being applied.

A Perspective is the application of one Semantic Area to one Modeled System.
It is therefore not equivalent to either a Repository or a Modeled System.
The Repository view groups the Modeled Systems for which that Repository
provides source; the grouping does not merge their identities.
Corpus Consumers MUST preserve these axes independently so a user can compare
one Semantic Area across several Modeled Systems, several Semantic Areas within
one Modeled System, or the contribution of several Repositories.

Within a Perspective, the primary containment order is:

```text
Perspective -> Facet -> Aspect
```

The Semantic Model defines Facet Kinds and Aspect Kinds; a Perspective contains
Facets and Aspects classified by those kinds. A Perspective may contain several
Facets of the same Facet Kind. The kind defines what makes one Facet a coherent
modeling boundary, so file size alone does not determine that boundary.

Each Facet is authored in one **facet file**, which contains that Facet and all
of its Aspects. A facet file cannot combine several Facets or distribute its
Aspects across files. A Facet has at most one Aspect of each kind; the Semantic
Model determines which kinds are required. Collections and table rows within an
Aspect remain its content rather than becoming independently identified Aspects.

Within a selected system root, a Facet's identifying path and an Aspect's
normalized kind name determine their addresses. Changing either requires
reference updates; changing a display title or heading capitalization alone
does not. Authors must be able to locate each unit independently without adding
another containment level.

Containment establishes ownership and navigation. It does not imply that all
semantic relationships form a tree. Relationship Claims may connect peers or
cross Facets, Perspectives, and Repositories. They may describe cycles when
their predicates permit them. Dependencies among Semantic Areas follow the
acyclic rule in the Semantic Area Contract below.

## Semantic Area Contract

The selected Modeler supplies the namespace for Semantic Area, Facet Kind,
Aspect Kind, and predicate identifiers. Modelers may use the same local names
for independently governed definitions. Consumers MUST retain the Modeler
identity when comparing definitions across Corpora; equal local identifiers do
not establish equivalent meanings.

A Semantic Area's contract captures knowledge and authoring conventions that
emerge through modeling. Once established for reuse, it MUST define three
jointly governed parts:

1. The **Semantic Model** states the problem addressed, consumer questions,
   owned concepts and relationships, boundaries, dependencies, and non-goals.
   It defines Facet Kinds, Aspect Kinds, their meanings and multiplicity, and predicate meanings.
2. The **Representation Profile** states how those semantics are authored in
   Markdown. It declares field descriptions, value types, requiredness, reference
   targets, allowed values, minimum lengths or counts, and evidence constraints.
   Its templates give each kind a reviewable layout and express its identities,
   fields, relationships, provenance, and permitted knowledge states through the
   shared Corpus Markdown Convention. It includes
   representation-specific authoring and migration instructions, not separate
   rules for compiling each template's layout.
3. The **Validation Policy** evaluates Semantic Area instances through a fixed
   source-fact and graph-fact interface. An instance is the system-specific
   knowledge in a Perspective, including its Facets, Aspects, and Claims.

The Semantic Area's scope emerges from evidence-backed modeling and the
shared meanings needed to answer its consumer questions. Exploratory modeling
MUST be able to begin before a Semantic Model or reusable Representation Profile
exists. A modeler can record provisional concepts and unresolved relationships
without presenting them as an accepted reusable contract.

A reusable Representation Profile generalizes recurring structures and
meaningful variations exposed by repeated modeling across systems. Its
templates and representation-specific authoring instructions state their
applicability and limits; the Semantic Model makes the concepts and
relationships explicit. Later modeling may justify a reviewed contract
revision. Ordinary corpus authoring uses the established contract and MUST NOT
silently change it. Publication of validated corpus Markdown requires the
applicable Representation Profile and Validation Policy to be defined.

The [Versioning Specification](versioning-specification.md) distinguishes
Semantic Area compatibility, layout support, software and workflow provenance,
and source provenance. A Perspective's version mirrors its
governing Semantic Area release. The specification's dependency rules determine
when a released contract change requires reconciliation; a changed input alone
does not establish invalidity.

Semantic Areas MAY depend on other Semantic Areas. These dependencies MUST
form a directed acyclic graph. Each dependency points from the area consuming
knowledge to the upstream area that owns it; self-dependencies, mutual
dependencies, and longer dependency cycles are invalid. An area may consume
several upstream areas. Each dependency MUST state which upstream concepts or
relationship families it consumes and the maintenance consequence of a
compatible or breaking change. If modeling reveals a cycle, the modeler must
reconsider concept ownership and area boundaries before accepting the
dependency.

A corresponding Perspective dependency records the application of an area
dependency to Modeled Systems and MUST preserve its direction. A downstream
finding may prompt review of an upstream Semantic Model without creating a
reverse semantic dependency. Changing an upstream Semantic Area can require
reconciliation of dependent Semantic Areas and their Perspectives; a change
confined to a dependent area leaves unaffected upstream areas unchanged.

## Authored And Derived Knowledge

Markdown is the authoritative serialization for corpus knowledge. Semantic
Models and Representation Profiles also use Markdown. A Validation Policy
expresses the checks that establish conformance to that authored contract.
Mechanically decidable distinctions MUST use
stable Markdown structures, such as headings, labeled fields, tables, lists,
or links, so authors explicitly declare direction, identity, ownership, and
classification rather than leaving their interpretation to ordinary prose.

The authored Markdown documents collectively express the Corpus Graph.
Publishing the Assurance Corpus publishes those documents with the required
provenance and acceptance records. A published Corpus snapshot is an immutable
revision of that Markdown and those records, not a separately serialized graph.
Operational Graph Projections MUST NOT be committed or published as separate
graph artifacts in the Assurance Corpus repository.

Graph Projections and any indexes or manifests that project authored semantic
content MUST be generated deterministically. Operational systems MAY maintain
projections in memory or persist them in a graph database for querying. Such
storage does not make that data authoritative or create another corpus
publication. Each projection MUST identify the governing contracts and whether
its corpus inputs are committed revisions or captured local files, and preserve
their semantics. Tooling must be able to rebuild or reconcile it from those inputs.
Modeling, validation, review, and inspection may use captured local files
without establishing an immutable corpus revision. Published views still
identify the published corpus revision.
Semantic corrections are authored in Markdown and validated before they are
reflected in operational projections. Operator publication remains a separate
decision.

A deliberately separate control-plane artifact, such as a Rego module, tool
configuration, or engineering boundary contract, may use its native format.
It governs only that separate responsibility and cannot redefine knowledge
owned by Markdown.

Shared corpus concepts have one authoritative definition. Semantic Area-specific
Facet Kinds, Aspect Kinds, additional concepts, and predicates are declared in the
owning Semantic Model. Representation Profiles declare their field structures
and express them through templates; they do not establish a second definition
of semantic kinds or predicates. Any executable registry derived from those
Markdown definitions remains a projection.

The authored documents MUST retain the explanatory prose alongside their
explicit units, fields, and relationships. Authors and consumers must be able to
recover the knowledge without rerunning the templates or modeling workflows
that produced it. Free-form prose is not silently promoted to a Claim. A
sentence or source symbol does not require an independent corpus identity merely
because it occurs in the source.

New domain intent, vocabulary, or policy requires explicit acceptance in its
governing specification; implementation observations supply evidence for that
decision.

## Aspect Kinds And Content

Every Facet MUST declare a Facet Kind qualified by its governing Semantic Area.
Every Aspect MUST declare an Aspect Kind qualified by that area and Facet Kind.
The Semantic Model defines the Aspect Kind's meaning, applicability,
multiplicity, and relationship constraints. The Representation Profile declares
the fields that express that meaning, including descriptions, value types,
requiredness, cardinality, reference targets, and permitted value and evidence
states. A profile MUST NOT introduce a new semantic distinction merely by adding
a heading or field. The area release governs both parts; individual Aspects do
not invent their own shapes.

Kinds SHOULD be coarse enough that reviewers recognize the whole form of the
knowledge being captured. Authors choose a kind and fill its defined structure,
rather than assemble an Aspect from a universal menu of optional fields. A
kind may contain structured or repeated fields and explicitly defined variants
when their meanings belong together. Independently addressable knowledge
remains a separate Aspect or another justified corpus unit.

An Aspect may contain nested fields, introductory explanation, and collections
when its governing profile permits them. The content MUST retain the author's
labels and organization for reading while preserving the declared field meanings.
Collections within a field do not introduce new Aspect identities.

All Aspects share identity, kind, ownership, and provenance conventions. Their
content remains specific to their kind; a different field layout does not by
itself introduce a new domain entity.

## Relationship Semantics

Relationship Claims SHOULD normally connect Aspects because Aspects
provide the useful boundary for claim meaning, evidence, and change impact.
Facet-to-Facet relationships SHOULD be derived as navigation
rollups from their Aspect relationships. An author may state a Facet
relationship only when the predicate applies to each Facet as a
whole and cannot be represented more faithfully by its Aspects.

Relationship Claims carry system knowledge, not just navigation. Authors MUST
state their identities, predicates, endpoints, conditions, and evidence in the
Markdown using the shared convention. A general Markdown link is not a typed
Relationship Claim unless it occurs in a declared relationship structure.

Perspective-to-Perspective dependencies serve a separate purpose. They expose
which knowledge application consumes another and define the boundary for
reconciliation and impact analysis. They MUST NOT be inferred solely from the
presence of lower-level Relationship Claims.

Every registered predicate MUST define:

- a stable identifier and meaning, with a short verb phrase for readers when the selected layout supports predicate labels;
- its semantic direction as a subject-predicate-object statement;
- allowed source and target node kinds, refined by Aspect Kind where applicable;
- cardinality and containment-boundary rules when applicable;
- whether cross-Perspective or cross-Repository use is permitted;
- cycle semantics;
- provenance and source-location requirements;
- the consequence of an upstream change; and
- representative valid and invalid examples.

A Relationship Claim has its own stable identity, predicate, endpoints,
applicability conditions, provenance, and source location. The initial domain
model treats it as an identified relationship rather than a separate entity. A later Semantic
Area may do so only when claims about claims, n-ary relationships, or an
independent claim lifecycle demonstrate that need.

## Validation Policy

Validation establishes whether authored knowledge conforms to its selected
contracts. Authors receive findings about both the authored Markdown and the
relationships expressed by the Corpus Graph. Area-specific authoring forms
belong in the Representation Profile; constraints on their meaning belong in
the Semantic Model. The Validation Policy enforces those rules.

A Validation Policy MUST produce repeatable results from its declared inputs.
Its result must not depend on undeclared environmental state. Findings MUST
identify stable diagnostic codes, severity, the affected subject when known,
and source locations when available, so authors can understand and correct the
reported problem. A change to validation machinery cannot silently change the
meaning of a Semantic Area's accepted rules.

## Integrity And Quality

A Corpus is publishable only when the applicable hard-integrity rules pass.
Those rules cover at least:

- Markdown parseability, shared-convention conformance, and applicable
  Representation Profile conformance;
- registered Facet Kinds and Aspect Kinds and conformance to their structures;
- unique and stable identities;
- containment and canonical ownership;
- resolvable references and permitted endpoint kinds;
- registered predicates and direction;
- Semantic Area and Perspective dependency authorization;
- acyclicity of Semantic Area dependencies;
- required provenance and source spans;
- declared cycle behavior; and
- consistency between the candidate Markdown, its governing contracts, and the
  graph projection used to validate it.

Passing these checks is necessary for publication, but does not establish that
every Claim accurately describes the Modeled System. Reviewers must assess
supporting evidence, declared coverage, and unresolved knowledge under the
applicable acceptance rules. Publication MUST retain the provenance and
acceptance records that identify the knowledge and contracts actually reviewed.

Quality measurements remain distinct from validity unless a Semantic Area
defines a threshold as a hard rule. The product SHOULD measure orphaned units,
unused dependencies, expected-relationship coverage, provenance coverage,
coupling and fan-out, unresolved or unknown knowledge, competency-question
coverage, compilation and validation cost, and incremental impact-closure size.
Each measurement MUST state its denominator and scope so results from different
Repositories, Modeled Systems, or Semantic Areas can be compared honestly.

Unknown, uninvestigated, absent, not applicable, deferred, and invalid are different
states. The Semantic Model MUST define how these distinctions affect completeness,
traversal, and publication. The Representation Profile and workflow records state
where authors express them, and the Validation Policy enforces their mechanically
decidable rules. Compact accounts inherit their source-derived basis from the model
context. They preserve material uncertainty in subject prose and unfinished
examination in construction records, without a mandatory knowledge-state field on
every Aspect.

Compact areas must preserve the distinctions in the shared
[compact completion contract](../../modelers/shared/system-model-completion.md#compact-completion).
A consumer must be able to distinguish
source inventory, subject examination, and behavioral coverage before relying
on a completeness claim.

## Corpus Consumers And Answer Graphs

Corpus Consumers MUST preserve the meaning of the Corpus Graph when presenting
its knowledge with prose and source locations. A consumer view cannot introduce
an alternative interpretation of an authored Claim or establish a semantic
change without changing the authoritative corpus knowledge.

Question-answering capabilities may derive an answer graph that identifies the
selected corpus nodes, relationship paths, assumptions, conditions, evidence,
and unresolved gaps. An answer graph records the selected local-file basis or
published Corpus revision and governing contracts from which it was derived.
It may be rendered as
Markdown or another consumer format, but it is a derived result unless a
separate workflow adds new reviewed claims and accepts them as authored corpus
knowledge.

### Snapshot Replacement

A user may request an updated corpus snapshot while continuing to use the
existing qualified corpus snapshot. The available knowledge and the outcome of
that update are distinct:

- While a replacement corpus snapshot is being prepared, the existing usable
  corpus snapshot and its associated validation report MUST remain available
  to the user. If preparation fails or is interrupted, that snapshot and report
  MUST remain available.
- The user MUST be able to distinguish an unsuccessful replacement attempt from
  the corpus snapshot that remains available. If the attempt produced validation
  evidence, that evidence MUST identify the attempted inputs and remain distinct
  from the validation report associated with the available snapshot.

A publication deliberately withdrawn from the corpus need not remain available
after a successful update. An unsuccessful replacement attempt does not itself
withdraw a publication.
