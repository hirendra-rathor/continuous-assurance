"""Read captured queue admission rules using identities discovered through MCP."""

import argparse
import asyncio
import json


class _Rejected(Exception):
    """Stop the example after retaining the tool's structured recovery response."""


async def investigate(client, text="admission", *, snapshot_id=None):
    """Return complete tool arguments, captured answers, reading, and known gaps."""
    report = {"search_text": text, "exchanges": [], "gaps": [], "reading": {}}

    async def call(tool, arguments):
        answer = await client.call_tool(tool, arguments)
        entry = {"tool": tool, "arguments": arguments, "result": answer.structured_content}
        report["exchanges"].append(entry)
        if answer.is_error:
            raise _Rejected
        if tool.startswith("read_"):
            entry["authored_text"] = answer.content[0].text
        return answer

    async def run():
        snapshot = (await call("corpus_snapshot", {"snapshot_id": snapshot_id} if snapshot_id else {})).structured_content
        report["snapshot"] = snapshot

        async def pages(**options):
            # Each recorded arguments object is directly runnable with call_tool.
            arguments = {"request": {"snapshot_id": snapshot["snapshot_id"], **options}}
            records = []
            while True:
                page = (await call("graph_query", arguments)).structured_content
                records.extend(page["records"])
                if page["truncated"] or page["unavailable_perspectives"] or page["diagnostics"]:
                    report["gaps"].append({"exchange": len(report["exchanges"]) - 1,
                        "reason": "Retain this query's bounds, unavailable scopes, and diagnostics in the explanation."})
                if page["next_cursor"] is None:
                    if not page["complete"]:
                        report["gaps"].append({"reason": "The final query page is incomplete."})
                    return records
                # Replace only the cursor. Earlier arguments/results stay intact.
                arguments = {"request": {**arguments["request"], "cursor": page["next_cursor"]}}

        await pages(operation="report", report_kind="kinds", selection={"node_kind": "facet"},
                    limit=2, max_work=1000)
        await pages(operation="registry", registry_category="facet-kind", limit=200, max_work=1000)
        await pages(operation="select", selection={"node_kind": "aspect"}, limit=2, max_work=1000)
        matches = await pages(operation="search", text=text, selection={"node_kind": "facet"},
                              excerpt_limit=160, limit=2, max_work=1000)
        if not matches:
            report["gaps"].append({"reason": "No matching Facet was found within the search scope and work bound."})
            return

        # The first match demonstrates navigation. The caller judges relevance.
        facet_id = matches[0]["identity"]
        aspects = await pages(operation="containment", identity=facet_id, limit=2)
        if not aspects:
            report["gaps"].append({"reason": "The matching Facet has no available Aspects in the bounded result."})
            return
        aspect_id = aspects[0]["id"]
        report["chosen_aspect"] = aspect_id
        definition = (await pages(operation="registry", registry_category="aspect-kind",
                                  registry_id=aspects[0]["aspect_kind"]))[0]
        if definition.get("fields"):
            # The first declared field illustrates scoping, not relevance ranking.
            await pages(operation="search", text=text,
                        selection={"aspect_kind": definition["id"], "aspect": aspect_id},
                        search_fields=[{"content_field": definition["fields"][0]["name"]}],
                        excerpt_limit=160, limit=2, max_work=1000)
        claims = await pages(operation="context", identities=[aspect_id],
                             categories=["relationship-claim"], include_provenance=True,
                             limit=1, max_work=1000, max_response_bytes=65536)
        # Every page retained in exchanges contains complete selected/endpoint
        # content and dictionaries of definitions, evidence, and citations.

        async def read(tool, parameter, identity):
            arguments = {"snapshot_id": snapshot["snapshot_id"], parameter: identity}
            chunks = []
            while True:
                answer = await call(tool, arguments)
                chunks.append(answer.content[0].text)
                metadata = answer.structured_content
                if metadata["next_cursor"] is None:
                    if not metadata["complete"]:
                        report["gaps"].append({"reason": "The captured Markdown read is incomplete."})
                    report["reading"][identity] = "".join(chunks)
                    return
                arguments = {**arguments, "cursor": metadata["next_cursor"]}

        await read("read_aspect", "aspect_id", aspect_id)

        if not claims:
            report["gaps"].append({"reason": "No incident authored claim was found within the connection query bounds."})
            return
        # Exact claim selection needs no connection filters. The same operation
        # supplies its endpoints, meaning, evidence and optional provenance.
        claim = (await pages(operation="context", identities=[claims[0]["id"]], include_provenance=True))[0]
        # Endpoint ownership supplies the Perspective IDs; their spelling does
        # not determine membership. Incoming traversal preserves the stored pair.
        nodes = report["exchanges"][-1]["result"]["nodes"]
        perspectives = {}
        for side in ("source", "target"):
            node = nodes[claim[side]]
            facet = nodes[node["owner"]] if node["node_kind"] == "aspect" else node
            perspectives[side + "_perspective"] = facet["owner"]
        await pages(operation="connections", identity=claim["target"], direction="incoming",
                    categories=["relationship-claim"], predicates=[claim["predicate"]],
                    limit=1, max_work=1000, **perspectives)
        # Reports retain the same endpoint filters. Counts describe retained
        # facts; they do not decide whether additional relationships are needed.
        await pages(operation="report", report_kind="connections",
                    identity=perspectives["source_perspective"], categories=["relationship-claim"],
                    predicates=[claim["predicate"]], limit=1, max_work=1000, **perspectives)
        absent = await pages(operation="report", report_kind="unconnected-facets",
                    identity=perspectives["source_perspective"], categories=["relationship-claim"],
                    predicates=[claim["predicate"]], limit=2, max_work=1000, **perspectives)
        if absent:
            await read("read_facet", "facet_id", absent[0]["facet_id"])
        # Use the declared predicate explicitly; a rollup adds no authored claim
        # and does not reinterpret this predicate as composition or responsibility.
        await pages(operation="summaries", identity=facet_id, categories=["relationship-claim"],
                    predicates=[claim["predicate"]], limit=2, max_work=1000)
        # Reverse traversal retains each authored source/target and predicate.
        await pages(operation="paths", identity=claim["target"], target=claim["source"],
                    direction="incoming", categories=["relationship-claim"], predicates=[claim["predicate"]],
                    max_depth=2, max_work=1000, limit=2)
        if not claim["evidence"]:
            report["gaps"].append({"reason": "The selected authored claim declares no evidence references."})

    try:
        await run()
    except _Rejected:
        # In particular, never restart silently after snapshot-mismatch: the
        # caller must discard this investigation before selecting another capture.
        report["stopped"] = "tool-rejection"
    return report


async def main():
    import sys
    from pathlib import Path
    from mcp import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, help="Source worktree of the registered clone.")
    parser.add_argument("--tooling-root", required=True, help="Installed Continuous Assurance resources.")
    parser.add_argument("--modeler-root", help="Optional installed modeler package override.")
    parser.add_argument("--text", default="admission", help="Literal phrase used to discover a Facet whose Aspects can be read.")
    arguments = parser.parse_args()
    args = ["-m", "corpus_mcp.stdio", "--tooling-root", arguments.tooling_root]
    if arguments.modeler_root:
        args.extend(["--modeler-root", arguments.modeler_root])
    async with stdio_client(StdioServerParameters(command=sys.executable, args=args)) as streams:
        async with ClientSession(*streams) as client:
            await client.initialize()
            opened = await client.call_tool("open_workspace", {"source_root": str(Path(arguments.source_root).resolve())})
            if opened.is_error:
                report = {"stopped": "workspace-rejection", "result": opened.structured_content}
            else:
                selection = opened.structured_content
                report = await investigate(client, arguments.text, snapshot_id=selection["status"].get("snapshot_id"))
                await client.call_tool("close_workspace", {"workspace_id": selection["workspace_id"]})
    print(json.dumps(report, indent=2))
    return 1 if "stopped" in report else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
