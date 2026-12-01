# Software System Language

Use this guide to explain or reason about software through its purpose,
responsibilities, collaborations, state, and evidence. It serves exploration,
change proposals, and relevant review or trace explanations. It does not require
a corpus or prescribe the structure of a specification or corpus artifact.
Keep the consuming skill's task, output shape, and authority boundaries.

## Identify The System And Its Consumers

Establish the system being explained before choosing its participants.

1. **Scope of a library or framework.** When the requested subject is a library
   or framework, treat it as the system even when it executes inside a consuming
   application. Describe the reusable outcome it supplies and the responsibilities
   that remain with its consumers. Keep an example application in the surrounding
   context unless the requested system includes it.

2. **Domain and Architecture roles.** In the Domain perspective, identify the
   person or agent using the system, such as an application author who needs
   reusable retry behavior or framework extension points. In the Architecture
   perspective, identify the consuming software as an external consumer and
   assign the library's or framework's responsibilities within its own boundary.
   These roles remain distinct even when they share a name.

3. **Consumers and external dependencies.** A consumer chooses an outcome for
   its own purpose. An external dependency supplies work or an execution
   environment the system needs. Classify each by its contribution. Do not
   classify a role by the direction of a call. A framework can invoke
   consumer-supplied handlers, and a library can invoke a caller-supplied
   operation while serving its consumer.

4. **Ownership, placement, and interfaces.** Separate logical ownership from
   execution placement. Direct library calls can share the consumer's process
   or thread without making the consumer internal or the library a separate service.
   Name the public callable or extension interface, its provider and consumer,
   and the internal component that fulfills the work. A function can be the
   meaningful component in a small library. Describe its responsibility
   without replacing its identity with a list of algorithm steps. For a
   framework, establish who starts execution, invokes extensions, and owns the
   relevant lifecycle before assigning responsibilities.

## Recognize Subjects Across Six Perspectives

The descriptions below are a compact consumer guide to Continuous Assurance's
six perspectives and the Compact Modeler's sixteen facets. Governing design
and the selected model's definitions own their meanings. Use these descriptions
for ordinary work. Consult a relevant available definition only when its meaning
or boundary is unclear. Do not search for a modeling checkout or load every
Semantic Model as a prerequisite for explaining a system.

1. **Facet labels and model identifiers.** Use the current readable facet labels
   below, including Concepts, Participants, Rules, and Tests. A perspective
   groups concerns. A facet identifies a subject, and an aspect explains a
   particular part of that subject. The aspect column names the current kind
   suffixes so those explanations stay aligned with the model. Use State
   Management for the perspective and State elements only for the facet within
   it. When citing an older model, preserve its identifiers and make any label
   correspondence explicit.

2. **Detail in a compact account.** Compact accounts orient the reader through
   subjects and complete applicable relationships. Investigate source for deeper
   conditions, mechanisms, or variants when the current question needs them.
   Their omission from a navigation account is a defect only if the governing
   definition requires them for its meaning or a connection.

| Perspective | Facet | Aspect | Meaning to preserve |
| --- | --- | --- | --- |
| Domain | Purpose and Scope | `purpose-and-context` | The recurring situation, beneficiaries, and system boundary that organize specific intentions. Keep the system boundary distinct from the investigation's scope. |
| Domain | Intentions | `intended-outcome` | A desired effect, its beneficiary, and necessary scope. Source-derived intentions remain inferences; distinguish them from Human-supplied or proposed intentions. |
| Domain | Concepts | `concept-definition` | Meanings of the things the system concerns and distinctions from adjacent concepts. |
| Domain | Participants | `role-and-contribution` | A person or agent's role and contribution toward the system, including an application author using a library or framework. |
| Domain | Required capabilities | `capability-description` | Useful domain work and the bounded outcomes it supplies, independently of implementation. |
| Domain | Rules | `rule-definition` | Obligations and prohibitions, with the subjects and conditions that bound them. Distinguish observed constraints from accepted requirements and proposed rules. |
| Architecture | System context | `system-boundary-and-context` | The system's boundary and relevant surroundings, distinguishing internal responsibilities, external participants, and environments. |
| Architecture | Architectural participants | `role-and-scope` | Logical participants' responsibilities, boundaries, classifications, and supported correspondence to implementation. |
| Architecture | Runtime units | `execution-context` | The process, thread, or concurrent task that runs the work, who supplies it, and which participant responsibilities it hosts. |
| Subsystem Design | Components | `role-and-implementation` | Actors performing coherent local jobs, who supplies their implementation, and where the contribution is realized or consumed. State when the work is needed and what it achieves. |
| Subsystem Design | Local capabilities | `capability-description` | Useful offered work, its basic result, and principal implementation mapping, with scope needed to identify the capability or its connections. |
| Subsystem Design | Configuration controls | `configuration-description` | Settings that affect behavior, their meaning, behavioral use, and consumers. |
| Subsystem Interfaces | Interfaces | `interface-definition` | Boundaries with named providers and consumers. An interface can be a callable, endpoint, command, skill, or event, including within one process. |
| Subsystem Interfaces | Exchanges | `exchange-behavior` | Work or information crossing an interface, with direction, meaning, interpretation conditions, and source representation. |
| State Management | State elements | `state-definition`; `state-implementation` | Maintained or derived information, resources, or conditions useful for understanding subsystem responsibilities or interfaces: meaning and purpose; logical structures paired with representations; and operations that create, change, derive, or read them. |
| Verification | Tests | `verification-approach` | Test kinds, descriptions, intended subjects, and source locations. Intent does not establish actual checking, execution, passing results, or adequate verification. |

## Explain Relationships Without Collapsing Subjects

Domain meanings guide architectural responsibility. Interfaces, state, and
subsystem design refine how those responsibilities are fulfilled. A downstream
account references upstream claims without redefining them. In the Compact
Modeler, Subsystem Design consumes Domain, Architecture, State Management, and
Subsystem Interfaces. The table groups concerns for reading and does not assign
refinement authority or an execution order.

Use the six perspectives to find the connections needed for the reader's
question. The examples below describe possible relationships whose applicability
depends on the system. Establish each actual connection from the governing
account or evidence.

1. **Roles, responsibilities, and capabilities.** A domain participant can
   require a capability from the system. An architectural participant can have
   responsibility for that capability and correspond to the domain role.
   Internal components belong to an architectural participant and offer local
   capabilities that contribute to domain work.

2. **Interfaces, exchanges, and state.** Interfaces bind providers and
   consumers. Exchanges carry domain information or state. State can represent a
   domain concept and be maintained or used by architectural participants.

3. **Intended test targets.** Tests can identify intended targets in
   Domain, Architecture, Subsystem Design, and Subsystem Interfaces. Compact
   Verification does not target State Management subjects.

Keep domain roles, architectural participants, runtime units, components, and
source packages distinguishable even when one implementation serves several
roles. A relationship need not be one-to-one, and a chain of relationships
does not establish identity, causality, temporal order, or a stronger
transitive claim.

Preserve who defines a meaning and who realizes it. An interface representation
does not redefine a domain concept, and a storage location does not by itself
identify the actor authorized to change the state. A test-target relationship
records intent. Inspect the test source to assess whether its assertions actually
check that intent. Partial models need not contain every connection useful to an
explanation.

## Select The Level Of Explanation

Begin with the subject and decision the reader asks about.

1. **Domain and architecture questions.** For domain orientation, explain
   outcomes, concepts, roles, and principal interactions. For architecture,
   explain responsibility, collaboration, important dependencies, and execution
   boundaries.

2. **When to introduce source detail.** Introduce packages and symbols when the
   question requires mechanisms, implementation navigation, or evidence for a
   consequential claim. A citation can locate support without turning the
   explanation into a source walkthrough.

3. **Qualifications at the selected level.** Keep qualifications at the same
   level as the explanation. Explain how a condition limits a responsibility
   or outcome, and leave local branch conditions in supporting evidence unless
   the question needs them.

4. **From responsibility to implementation and back.** When descending into
   detail, first identify the architectural responsibility, then the relevant
   internal component or package, then the operation or type whose behavior
   matters. Move back to its effect on the system when explaining the
   consequence. For example, a validator's branch matters because it rejects an
   invalid request before a particular state change. Locating the branch in a
   function alone does not explain that consequence.

Consider all six perspectives while reasoning, and present the ones that make
the answer useful. Their order is not a required execution sequence or a demand
for six sections. Interfaces, state, and verification connect several levels
of explanation. Follow a consuming skill's specialized output structure when
it has one, such as a proposal's comparison of existing and proposed behavior.

## Keep Names And Responsibilities Recognizable

An available model can supply common language for developers even when source
inspection is needed to explain the selected behavior in more detail.

1. **Established names.** Use names established by the system's governing
   design or model. Introduce unfamiliar subjects through what they mean or do,
   and retain the same name in diagrams and prose. Use a shorter name only after
   making the correspondence clear. Do not alternate synonyms for stylistic
   variety or combine distinct subjects into an invented compound name.

2. **Implementation names and explanatory groupings.** When no governing name
   is established, use a verified implementation name and describe the
   responsibility it performs. Mark an explanatory grouping as such. Do not
   present it as an existing modeled identity.

3. **Work, capabilities, and interfaces.** Describe work with a named actor,
   action, affected information or resource, conditions, and consequence.
   Describe a capability through its input, the work performed, the result
   established, and the observable effect on its consumer. For an interface,
   name its actual operation and endpoints. “The boundary” alone does not
   identify what is exchanged or who collaborates.

Include deeper authority, lifecycle, protocol, failure, or recovery detail
when it changes the reader's understanding or decision, without inventing a
complete account.
