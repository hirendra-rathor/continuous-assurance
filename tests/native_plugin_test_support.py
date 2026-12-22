"""Substitute Claude Code and Codex plugin CLIs for offline installer and wheel tests.

Each process uses the selected temporary profile, copies Codex's installed cache
and filters inventory by marketplace. Real-host qualification covers actual discovery.
"""

import json
import os
from pathlib import Path
import shlex
import shutil
import sys


def install_host_commands(directory):
    directory.mkdir(parents=True, exist_ok=True)
    for host in ("codex", "claude"):
        script = directory / host
        command = shlex.join([sys.executable, str(Path(__file__).resolve()), host])
        script.write_text(f'#!/bin/sh\nexec {command} "$@"\n')
        script.chmod(0o755)


def fixture_state(root):
    path = root / "native-fixture.json"
    return json.loads(path.read_bytes()) if path.exists() else {"markets": {}, "installed": {}, "calls": []}


def save_state(root, state):
    root.mkdir(exist_ok=True, parents=True)
    (root / "native-fixture.json").write_text(json.dumps(state))


def main(host, *argv):
    variable = "CLAUDE_CONFIG_DIR" if host == "claude" else "CODEX_HOME"
    root = Path(os.environ.get(variable) or Path.home() / ("." + host))
    state = fixture_state(root)
    markets, installed = state["markets"], state["installed"]
    assert argv[0] == "plugin"
    args = list(argv[1:])
    if args[:2] == ["marketplace", "list"]:
        rows = ([{"name": key, "source": "directory", "path": value} for key, value in markets.items()]
                if host == "claude" else {"marketplaces": [{"name": k, "root": v, "marketplaceSource": {
                    "sourceType": "local", "source": v}} for k, v in markets.items()]})
    elif args[0] == "list":
        if host == "claude":
            assert args == ["list", "--json"]
            rows = [dict(row, id=key, scope="user") for key, row in installed.items()]
        else:
            assert args[:2] == ["list", "--marketplace"] and args[3:] == ["--json"], args
            assert args[2] in ("continuous-assurance-plugins", "continuous-assurance-toolkit")
            rows = {"installed": [dict(row, pluginId=key, installed=True)
                                  for key, row in installed.items() if key.partition("@")[2] == args[2]]}
    else:
        state["calls"].append(args)
        save_state(root, state)
        if args[:2] == ["marketplace", "add"]:
            assert args[3:] == (["--scope", "user"] if host == "claude" else [])
            market = Path(args[2])
            catalog = json.loads((market / ".claude-plugin/marketplace.json").read_bytes())
            markets[catalog["name"]] = str(market)
            rows = {}
        else:
            key = args[1]
            assert args[0] in (("update", "install") if host == "claude" else ("add",))
            assert args[2:] == (["--scope", "user"] if host == "claude" else ["--json"])
            if state.get("deny_install"):
                print("plugin installation denied", file=sys.stderr)
                return 1
            name, market_id = key.split("@")
            source = Path(markets[market_id]) / "plugins" / name
            version = json.loads((source / ".claude-plugin/plugin.json").read_bytes())["version"]
            enabled = installed.get(key, {}).get("enabled", True) if args[0] == "update" else True
            installed[key] = {"enabled": enabled, "version": version}
            if host == "codex":
                copy = root / "plugins/cache" / market_id / name / version
                if copy.exists():
                    shutil.rmtree(copy)
                shutil.copytree(source, copy)
                rows = {"pluginId": key, "installedPath": str(copy)}
            else:
                installed[key]["readFromFolder"] = str(source)
                rows = {}
        save_state(root, state)
    print(json.dumps(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:]))
