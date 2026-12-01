# Assistant integration setup

`ca setup --assistant codex|claude` installs all four public Design Graph skills
and one project-independent MCP registration from the running wheel. The profile
adapter selects configuration paths and serialization. The MCP server checks each requested worktree against the user's private clone registry.

The launcher uses the wheel's absolute Python with `-I -m continuous_assurance mcp
serve`. Setup records the launcher and profile in an ownership receipt, and records
the profile in the virtual environment's integration registry. An existing server
name without that receipt, a modified owned launcher, or an unowned skill prevents
replacement. Unrelated settings, server entries, and skills are preserved. An explicit
setup can rebind a profile to another runtime; an automatic refresh cannot.
When an owned registration already matches the requested launcher, setup preserves
the configuration's original bytes so formatting alone does not cause a refresh.

## Publish and recover

Setup holds the runtime registry lock before taking profile and skill locks. It
preflights ownership, prepares all four bundles with the existing package validator,
and stages replacement configuration and receipts. The coordinated journal resides
beside the runtime registry, independently of profile-local recovery state. Its pending profile
selection is durable before the journal, so recovery can find an interrupted first
installation even before the profile appears in the registry. One journal stores
the previous and proposed skills, configuration, ownership receipt, and registry
before any destination changes. Each destination is published
with a sibling rename, so profiles and runtimes may reside on different filesystems.
The configuration replacement retains the digest of the bytes it parsed. Setup
rejects a changed configuration before publishing a replacement built from older bytes.

On POSIX, setup verifies operator ownership before reading recovery state or
ownership receipts and refuses directories or records writable by another account. It checks
ancestors as well; a system-owned sticky parent may contain an operator-owned
profile. Remembered configuration paths must match the assistant's supported
profile locations. Profile-local journals cannot authorize recovery or registry
writes and require manual inspection. Setup creates sibling staging copies with
mode `0600` before writing content. Recovery requires the transaction directory
to remain private with mode `0700`.
Control files are created with mode `0600`, independently of umask. Saved images
retain destination modes inside that private directory; recovery checks their
owner and file type without rejecting preserved group permission bits.
Publication and restoration preserve ordinary permission bits and strip special bits.

On Windows, setup uses the operator-selected profile and runtime directories
on local NTFS. It refuses reparse points in those paths and does not audit
Windows ACL ownership. A lock handle denies other opens until the process
closes it or exits. Setup flushes each new file, verifies the old configuration
through an open handle that excludes writers, then renames that entry aside
through the same handle. It installs the replacement only while the destination
name is vacant. A competing editor can therefore cause a conflict without
losing its settings. The journal covers interruption between the two renames.
If an editor fills the vacant name, recovery keeps the editor's file there and
reports the path of the displaced original beside it. The operator can compare
the two and recover settings from the original before retrying.

On failure, setup restores the previous content. A process interruption leaves the
journal for the next invocation to recover before new work begins. Recovery checks
that destinations still match known transaction content. If a host or user edited
a destination concurrently, recovery preserves that edit, restores every other
known destination, and closes the journal. It reports the preserved paths so the
operator can retry when host settings are idle. Recovery can resume after an
interruption during rollback. A damaged or incompatible journal remains available
for inspection. Setup callers must keep hosts
and other installers idle. These transactions protect one profile at a time; they
do not roll back Python package installation or completed refreshes of other profiles.

The [setup recovery diagram](assistant-setup.mmd) shows the durable ordering and
the boundary between profile content and installation-owned recovery state.

After `ca upgrade` installs a release or replaces development code and reconciles
dependencies against its resolved commit, it invokes `setup --refresh` in a fresh
isolated interpreter, requesting JSON so the upgrade command can present the
combined package and assistant outcome. Users can also run `ca setup --refresh`
to retry assistant updates without reinstalling the package. Refresh processes
profiles independently and reports each failure with a
repair command that preserves the selected profile. Missing ownership receipts
and receipts bound to another runtime remove only the stale registry entry; no
profile files are recreated or reassigned. Other ownership conflicts remain
registered for retry. Upgrade reports package installation separately from profile
refresh. Each successful setup result includes `changed`, based on the transaction's
before and after content for the profile, skills, and ownership receipt; registry-only
changes do not count. Refresh output requests a new session only when the package
or assistant setup changed. Development replacement counts as a package change
even when the version is unchanged. Checkout installation uses the same setup
command. Portable plugin exports carry their own release-checked MCP launcher
and require re-export after upgrades.

Doctor checks registration ownership and launcher agreement alongside skill bindings.
Its public assistant selector is `--assistant`, matching setup. Setup and Doctor
default to concise text, expose paths through `--verbose`, and retain structured
results through `--format json`, indented for reading without changing JSON parsing.
Doctor presents one standalone setup repair command for combined skill and MCP
failures and includes it as `repair` in JSON results. With `--install-root`, the
command refreshes the profiles registered with the checked runtime. Configuration
parse failures include the selected file. Repair commands use the recorded
interpreter and choose the profile with explicit setup arguments. A default
Claude repair selects the per-user configuration file, and a split Codex
profile retains its separate skills directory. The caller's environment
continues to select the same host profile after the repair.
Tests qualify configuration preservation, ownership conflicts, rollback, concurrent
edits, interruption recovery, both profile formats, and actual installed launchers in
disposable environments. No test requires an operator's personal assistant profile.
