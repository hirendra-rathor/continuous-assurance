<!--
One exchange meaning or coherent family under one interface. Split when direction, information meaning, or independently useful endpoints differ; a conditional variant alone need not create another exchange.
-->
# {{subject_title}}

<!--
The exchange meaning, direction, and useful source correspondence identify what crosses the boundary. Conditions distinguish meanings or qualify connections when needed.

Required: true
-->
## exchange-behavior

<!--
Name what crosses the interface and what it means to the recipient. Use a concrete example when a generic name would hide the exchanged information. Retain a condition only when needed to distinguish its meaning or a connection; do not explain the receiver’s downstream processing.

Type: string
Required: true
Minimum: 1
-->
### exchange-description

{{exchange_description_account}}

<!--
For each supported direction, name the sender, the information it sends and the receiver. Refer to the participants and information by the same names as the description. Distinguish an acknowledged receipt from a completed domain result.

Type: string
Required: true
Minimum: 1
-->
### sender-and-receiver

{{sender_and_receiver_account}}

<!--
Identify the principal construction, sending, receiving, or binding locations that realize the exchange. Explain only the correspondence needed to identify it and support its connections.

Type: string
Required: true
Minimum: 1
-->
### implementation-mapping

{{implementation_mapping_account}}
