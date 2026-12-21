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

Use disposable source directories and model fixtures. Tests supply replacement
content explicitly. Check that the application leaves files and Git state
unchanged. No personal model is needed. When changing coverage, keep these
checks with the layer that exercises the affected behavior.

1. **Captured inputs.** Keep checks for modified and untracked files, normal
   and linked payloads, rejected replacements, fixed identities and operation
   without Git in the shared runtime suite. Verify captured Markdown,
   supporting bytes and relationships through Design Explorer's HTTP API.
2. **Modeled knowledge.** Exercise example and maintained Semantic Area profiles
   with the real compiler and Rego policies. Cover every question in the
   [lens policy](../../contracts/continuous-assurance/lenses.yaml) and the
   [reader requirements](design/corpus-reading.md#snapshot-lifecycle-and-verification).
3. **Browser behavior.** Follow the path from maintained definitions to
   articles, diagrams, connections and evidence. Check that a rejected Reload
   preserves the previous diagram and definitions, and that a transport
   failure leaves loaded connection pages available for retry.
4. **Distribution.** Check the supported routes, assets, installed modules
   and command options. Build the wheel with cached dependencies and exercise
   HTTP assets and snapshot construction in isolation so files in the tooling
   checkout cannot conceal missing package contents.
