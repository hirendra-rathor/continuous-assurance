# AGENTS.md - apps/design-explorer/

Read the affected [design documents](README.md#design-and-contracts) before
changing application behavior. Read the affected task in
[operations.md](operations.md) when changing startup, configuration, or snapshot
refresh behavior.

## Verification

Run deterministic configuration, snapshot, HTTP, process-lifecycle, and
frontend checks with:

```sh
make validate-design-explorer
```

This target includes Design Explorer's browser scenarios as well as its unit and
integration tests. The [local pre-PR checkpoint](../../DEVELOPMENT.md#validation-checkpoints)
runs affected unit and component tests. Hosted PR validation also reaches the
installed-wheel checks through the packaging component's consumer dependency.

Before delivering a change to browser-visible behavior, qualify it with the
browser suite, either through the Design Explorer target above or with
`make validate-design-explorer-browser`. This includes reader pages, the System Map,
the Semantic Area explorer, browser assets, and Reload interactions. Set
`DESIGN_EXPLORER_CHROME` to the Chrome or Chromium executable if automatic discovery
cannot find it.

The packaging regression builds a wheel with the cached build dependencies and
loads its application and resources from an isolated directory. It exercises
HTTP assets and shared snapshot construction without reading application files
from the tooling checkout.

Qualification uses disposable source directories and model payloads. The
application never changes their files or Git state; tests author replacement
content explicitly. These checks qualify the application boundaries:

| Boundary | Evidence |
| --- | --- |
| Captured inputs | Shared runtime workspace tests cover current modified and untracked files, normal and linked payloads, failed replacement preservation, fixed identities, and operation without Git. Design Explorer tests qualify captured Markdown, supporting bytes, and relationships through HTTP. |
| Representative modeled knowledge | Reader and connected-view tests use example and maintained Semantic Area profiles with the real compiler and Rego policies. They check Facet multiplicity, H6 content, typed references, all six questions, authored direction, qualifications, evidence, and derived support. |
| Integrated browser behavior | Browser tests explore maintained definitions, switch to corpus reading, follow supporting documents and diagrams, inspect connections and evidence, and reload. An invalid context fails Reload while the prior diagram and reusable definitions remain accessible. Transport failures preserve loaded connection pages for retry. |
| Supported application surface | HTTP and packaging tests constrain exposed routes, assets, installed modules, and accepted command options to the supported application. |

The checked-in test corpus consists of fixtures; qualification does not require
a personal corpus or modify one.
