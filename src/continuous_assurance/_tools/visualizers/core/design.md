# Local Visualizer HTTP Boundary

Shared visualizers serve local review content through `VisualizerRequestHandler`.
The handler MUST validate exactly one Host header before dispatching any method,
including methods inherited from the HTTP library. It accepts `localhost`, IPv4
loopback addresses, and bracketed IPv6 loopback addresses, with an optional port
that matches the bound server. URL credentials, decorations, malformed hosts,
missing headers, and duplicate Host headers are rejected with 403. A rejected
request closes the connection without consuming its body.

A browser request with an Origin header must name the HTTP origin in its Host
header. When present, Sec-Fetch-Site must be `same-origin` or `none`. A client
may omit these headers. A visualizer that accepts a cross-origin navigation
must limit the exception to a data-free entry page and retain the Host check.

Every response MUST carry the shared Content-Security-Policy,
`X-Content-Type-Options: nosniff`, `Cross-Origin-Resource-Policy: same-origin`,
and `Referrer-Policy: no-referrer`. This includes static assets, JSON, application errors, malformed
requests, and unsupported methods. The policy permits local
scripts and connections, inline diagram styling, and local or data images. It
disallows embedded objects, base URL changes, and framing by another page.
Applications may supply the Host rejection's error envelope; they cannot opt
out of the shared check. Application-specific binding and mutation rules remain
additional constraints.

The handler times out idle socket reads. Access logs record known routes and
status codes. The server escapes terminal controls in diagnostics and keeps
request lines, queries, and headers out of access logs.

Transport tests exercise the handler directly, without an application subclass,
and verify valid local authorities and headers on both success and failure.
