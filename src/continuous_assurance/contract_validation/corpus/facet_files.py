"""Check Facet ownership and file layout using graph declaration locations.

This bounded check does not parse Markdown or qualify a complete Corpus build.
It aggregates independent faults and skips checks whose owners are unusable.
"""

from collections import defaultdict
import json
from pathlib import Path, PurePosixPath

from ..schemas import diagnostic, validate_payload


def validate_facet_files(repository: Path, graph: dict) -> list[dict]:
    """Validate graph shape first, then ownership, scope, and file co-location."""
    errors = validate_payload(repository, "graph-facts", graph)
    if errors:
        return errors
    by_id = defaultdict(list)
    by_file = defaultdict(list)
    for node in graph["nodes"]:
        by_id[node["id"]].append(node)
        source = node["location"]
        by_file[(source["repository"], source["path"])].append(node)

    def report(error, node, index, field=""):
        errors.append(
            {
                **error,
                "subject": node["id"],
                "location": node["location"],
                "pointer": f"/nodes/{index}" + (f"/{field}" if field else ""),
            }
        )

    for index, node in enumerate(graph["nodes"]):
        if len(by_id[node["id"]]) != 1:
            report(
                diagnostic(
                    "corpus.node-identity-duplicate",
                    "Each node identity must have one declaration in the supplied graph.",
                ),
                node,
                index,
                "id",
            )

        kind = node["node_kind"]
        if kind == "perspective":
            area = "area:" + node["id"].split(":")[1]
            if node["content"].get("semantic_area") != area:
                report(
                    diagnostic(
                        "corpus.kind-scope-invalid",
                        "The Perspective's declared Semantic Area must match its identity's area.",
                    ),
                    node,
                    index,
                    "content/semantic_area",
                )

        if kind not in {"facet", "aspect"}:
            continue
        source = node["location"]
        if kind == "facet":
            neighbors = by_file[(source["repository"], source["path"])]
            # Duplicate declarations have their own diagnostic; file layout
            # counts distinct Facet identities while checking other neighbors.
            facets = {
                other["id"] for other in neighbors if other["node_kind"] == "facet"
            }
            if len(facets) != 1 or any(
                other["node_kind"] not in {"facet", "aspect"} for other in neighbors
            ):
                report(
                    diagnostic(
                        "corpus.facet-file-invalid",
                        "A facet file contains one Facet and its Aspects; context nodes occupy separate files.",
                    ),
                    node,
                    index,
                )

        owners = by_id.get(node["owner"], [])
        owner_kind = "perspective" if kind == "facet" else "facet"
        if len(owners) != 1 or owners[0]["node_kind"] != owner_kind:
            report(
                diagnostic(
                    "corpus.facet-owner-invalid",
                    f"The {kind} requires one available {owner_kind} as its declared owner.",
                ),
                node,
                index,
                "owner",
            )
            continue
        owner = owners[0]
        if node["id"].rsplit(":", 1)[0] != owner["id"]:
            report(
                diagnostic(
                    "corpus.identity-scope-invalid",
                    "The identity must extend its declared owner's identity with one local name.",
                ),
                node,
                index,
                "id",
            )
        field = "facet_kind" if kind == "facet" else "aspect_kind"
        expected = owner["id"].split(":")[1] if kind == "facet" else owner["facet_kind"]
        if node[field].rsplit(":", 1)[0] != expected:
            report(
                diagnostic(
                    "corpus.kind-scope-invalid",
                    "The kind must belong to the owner's Semantic Area or Facet Kind.",
                ),
                node,
                index,
                field,
            )
        elif kind == "facet" and len(by_id[node["id"]]) == 1:
            path = PurePosixPath(source["path"])
            area, facet_kind = node["facet_kind"].split(":")
            expected_identity = f"{node['owner']}:{facet_kind}/{path.stem}"
            if (
                path.parts[-3:] != (area, facet_kind, path.name)
                or path.suffix != ".md"
                or node["id"] != expected_identity
            ):
                report(
                    diagnostic(
                        "corpus.facet-file-invalid",
                        "Facet identity and source path must agree with <area>/<facet-kind>/<subject>.md beneath the selected system root.",
                    ),
                    node,
                    index,
                )
        elif (
            kind == "aspect"
            and node["id"].rsplit(":", 1)[1] != node["aspect_kind"].rsplit(":", 1)[1]
        ):
            report(
                diagnostic(
                    "corpus.kind-scope-invalid",
                    "An Aspect identity ends with its registered kind name.",
                ),
                node,
                index,
                "aspect_kind",
            )
        if kind == "aspect" and any(
            source[field] != owner["location"][field]
            for field in ("repository", "path")
        ):
            report(
                diagnostic(
                    "corpus.facet-file-invalid",
                    "An Aspect must be declared in the same repository file as its Facet.",
                ),
                node,
                index,
            )

    def order(error):
        source = error["location"]
        start = source["span"]["start"]
        return (
            error["owner"],
            error["code"],
            error["subject"],
            source["repository"],
            source["path"],
            start["line"],
            start["column"],
            error["pointer"],
            error["message"],
            json.dumps(error, sort_keys=True),
        )

    return sorted(errors, key=order)
