# System Architecture Preferences

Apply this category only when selected by
[Engineering Preference Routing](preference-routing.md). The router owns its
scope, precedence, and exclusions.

## Boundaries And Ownership

### Keep Boundary Contracts External To Implementations

When information crossing a component, process, durable store, or external
service boundary must be independently versioned, validated, audited, or
consumed by more than one implementation, define its contract in a
repository-managed machine-readable artifact. Keep local implementation detail
local, but do not make an important shared payload recoverable only from
classes, constants, or prompts.

### Separate Fact Authority From Representation Recording

When a fact or decision is normalized or persisted outside its source, treat
authority for the fact, recording of the normalized object, and consumption of
that object as separate responsibilities. Ownership of the representation's
contract must not silently transfer authority from the source.

### Assign Responsibility To The Capability Owner

When responsibility for an operation is an architectural choice, place it with
the capability that owns the lifecycle, environment, or context needed to
perform it safely. The ability of a coordinating component to invoke an
operation is not, by itself, a reason for that component to own it.

### Separate Owned Jobs From Means And Limits

State a responsibility as an active job performed by a named participant and
pair it with the architecture-level outcome for which that participant is
accountable. Record a facility or competence as an enabling capability, a rule
that narrows valid behavior as a constraint, and deliberately unallocated
authority as an explicit exclusion. Do not disguise a permitted tool set,
prohibition, boundary condition, or passive property as work that a subsystem
performs.

### Keep Reusable Architecture Shapes Role-Neutral

When an architecture template or authoring method is intended for more than
one system, require only semantic distinctions that apply across those systems
and make specialized role patterns optional. Put product-specific participants
and relationships in populated artifacts, not in the reusable skeleton. Test a
reusable shape against at least one structurally different architecture before
accepting it; a template derived from an orchestration service, for example,
must not require a scheduler, pure-decision owner, adapter, or canonical writer
to describe a Kubernetes controller or storage subsystem.

### Use One Canonical Identity Across Connected Surfaces

When a design represents the same system or line of work across repository
artifacts, runtime namespaces, configuration, and connected services, derive
those identifiers from one canonical name or slug. Treat the repository and
checkout supplied to the task as fixed scope rather than identity surfaces to
create or reorganize, and translate the canonical identity only where an
external contract requires it.

### Use Decision-Relevant Abstractions

When choosing an architectural review boundary, model internal components as one
subsystem when they share one responsibility and distinguishing them would not
change a design or operating decision. Expose their topology when it changes
authority, lifecycle, failure or recovery behavior, deployment, or an external
contract.

## Composition And Evolution

### Prefer Composition Before Invention

When a design needs infrastructure or a generic capability, first evaluate the
repository's existing foundations and established components that satisfy the
actual requirements. Add the smallest custom layer that closes a demonstrated
gap; build a replacement only when the unmet requirement justifies owning its
lifecycle and complexity.

### Keep Portable Domain Decisions Independent Of Delivery Mechanisms

When domain decisions can be expressed independently of transport, persistence,
user interface, automation framework, or external provider, keep them in a
deterministic cohesive core and place environment-specific effects behind narrow
boundaries. Do not manufacture this separation when the behavior is inherently
defined by one integration; use it to prevent incidental technology from owning
otherwise portable domain policy.

### Make Tunability Explicit But Compact

Expose operator-facing configuration only for choices expected to vary among
supported runs or deployments and whose changes materially affect observable
behavior, safety, capacity, cost, or output quality. Keep invariants in contracts
or code and lower-impact implementation tuning internal; group the remaining
validated knobs into a small set of coherent configuration surfaces.

### Design For Nearby Scale While Deploying Simply

When evidence identifies a plausible near-term operating mode that changes
volume, concurrency, or deployment topology, preserve a bounded configuration
or extension path to it while implementing the simplest arrangement that meets
current requirements. Do not introduce distributed machinery or generalized
abstractions solely for uncommitted scale.
