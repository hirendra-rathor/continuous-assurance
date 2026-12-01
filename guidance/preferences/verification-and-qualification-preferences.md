# Verification And Qualification Preferences

Apply this category only when selected by
[Engineering Preference Routing](preference-routing.md). The router owns its
scope, precedence, and exclusions.

These preferences govern the design or material revision of a testing system,
qualification harness, or validation strategy. They specify the capabilities
and execution boundaries the design should provide; they do not authorize the
assistant to provision an environment or conduct a qualification run.

## Test Environments And Layers

Use this section to design where qualification can execute, how its layers
divide responsibility, and which environment-lifecycle decisions require human
disposition.

### Design Integration Qualification For An Isolated Sandbox

When a testing system must exercise real external-system mutations, design it to
execute only within resources explicitly designated for the task: sandbox
repositories or checkouts, service tenants or namespaces, identities, and local
state. Define reproducible setup, smoke-test, reset, and teardown contracts and
a boundary that prevents accidental effects on production work.

### Make Qualification-Harness Persistence A Human Decision

When an isolated environment and its scenarios could serve as durable regression
infrastructure, present a persistent qualification harness and a disposable
sandbox as explicit alternatives before fixing the environment lifecycle.
Record the human decision and design setup, reset, and teardown behavior around
it; neither retention nor deletion follows automatically from task completion.

### Design Separate Deterministic And Live Qualification Layers

When an integration has domain behavior separable from its live seams, design a
deterministic layer for policy, state transitions, failures, and recovery, and a
bounded live-qualification layer for behavior that cannot be established
faithfully without the real integration.
Assign each behavior to an owning test layer. Integration cases qualify the
connections between components without repeating their lower-level rule suites;
reuse expensive setup across assertions that can share one prepared state.

### Include An Early Gate For The Highest-Risk Seam

When implementation depends on an uncertain external capability or integration
behavior, make the smallest end-to-end probe that can confirm the assumption an
explicit early qualification gate. Its result must be able to change or stop
the dependent design rather than be hidden behind more machinery.

### Include Operator Experience In Acceptance Criteria

When the testing system qualifies a tool intended for routine human use, include
hands-on evaluation of navigation, states, failure visibility, and recovery
controls in its acceptance criteria. Technical capability alone is insufficient
evidence for accepting the operating interface.

## Qualification Progression

Use this section to design the order and state semantics of qualification runs.
It defines what planned executions should establish without initiating them.

### Design Qualification To Increase Complexity In Controlled Stages

Define a progression that establishes one ordinary end-to-end execution before
introducing coordination, concurrency, contention, or recovery. Add complexity
in controlled stages and increase concurrency incrementally so failures remain
attributable.

### Model Runtime Artifact Production As Test Behavior

When runtime artifact creation and correlation are behavior under test, design
fixtures to remain declarative and limited to the scenario and harmless source
material. Require the executing system to produce the runtime artifacts and the
qualification system to verify the resulting external state.

### Define Identity Semantics For Retries And Independent Runs

For qualification that creates durable or correlated external state, define run
identity so a retry within one execution reuses its identity and reconciles that
state, while a deliberate independent rerun receives a fresh identity bound to a
verified baseline. Preserve prior-run evidence so repeatability can be compared
rather than overwritten.

### Include Qualification For Configuration-Only Growth

When a supported operating mode is promised to be operator-configurable,
include a qualification case showing that configuration alone produces that
mode without redesigning unrelated contracts or components. Expose accidental
hard-coding without implying that every internal tuning value belongs in
operator-facing configuration.

### Design Deterministic Coverage For Expensive Failures

Design failure coverage so deterministic fixtures establish recovery from
costly assistant or external-service failures whenever a fake is faithful to the
rule. Reserve live qualification for integration fidelity rather than exhaustive
adverse conditions.

## Validation Evidence

### Define Evidence Reuse And Invalidation

Design validation so authoritative completion evidence remains reusable while
the governed artifact, integration baseline, and environment are unchanged, and
define the changes that invalidate it. Avoid broad repeat validation without
treating stale or uncertain evidence as authoritative.
