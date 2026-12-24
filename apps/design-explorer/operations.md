# Operate Design Explorer

Design Explorer reads the model registered for the calling Git clone. It serves
local files over loopback HTTP and leaves source, model, and Git state unchanged.
Use another process for another source checkout.

## Run And Configure

1. **Select the model.** [Install the toolkit](../../docs/README.md#11-set-up-the-toolkit)
   and activate its environment. To select a shared model, run
   `ca associate-model MODEL` from a worktree of the source clone.
2. **Open the browser.** Run `ca browse` from any worktree of that clone.
   From another directory, use `ca browse --source-root /path/to/source`.
   For an explicit source outside Git, also supply `--model-directory /absolute/model`.
   Keep the terminal open while reading in your default browser.
3. **Check the overview.** Confirm the selected model and its Perspectives.
   Review graph preparation and [recorded validation](#check-model-qualification)
   before relying on the results. The [reading guide](../../modelers/compact/reading-a-model.md)
   explains what each Perspective can tell you.

## Inspect a connection

1. **Choose a topic.** Select **Open design graph**, then **Topic Connections**.
   This view also works when a guided view is disabled. Select a topic in
   the overview to read its article and see its direct connections.
2. **Inspect an arrow.** In **Selected connections**, select the arrow to read
   the original claims, their direction, endpoints and conditions. A dashed
   arrow summarizes relationships between the underlying subjects. Check the
   individual claims before attributing a relationship to the whole topic.
3. **Follow the evidence.** Open a claim's evidence to find the cited link or
   repository path and line range. An unresolved reference shows its ID and
   a diagnostic. For a relationship within one topic, look under
   **Relationships within this topic** in the inspector.

## Render diagrams

Both corpus diagrams and Semantic Area explanation graphs use Mermaid CLI. Install
Node.js and `@mermaid-js/mermaid-cli` outside the source, model and modeler directories.
Run `npm install --global @mermaid-js/mermaid-cli` from a trusted tools directory
to install the CLI and its matching browser. Use absolute `PATH` entries for
tools managed by you or your administrator. On Windows, Explorer locates the npm
package beside `mmdc.cmd` and launches its JavaScript entry point with `node.exe`.

To select another installed CLI or browser, set `MMDC` or `PUPPETEER_EXECUTABLE_PATH`
to its absolute path before starting Explorer. A missing tool leaves the diagram
source and a diagnostic on its page. Other pages remain available.

The renderer gives child processes a private home and configuration directory.
If a version-manager shim depends on its original home, set `MMDC` to the
installed Mermaid package's `src/cli.js` and `CA_NODE_EXECUTABLE` to the
installed Node.js binary's absolute path. Both paths must be outside the source,
model and modeler directories. These settings bypass the home-dependent shim
while retaining the selected Node installation.

## Check model qualification

A currently qualified model requires the recorded source commit and a clean source checkout.
A claim about committed model storage also requires a clean model checkout at its recorded revision. If source, storage, or
installed resources have changed, Design Explorer can still display an unchanged, previously qualified
model when its receipts agree and the graph compiles. **Diagnostics** explains why the earlier
pass no longer applies to the current environment.

The installed runtime supplies the modeler. To select a different installation of the package
declared by the model, pass `--modeler-root /path/to/modeler`. Its modeler identity and
Semantic Area releases must match the model, and the installed software must support both
layout versions. The package revision may differ. Run `ca version` to inspect the bundled
releases. Browsing preserves the model's recorded revision and validation evidence; a resource
change can produce a stale-qualification warning without preventing graph reading.

## Open A Private Session

On a headless machine, or to choose when to open the browser, run `ca browse --no-open`.
Open the local HTML file named on the terminal's **Launch file** line in a browser
on the same computer. The same file is available if the desktop could not open it
automatically. It is readable by your account and carries a ticket valid for two
minutes and one exchange. The file path can contain spaces.

The browser must be able to read the private launch file. On Linux, browsers
confined by Snap or Flatpak may have a different view of `/tmp`. If the file
cannot be opened, use a browser with access to that path or the Python client
below on the host. Native access from those confined browsers still requires
platform qualification.

After the overview opens, refresh, follow article anchors, or open a link in
another tab. Keep an authorized Explorer tab open when using a deep link in
a new tab of the same browser profile. Hover over the workspace name to see
the selected source directory.

Press Ctrl+C in the terminal to revoke the session and remove the handoff.
If the ticket expires, all authorized tabs close, or the server restarts,
run `ca browse` again after stopping any previous process. Use the new launch
file for the new process.

## Connect An HTTP Client

Start `ca browse --no-open` and give the private file path to the client that
will redeem it. The Python package includes a client that reads the ticket,
exchanges it on the loopback origin, and keeps the resulting credential in memory.

```python
import json
from pathlib import Path
from continuous_assurance_design_explorer.client import ExplorerSession

session = ExplorerSession(Path(input("Launch file path: ")))
with session.open("/api/design-explorer/workspace") as response:
    workspace = json.load(response)
```

Other clients can read the loopback origin from the private launch form's
`action` and the ticket from its hidden `ticket` input. Send an empty
`POST /api/design-explorer/session` to that origin with
`Authorization: Bearer <ticket>`.
The JSON response supplies `credential`. Send `Authorization: Bearer <credential>`
on subsequent API requests to that origin, including health, workspace metadata,
diagrams, and reload. Disable proxies and redirects for this exchange
and keep both values out of URLs, command arguments and logs. A client without
browser metadata may omit `Origin` and `Sec-Fetch-Site`. A 401 response requires
a fresh session. A 403 response means the host or browser origin check failed.

## Explore model definitions

Run `ca browse` from an existing directory, even one without a model. Choose
**Design vocabulary** in the browser. Select a semantic area to read its definitions,
or choose **Open definition graph** to see relationships between areas. Click
anywhere in a row on the left to check or uncheck that area.
The selected package supplies these definitions independently
of the source directory's model. If the package is unavailable, select a matching installation
and restart.

## Separate Source Checkouts

Launch one process per checkout. Each process keeps its own model snapshot and
navigation. By default the operating system assigns an available port. The server
prints the origin it bound. Use `--port NUMBER` to choose a starting port and
`--no-port-fallback` to require that exact port. Ports range from 0 through 65535;
0 requests an available port from the operating system. `--host` accepts an IPv4
loopback address or `localhost`. Bind failures print a diagnostic and exit with
status 2.

The header identifies Continuous Assurance and Design Explorer. The overview and
reading navigation identify the selected system; browser tabs retain the checkout
or system name and current view. Use **Light theme** or **Dark theme** in the header
to switch appearance. The choice is shared by Explore and Design vocabulary and remembered
for later visits.

## Reload And Recover

Relaunch Design Explorer after the modeling workflow has updated the model and
recorded passing whole-model validation. Programmatic clients can refresh an existing process through the reload endpoint. Direct local model edits require the
model review workflow before consumption. Keep inputs unchanged while capture
is running. Reload reads the recorded validation and prepares a new graph; it
does not perform fresh authoring validation.

Send `POST /api/design-explorer/reload` with `Content-Type: application/json` and an
empty JSON object. Success returns the process workspace and reload state. Invalid
input returns 400 `invalid-request`; a valid request whose replacement fails
returns 503 `reload-failed`. Both errors use the published API error envelope.
`GET /api/design-explorer/workspace` reports the fixed binding and current reload state.

When a replacement fails, Design Explorer keeps the last usable snapshot and shows the failed attempt
separately. On the overview, open **Diagnostics** to inspect the cause. For a modeling attempt
with validation failures, inspect `validation.yaml` in the selected model or request a page of diagnostics
from the CLI.

```sh
ca modeler lifecycle diagnostics --source-root /path/to/source --limit 25
```

A replacement that loses available Perspectives or is superseded reports
`design-explorer.reload-rejected` with its explanation. A changed binding or identity
reports `corpus.input-selection-invalid` and requires restarting the application.
An unexpected `design-explorer.load-failed` diagnostic points to the server's stderr
for the logged exception and its cause. The failed load remains retained until
Reload; repeated overview requests do not repeatedly execute the failing capture.

Correct the reported problem through the owning modeling workflow. Once its required checks
pass, relaunch Design Explorer or repeat the programmatic reload. An old detail link after successful
replacement returns to the active overview.

Restart after changing the registered model, corpus or system
identity, source repository binding, modeler, or tooling resources. Design Explorer
cannot switch source directories in a running process. Missing directories,
broken links, and malformed context produce browser diagnostics. An unavailable
or mismatched modeler package instead stops startup with exit code 2 and a
“Design Explorer could not start: …” diagnostic on standard error; no browser
session is started. Supply the matching package and restart. The application
does not create, migrate, or repair these inputs.

When the overview recommends an update, open **Diagnostics** for the reason or
**How to update** for the instruction to give your coding assistant. **Graph details**
shows the Git commit used for the graph and whether the local checkout has uncommitted
changes. **Technical details** includes the graph’s location and overall check
results. These values describe the retained capture, including after a failed replacement. Source commit distance
uses the source commit recorded under the model’s layout. A validation pass
does not establish semantic accuracy. Local source
locators and external references remain explicit.

## Interpret Source Commit Distance

At Open and Reload, Design Explorer compares the local checkout’s HEAD with the
model’s recorded source commit. The source binding in `model/source.yaml` identifies the modeled
repository and its verified target commit when available. Other repositories cited as evidence
do not enter this comparison.

The display distinguishes ahead, equal, behind, diverged, and unknown. Equal
commits establish zero distance even in a shallow checkout. Different commits
in shallow history, missing commits, and missing or invalid source bindings
report an unknown distance. The working-tree state is separate and may include
model files. Design Explorer neither fetches remote history
nor polls for later changes; Reload obtains a new observation. A recorded commit
provides context for the construction basis, not the identity of consumed dirty
bytes or proof that the current model is accurate.
