# Design diagrams

In a proposal, the opening overview explains why the change matters and how to
verify it. In an exploration, it connects the participant's intentions to the
behavior and checks at the revision under discussion. The collaboration diagrams
introduce the technical explanation by showing who performs the work. Carry the
same example and comparison baseline through both views. Give shared subjects
the same names so the developer can follow a responsibility from one figure to
the other.

## Expanded summary

Give each box one named subject and a short
[facet label](software-system-language.md#six-perspectives).
Keep subjects from different facets in separate boxes.

1. **Six-column layout.** Place all six column headings on one horizontal row. From
   left to right they are Domain, Architecture, Subsystem Design, Subsystem
   Interfaces, State Management, and Verification. Stack subjects under their own
   heading. Keep the heading visible when a column has no relevant subject. If
   space is tight, provide a full-size view or split the overview into legible
   figures. Each overview keeps the six columns and repeats the subjects that
   connect it to the others.
   Alternate light neutral backgrounds for the full height of the columns so
   each heading stays visibly connected to its subjects.

2. **Domain outcomes and rules.** In Domain, identify who seeks the outcome, what
   they want to achieve, and which capability they need. Give each material rule
   its own box. Draw an arrow from the rule to the intention it protects or the
   capability it constrains. Show both relationships when both explain the
   decision. Label the arrow with the reason or limiting condition so the two
   subjects and the label read as a claim.

   The Domain column requires at least one box for each of **Participants**,
   **Intentions**, **Required capabilities**, and **Rules**. Give independently
   meaningful intentions separate boxes. Show who pursues each intention,
   which capability they require, how it contributes to the intention, and
   which check demonstrates the outcome. Include other Domain facets when
   they explain the case. If a required facet is uncertain, name the inference
   or open question in its box.

3. **Direction of relationships.** Links can run within a column, point back, or
   branch across columns according to their meaning. For example, a component can
   implement an interface and a test can exercise one of its operations.

4. **Participants and their work.** In Architecture, name the principal
   participants in separate boxes and connect them by the work they do for one
   another. Identify the caller, who provides the capability, and any other
   participant on which the outcome depends. For example, a browser sends a request
   to an API, and the API writes to a store. Name the actual participants even when
   they share a process. Put the stored facts in State Management. For each
   principal participant in the collaboration diagram, check that the overview
   identifies it by the same name. Introduce its internal components under their
   owner as needed.

   When software acts for a Domain participant, keep the person or agent seeking
   the outcome in Domain. Draw the software in its own Architecture box and
   label what it does on that participant's behalf. Use the
   [participant definitions](software-system-language.md#domain-and-architectural-participants)
   to identify its responsibility relative to the system boundary.

5. **Observable checks.** End the relevant paths in checks with observable
   assertions, including a retained guarantee when it matters. In a proposal to
   add piped input to a line counter, a two-line pipe and a two-line named file
   should each yield two. A separate check inspects whether the borrowed stream
   remains open after the call. Identify proposed or missing checks and the limits of any
   executed checks.

6. **Reading the overview.** Read the rendered overview on its own. Can the
   developer read the six headings across the page, identify who works with whom,
   and follow each rule to the outcome it protects or the limit it imposes? Can
   they predict what the caller would observe at the check?

## Implementation collaboration view

1. **Collaborations and exchanges.** Draw the affected architectural participants
   and components, the interfaces and information they exchange, and the state they
   read or maintain. Arrange them around their collaboration. Use labeled calls,
   exchanges, and state operations, with boxes or edges for interfaces according to
   whether the interface needs independent explanation. A single changed component
   can appear with its existing caller and the information they exchange. A
   sequence diagram fits when the order of calls and replies explains how those
   participants deliver the outcome.

2. **Library and framework boundaries.** For a library or framework, make its
   system boundary and consuming software visible. Place public callables or
   extension interfaces on the relevant collaborations and name the internal
   function or component performing the work. Show callbacks in their actual
   direction while preserving the consumer's role. Use a separate boundary or
   annotation for a shared process so it does not erase the distinction between the
   system and its consumer.

3. **Calls, decisions, and resource operations.** Use separate paths or views when
   a reader needs to distinguish which operation reads, changes, or releases each
   resource. Label a call with its actual caller and destination. Distinguish the
   component that makes a decision, the mechanism that enforces it, and the record
   that survives it.

4. **Layout and grouping.** Do not repeat the six perspective lanes or add columns
   for Subsystem Design, Subsystem Interfaces, or State Management. Group elements
   only where the system has a meaningful subsystem, ownership, process, or storage
   boundary. Identify what each boundary means. Shared code used in separate
   processes must not look like a shared running service; containment must not
   imply unsupported deployment or ownership. Natural role labels can help identify
   a client, component, or stored record without making perspective classification
   the layout.

5. **Operation and failure paths.** Draw the participants in the operation under
   discussion, including a production validator when it performs part of the work.
   Include consequential failure and recovery paths where they clarify effects,
   caller observations, or retained state.

6. **Context and removals in proposals.** Show proposed collaborations and the
   existing surroundings needed to understand them. Keep removed components clearly marked,
   with their former connections identified or in a separate removal group, so they
   do not appear to participate in the proposed operation. Use the proposal's names
   and change markers while spending this view's space on interactions and
   ownership.

## Illustrate a decision

Use the developer's example inside either figure or add a focused illustration
alongside it. An instance with its identifiers and links can show what survives a
shared-state change. A short sequence can show an end-user interaction. A
transition table can show the result of repeating an action in each state.

1. For an open choice, use one input for which the alternatives produce different
   outcomes.

2. For a timing boundary, show events on either side and at equality using values
   exactly representable in the implementation's units. If rounding or clock
   resolution decides the outcome, verify the comparison in source or with a
   read-only run, or identify the result as unverified.

## Examples and rendering

This skill's [line-counter example](diagram-examples.md) follows a two-line pipe
and a two-line named file through input selection. The exploration shows what
happens when the router treats every argument as a path. The proposal shows which
component opens or borrows each input. Its decision table compares what the
caller observes under the two stream-ownership policies.

1. **Renderer for change markers.** For views with change markers, choose a
   renderer that supports muted existing behavior and corner tabs. If it loses
   those distinctions, lay out the diagram in SVG and render it for inspection.

2. **Images and editable sources.** Render and inspect the figures, keep their
   editable sources with the response assets, and show the images inline when the
   client supports it.

3. **Inspection at reading size.** Follow the shared
   [rendering and meaning checks](using-source-evidence.md#render-and-inspect-diagrams).
   Inspect at reading size. For boxes with change markers, check the tabs, muted
   comparisons, and contrast against the actual background. For each important
   collaboration arrow, identify who acts, on what, and when. A test arrow should
   name what the test can observe. Check for ambiguous paths, clipped labels, and
   containment that implies the wrong process or owner.

4. **Text terminal delivery.** In a text terminal, explain the decisive sequence or
   comparison in the response and give the developer a complete, copyable path to
   the rendered figure or, for several figures, their index. Check that the exact
   path in the answer opens the intended file and the index resolves its figures.

5. **Missing or uninspected figures.** If you cannot render a required figure, tell
   the developer which figure is still due and what prevented rendering. If you can
   render it but cannot inspect it, explain the limitation beside its path and mark
   it as unverified.

Prefer storage the developer can revisit and identify temporary storage when used.

Revise the views and prose together when the premise, comparison baseline, or
decision changes.
