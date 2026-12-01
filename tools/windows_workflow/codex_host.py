"""Ask the real Codex app server to discover its installed skills and stdio tools."""

import asyncio
import json
from pathlib import Path
import sys


async def check(command):
    host = await asyncio.create_subprocess_exec(
        *command, "app-server", stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        limit=4 * 1024 * 1024)

    async def send(message):
        host.stdin.write(json.dumps(message).encode() + b"\n")
        await host.stdin.drain()

    async def request(identity, method, params):
        await send({"id": identity, "method": method, "params": params})
        async with asyncio.timeout(90):
            while line := await host.stdout.readline():
                answer = json.loads(line)
                if answer.get("id") == identity:
                    assert "result" in answer, answer
                    return answer["result"]
        raise RuntimeError(f"Codex closed its output during {method}")

    try:
        await request(1, "initialize", {"clientInfo": {"name": "ca-wheel-check", "version": "1"}})
        await send({"method": "initialized"})
        listing = await request(2, "skills/list", {"cwds": [str(Path.cwd())]})
        names = {s["name"] for entry in listing["data"] for s in entry["skills"] if s["enabled"]}
        expected = {"continuous-assurance-mcp:" + skill for skill in ("design-graph", "design-proposal", "explore-design", "trace-modeling")}
        assert expected <= names, names
        thread = await request(3, "thread/start", {"cwd": str(Path.cwd()), "ephemeral": True})
        status = await request(4, "mcpServerStatus/list", {"threadId": thread["thread"]["id"]})
        server, = (row for row in status["data"] if row["name"] == "continuous-assurance")
        assert server["name"] == "continuous-assurance" and {"open_workspace", "graph_query"} <= server["tools"].keys(), server
        print("Codex discovered all four skills and the live MCP tools:", sorted(server["tools"]), flush=True)
    finally:
        host.stdin.close()
        try:
            await asyncio.wait_for(host.wait(), 10)
        except TimeoutError:
            host.kill()
            await host.wait()


if __name__ == "__main__":
    asyncio.run(check(sys.argv[1:]))
