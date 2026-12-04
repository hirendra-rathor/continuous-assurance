# Proposal decisions and checks

Select affected facets using the sixteen named concerns in the
[system language guide](software-system-language.md). Use the concerns that help the developer decide what should change and how to verify it.

## Domain intentions and system boundary

1. **Intentions and their basis.** Every proposal includes **Intentions**: one or
   more desired effects that explain why the system should provide the proposed
   behavior, who benefits, and within what scope. Derive them from the developer's
   request, governing design, and available evidence. Distinguish a supplied or
   accepted intention from a proposed intention or an inference from source. When
   intent is uncertain, state the assumption for review; do not invent an accepted
   requirement. A retry-limit proposal can name an intended effect such as
   returning control to callers after a bounded number of failed attempts. Sparing
   application authors from writing their own retry loops is a broader intention
   that can remain as unchanged context. State the effects the proposal serves,
   rather than using "add a retry limit" as the intention.

2. **Connections to capabilities, rules, and checks.** Keep independently
   meaningful intentions separate. Connect each to the capability it requires and
   the checks that would demonstrate the outcome. Where a rule applies, explain
   whose outcome it protects or what the system must allow or prevent under that
   condition. Include an unchanged intention as context in the opening overview
   when it explains why a component needs to change.

3. **Intentions in revisions.** Retain the applicable intentions in later
   revisions. If the developer requests only selected sections, refer back to
   unchanged intentions and update any affected ones.

4. **System and consumer responsibilities.** Use the shared system-boundary
   guidance to make the system under design the focus. For a retry library, the
   application author needs a reusable capability to invoke an operation again
   under selected failure conditions; the consuming application uses the library's
   public API. Architecture assigns retry control inside the library and keeps the
   consumer's responsibilities outside it. Subsystem Design identifies the function
   or component that performs that work, while Interfaces describes the callable
   and its exchanges. Keep the consumer's example domain in context rather than
   turning it into the library's domain. For frameworks, also identify the
   extension contract and the framework's responsibility for invoking
   consumer-supplied behavior.

## Compare affected subjects

For each material change, explain the concrete subject, its existing behavior or
responsibility, the proposed difference, and its consequence. For a new subject,
explain the gap it fills; do not invent a previous arrangement to complete the
comparison.

1. **Settled and proposed rules.** Identify which consequential rules the request
   or an existing contract settles and which the proposal introduces. A requirement
   to give items a name leaves open whether two spellings identify the same item.
   Explain that choice through the result of creating the second item. Put the
   spelling of an API field or wire value with its interface so the reader can
   distinguish the representation from the rule it implements.

2. **Eligibility while a request waits.** When work can wait in a queue or for a
   lock, separate the caller's eligibility from the moment the system can act. If
   either arrival or execution could decide eligibility, take one request whose
   circumstances change while it waits. State the outcome under each policy and
   explain who bears the cost of waiting. Recommend a policy and ask the developer
   to confirm it. If the contract already fixes that moment, use the same case to
   verify it.

3. **Subject names and ownership changes.** Use names established by the repository
   and keep them consistent across the prose and diagrams. Check source before
   calling a component new. Name both owners when responsibility moves. When a
   change moves a responsibility or alters a relationship, identify both
   participants.

4. **Facet boundaries.** Include conditions, rationale, constraints, and material
   failure consequences with the facet they affect. Architecture explains
   responsibility and placement; Subsystem Design explains the internal work needed
   for the change. Interfaces identify operations and exchanged information; State
   Management identifies meaning, representation, and affected operations. Keep
   domain meanings distinct from those realizations. Source locations identify
   realization without changing the subject's perspective.

5. **State meaning and implementation.** Explain state subjects through their state
   definition and state implementation: what the state means, how its logical
   structure is represented, and which operations create, change, derive, or read
   it. Select the details that change the developer's decision.

6. **Examples through the acceptance check.** When the developer supplies a
   concrete example, carry it from the domain rule to its acceptance check. If
   several views share an object, follow one identifier through the operation. Show
   which fact changes, which references persist, and what the user sees on the next
   read.

## Subsystem Design

For a substantive change to a subsystem, explain the **Components** facet in a
compact table under **Subsystem Design**. In the **Package or module** column, show
each affected name or path with its
[change marker](#colors-and-corner-tabs) (`new`, `changed`, or
`deleted`). Name the component under **Components** and compare its current and
proposed responsibilities in the same row. Link to existing code where it
establishes the comparison.

When several modules share one package, name it above the table and use the shorter
module names in its rows. Group related files by the job they perform. For a
workflow without packages, label the first column for the steps or resources that
own the work.

## Verification

1. **Assertions and invocation.** For a narrow change, give the assertion that
   distinguishes the new behavior and the assertion for any existing guarantee the
   change must preserve. Name the command or manual steps that would exercise them.

2. **Tag for each check.** Put one test-kind tag beside each written verification
   entry, including a single check in prose. Choose the tag by the primary boundary
   the scenario exercises. Use `[unit]` for one small implementation
   responsibility, `[component]` for a component's behavior through its own
   boundary, `[integration]` for collaboration across an identified real
   implementation boundary, and `[end-to-end]` for a user-visible path through its
   participating layers from entry to outcome.

3. **Rows for comparing checks.** When several checks need comparison, group them
   under **Tests** by purpose and layer, with one row per group. Serving an API
   request and upgrading an existing database can both be integration checks and
   still warrant separate rows. Include end-to-end checks where relevant and
   identify manual rehearsals by what the user must observe.

   For each row, give the expected assertion or signal, the prerequisites, and
   the invocation. If several rows share a command, name those groups and give
   the command once beside the table. Identify real dependencies or substitutes
   for each group when they limit what it can establish. A claim about the whole
   suite must also hold for its smoke and end-to-end checks.

4. **New and preserved guarantees.** For a guarantee introduced by the proposal,
   name a plausible failure and the observation that would expose it. If a
   substitute bypasses the behavior being promised, exercise that behavior through
   its ordinary entry point or state what remains unverified. Include checks for
   existing guarantees the change must preserve.

5. **Check availability, results, and limits.** Distinguish a proposed check from
   one already available, and flag missing checks or unknown entry points. For an
   actual run, report what was exercised and what happened. Explain separately
   which claims the evidence verifies and where coverage is still inadequate.

## Select useful surrounding context

Include participants supported by the implementation or needed for the proposed
behavior.

1. **Selection.** Include an unchanged subject when it explains why a change
   matters, identifies a producer or consumer, establishes ownership, exposes an
   interface that must remain compatible, or makes a preserved condition
   understandable. An existing intention can explain a changed rule in the
   overview. The client that uses the affected interface can show where the
   collaboration begins.

2. **Context and relationship markers.** Mark those subjects as `context` and state
   their relevant role briefly. A context marker means no proposed semantic change
   to that subject; the absence of a source-file edit does not establish that its
   responsibility or behavior is unchanged. Mark a changed relationship
   independently when its endpoints remain unchanged.

Base each marker on the current implementation or governing contract.

## Name subjects and compare changes

Lead each box with its subject and keep behavior in the supporting text.

| Perspective | Subject to name | Supporting text explains |
| --- | --- | --- |
| Domain | An intention, concept, participant, capability, or rule | Meaning, conditions, required outcome, and proposed change. |
| Architecture | An architectural participant, system boundary, or runtime unit | Who performs the work and how responsibilities or placement change. |
| Subsystem Design | A component, local capability, or configuration control | Its changed job, offered work, or behavioral effect. |
| Subsystem Interfaces | A named interface or exchange | Providers, consumers, inputs, responses, and conditions. |
| State Management | A named state element, such as a context, record, identity, or resource | Meaning, occurrence scope, representation, and affected operations. |
| Verification | An existing or proposed test or test family | Its bounded subject, expected assertion or signal, and execution limits. |

1. **Subject labels.** An interface title such as "Command-line input" names the
   interface; "Agent checks inputs and routes work" does not. Keep state labels
   centered on the information or resource. Keep the main label stable rather than
   replacing it with an action sentence.

2. **Responsibility and ownership.** Name both owners when responsibility moves.
   When an owner stays the same, compare its old and new duties.

3. **Existing, proposed, and continuing behavior.** In overviews and collaboration
   diagrams, compare materially changed subjects against the existing behavior or
   arrangement. Separate concise `Today:` and `Proposed:` text within the box.
   Render the `Today:` passage in a muted, readable gray and the `Proposed:`
   passage in the normal, stronger foreground. Keep both at a legible size, with
   sufficient contrast against the actual background. Use text color to reduce the
   old passage's emphasis; do not fade the whole box, subject name, status tab, or
   relationship. The labels must make the comparison understandable without relying
   on color alone.

   Mute only the previous behavior being compared. Put continuing conditions in normal
   text, so partial replacement does not imply that the whole subject or all of its
   earlier behavior disappears. Keep unchanged context in normal text with its gray
   outline and `context` tab. The temporal comparison and the change status have
   different meanings.

4. **Additions and removals.** A new subject should explain the gap it fills; a
   deleted subject should identify what is removed. Do not invent a previous
   arrangement to complete a comparison.

5. **Baseline for comparison.** Use the same comparison baseline across views and
   revisions: revising a proposal does not make a proposed new subject an existing
   one. If the developer changes the baseline, reassess every comparison and
   marker.

## Colors and corner tabs

For overviews and collaboration diagrams, use neutral fills with these outline
colors and matching corner tabs. In a supplementary timeline, sequence, or
instance diagram, label events, outcomes, and identities directly. Use change
markers there only when the reader needs the comparison.

| Meaning relative to the comparison baseline | Outline | Corner text |
| --- | --- | --- |
| New subject, relationship, or obligation | Green `#22a06b` | `new` |
| Changed subject, relationship, or obligation | Blue `#3b82f6` | `changed` |
| Deleted subject, relationship, or obligation | Red `#dc2626` | `deleted` |
| Unchanged surrounding context | Gray `#a3a3a3` | `context` |

1. **Legend and color meanings.** Place a compact legend in the upper-right corner
   of each image. For each status used in that image, put its lowercase word inside
   a badge filled with the corresponding color. Use contrasting text on both the
   legend badges and the matching subject tabs. When edge colors mark change
   status, say so in the image header. Include the color meanings in the image's
   text alternative. Omit any footer that repeats the key.

2. **Subject tabs and relationship edges.** Place the matching status tab on each
   subject's upper-right border, clear of the subject and facet labels. Mark a
   changed relationship on the edge and retain its relationship label even when its
   endpoints are unchanged.

3. **Extent of a change or removal.** Mark an aggregate as changed when the
   proposal alters its behavior, responsibility, contract, state arrangement, or
   placement. Split it when an important addition or deletion would otherwise be
   hidden. Apply deletion to the thing actually removed, not to a broader
   capability that remains. Keep retained conditions outside a removal group's
   boundary. Do not invent deletions to use every color.

4. **Changes to tests.** Verification uses the same notation: green means a new
   test, not a passed check; red means removal, not failure.
