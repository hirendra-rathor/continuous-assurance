# Continuous Assurance Corpus Architecture Specification

## Authority And Scope

This specification assigns the domain's required capabilities to software
subsystems and defines their interactions, write boundaries, and architectural
constraints. It realizes the [Corpus Domain Specification](domain-specification.md)
and the product's release and provenance rules in the
[Versioning Specification](versioning-specification.md).

This is a normative target specification. Component names describe
architectural responsibilities rather than existing modules, processes, or
deployment units. Later subsystem and boundary-contract work may combine or
split implementation units without changing these responsibility boundaries.

Release numbering, source compatibility, and the distinction between software
releases and source provenance follow the
[versioning rules](versioning-specification.md). Architectural capabilities MUST
preserve those distinctions when selecting inputs, validating knowledge, and
recording execution or publication.

## Architectural Drivers

The architecture MUST support corpus authoring that is comfortable for Humans
and Assistants while making the resulting knowledge deterministic,
machine-readable, and enforceable. It must also support many Repositories,
Modeled Systems, and Semantic Areas without coupling Corpus Consumers to
Markdown layout or to one persistence technology.

Authoring and review establish the knowledge in Markdown. Compilation and
validation then prepare it for publication. These activities form an iteration
loop until the candidate is accepted; publishing it has a separate, explicit
boundary. The Markdown expresses the Corpus Graph; the remaining
representations make that same knowledge available for machine operations:

```text
Authored Corpus Markdown (authoritative)
    -> normalized Markdown AST and source facts
    -> operational graph projection
        |-> in-memory graph adapter -------------------------\
        |-> projector -> optional graph database -> adapter --+-> Graph Access
                                                                 -> Corpus Consumers
```

The in-memory and database representations are derived Graph Projections, not
separately published graph artifacts. Their adapters expose the same Graph
Access semantics. Database records may persist for operational use, but the
authored Markdown remains the authoritative representation of the graph.

## Authority And Write Boundaries

The shared workspace resolver takes the caller's source worktree and resolves
its Git common directory to the user's registered model directory. It returns
both the actual source worktree and the selected model root. CLI commands,
Agent Tools, Design Explorer, and Corpus MCP use that same selection. Each
consumer applies its own access boundary before opening the model. A read
reports a missing or unusable association without creating directories or state.

Deterministic CA software owns clone identification, registry updates, directory
allocation and preparation, and private validation receipts. It allocates a
personal model in the user's CA home or uses the directory explicitly selected
by a person or CI job. Operators acquire shared checkouts and choose their
branches and destinations. The modeling skill conveys the requested operation
and any supplied destination through the CLI, then works with the returned
roots. A program or CI job can perform the same operations without a coding
assistant. Skills must delegate filesystem setup, registry edits, and receipt
management to the deterministic tools.

Preparation validates the roots and the declared Corpus, Modeled System, source
Repository, and modeler before changing model files. It preserves existing
content and keeps the selection fixed during each run. The selected root holds
the authored model, construction and review records, and portable validation
evidence. Private receipts belong to the validating user. Grouping those
receipts by clone permits inspection while each check remains bound to the
particular source worktree, model directory, and checked inputs.

Modeling is an agentic operation invoked through skills in Codex or Anthropic
Claude app and CLI environments. The agent interprets evidence, authors claims,
reconciles meaning, and judges semantic adequacy. Existing deterministic tools
may inspect, compile, and validate the selected files. Prerequisite scripts do
not invoke modeling, and this delivery introduces no script-driven modeling
runner or generation CLI wrapper. Neither scripts nor modeling workflows own
catalog selection, cloning, fetching, branches, worktrees, submodules, commits,
pushes, merges, or publication decisions.

The installed `design-graph` skill prepares inputs and delegates one operation
at a time to a native Codex or Claude Code sub-agent. The coordinator passes its
worker the bundled operation instructions, selected runtime, and prepared
workspace. Only one worker may write the model at a time. The coordinator
reports progress and verifies the completion record before scheduling dependent
work. A separately requested independent review runs in a fresh context that
did not author or reconcile the candidate. Developers install their candidate
in an isolated host profile to exercise the same path as users.

Semantic Area and workflow maintainers write reusable contracts and methods in
their owning repositories. The Corpus Compiler extracts declared structure
without inventing Claims from prose. The Integrity Engine checks that structure
without repairing it. Operational projections remain derived; writing or
querying a projection cannot change the authored knowledge.

## Authoring And Publication Lifecycle

The [Modeling Approach Specification](modeling-approach-specification.md#operator-modes-and-reuse-across-systems)
governs exploratory and established modeling. Both use the prepared model root:

1. **Prepare inputs.** The operator selects the source worktree, scope, and
   modeler. Deterministic setup resolves the model, validates the selection,
   and establishes missing structure and context for construction. Reconciliation
   opens the existing model. The operator keeps the source, resources, and
   selection stable for the run.
   The installed CLI observes the source at each group entry and at both
   reconciliation boundaries. It records the phase start before semantic edits,
   presents any dirty-source decision to the skill, and checks the clean Git
   baseline and target when maintenance is requested. The agent relays the
   user's decision and owns the semantic work.
2. **Author and reconcile.** Agents invoke the selected skills, write model
   knowledge and construction records, and reuse deterministic support tools.
   They reconcile the supported construction scope and perform bounded author
   self-review. A run records unfinished work and known failures without
   changing their meaning because files were saved or committed.
3. **Validate and independently review.** The compiler and Integrity Engine
   produce results for the files actually captured. An independent reviewer
   assesses the same declared model and evidence basis. Conformance does not
   prove semantic adequacy; review acceptance does not publish the model.
   Reading or reviewing current files requires no committed candidate.
   Maintenance completes its own semantic update and consistency work, then
   advances the trusted baseline after passing validation and the completion
   source check. It requires neither independent review nor Human acceptance for
   that advancement; an explicitly requested review remains separate.
4. **Hand the result to the operator.** The model and its applicable construction,
   review, and validation records remain at their final relative paths. The
   operator decides whether and how to publish them through ordinary repository
   procedures. Git storage, history, branch selection, acceptance permissions,
   and catalog updates remain outside the modeling workflow.

Shared repository administration and publication procedures belong to the
operator. The modeling workflow retains source provenance and acceptance evidence
without allocating Corpus or Perspective publication counters.

Design Explorer loads a qualified model. The MCP server can also
expose the perspectives it can compile and reports the qualification of that capture.
Maintenance integrates committed-source checks, aggregate B-to-T Git
and membership analysis, reverse evidence lookup, and the installed workflow.
The agent still owns new-subject discovery and semantic impact decisions. The
Job Runner qualification exercises repeated maintenance and interruption; it does
not establish autonomous monitoring or unbounded repository scalability.

## Architectural Capabilities

### Corpus Authoring And Review

This capability supports Humans and Assistants in the selected model root under
the [Modeling Approach Specification](modeling-approach-specification.md).
It applies available templates, retains source evidence and production
provenance, and presents changes, review findings, and compiler diagnostics for
iteration. Authors correct
Markdown; they do not repair the candidate projection directly. Reviewers record
the scope, result, remaining gaps, and candidate to which their acceptance
applies. Assigned roles and permission to accept work follow the
[Personas](../personas.md).

For maintenance, this capability applies the [Partial Maintenance And Area
Upgrades](versioning-specification.md#partial-maintenance-and-area-upgrades)
rules. It retains the governing area release for partial maintenance and
records the Corpus-wide review required when adopting another release.
The compact maintenance entry point selects a shared maintenance procedure. The procedure consumes a verified B baseline and target T, an
aggregate file change account, and qualified evidence/dependency lookup results.
The agent resolves semantic identity, impact, and additions; file matches alone
cannot make those decisions. One compact run record retains the next invocation's
baseline or continuation basis. The
[workspace contract](../../contracts/continuous-assurance/model-workspace.md)
owns source checks, exclusions, provenance, and advancement rules.

### Corpus Source Loader

The [modeler reference in corpus context](versioning-specification.md#modeler-reference-in-corpus-context)
locates the package supplying the Semantic Areas. The loader checks the supplied
package against the operation's requirements under that rule, then discovers areas
in its `semantic-areas/` directory. The area releases recorded by the Perspectives
govern interpretation. The loader preserves the recorded package reference and
separately identifies the package actually supplied for reading.

For direct model selection, the Corpus Source Loader consumes the prepared root
without catalog discovery or publication eligibility checks. Construction,
validation, and inspection use its current files and retain its declared member
Perspectives. A focused view may select a subset of those members but cannot
choose their revisions independently. Operators prepare any historical checkout
explicitly; this direct path does not acquire or select a different revision.

For explicit committed capture, the operator supplies the selected repository
revision and context path. The loader binds capture to that commit without
catalog discovery or source-to-corpus branch inference. Both committed and
filesystem capture select the entrypoint's declared Corpus Layout and reject
unsupported input before interpreting members under that layout.

For contexts whose layout does not include a modeler reference, the caller
must explicitly supply one local directory containing the complete Semantic
Area set. Applications do not infer a modeler or substitute another area set. For either source of area inputs,
the loader discovers every area manifest in the supplied directory and derives
each area's identity, release, and layout from its captured bytes. Repository
checkouts and deployed packages use the same local-file interface without
requiring Git metadata.

Each Perspective's `semantic_area` and `version` declare its governing area and
release. The engine checks that conformance against the discovered set; it does
not reinterpret a Perspective under a different release. The loader rejects
duplicate area identities and unsupported layouts. Area dependencies must be
present in the supplied set, satisfy their accepted ranges, and form a DAG.
It neither downloads missing areas nor chooses another release combination.
One combined load selects at most one release of each area identity and follows
the layout-version scope in the
[Versioning Specification](versioning-specification.md#source-layout-contract-versions).
Changing software installation cannot change a supplied area selection.

The loader owns acquisition and capture. Structural interpretation, semantic
interpretation, compilation, and validation consume the captured inputs and
MUST NOT independently reacquire them. Member paths must remain inside their
declared source boundaries after symlink resolution.

Direct model capture uses local-file origins, including selected modified and
untracked corpus files. Filesystem scope and exclusions determine membership;
Git ignore rules, trackedness, and clean-tree status do not gate this operation.
The loader captures each input once and downstream stages use those bytes.
Local-file provenance does not establish immutable replay or publication.

The caller MUST keep source files, model inputs being read, selected resources,
and the model binding stable during capture and use. This assumption is not an
atomic snapshot or a concurrent-change detector. A known violation prevents an
accepted result for the affected basis. Validation and review outputs remain
outside `model/` and do not become model-source inputs.

The existing committed-capture operation is a distinct interface. When it
claims a commit as the identity of captured bytes, its clean-checkout and
change checks still apply. It must not be used as a prerequisite for direct
filesystem modeling or inspection. Semantic Area resources always use captured
local-file origins. Software schemas and shared policy libraries belong to the
executing release and remain unchanged for the process lifetime.

### Markdown Front End

The Markdown Front End parses each source into a standards-based Markdown AST.
It preserves file, source span, heading ancestry, link target, table or list
position, and other syntax facts needed by the shared convention and source
validation. It emits a normalized source-fact model so policies and compilers
do not depend on a parser library's private AST classes.

The front end owns syntax and normalization. It does not infer semantic
direction, identity, or ownership from free-form prose.

Structural layout interpretation MUST reuse this normalized syntax. The
`source_layouts` package validates declarative directory and Markdown rules
and returns located structural records and diagnostics. Its document interface
MUST accept captured, normalized documents so integration does not introduce
another source acquisition boundary. Its filesystem interface supports direct
layout inspection; it does not establish a production snapshot. Source loading,
Semantic Area interpretation, Corpus Markdown decoding, preparation, and
compilation retain their existing responsibilities and public exchanges.
The structural reader validates layout definitions before source inspection,
aggregates independent source faults, and stops only the subtree or declaration
whose prerequisites are unusable. Inspection records do not by themselves
qualify domain knowledge.

### Corpus Compiler

Compilation for publication requires declared Representation Profiles and
Validation Policies for the modeled knowledge being published, including
knowledge developed through exploratory modeling. The [Semantic Area
Contract](domain-specification.md#semantic-area-contract) owns those
conformance prerequisites.

The Corpus Compiler applies the shared Corpus Markdown Convention to the
normalized source facts. It preserves declared identities, resolves explicit
references, materializes registered nodes and Relationship Claim edges, and
attaches typed content and provenance. It produces deterministic graph content
and ordering. The same captured source bytes, selected files and Semantic Area
releases, layout contracts, and executing software release MUST produce the
same graph projection and diagnostics. Selected files include registry sources and area policies.

Preparation binds normalized facts, decoded declarations, and resolved governing
definitions to one capture. Compilation and source validation MUST reuse that
preparation when their selections and captured inputs agree. Reuse does not
suppress independent checks or turn compilation completeness into validation
success. Standalone authoring and compilation retain the same failure boundaries.

The compiler reads explicit profile declarations through the shared convention;
it does not infer extraction behavior from placeholder text or rendered layout.
Representation Profiles supply field structures and source-conformance rules,
while the emitted corpus Markdown supplies the instance facts. The applicable
Semantic Models supply kind and predicate declarations through generated registries.

The compiler MUST combine the captured model and profile declarations before
interpreting instances. It preserves authored content structure, labels, and
source locations; validation uses the governing field definitions rather than
inferring a schema from instance values.

Successful compilation produces a complete graph projection for the declared
build scope. During candidate validation, completeness concerns compilation of
the declared inputs, not the absence of unknown domain knowledge. If
compilation cannot complete, the compiler MAY keep an explicitly marked partial
projection in the working process to support diagnostics. A partial projection
cannot qualify its Markdown for publication, even if some integrity checks pass.
Neither a complete nor a partial projection is committed as a corpus artifact.

### Integrity Engine

Validation Policies use Rego instead of a product-specific policy language.
The product MUST constrain Rego to keep validation portable and repeatable:

- policies receive only declared source-fact or graph-fact inputs through the
  interface guaranteed by support for their Semantic Area Layout;
- policy evaluation MUST NOT depend on network access, ambient files, wall
  clock time, or other undeclared state;
- results use stable diagnostic codes, severity, subject identity, and source
  locations when available;
- every rule has positive and risk-weighted negative tests; and
- an implementation escape hatch requires a named rule, rationale, equivalent
  diagnostic contract, and explicit review.

A product-specific policy language would add a parser, evaluator, tooling, and
compatibility contract without yet providing a demonstrated semantic benefit.
Reconsider that choice only if a required policy cannot be expressed or safely
bounded in Rego and the missing capability is supported by exercised Semantic
Area cases.

The Integrity Engine runs universal checks supplied with the software and Rego
policies supplied by the selected Semantic Area releases. Source policies
consume normalized Markdown facts before corpus publication. Graph policies
consume node, edge, provenance, registry, dependency, and corpus-revision facts.

Support for a Semantic Area Layout MUST include the policy-facing fact shapes
and meanings, shared helper functions, diagnostic results, prerequisite rules,
and bounded evaluator capabilities. The supported layout contract guarantees
this interface to independently supplied area policies.
Rego bodies remain opaque to structural layout reading. The engine supplies
facts through that interface and checks that policy modules and inputs belong
to the same captured area selection. It MUST NOT require equality with the
software release that originally produced the area or corpus.

Software developers may change internal graph or syntax representations while
preserving the supported policy interface. They adapt those representations at
the evaluation boundary and qualify retained area policies against it. A change
that cannot preserve the promised interface requires a Semantic Area Layout
change and the applicable migration; removing a version field alone does not
establish policy compatibility. These guarantees also cover shared library
functions imported by area modules and permitted evaluator built-ins.

The engine validates each Aspect against its declared Aspect Kind and checks
Relationship Claim endpoints against the predicate's permitted semantic kinds.
An unknown kind, an undeclared content field, or an invalid field value must
produce a diagnostic rather than be silently dropped or reinterpreted.

The engine returns validation results tied to the candidate Markdown and
governing contracts used to construct the projection. It does not complete a
partial projection or change its content to make it pass. If authors correct
the Markdown, the Corpus Compiler regenerates its projection and the Integrity
Engine validates it again.

The engine MUST reject self-dependencies and cycles in the Semantic Area
dependency graph and verify that corresponding Perspective dependencies follow
the declared area direction. Relationship Claims use their own predicate cycle
rules, so cycles in modeled system behavior do not by themselves violate the
Semantic Area dependency rule.

The engine aggregates independent diagnostics when their prerequisites remain
valid and stops a dependent check when continuing would create misleading
cascades. Every diagnostic carries a stable code, severity, responsible
Semantic Area or universal rule set, affected identity when known, and source
location when available.

### Recorded Validation Production

Agent Tools records the latest modeling attempt separately from
captured model inputs. It invalidates prior current qualification before candidate edits,
retains the evidence required by the selected layout, and publishes the resulting outcome only
after source-boundary checks and record writes succeed. It records the declared
modeled-source Git revision separately from external model-storage provenance.
Compilation and low-level validation remain usable without mutating this state.
The Versioning Specification owns the layout and migration requirements.
Recorded conformance neither supplies semantic acceptance nor publishes a model.
The modeling workflow retains check categories, diagnostics, and the checked basis in its state
and validation files. Each
completed phase and the successful baseline preserve their own evidence. YAML
owns normalized facts and authority, while Markdown owns semantic examination,
review conclusions and still-relevant maintenance amendments.

### Retained Production And Acceptance Evidence

The operator retains the selected model's Markdown, context, construction
records, validation evidence, and independent review results together.
The records identify the files consumed, source scope, Modeled Systems,
Perspectives, modeler and area releases, layouts, executed software and policies,
review basis, and remaining gaps. Git context cannot identify uncommitted source
bytes as a recorded commit's contents.

The [Versioning Specification](versioning-specification.md#production-provenance)
defines the retained source basis and governing releases. A later projection
rebuild retains its own execution evidence without replacing the evidence of the
accepted model. The operator chooses the publication procedure.

### Graph Access

Graph Access is the sole query boundary for Corpus Consumers. It supports
identity lookup, typed traversal, containment, dependency and reverse-impact
queries, provenance retrieval, cross-axis filtering, and retrieval of the
Markdown explanation behind an extracted fact. Its semantics remain the same
across persistence adapters. Consumers select the current model files or an
operator-prepared model and receive qualified members with explicit
missing or blocked Perspectives. Neither
Graph Access nor a consumer reconciles knowledge or searches for a compatible
combination of historical Perspectives.

The initial adapter SHOULD operate on an in-memory graph projection. Graph
Access obtains qualified scopes from captured local model files or an explicitly
selected published Markdown revision through the shared compiler path, using supported layout
contracts and the selected Semantic Area releases. The original producer's
software release is provenance, not a required reader version. Each rebuild
records its executing release without changing the publication record.
It MAY reuse a validated candidate projection when the authored inputs and
governing contracts match the published records; otherwise it rebuilds the
projection. No committed graph file is needed for either path.

This keeps deployment simple while query shapes, scale, and update patterns are
measured. Corpus Consumers MUST NOT rely on adapter-specific query languages or
database identifiers. Rebuilding a projection does not publish a new Corpus
revision.

The shared Corpus Runtime MUST retain captured snapshots and coordinate loading
and replacement independently of application presentation. One assistant MCP
registration launches a stdio process independent of project paths. Each client
connection can select several immutable captures through `open_workspace`.
The user's private clone registry establishes read authority. The server verifies
the requested worktree against the registered clone and captures the selected
model within pinned directory boundaries. It rechecks the association and
directory identities before retaining the capture and before serving each read.
A changed selection invalidates its affected captures. The shared reader
preserves recorded evidence and reports current checkout freshness as unverified.
Closing a workspace invalidates its snapshot and cursors. Closing the connection
releases its captures.
The supported design has no transport bridge, detached worker, endpoint registry,
or process kept warm across sessions.

Design Explorer consumes the shared runtime in process and retains its application
HTTP boundary and explicit Reload operation. It may also browse an unchanged
model using internally consistent recorded passing qualification
when source, resource, or storage applicability has drifted. That view requires
complete graph preparation and an explicit stale-qualification warning; it does
not establish current conformance or alter producer records. The MCP server can inspect readable
perspectives when current qualification is unavailable. It identifies the inspection-only
capture and any unavailable perspectives.

#### Preparation And Consumption

For consumption that requests recorded validation, the shared Corpus Runtime
admits the selected workspace using its latest whole-model health record and
the modeled-source Git boundary. It compares the recorded source revision with
the calling worktree's HEAD and checks that worktree's cleanliness. A claim
about a committed model additionally requires a clean model checkout at the
storage revision verified by the reader. The producer's pre-attempt storage
observation is separate from that publication revision. A model outside Git
can qualify from its checked local files. This admission mode is separate from
direct authoring and inspection, which retain their filesystem capture contract.

After admission, the runtime captures and compiles once through shared graph
preparation without invoking the Integrity Engine. It retains recorded validation
separately from current preparation and storage provenance. A missing, unreadable,
nonpassing, or mismatched record cannot qualify a new snapshot. The runtime does
not repair the record, derive health from older reports, or mutate Git state.
For a lifecycle-qualified model the reader verifies the captured candidate, semantic records,
governing resources, and recorded validation against the receipts. A release-based receipt
identifies bundled resources by contract and binds mutable inputs by content.
Manual edits cannot retain qualification. These checks establish current
applicability; semantic truth still requires the model review workflow.

The runtime retains a build result with loading and compilation outcomes,
candidate graph facts, validation coverage, executed checks, diagnostics, and
input provenance. Failed preparation MUST remain inspectable even when no
Perspective qualifies for consumption.

A qualified corpus snapshot supplies graph records, matching captured content,
document syntax needed for reading and navigation, resolved governing definitions,
consumer provenance, and query scope availability. It MUST NOT require the
acquisition object or the full build report. Build and snapshot identities
associate served knowledge with its evidence and remain distinct from repository
commits and governing releases.

Qualification verifies this association before runtime consumption. It MUST
reject mismatched inputs or evidence, invalid captured spans, and availability
without the required successful checks. Only qualified scopes are served;
independent available Perspectives may survive a partial build. Returned mutable
values MUST NOT alter retained graphs, content, definitions, availability, or
reports. Internal consumers reuse the qualified snapshot and query resources;
serialized exchanges still require validation at their receiving boundary.

The Corpus Runtime is responsible for satisfying the domain's
[snapshot replacement requirements](domain-specification.md#snapshot-replacement).
It owns candidate preparation, the decision to accept or reject a replacement,
and the retention of active snapshots and failed-attempt evidence. Application
adapters present those outcomes to their consumers and declare which captured models
must remain available after replacement.

#### Source-to-Design Impact

Graph Access derives code-to-design navigation from Source References and their
authored uses as Aspect evidence or Relationship Claim evidence. The index is
part of the projection for one selected Corpus revision; authors do not maintain
a second inverse mapping or an implementation Facet solely for navigation.
Evidence identifies support. A claim that code represents state, enforces an
invariant or authorizes a transition remains in its owning design assertion;
the index MUST NOT infer that role from the presence of a citation.

For supported source-code locators, the projection records repository identity,
analyzed revision, normalized file path and any declared range, together with
the Source Reference identity and its authored consumers. It preserves the
distinction between direct Aspect evidence, Relationship Claim evidence and
subsequent dependency traversal. Unsupported locators remain explicit retrieval
limits rather than guessed file mappings.

A change-impact consumer matches changed files against these locators and asks
Graph Access for directly supported assertions and their declared consumers.
Range matching requires correspondence between the analyzed source revision
and the change's base revision; line numbers from different revisions MUST NOT
be treated as interchangeable. Renames and deletions retain the prior path and
revision when identifying affected evidence. Where narrower correspondence is
unavailable, results retain that limitation instead of claiming range precision.

Each candidate result retains its source reference and the authored connections
that explain its inclusion. Matching and traversal identify candidates for
review, not design violations. The consumer compares the proposed change with
the retrieved assertions and qualifications before presenting review feedback.
An unmatched change supplies no evidence of absence of design impact; new code,
missing source references and incomplete corpus coverage remain possible.

### Optional Graph Database Projection

A graph database adapter MAY be introduced when measured cross-Repository graph
volume, traversal latency, concurrency, or operational query requirements
justify it. A projector loads the compiler's operational representation of a
selected published Markdown revision into the database. It preserves the
authored identities, relationships, and typed content, and records the corpus
revision and governing contracts without adding semantic facts. The database
may persist these derived records for operational use; its contents are not
committed to the Assurance Corpus repository or published independently.

The adapter MUST isolate projections or replace them atomically and reject
mixed-revision data. It must support reconciliation against a projection
rebuilt from the same published Markdown and governing contracts. Direct
database mutation is not a corpus-authoring or repair path. Rebuilding the
database from those inputs MUST restore the same observable Graph Access
behavior.

### Corpus Consumers

Design Explorer, Assistant retrieval, impact analysis, quality reporting, and
answer-graph generation use Graph Access. A Corpus Consumer may choose a
focused view and join structured facts with authored prose, but it does not own
a separate Markdown parser or predicate interpretation.

Each Design Explorer process opens the model selected for its source worktree.
It opens the Modeled System overview and presents each Perspective as the
application of a Semantic Area to that system. Repository, Modeled System, and
Semantic Area remain separate domain identities, with area versions and source
provenance retained in every page response. Ordinary reading identifies the system,
Perspective, and topic without repeating technical metadata. The overview’s
Graph details disclosure retains governing releases and capture provenance;
article source disclosures and graph inspection retain supporting evidence.
Stdio MCP uses the shared selection for read-only inspection and any applicable
recorded qualification. Generic views discover
named kinds, fields, and predicates from area definitions. A specialized view
that interprets an area-owned predicate must use an explicit area binding or
declare its supported area meaning; structural graph compatibility alone does
not establish that interpretation.

Operator-facing views use the version and revision references defined in the
[Versioning Specification](versioning-specification.md#digests-and-operator-facing-identity),
with repository commit IDs available as secondary technical detail.

## Compilation And Validation Lifecycle

Each candidate build follows this order within the authoring and publication
lifecycle. Running the build does not authorize a merge:

1. **Resolve inputs.** Capture current model files, or use an explicitly selected
   committed-capture operation, together with the source boundary, Modeled
   Systems, Semantic Areas, and policy bundles for the build.
2. **Parse and normalize.** Produce source facts and syntax diagnostics from
   Markdown ASTs.
3. **Validate source contracts.** Evaluate universal source rules and
   Semantic Area source policies for inputs that parsed safely.
4. **Construct the graph projection.** The Corpus Compiler applies the shared
   Markdown convention and the node, Aspect Kind, and predicate declarations
   to produce a complete candidate projection with provenance. A partial result
   remains diagnostic output.
5. **Validate graph integrity.** The Integrity Engine evaluates the candidate's
   identity, ownership, references, relationship semantics, dependencies,
   cycles, completeness, and freshness without changing its content.
6. **Retain results.** Keep the Markdown and validation records that identify
   the consumed inputs and governing contracts. The graph projection remains
   operational working data. Semantic review and operator publication remain
   separate decisions under the lifecycle above.

Incremental compilation uses the same stages and contracts. It may restrict
work to changed sources and the smallest sound dependency closure, but it MUST
produce the same semantic result as a full build at the target revision using
the same compilation inputs and software release, apart from deliberately
preserved identities and review history. Missing or
untrusted identity, coverage, or dependency data widens the build boundary and
produces a diagnostic explaining why.

Incremental compilation does not waive the Corpus-wide review required for a
Semantic Area upgrade. Reusing unaffected content or checks follows the
Versioning Specification's maintenance rules; the review still accounts for
the whole Corpus governed by that area and affected dependent knowledge.

## Corpus Markdown Convention

The compilation contract is shared across Semantic Areas. Corpus Layout owns
the directory organization and context boundary. Semantic Area Layout owns the
grammar for area declarations and instance Markdown; the selected area release
owns the named kinds, predicates, fields, and semantic obligations expressed
through that grammar. The Corpus Markdown Convention defines how
normalized Markdown structures declare a corpus unit's identity, node kind,
semantic kind, owner, typed fields, explanation, and references. It also
defines how a Relationship Claim declares its identity, predicate, source,
target, interpretive context, conditions, and evidence. The front end supplies
source spans without requiring authors to maintain line numbers.

Representation Profile templates MUST emit these declarations using the shared
convention. They may organize explanatory content for their readers, but MUST
NOT require a template-specific parser or mapping program. The authored
Markdown and its selected system context supply the instance facts. The front
end derives identity and ownership from corpus paths and normalized kind
headings through the shared convention, and emits those fields explicitly. The
compiler also uses registered semantic definitions to interpret and validate
the facts. It does not rerun modeling workflows or inspect the modeled system
to invent missing knowledge.

The convention MUST distinguish ordinary prose and navigation links from
declared facts and Relationship Claims. It MUST define typed scalar,
structured, and repeated content, reference resolution, ownership, and
permitted derivations such as containment. A shared encoding for structured
content does not make all fields valid for every Aspect Kind.

Concrete Markdown syntax and serialized engineering interfaces are detailed
design decisions. Their qualification MUST exercise distinct Aspect Kinds and
relationship cases. Those contracts do not establish a second authored YAML or
JSON representation of corpus facts.

A facet file declares one Facet and all of its Aspects. The Facet names its
Perspective as owner; each Aspect names that Facet. The compiler preserves the
declaration locations so validation can reject multiple Facets in one file or
Aspects declared outside their Facet's file. Generic context nodes use the
shared node declaration; Facets and Aspects have dedicated declaration forms.

## Corpus Node Registry

The Corpus Node Registry defines the universal node kinds needed to preserve
identity, containment, provenance, reuse, and cross-Perspective traversal:

| Node kind | Architectural meaning |
| --- | --- |
| `repository` | A versioned source and provenance container. |
| `modeled-system` | The bounded software system represented by corpus knowledge. |
| `semantic-area` | A scope of concepts and relationships that governs a reusable contract. Its Semantic Model, Representation Profile, and Validation Policy share one semantic version recorded as metadata. |
| `perspective` | One Semantic Area applied to one Modeled System. |
| `facet` | One bounded body of knowledge within a Perspective, classified by a Facet Kind. Several Facets may share that kind. |
| `aspect` | One independently addressable part of a Facet's knowledge, with a declared Aspect Kind and content that conforms to that kind. |
| `source-reference` | A resolvable provenance anchor. |

A Semantic Area may register additional node kinds only when a Corpus Consumer
must independently identify, relate, evidence, validate, or review that kind.
The compiler MUST NOT turn every heading, paragraph, sentence, or source symbol
into a node merely because the AST exposes it.

The common Aspect record carries stable identity, Aspect Kind, containment,
and provenance. Its content uses the complete structure declared for that
kind by the owning Representation Profile, preserving the Semantic Model's
meaning and checked by its Validation Policy. The shared record does not
contain a universal collection of optional domain fields.

The compiler preserves the declared structure and value types. Graph Access
exposes the Aspect Kind and its content without flattening distinct kinds into
one undifferentiated field set. Kind declarations are governed by their Semantic
Area release; they are not independently versioned for each Facet or Aspect.

## Corpus Edge Registry

The Corpus Edge Registry defines these shared structural and provenance
predicates with their semantic directions:

| Subject | Predicate | Object | Meaning |
| --- | --- | --- | --- |
| `repository` | `provides-source-for` | `modeled-system` | The Repository contributes governed source evidence to the Modeled System. |
| `semantic-area` | `depends-on` | `semantic-area` | The subject Semantic Area consumes concepts or relationships owned by the upstream object Semantic Area. These edges form a directed acyclic graph. |
| `perspective` | `models` | `modeled-system` | The Perspective represents the Modeled System through its applied Semantic Area. |
| `perspective` | `applies` | `semantic-area` | The Perspective instantiates the Semantic Area contract. |
| `perspective` | `contains` | `facet` | The Facet belongs to the Perspective. |
| `facet` | `contains` | `aspect` | The Aspect belongs to the Facet. |
| `perspective` | `depends-on` | `perspective` | The subject Perspective consumes knowledge owned by the object Perspective in the same or a related Modeled System. When applying an area dependency, it preserves the declared area direction. |
| `aspect` | `grounded-by` | `source-reference` | The source reference supplies direct support for the Aspect. |

Containment and applicable provenance edges may be compiled from structures
declared through the shared Markdown convention. Dependency and Relationship
Claim edges require authored declarations; derived navigation rollups are
distinguished from those Claims.

Aspect-to-Aspect Relationship Claims carry the modeled system knowledge.
Their predicates are declared by the owning Semantic Model rather than placed
in one universal list prematurely. Each registration provides the direction,
permitted endpoint node kinds and Aspect Kinds, cardinality, cross-boundary
rules, cycle behavior, provenance obligations, maintenance consequence, and
policy tests required by the Domain Specification. A compiled Relationship
Claim is an edge record with identity, explicit endpoints, conditions, and
provenance; it is not initially a separate node or an untyped hyperlink.

Facet relationship rollups are derived from Aspect relationships and are
marked as derived by Graph Access. An authored Facet relationship remains
available only for a predicate registered as applying to whole Facets.

## Multi-Repository Identity And Composition

Canonical identities include enough namespace to distinguish Modeled Systems,
Semantic Areas, Perspectives, and local entries across selected Repositories.
Composition retains the selected Modeler alongside area, kind, and predicate
identifiers so independently defined names from different modelers remain distinct.
The front end derives Facet and Aspect addresses from the selected system
namespace and the paths and normalized kind headings defined by the Corpus
Markdown Convention. Changing an identifying path or normalized kind name
changes the address and requires reference updates, even when the modeled
meaning survives.
Display titles and source-code symbol names do not change an address unless
its identifying structure also changes.

Graph Access may compose projections of several published Corpus revisions for
comparison. It preserves each corpus identity, revision, and governing contract
reference, and never merges equal-looking local identifiers without an explicit
identity mapping. Cross-Repository relationships identify both endpoint
namespaces and comply with the predicate's boundary rules.

## Engineering Contracts And JSON Schema

Normalized source facts, operational graph projections, diagnostics, query
requests and results, database projection records, and answer graphs become
engineering contracts when they cross independently owned component, process,
or storage boundaries. Each such contract MUST be stored under `contracts/` and
use JSON Schema when its serialized objects are JSON or YAML. The contract
defines identity, required fields, and validation for the exchange. A component
or process boundary alone does not require an independent compatibility version
when both sides ship in the same software release. The independently supplied
area-policy interface follows the layout-support guarantees above.

These schemas do not belong to a Semantic Area Validation Policy and do not
define world knowledge. Implementation-local data structures do not require a
repository contract merely because they resemble an exchanged object.
An exchange schema for a graph projection does not require that projection to
be stored or published as an Assurance Corpus artifact.

## Architectural Constraints And Deferred Choices

Downstream work MUST preserve these constraints:

- Authored corpus Markdown remains the authoritative specification.
- Corpus authoring uses the selected model directory. Its contents have the
  same meaning in personal and shared storage. Operators own repository
  administration and publication.
- The normalized AST interface insulates semantic compilation from a parser
  library.
- Shared Markdown declarations determine extraction; profile comments declare
  field constraints, while template layout supplies no separate compilation program.
- The Markdown expresses the Corpus Graph; its operational projections are
  deterministic and reproducible from declared inputs.
- Rego evaluates bounded facts and cannot acquire undeclared state.
- Corpus Consumers use Graph Access rather than parsing Markdown or querying a
  graph database directly.
- A graph database remains an optional operational projection and never owns
  semantic truth.
- Derived YAML and JSON are generated rather than co-authored with Markdown.

Detailed design may select the implementation language, parser, internal graph
structures, exchange representations, in-process versus separate-process
boundaries, graph database product, and physical deployment topology while
preserving this specification's responsibilities, contracts, and decision and
write boundaries. A graph database still requires the measured need established
under [Optional Graph Database Projection](#optional-graph-database-projection).
Existing implementation choices remain recorded at their component or contract
owner; they are not unresolved merely because this specification delegates them.
