"""Project and validate nodes declared by captured system context metadata."""

import re

from ..model_ids import MODELED_SYSTEM_ID, perspective_id
from ..repository_files import checked_path


def context_records(value):
    """Normalize typed authoring objects and retain their authored pointers."""
    repository = value["repository"][0]
    yield "/title" if "title" in value else "/repository/0", {
        "id": MODELED_SYSTEM_ID,
        "node_kind": "modeled-system",
        "content": {"title": value.get("title", repository["title"]), "repositories": [repository["id"]]},
    }
    for field in (
        "repository",
        "source_reference",
        "perspective",
        "semantic_area",
    ):
        for index, record in enumerate(value.get(field, [])):
            yield f"/{field}/{index}", {
                "id": record["id"],
                "node_kind": field.replace("_", "-"),
                "content": {
                    **{key: item for key, item in record.items() if key != "id"},
                    **({"system": MODELED_SYSTEM_ID} if field == "perspective" else {}),
                },
            }


def check_node(node, releases, nodes):
    content, kind = node["content"], node["node_kind"]
    fields = {
        "repository": {"title", "url"},
        "modeled-system": {"title", "repositories"},
        "semantic-area": {"title"},
        "source-reference": {"title", "uri", "revision"},
        "perspective": {
            "title",
            "system",
            "semantic_area",
            "version",
            "depends_on",
        },
    }
    if kind == "repository":
        fields[kind] = {"title", "name"} | ({"url"} if "url" in content else set())
    local_reference = kind == "source-reference" and content.get("source") == "local-files"
    if local_reference:
        fields[kind] = {"title", "source", "repository", "path"}
        if "lines" in content:
            fields[kind].add("lines")
    if kind not in fields or set(content) != fields[kind]:
        raise ValueError(
            f'Context node {node["id"]} requires the registered fields for {kind}.'
        )
    if any(
        not isinstance(content[name], str) or not content[name].strip()
        for name in fields[kind]
        - {"repositories", "depends_on", "lines"}
    ):
        raise ValueError(f'Context node {node["id"]} requires nonempty text values.')
    if local_reference:
        checked_path(content["path"])
        repository = nodes.get(content["repository"])
        if repository is None or repository["node_kind"] != "repository":
            raise ValueError("A local Source Reference requires a declared Repository identity.")
        if "lines" in content:
            lines = content["lines"]
            if (not isinstance(lines, dict) or set(lines) != {"start", "end"}
                    or any(type(lines[key]) is not int for key in ("start", "end"))
                    or not 1 <= lines["start"] <= lines["end"]):
                raise ValueError("Source Reference lines require positive integers with start <= end.")
    if kind == "modeled-system":
        if (
            not isinstance(content["repositories"], list)
            or not content["repositories"]
            or len(set(content["repositories"])) != len(content["repositories"])
            or any(
                r not in nodes or nodes[r]["node_kind"] != "repository"
                for r in content["repositories"]
            )
        ):
            raise ValueError(
                "A Modeled System requires distinct declared Repository identities."
            )
    if kind == "perspective":
        area = content["semantic_area"]
        if (
            MODELED_SYSTEM_ID not in nodes
            or nodes[MODELED_SYSTEM_ID]["node_kind"] != "modeled-system"
            or node["id"] != perspective_id(area)
            or area not in releases
            or content["version"] != releases[area]
        ):
            raise ValueError(
                "A Perspective must identify its local Semantic Area and selected release."
            )
        if not re.fullmatch(
            r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", content["version"]
        ):
            raise ValueError(
                "Perspective version requires three nonnegative decimal components."
            )
        if not isinstance(content["depends_on"], list):
            raise ValueError("Perspective depends_on must be a list.")
        for dep in content["depends_on"]:
            if (
                not isinstance(dep, dict)
                or set(dep) != {"target"}
                or not isinstance(dep["target"], str)
                or not dep["target"].strip()
            ):
                raise ValueError(
                    "Each Perspective dependency requires only a target identity."
                )
