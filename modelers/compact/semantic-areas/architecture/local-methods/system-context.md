# System context

Use this method to answer: What is inside this system boundary, and what
surrounds it?

## Information Needed

- **Prior accounts relevant to the boundary.**
  Completed State and Subsystem accounts of local responsibilities, interfaces,
  exchanges, and state that help distinguish the selected system from its
  surroundings.
- **The selected system's entry boundaries and the responsibilities exposed there.**
- **Source connecting the system to its surroundings.**
  Composition, embedding, or deployment source connecting those responsibilities
  to surrounding actors and resources. A library's caller and an application's
  external service can supply different setting evidence.

## Criteria for Identifying and Recording the Subject

- **Membership by responsibility and setting.**
  The included responsibilities and their interactions with the setting identify
  the boundary. A repository, package, or process alone cannot establish
  membership. A library may be the selected system while its host remains
  outside.

- **Separate contexts and limits on examining alternative deployments.**
  Distinct inclusion decisions warrant separate contexts when one boundary
  statement would hide them. Alternative deployments warrant examination only if
  they change the boundary or a required connection.

- **What to record in `system-boundary`.**
  `system-boundary` names the selected system, the responsibilities it
  fulfills, and what lies inside and outside its boundary.

- **Surroundings and relevant calls in `external-context`.**
  In `external-context`, identify the surrounding participants, resources, or
  environment that explain the setting. If a call shows how the system
  interacts with its surroundings, name the caller, the operation it invokes,
  and any result needed to understand that interaction.

- **Resolving or qualifying uncertain membership.**
  Entry and composition evidence can settle ambiguous membership. An imported
  dependency's use determines whether it fulfills an internal responsibility
  or supplies an external service. An unresolved inclusion decision qualifies
  the affected part.

- **When to connect the boundary to a Domain purpose.**
  Connect the system boundary to a Domain purpose when the evidence
  identifies how the system supports it. An unresolved purpose can be recorded
  alongside an established technical boundary.

- **Evidence for the account and limits on explaining grouping decisions.**
  Evidence supports the account without a narrative for every grouping decision.

- **When the boundary inquiry can close.**
  The inquiry can close when the boundary and relevant setting are intelligible
  and supported. Neither a complete dependency inventory nor a quality-driver
  analysis is needed.

## Subject Naming

Name the selected system in its relevant setting, such as “Report service within
the accounting platform.” The product name alone does not identify its context.
Choose the surroundings or embedding relationship that explains the boundary;
the title need not enumerate every external collaborator or environment.
