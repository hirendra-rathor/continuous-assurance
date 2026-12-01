"""Substitute stdio server for qualification transport and failure tests.

This standard-library process speaks just the bounded exchange under test. It
does not import application code; the shared packaging journey uses the real server.
"""

import json
from pathlib import Path
import sys
import subprocess
import time


fault = sys.argv[1]
print("fixture server stderr", file=sys.stderr, flush=True)
if fault == "crash": sys.exit(7)
if fault == "timeout": time.sleep(60)
if fault == "noise": print("non-protocol output", flush=True)


def send(value):
    print(json.dumps({"jsonrpc": "2.0", **value}), flush=True)


def answer(identity, value):
    send({"id": identity, "result": value})


def tool(identity, value, error=False):
    answer(identity, {"content": [{"type": "text", "text": json.dumps(value)}], "structuredContent": value, "isError": error})


status = {"state": "unavailable", "model_status": {"diagnostics": ["layout.count-invalid: perspective: found 0"]}}
if fault == "status": status["snapshot_id"] = "unexpected-snapshot"
pending = None
for line in sys.stdin:
    message = json.loads(line)
    method, identity = message.get("method"), message.get("id")
    if method == "initialize":
        if fault == "partial-hang":
            print('{"jsonrpc":"2.0","id":', end="", flush=True)
            time.sleep(60)
        answer(identity, {"protocolVersion": message["params"]["protocolVersion"], "capabilities": {"tools": {}},
                          "serverInfo": {"name": "wrong" if fault == "identity" else "corpus-mcp",
                                         "version": "0.10.0rc2" if fault.startswith("published-") else "1.2.3"}})
    elif method == "tools/list":
        names = ["open_workspace", "close_workspace", "corpus_status", "corpus_snapshot", "graph_query", "read_facet", "read_aspect"]
        if fault == "tools": names.pop()
        inputs = {"open_workspace": ["source_root"], "close_workspace": ["workspace_id"],
                  "corpus_status": ["workspace_id"], "corpus_snapshot": ["snapshot_id"],
                  "graph_query": ["request"], "read_facet": ["snapshot_id", "facet_id"],
                  "read_aspect": ["snapshot_id", "aspect_id"]}
        tools = [{"name": name, "inputSchema": {"type": "object", "required": inputs[name],
                  "properties": {key: {} for key in inputs[name]}}, "outputSchema": {"type": "object"}} for name in names]
        if fault == "schema": tools[0].pop("outputSchema")
        if fault == "schema-invalid": tools[0]["outputSchema"]["type"] = "invalid-type"
        if fault == "input-schema": tools[0]["inputSchema"]["required"] = []
        answer(identity, {"tools": tools})
    elif method == "tools/call":
        name = message["params"]["name"]
        if name == "open_workspace":
            if fault == "mutation":
                (Path(message["params"]["arguments"]["source_root"]) / "unexpected-state").write_text("changed")
            if fault in ("roots", "published-roots", "elicitation"):
                pending = identity
                if fault in ("roots", "published-roots"):
                    source = Path(message["params"]["arguments"]["source_root"])
                    send({"id": 900, "method": "roots/list", "params": {}})
                else:
                    send({"id": 900, "method": "elicitation/create", "params": {"mode": "form", "message": "Fixture", "requestedSchema": {"type": "object", "properties": {}}}})
            else:
                tool(identity, {"workspace_id": "" if fault == "open" else "fixture", "status": status}, error=fault == "tool-error")
        elif name == "corpus_status": tool(identity, status)
        elif name == "close_workspace": tool(identity, {"workspace_id": "fixture", "closed": fault != "close"})
    elif identity == 900:
        if fault == "published-roots":
            assert [root["uri"] for root in message["result"]["roots"]] == [source.as_uri()]
            assert (source / ".assurance/model/corpus-context.yaml").is_file()
        tool(pending, {"workspace_id": "fixture", "status": status})
if fault == "eof-hang": time.sleep(60)
if fault == "child-eof": subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
if fault == "eof-error": sys.exit(7)
if fault == "trailing-noise": print("shutdown noise", flush=True)
if fault == "partial-frame":
    print(json.dumps({"jsonrpc": "2.0", "method": "notifications/message", "params": {"level": "info", "data": "unterminated"}}), end="", flush=True)
