"""Check the source-fact boundary beyond JSON Schema's coordinate shapes."""

from __future__ import annotations

from pathlib import Path

from ...source_models import FileSelection
from .context import metadata_members

from ...source_markdown.positions import SourceCoordinates
from ...diagnostics import diagnostic, ordered_diagnostics
from ..schemas import validate_payload


def validate_source_facts(repository: Path, payload: dict) -> list[dict]:
    errors = validate_payload(repository, "source-facts", payload)
    if errors:
        return errors
    inputs = payload["inputs"]
    repositories = [item["id"] for item in inputs["repositories"]]
    files = [(item["repository"], item["path"]) for item in inputs["files"]]
    documents = [
        (item["source"]["repository"], item["source"]["path"])
        for item in payload["documents"]
    ]
    areas = [item["id"] for item in inputs["areas"]]
    registries = [(item["repository"], item["path"]) for item in inputs["registries"]]
    systems = [(item["repository"], item["path"]) for item in inputs.get("systems", [])]
    metadata = [
        (item["source"]["repository"], item["source"]["path"])
        for item in payload.get("metadata", [])
    ]
    allowed_metadata = set(systems)
    for source in inputs.get("systems", []):
        allowed_metadata.update((m.repository, m.path) for m in
                                metadata_members(FileSelection(**source), {}).values())
    bindings = (
        [area["manifest"] for area in inputs["areas"]]
        + inputs["registries"]
        + inputs.get("systems", [])
    )
    if (
        len(systems) != len(set(systems))
        or len(metadata) != len(set(metadata))
        or any(item not in files or item not in allowed_metadata for item in metadata)
        or len(repositories) != len(set(repositories))
        or len(files) != len(set(files))
        or len(documents) != len(set(documents))
        or len(areas) != len(set(areas))
        or len(registries) != len(set(registries))
        or any(repo not in repositories for repo, _ in files)
        or any(item not in files for item in documents)
        or any((item["repository"], item["path"]) not in files for item in bindings)
    ):
        errors.append(
            diagnostic(
                "corpus.source-facts-invalid",
                "Source facts require unique repositories, files, documents, area releases, and registry bindings within the selected inputs.",
                pointer="/inputs",
            )
        )
    for index, document in enumerate(payload["documents"]):
        source = SourceCoordinates(document["text"])
        facts = document["facts"]
        by_id = {fact["id"]: fact for fact in facts}
        invalid = len(by_id) != len(facts)
        for fact in facts:
            try:
                source.slice(fact["span"])
                previous_level = 0
                for identity in fact["heading_path"]:
                    heading = by_id[identity]
                    if (
                        identity == fact["id"]
                        or heading["kind"] != "heading"
                        or heading["level"] <= previous_level
                        or source.raw_offset(heading["span"]["start"])
                        > source.raw_offset(fact["span"]["start"])
                    ):
                        raise ValueError("Invalid heading ancestry.")
                    previous_level = heading["level"]
                nested = []
                if fact["kind"] == "table":
                    for row in fact["rows"]:
                        for cell in row["cells"]:
                            if source.raw_offset(
                                cell["span"]["start"]
                            ) < source.raw_offset(
                                row["span"]["start"]
                            ) or source.raw_offset(
                                cell["span"]["end"]
                            ) > source.raw_offset(
                                row["span"]["end"]
                            ):
                                raise ValueError("Table cell span leaves its row.")
                    nested = [
                        *fact["columns"],
                        *fact["rows"],
                        *(cell for row in fact["rows"] for cell in row["cells"]),
                    ]
                elif fact["kind"] == "list":
                    nested = fact["items"]
                for child in nested:
                    source.slice(child["span"])
                    if source.raw_offset(child["span"]["start"]) < source.raw_offset(
                        fact["span"]["start"]
                    ) or source.raw_offset(child["span"]["end"]) > source.raw_offset(
                        fact["span"]["end"]
                    ):
                        raise ValueError("Child span leaves its source fact.")
            except (ValueError, KeyError):
                invalid = True
        if invalid:
            errors.append(
                diagnostic(
                    "corpus.source-facts-invalid",
                    f"Document {document['source']['repository']}:{document['source']['path']} has ambiguous fact identities, invalid heading ancestry, or spans outside its captured text.",
                    pointer=f"/documents/{index}",
                )
            )
    return ordered_diagnostics(errors)
