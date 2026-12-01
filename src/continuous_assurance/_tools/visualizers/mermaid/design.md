# Mermaid Browser Presentation

The shared renderer accepts captured Mermaid source and returns sanitized SVG.
Mermaid runs in strict mode. The SVG adapter MUST apply its own allowlist before
returning either an interactive diagram or a render-only result; strict mode and
the serving Content-Security-Policy supply additional protection.

The caller identifies the directories supplying model content. The renderer
resolves the CLI, its executable search path and its browser installation outside
those directories. On Windows it can launch Node with the entry point from the
installed npm package. Each invocation supplies its own Puppeteer configuration,
working directory, browser profile and temporary files in a private workspace.
The shared process runner enforces a 60-second timeout and a 1 MiB limit on
each diagnostic stream.
Local rendering keeps Chromium's sandbox enabled. If tooling is unavailable,
the caller can still present the captured source and retry the diagram.

The allowlist retains SVG shapes, text, groups, markers, local paint resources,
and passive filters. `foreignObject` labels may contain the supported XHTML text,
list, and emphasis elements. Namespace changes cannot introduce another document
vocabulary within a label. Unknown elements lose their entire subtree; text after
that subtree remains readable. Scripts, event handlers, embedded browsing or
media elements, forms, images, animation, and attributes that load or submit
content are not allowed. Link and resource references may only name local
fragments. Application navigation comes from checked graph metadata rather than
authored SVG destinations.

CSS is parsed and rebuilt from permitted presentation properties and values.
Stylesheet selectors MUST stay under the diagram root. Imports, font loading,
custom properties, generated content, animation, and unapproved functions are
removed. URL-bearing paint properties permit only local fragments; properties
such as cursor cannot acquire a resource URL. The adapter retains ordinary
Mermaid label layout, colors, strokes, emphasis, and local markers for the XML
graph mount. It does not promise arbitrary HTML, CSS, or animated renderer output.

Two production consumers parse the sanitized string differently. `graph.js`
imports an XML document into its SVG canvas. The Design Explorer reader's
`views/reading.mjs` places it in an HTML-parsed `iframe.srcdoc`; an empty sandbox
and a restrictive meta CSP add isolation from the application. Both consumers
MUST receive sanitized output. The reader's HTML parser does not give prefixed
XHTML label elements the same semantics as the XML graph mount, so its label
formatting is not qualified as equivalent.

Structural tests cover namespaces, active subtrees, attributes, and encoded CSS
URLs. Browser qualification exercises both production consumers with and without
CSP, checking script markers, embedded elements, and hostile network or navigation
attempts. Real Mermaid flowcharts and state diagrams qualify visible label bounds
and local markers in both consumers. The graph mount additionally checks styling,
selection, keyboard interactions, and node dragging; the reader checks fit and
zoom controls. Source mapping remains an adapter responsibility and retains its
bounded-regression coverage.
