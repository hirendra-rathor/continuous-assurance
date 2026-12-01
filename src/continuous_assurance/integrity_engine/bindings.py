"""Check candidate bindings and source coordinates against captured input bytes."""

from ..source_markdown.positions import SourceCoordinates
from ..diagnostics import diagnostic
from ..source_models import FileSelection


def input_errors(facts, plan):
    if facts["inputs"] != plan.inputs:
        return [
            diagnostic(
                "corpus.integrity-input-invalid",
                "Policy selection and candidate facts must identify the same captured inputs.",
                pointer="/inputs",
            )
        ]
    return []


def graph_locations(graph, plan):
    """Check spans without parsing declarations or reconstructing the graph."""
    captures = {item.source: item.content for item in plan.captures}
    return source_locations(graph_location_records(graph), captures)


def graph_location_records(graph):
    """Pair retained graph coordinates with the identity they describe."""
    return [
        *[(n.get("id"), n["location"]) for n in graph["nodes"]],
        *[(c["id"], c["location"]) for c in graph["claims"]],
        *[(e["source"], e["origin"]) for e in graph["structural_edges"]],
        *[(r["source"], r["location"]) for r in graph["content_references"]],
        *[(r["id"], r["location"]) for r in graph["registries"]],
        *[
            (r["id"], p["location"])
            for r in graph["registries"]
            for p in r.get("endpoint_pairs", [])
        ],
    ]


def source_locations(records, captures, *, coordinates=None):
    """Check spans without parsing; cache each source's coordinates within the call.

    Callers supplying coordinates must first compare their text with the capture.
    Missing indices are built lazily from captured bytes in the same cache.
    """
    texts = {} if coordinates is None else coordinates
    errors = []
    for subject, location in records:
        binding = FileSelection(location["repository"], location["path"])
        try:
            if binding not in texts:
                texts[binding] = SourceCoordinates(captures[binding].decode("utf-8"))
            texts[binding].span_offsets(location["span"])
        except (KeyError, ValueError, UnicodeError):
            errors.append(
                diagnostic(
                    "corpus.graph-location-invalid",
                    "The graph location must address a span within captured source text.",
                    subject=subject if subject and ":" in subject else None,
                    location=location,
                )
            )
    return errors


def source_bytes(facts, plan):
    captures = {item.source: item.content for item in plan.captures}
    errors = []
    for document in [*facts["documents"], *facts["metadata"]]:
        binding = FileSelection(**document["source"])
        try:
            agrees = document["text"].encode("utf-8") == captures[binding]
        except (KeyError, UnicodeError):
            agrees = False
        if not agrees:
            errors.append(
                diagnostic(
                    "corpus.integrity-input-invalid",
                    "Source facts must retain the captured Markdown and system metadata text.",
                    location={
                        **binding.binding(),
                        "span": {
                            "start": {"line": 1, "column": 1},
                            "end": {"line": 1, "column": 1},
                        },
                    },
                )
            )
    if facts["complete"]:
        present = {FileSelection(**d["source"]) for d in facts["documents"]}
        expected = {
            item.source
            for item in plan.captures
            if item.source.path.endswith(".md") and item.roles != {"symlink"}
        }
        if present != expected:
            errors.append(
                diagnostic(
                    "corpus.integrity-input-invalid",
                    "Complete source facts must account for every captured Markdown document.",
                    pointer="/documents",
                )
            )
        present_metadata = {FileSelection(**d["source"]) for d in facts["metadata"]}
        expected_metadata = {
            FileSelection(**source) for source in plan.inputs["systems"]
        }
        expected_metadata.update(item.source for item in plan.captures
                                 if item.roles & {"model-source", "source-references"})
        if present_metadata != expected_metadata:
            errors.append(
                diagnostic(
                    "corpus.integrity-input-invalid",
                    "Complete source facts must account for every selected system metadata file.",
                    pointer="/metadata",
                )
            )
    return errors


def area_dependencies(graph, plan):
    """Compare area dependency records with their captured manifest declarations."""
    from continuous_assurance.yaml_loader import YamlLoadError, load_yaml_bytes

    captures = {item.source: item.content for item in plan.captures}
    errors = []
    for area in plan.inputs["areas"]:
        binding = FileSelection(**area["manifest"])
        location = {
            **binding.binding(),
            "span": {
                "start": {"line": 1, "column": 1},
                "end": {"line": 1, "column": 1},
            },
        }
        try:
            manifest = load_yaml_bytes(captures[binding])
            expected = {(d["target"], d["accepts"]) for d in manifest["dependencies"]}
        except (KeyError, ValueError, TypeError, YamlLoadError, RecursionError):
            errors.append(
                diagnostic(
                    "corpus.policy-selection-invalid",
                    "The captured area manifest must provide usable dependency declarations before graph dependencies can be checked.",
                    subject=area["id"],
                    location=location,
                )
            )
            continue
        observed = {
            (e["target"], e["accepts"])
            for e in graph["structural_edges"]
            if e["predicate"] == "depends-on" and e["source"] == area["id"]
        }
        if observed - expected or (graph["complete"] and expected != observed):
            errors.append(
                diagnostic(
                    "corpus.graph-structure-invalid",
                    "Area dependency edges must retain the targets and ranges declared in the captured manifest.",
                    subject=area["id"],
                    location=location,
                )
            )
    return errors
