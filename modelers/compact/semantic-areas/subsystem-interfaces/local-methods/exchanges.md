# Exchanges

Use this method to answer: What is communicated across an interface, in which
direction, and where is that exchange represented?

## Information Needed

- **Source locations for meaning, direction, and participants.**
  Construction, sending, and receiving or binding locations that identify the
  communication's meaning, direction, and participants. Registrations, channels,
  adapters, or generated boundaries can separate this evidence.
- **Receiver handling and the limits of one-sided evidence.**
  Receiver handling when needed to settle meaning, direction, or participation.
  For a one-sided observation, the available source and the conclusions that
  require the missing side.
- **State and Subsystem subjects for proposed connections.**
  The interface, carried state, and participating local capabilities identified
  within State and Subsystem for the proposed connections.

## Criteria for Identifying and Recording the Subject

- **What belongs in one exchange.**
  An exchange communicates information for an intelligible purpose across one
  interface. Operations can share an exchange when meaning, direction, and
  required connections remain coherent. Conditional variants alone need no
  split. Shared payload structure or transport alone cannot establish one
  exchange, and independently governed interfaces require distinct accounts.

- **Describing the information sent, its meaning, and any reply.**
  Open `exchange-description` with the specific information sent and what it
  means to the recipient. When “arguments” or “result” could describe several
  exchanges, give one source-supported example. A route-list command asks for
  registered routes and returns paths and methods. A server-start command
  requests an action. Identify any reply separately from the action requested.

- **Who sends what to whom in each evidenced direction.**
  In `sender-and-receiver`, say who sends what to whom for each evidenced
  direction. Use the same names for participants and information in both fields,
  with verbs such as “requests”, “returns” or “notifies”. Explain a variant
  separately when the recipient or what it receives changes. When a reply
  acknowledges receipt, distinguish that acknowledgment from any completed
  domain result the reply reports.

- **Source locations and the limits of sender-side evidence.**
  `implementation-mapping` identifies the code that constructs, sends,
  receives, or binds the information. Sender-side evidence can establish what
  was sent. A claim about how the receiver interprets it or what happens on
  receipt needs evidence of the receiver's handling.

- **Local participation in an internal exchange examined on both sides.**
  When both sides of an internal exchange have been examined, the account
  identifies the local work on each side so its capabilities can record their
  participation.

- **Supported connections to the interface, concepts, and state.**
  The exchange owns `uses-interface` for an established boundary.
  Carried concept and state connections need support from the examined
  construction and use.

- **Missing correspondence and unknown effects.**
  A missing necessary receiver, reply, or interface correspondence narrows the
  account and stays an explicit gap. An unknown downstream effect supports
  neither success nor absence of effect.

- **Conditions on an exchange or a connection.**
  A condition belongs where it distinguishes the exchange or qualifies a
  connection.

- **When the exchange inquiry can close.**
  The inquiry can close when meaning, direction, and source correspondence are
  supported to the claimed extent. A message ontology, full interaction
  lifecycle, receipt guarantees, downstream behavior, or inventories of fields,
  retries, protocol states, ordering cases, and failure paths exceed that scope.

## Subject Naming

Use a noun phrase naming the communicated request, response, event, or other
information, such as “Report request and result.” Include its purpose or direction
when needed to distinguish exchanges. Preserve the difference between acceptance
and completion in names such as “Job acceptance response” and “Job completion
event”; the payload format alone does not express that meaning.
