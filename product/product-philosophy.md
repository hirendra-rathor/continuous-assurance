# Continuous Assurance Product Philosophy

## Product Worldview

Continuous Assurance treats a software system as a connected set of
specification perspectives whose claims have distinct semantic owners. The reading order is Domain,
Architecture, Subsystem Design, Subsystem Interfaces, State Management, and
Verification. Each connects to the source
evidence for its claims. Refinement adds responsibility assignments or realization
detail, and a downstream artifact references rather than silently redefines an
upstream claim.

The Software-System Specification Landscape below makes this worldview
operational for product capabilities, modeling methods, and published
Assurance Corpora.

## Software-System Specification Landscape

### Purpose And Boundary

This product-level document defines the terminology, refinement order, and
claim-ownership boundaries shared by the design perspectives for a software
system represented through Continuous Assurance. It lets each perspective
depend on accepted upstream knowledge without copying or silently redefining
it. The companion
[source-based reconstruction requirements](product-requirements.md#source-based-specification-reconstruction-and-maintenance)
define how the product constructs and maintains those perspectives from a
repository's source code.

The landscape does not define the substantive domain behavior, architecture,
state management, subsystem internals, boundary representations, or verification
design. Those definitions belong to their perspective-specific artifacts. It
also does not prescribe modeling participants or migrate existing claims among
perspectives.

### Specification Terminology

The upstream perspective is **Domain**. It covers purpose, intentions, concepts,
participants, capabilities, and rules, including source-supported observations
and inferences. A **Domain Specification** expresses normative knowledge within
that perspective; **Domain Intent And Behavior Specification** is its fuller
name when needed to distinguish it from a data model or ontology. It defines the
desired outcome, domain concepts, participant authority, required capabilities,
policies, behavioral flows, failure and recovery semantics, terminal outcomes,
and propositions that every acceptable realization must satisfy.

A **domain requirement** is one normative claim within the Domain perspective.
Requirements may state an outcome, obligation, constraint,
prohibition, invariant, or acceptance condition. The term does not name the
whole perspective because a list of requirements does not by itself
represent the relationships among domain concepts, actors, decisions, flows,
risks, and outcomes.

A **Bounded Behavior Specification** is an independently reviewable aggregate
within the Domain perspective. It selects the domain concepts, participants,
authority, identity, lifecycle semantics, Decisions, conditions, interaction
flows, recovery rules, concurrency rules, and invariants needed for one
bounded outcome.

A **Bounded Interaction Specification** is the specialization used when the
outcome depends on actions, Decisions, or authoritative facts from two or more
domain participants. Participant interaction is the stable domain distinction;
whether a participant is internal or external depends on the later
architectural system boundary. **Protocol** remains an optional domain
classification for a reusable rule-governed interaction, not the name of the
aggregate family or of the Domain perspective. A domain may contain
several bounded behavior aggregates, and some Domain knowledge
may belong to none.

The downstream terms retain narrower responsibilities:

- an **Architecture Specification** assigns required responsibilities,
  authority, interactions, runtime roles, and constraints to system owners;
- a **Subsystem Design Specification** defines how one architecture-owned
  subsystem fulfills its assigned responsibilities and contracts;
- a **Subsystem Interfaces Specification** defines the independently governed
  semantics and representation of one interaction across owners;
- a **State Management Specification** defines the maintained or derived state
  and the state-specific mechanisms that realize required behavior;
- a **Verification Specification** defines the evidence needed to evaluate
  claims from the preceding specifications; and
- **implementation and realization evidence** identifies where accepted
  specifications are represented, enforced, exercised, or not yet realized.

### Refinement And Feedback Order

The primary refinement order is:

```text
Domain
    defines why and what must happen
        |
        v
Architecture Specification
    assigns who and where
        |
        v
Subsystem Design, Subsystem Interfaces, and State Management Specifications
    define what crosses boundaries and how each owner fulfills its work
        |
        v
Verification Specification
    defines what evidence demonstrates that the accepted claims hold
        |
        v
Implementation and realization evidence
```

This order expresses semantic dependency and refinement, not an irrevocable
waterfall. Use **upstream** and **downstream** for the authority relationship:
a downstream specification consumes and specializes an accepted upstream
basis. Use stages or review cycles for the order in which modeling work is
performed.

A downstream finding returns to the earliest specification that owns the
unsettled decision. Architecture may expose missing, contradictory, or
infeasible domain behavior. State management or subsystem design may expose an
unresolved architectural owner or boundary. Verification may expose a gap in
any earlier claim. The feedback route revises the owning specification and
then reconciles affected downstream specifications; it does not let a
downstream artifact quietly replace upstream authority.

Verification has a later detailed specification while also receiving inputs
throughout refinement. Domain acceptance conditions, architecture constraints,
boundary obligations, state invariants, and subsystem responsibilities are
verification claims before their evidence methods are designed. Verification
results may therefore reopen any earlier specification even though detailed
verification modeling follows those specifications.

### Perspective Ownership Boundaries

Each claim has one canonical owner. Another perspective may reference that
claim, state a relationship involving it, or explain how it is satisfied, but
it does not maintain a second definition.

These ownership questions guide compact modeling and future detailed modeling. Each approach
selects the knowledge it retains without transferring a meaning to a different
perspective merely to fit its inventory. An omitted concern remains outside
that model's coverage; another perspective must not silently redefine it.

| Specification perspective | Canonical ownership question | Owns | Does not own |
| --- | --- | --- | --- |
| Domain | What outcome and behavior are required or observed? | Bounded outcomes; domain concepts and objects; participant roles and authority; policies and obligations; required capabilities; interaction identity and correlation; logical lifecycle semantics; Decisions, authoritative conditions, and continuation rules; ordinary and exceptional interaction flows; failure, recovery, abandonment, and terminal semantics; domain invariants, prohibitions, and acceptance conditions | Production subsystem assignment, process placement, transport, persistence mechanisms, payload schemas, internal component design, or verification methods |
| Architecture Specification | Which system owner realizes each required responsibility, and where? | System boundary; subsystem and responsibility assignment; authority and resource allocation; required interactions; runtime and deployment topology; architectural lifecycle and failure rules; architecture decisions, constraints, and realization mappings | Domain intent or behavior, complete boundary representations, state meaning, subsystem internals, or verification evidence |
| Subsystem Design Specification | How does one architecture owner fulfill its accepted responsibilities? | Internal components, capabilities, mechanisms, local behavior, dependencies, configuration, failure handling, source realization, and local verification obligations | The subsystem's architectural identity or allocation, neighboring owners' internals, domain-policy changes, or system-wide verification sufficiency |
| Subsystem Interfaces Specification | What exactly crosses an owner boundary? | Producer and consumer semantics; requests, facts, actions, observations, and outcomes exchanged; identity, correlation, ordering, delivery, rejection, and compatibility semantics; payload representation, validation, and versioning | The domain reason for the interaction, ownership allocation, either owner's internal implementation, or proof that the integrated behavior is correct |
| State Management Specification | What state realizes the required behavior, and how is it maintained? | State elements and meanings; state authority, persistence, derivation, mutation, and observation; state-specific responsibility overlays; state mechanisms, transitions, and invariants; state realization mappings | Domain authority or continuation policy, architecture-owned subsystem and runtime identities, complete subsystem interface contracts, or system-wide verification design |
| Verification Specification | What evidence is sufficient to evaluate accepted claims? | Assurance claims; verification and qualification capabilities; environments and fidelity; scenarios and fault models; oracles; evidence artifacts; coverage composition; limitations; invalidation conditions; and readiness implications | New domain behavior, architecture assignment, state meaning, subsystem mechanisms, or implementation authority |
| Implementation And Realization Evidence | Where and to what extent is an accepted specification realized? | Exact source, configuration, schema, process, deployment, validation, and test anchors; represented or enforced behavior; divergences and gaps | Independent design intent or proof beyond the recorded evidence |

### Load-Bearing Boundary Distinctions

Domain and architecture both discuss participants, authority, interactions,
and failure, but at different decision levels. The Domain Specification states
which role may decide or act and what behavior must follow. Architecture states
which subsystem, process, integration, or store performs, records, or enforces
that role. An architecture driver may reference a domain outcome or hazard and
add an architecture-local force, but it does not redefine the domain claim.

Domain and state management both discuss state and transitions. The Domain
Specification owns logical domain state, the meaning of durable correlation,
behaviorally significant transitions, and terminal results. State Management
owns the concrete maintained and derived state, persistence,
synchronization, state-specific mechanisms, and realization of those logical
semantics. Subsystem Interfaces owns any serialized correlation record or
cross-owner state representation.

Domain and verification both discuss acceptance. The Domain Specification
owns the condition that must be satisfied. Verification owns the capability,
environment, scenario, oracle, and evidence used to evaluate it. Neither test
presence nor source realization changes the meaning of the acceptance claim.

Architecture and subsystem design both discuss components and failure.
Architecture exposes a component only when its identity changes responsibility,
authority, lifecycle, deployment, failure, recovery, or an external contract.
Subsystem design owns the internal decomposition and mechanisms that do not
change those architectural decisions.

### Cross-Perspective Traceability

The intended forward trace is:

```text
domain outcome, hazard, obligation, or policy
    -> required capability, authority, lifecycle rule, or interaction flow
    -> architecture decision and assigned owner or interaction
    -> subsystem design, subsystem interfaces, and state management
    -> verification claim and evidence method
    -> implementation and realization evidence
```

The same relationships support reverse impact analysis. A changed source,
schema, configuration value, process, or test can be followed back through its
owning design entry to the architecture assignment and the domain claim that
must still hold.

A cross-perspective map is a traceability view, not a competing semantic
owner. Bidirectional navigation is allowed: for example, an architecture view
may navigate to a state element whose meaning belongs to State Management,
while State Management references the architecture subsystem that owns it.
Authored consumption dependencies remain distinct from derived reverse
navigation. The ownership invariant is one canonical definition per claim, not one-way
navigation or duplicated dependency declarations.

### Correspondence And Claim Strength

Cross-perspective correspondence names the connected propositions, their owners,
scope, evidence, and limits. Shared vocabulary, a common source citation, or
matching endpoint kinds alone does not establish identity, realization,
enforcement, or verification. A relationship must state only the strength
supported by its evidence. For example, a source location associated with a
rule may provide an investigation starting point without proving that it
enforces the rule in every relevant path.

Direct consumption dependencies remain explicit even when correspondence is
partial. A correspondence does not create a second definition, transfer Human
authority, or imply inverse or transitive claims. Uncertain mappings remain
qualified rather than being resolved by a stronger relationship label.

When comparing compact models with future detailed models, use the same readable term when its meaning
agrees. Qualify terms when their scopes or propositions differ. Their inventories
may contain different subjects and different levels of detail; neither requires
a one-to-one mapping to the other. Any authored comparison must distinguish
equivalence, a narrower or broader account, partial overlap, and unresolved
correspondence on an evidenced basis. It cannot transfer completeness, support,
or acceptance between independently maintained publications. Within each model,
every retained meaning still has one canonical owner.

### Adoption And Reconciliation

This landscape records the target division of responsibility. It does not
declare that the existing repository artifacts already conform to that
division. Until a perspective is populated, reviewed, accepted, and assigned
authority, its existing governing sources retain their present authority.

Adoption operates at claim and relationship granularity. It preserves accepted
knowledge until a replacement owner exists and makes every move, split,
retained definition, and new reference reviewable before cutover. When two
perspectives are being developed at different times, either may proceed in
shadow without reconciling against an unfinished counterpart; reconciliation
begins only from the accepted baselines named by the applicable modeling
program.
