# Installing Continuous Assurance MCP

`ca setup --assistant claude|codex` installs
`continuous-assurance-mcp@continuous-assurance-toolkit` through the selected
assistant’s native plugin manager. The assistant owns its install, enablement
and removal. The Python environment supplies the four skills, modeler and
stdio server for every project that profile opens.

## Catalog and launcher

Pip installs the wheel’s catalog at
`<venv>/share/continuous-assurance/marketplace/.claude-plugin/marketplace.json`.
Setup checks its path and SHA-256 against the installed distribution’s
`RECORD` before registering the marketplace directory. The catalog’s single
relative source is `./plugins/continuous-assurance-mcp`. The separate GitHub
marketplace publishes the two-skill Continuous Assurance edition.

Setup assembles the catalog’s plugin from the wheel’s reviewed manifests,
skills and launcher template. Each skill records the wheel release and absolute
Python executable. The native manifests load `.mcp.json`, which runs that
Python with `-I -m continuous_assurance mcp serve --expected-release RELEASE`.
This works in a new assistant session with the virtual environment off its
search path. Codex’s portable format requires a bare or plugin-relative command,
so the managed bundle uses its native manifest. The independent
`ca skills export-plugin` command includes portable metadata and launches
the matching `ca` on the assistant’s search path.

## Installation and recovery

Setup reads the assistant’s installed plugins and marketplace sources for the
selected profile. An installed public edition, including a disabled one,
requires the user to uninstall that edition before retrying. A registered
public marketplace alone is compatible. If the local marketplace ID already
points elsewhere, setup reports the source for the user to inspect.

An unfiltered Codex plugin listing can download the entire remote catalog.
Setup, refresh and Doctor therefore ask Codex for installed plugins only in
`continuous-assurance-plugins` and `continuous-assurance-toolkit`. If either
query fails, the operation reports the failure without requesting the global
inventory. To detect a skills-only installation from a renamed marketplace,
the toolkit checks for both a cached version and a matching plugin entry in
the selected profile’s `config.toml`. A leftover cache alone is insufficient.

Under the runtime and profile locks, setup publishes the bound source and its
content digest together using the runtime’s recovery journal. A pre-existing
plugin directory without a toolkit ownership record requires inspection. Before
registering a marketplace or installing a plugin, setup saves a pending profile
record under `<venv>/.continuous-assurance/native-plugins.json`. After the
assistant reports a successful install, setup checks its effective directory
and records the observed path. An explicit retry queries the assistant again
and completes any unfinished operation. The [installation sequence](assistant-setup.mmd)
shows which participant owns each change.

## Upgrade and diagnosis

After verifying the Python package, `ca upgrade` invokes `ca setup --refresh`
in the updated environment, including when only dependencies changed or pip
found no updates. A preview with `--check` skips refresh. Refresh compares
content as well as version so a same-version development build can replace
a stale cache. Claude Code can read the local source directly and supports
native updates. Codex copies the
plugin into its profile cache, and its native add operation refreshes that
copy. A disabled Codex plugin retains its previous copy until it is enabled
and refreshed because adding a plugin enables it. When the user uninstalls
the plugin, refresh keeps the remaining catalog current. Removing the
marketplace or profile retires its registry entry. If the user transfers the
marketplace to another toolkit environment, the previous runtime verifies the
new catalog against that wheel's RECORD and retires only its own profile
entry. An ambiguous or unreadable origin keeps the entry and reports a
diagnostic. A pending setup with a registered marketplace still requires an
explicit retry when the plugin is missing. Failures are reported per profile
with the selected interpreter and a copyable retry command.

`ca modeler doctor --assistant claude|codex` reads the native inventory,
checks the registered source, enablement and active files, then verifies the
skill bindings and server declaration. `--plugin-root PATH` inspects a
specific managed bundle or portable export. Both checks report the actual
files examined. A fresh assistant session establishes live MCP connectivity.
