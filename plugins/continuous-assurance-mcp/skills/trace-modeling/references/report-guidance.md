# Report Guidance

The walkthrough helps a reader move from a useful overview to one explained
activity and then to the underlying execution evidence. These are coverage and
quality guidelines, not a required tab count, field schema, or visual layout.
Adapt the supplied HTML starter or build another presentation when it makes the
confirmed questions easier to answer.

## Reading Path

Use these views as a starting point. Combine them, rename them, or add a view
when the observed workflow and the reader's questions justify it. Keep a visible
explanation when an expected kind of information is unavailable or inapplicable.

| Suggested view | Reader's question |
| --- | --- |
| Start here | What run and scope am I looking at, what happened, and where should I begin? |
| Ordered steps | What did each actor do, what supported its purpose, and what followed? |
| Representative activities | Which operations repeat, and which example explains each group? |
| Supporting records | Why is each supporting record kept, who updates it, and what later uses it? |
| Measurement | What was measured, from which inputs, and within what limits? |
| Evidence & limits | What can I inspect, what was not captured, and which conclusions remain uncertain? |

Start with the confirmed questions, selected case, execution and capture
boundaries, actors, and observed outcome. Orient the reader with the smallest
useful phase or artifact-flow map when one helps. Explain the outcome of the
target separately from the completeness of the trace. A failure, a human gate,
and an observation cutoff are different stopping conditions.

## Explain Steps With Their Evidence

1. **Step descriptions and links.** Keep stable links to all captured actions
   even when the primary view groups them. Use concise titles that name what
   happened, followed by enough context to explain its role. Show the actor,
   observed operation and result, supported purpose, instruction basis, and
   relevant inputs or outputs where available. Unknown information should be
   recognizable without filling every step with empty fields.

2. **Instruction and purpose.** Use the distinctions in
   [capture-and-measurement.md](capture-and-measurement.md) when describing
   instruction force, recorded statements, inferred purpose, or source-based
   explanations. Link a governing passage and its version rather than merely
   naming a document. If the trace cannot establish when an instruction was
   read, say so. A later citation does not establish that earlier read.

3. **Event order and grouping.** Keep the observed order intelligible while
   showing concurrent actors or uncertain ordering. Separate preparatory
   activity, target work, and report construction. A step may group several tool
   calls for reading convenience, but its constituent events must remain
   identifiable. Do not fabricate finer timing or separate calls inside an
   opaque operation.

4. **Artifact changes and later use.** When an artifact changes, show the
   relevant before/after version or a bounded diff and link its later use.
   Distinguish creating a helper, populating its data, executing it, and writing
   its outputs when those are separate observed actions. This lets the reader
   see whether a method came from the workflow instructions, the executor's
   choice, or the tracing setup.

## Select Representative Activities

1. **Group membership.** Group steps when they share an operation, governing
   purpose, and materially similar conditions and outcome. Similar filenames or
   commands alone do not prove equivalent activities. Preserve distinct
   instructions where a group spans different routes. Do not require the user to
   select these groups in advance.

2. **Representative example.** Prefer an example with enough retained evidence
   to explain the group's mechanics. Say what makes it representative and list
   or link the group's members.

3. **Exceptions.** Keep failures, retries, changed conditions, different
   authority, and unusual results visible as exceptions.

If no useful repetition exists, say so instead of inventing groups.

## Explain Supporting Records And Measurement

1. **Record lifetime and later use.** For each record relevant to the questions,
   connect its creation or update to a later consumer and the action it enables.
   Explain what information is retained and why its lifetime matters. State when
   there is no observed later consumer. The instructions may describe an
   intended use that the run did not reach. Distinguish that intended role from
   observed consumption.

2. **Optional measurement.** For optional measurement, connect markers and other
   retained inputs to the analysis operation and its results. Apply the capture
   reference's metric and attribution rules. A small statement that measurement
   was unavailable or not selected is sufficient when there is no useful
   analysis. Do not manufacture a dashboard for sparse evidence.

## Build An Inspectable Walkthrough

Deliver HTML with local navigation and expandable details so a reader can follow
one representative step without opening every raw record. No duplicated Markdown
narration or prescribed data schema is required.

1. **Starter content.** Use the [starter](../assets/walkthrough.template.html)
   for reusable navigation, typography, and disclosure components when helpful.
   Its comments and example content guide adaptation. Elements marked
   `data-starter` contain examples, notices, or links that need attention.
   Replace or remove them, and remove each marker only after reviewing its
   populated content. Check for remaining marker attributes, then reread the
   report for unmarked placeholder prose. Its section names and element
   arrangement are not a contract.

2. **Offline access and evidence links.** Prefer an offline document with no
   remote assets or runtime network dependency. Embed modest excerpts and link
   larger retained evidence using paths that travel with the bundle. Keep
   external sources recognizable as external. Avoid local machine paths as the
   only way to inspect retained evidence.

3. **Content Security Policy.** Keep the starter's Content Security Policy near
   the beginning of the document. It restricts resource loading and script
   execution while allowing inline styles and local or embedded images. Continue
   escaping evidence as text. The policy does not sanitize markup or establish
   that a link is suitable to follow. If a report needs a custom script, permit
   only that trace-authored script through a `script-src` hash, rather than
   enabling arbitrary inline scripts. Check the policy and any permitted script
   when adapting the starter.

4. **Navigation and disclosure.** Keep navigation and evidence usable by
   keyboard, retain visible focus, and use ordinary links for stable step
   anchors. Make tables and long commands usable at narrow widths. Keep key
   conclusions visible outside collapsed details. Reserve expansion for
   supporting excerpts, commands, differences, and less common paths. If adding
   custom interactivity, retain a useful reading path when it is absent.

The delivered result must distinguish the observations from explanations and
show the limits near the affected claims. A general disclaimer does not repair
an unsupported statement of completion or causality elsewhere in the report.
