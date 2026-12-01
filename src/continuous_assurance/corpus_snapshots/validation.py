"""Validate consumer exchanges and qualify their association with build evidence.

These checks aggregate independent consistency faults after schema validation.
They verify retained evidence, not the truth of authored claims or a new policy
pass. A snapshot alone cannot certify which preparation checks executed.
"""

from base64 import b64decode, b64encode
from binascii import Error as Base64Error
from itertools import chain
from pathlib import Path

from continuous_assurance.yaml_loader import YamlLoadError, load_yaml_bytes

from ..model_lifecycle.receipts import matches_recorded_selection
from ..contract_validation.schemas import validate_payload
from ..contract_validation.corpus.context import read_context
from ..corpus_sources.metadata import context_record
from ..contract_validation.corpus.content_references import content_reference_errors
from ..source_models import FileSelection, CapturedFile
from ..source_markdown.positions import SourceCoordinates
from ..diagnostics import diagnostic, ordered_diagnostics
from ..integrity_engine.bindings import graph_location_records, source_locations
from ..integrity_engine.checks import GRAPH_CHECKS
from ..semantic_areas.registry_context import definition_context_location
from .models import GRAPH_RECORDS, query_availability


def _fault(errors, message, pointer):
    errors.append(diagnostic("corpus.snapshot-input-invalid", message, pointer=pointer))


def _definition_locations(value, subject=None):
    if isinstance(value, dict):
        subject = value.get("id", subject)
        for key, item in value.items():
            if key in {"location", "purpose_location"}:
                yield subject, item
            elif isinstance(item, (dict, list)):
                yield from _definition_locations(item, subject)
    elif isinstance(value, list):
        for item in value:
            yield from _definition_locations(item, subject)


def _syntax_locations(documents):
    """Visit only the span-bearing records in the qualified document schema."""
    for document in documents:
        for fact in document["facts"]:
            records = [fact]
            if fact["kind"] == "table":
                records.extend(chain(fact["columns"], fact["rows"],
                                     *(row["cells"] for row in fact["rows"])))
            elif fact["kind"] == "list":
                records.extend(fact["items"])
            for record in records:
                yield None, {**document["source"], "span": record["span"]}


def _content_location_errors(payload, coordinates):
    """Check the reading index against retained declarations and syntax, without parsing."""
    errors = []
    nodes = {n["id"]: n for n in payload["graph"]["nodes"] if n["node_kind"] in {"facet", "aspect"}}
    locations = payload["content_locations"]
    if set(nodes) != set(locations):
        _fault(errors, "Reading extents must cover Facet and Aspect identities only.", "/content_locations")
    documents, section_ends = set(), {}
    for index, document in enumerate(payload["documents"]):
        binding = FileSelection(**document["source"])
        documents.add(binding)
        source = coordinates.get(binding)
        if source is None:
            continue  # The document's captured-byte prerequisite already failed.
        try:
            starts = sorted({source.raw_offset({"line": f["span"]["start"]["line"], "column": 1})
                             for f in document["facts"]
                             if f["kind"] == "heading" and f["level"] == 2 and f["document_level"]})
        except (ValueError, KeyError):
            _fault(errors, "Section headings must address their captured Markdown file.", f"/documents/{index}/facts")
            continue
        # A document without headings has no start to pair with its final offset.
        section_ends[binding] = dict(zip(starts, [*starts[1:], len(source.text)], strict=False))
    for identity in nodes.keys() & locations.keys():
        node, location = nodes[identity], locations[identity]
        pointer = "/content_locations/" + identity.replace("~", "~0").replace("/", "~1")
        binding = FileSelection(location["repository"], location["path"])
        if binding not in documents or any(location[key] != node["location"][key] for key in ("repository", "path")):
            _fault(errors, "A reading extent must use its declaration's captured Markdown file.", pointer)
            continue
        if binding not in section_ends:
            continue
        source = coordinates[binding]
        try:
            start, end = source.span_offsets(location["span"])
            _, last = source.span_offsets(node["location"]["span"])
            valid = start == 0 and end == len(source.text)
            if node["node_kind"] == "aspect":
                first = source.raw_offset({"line": node["location"]["span"]["start"]["line"], "column": 1})
                valid = (start == first and end >= last and end > start
                         and end == section_ends[binding].get(first))
            if not valid:
                raise ValueError("extent disagrees with declaration")
        except (ValueError, KeyError):
            _fault(errors, "A reading extent must preserve the complete Facet or a bounded Aspect section.", pointer)
    return errors


def validate_snapshot(payload: dict, *, tooling_root: Path) -> list[dict]:
    """Check consumer data; build qualification additionally verifies its report."""
    errors = validate_payload(tooling_root, "corpus-snapshot", payload)
    if errors:
        return errors

    def fault(message, pointer):
        _fault(errors, message, pointer)

    captures = {}
    for index, item in enumerate(payload["content"]):
        source_key = (item["source"]["repository"], item["source"]["path"])
        if source_key in captures:
            fault("Each captured source must appear once.", f"/content/{index}/source")
        try:
            content = b64decode(item["bytes"], validate=True)
            if b64encode(content).decode("ascii") != item["bytes"]:
                raise ValueError("noncanonical base64")
        except (Base64Error, ValueError):
            fault("Captured content must use canonical base64.", f"/content/{index}/bytes")
            content = None
        captures[source_key] = content
    expected = {(item["repository"], item["path"]) for item in payload["inputs"]["files"]}
    if set(captures) != expected:
        fault("Captured content must cover the recorded file bindings.", "/content")
    contexts = []
    recorded = payload.get("qualification", {}).get("validation")
    if recorded is not None and len(payload["inputs"].get("systems", [])) != 1:
        fault("Recorded qualification qualifies one selected model context.", "/inputs/systems")
    for source in payload["inputs"].get("systems", []):
        context_source = FileSelection(**source)
        raw = captures.get((context_source.repository, context_source.path))
        if raw is None:
            fault("Selected contexts require their captured bytes.", "/inputs/systems")
            continue
        context, _, invalid = read_context(tooling_root, CapturedFile(context_source, raw))
        if not invalid:
            contexts.append(context_record(context, context_source))
        if recorded is not None:
            if invalid:
                fault("Recorded validation requires a valid captured model context.", "/qualification/validation")
                continue
            matching_contracts = matches_recorded_selection(recorded["basis"]["resources"], context)
            from pathlib import PurePosixPath
            source_path = (PurePosixPath(context_source.path).parent / "source.yaml").as_posix()
            try:
                metadata_bytes = captures.get((context_source.repository, source_path))
                if metadata_bytes is None:
                    # Missing or malformed captures already have diagnostics.
                    revision = None
                else:
                    metadata = load_yaml_bytes(metadata_bytes)
                    source_errors = validate_payload(tooling_root, "model-source", metadata)
                    revision = None if source_errors else {"repository": metadata["binding"]["repository"], "commit": metadata["binding"].get("target_commit")}
            except (YamlLoadError, ValueError, TypeError, KeyError, RecursionError):
                revision = None
            if (not matching_contracts
                    or context.get("corpus") != recorded["corpus"]
                    or revision != recorded["source_revision"]):
                fault("Recorded qualification must identify the captured model and modeled-source revision.",
                      "/qualification/validation")
    if payload["inputs"].get("contexts", []) != contexts:
        fault("Captured context metadata must preserve the captured corpus identity, governing releases and complete member set.",
              "/inputs/contexts")
    modeler = payload["inputs"].get("modeler")
    references = [p.get("modeler") for p in contexts]
    if modeler is not None:
        # Captured supply identifies this read; contexts retain producer provenance.
        selected = {key: modeler[key] for key in ("id", "revision")}
        source = modeler["manifest"]
        raw = captures.get((source["repository"], source["path"]))
        try:
            manifest = load_yaml_bytes(raw) if raw is not None else None
        except (YamlLoadError, ValueError, TypeError, RecursionError):
            manifest = None
        if (manifest is None or validate_payload(tooling_root, "modeler", manifest)
                or any(manifest[key] != selected[key] for key in selected)
                or any(reference is None or reference["id"] != selected["id"] for reference in references)):
            fault("The modeler binding must match its captured manifest and the corpus modeler identity.", "/inputs/modeler")
    elif any(reference is not None for reference in references):
        fault("Packaged contexts require their resolved modeler binding.", "/inputs/modeler")
    members = {member["id"]: (member, context["source"])
               for context in contexts for member in context["perspectives"]}
    for index, node in enumerate(payload["graph"]["nodes"]):
        if node["node_kind"] != "perspective":
            continue
        member, source = members.get(node["id"], ({}, {}))
        if (not member or any(node["location"].get(key) != value for key, value in source.items())
                or any(node["content"].get(key) != member[key]
                       for key in ("semantic_area", "version"))):
            fault("Perspective metadata must match its captured context member.",
                  f"/graph/nodes/{index}/content")
    documents, coordinates = set(), {}
    for index, item in enumerate(payload["documents"]):
        binding = (item["source"]["repository"], item["source"]["path"])
        try:
            matches = item["text"].encode("utf-8") == captures.get(binding)
        except UnicodeError:
            matches = False
        if not matches:
            fault("Reading documents must preserve their captured bytes.", f"/documents/{index}/text")
        elif FileSelection(*binding) not in coordinates:
            # Both reading extents and other source locations use this index.
            # Only seed it after text has been compared with captured bytes.
            coordinates[FileSelection(*binding)] = SourceCoordinates(item["text"])
        if binding in documents:
            fault("Each reading document must appear once.", f"/documents/{index}/source")
        documents.add(binding)
    # Missing reference records remain diagnostic material for unavailable scopes.
    graph = {**payload["graph"], "complete": False}
    errors.extend(content_reference_errors(graph))
    errors.extend(_content_location_errors(payload, coordinates))
    errors.extend(_registry_context_errors(payload, coordinates))
    usable = {FileSelection(*binding): content for binding, content in captures.items() if content is not None}
    records = chain(graph_location_records(payload["graph"]),
                    _definition_locations(payload["definitions"]["definitions"]),
                    _syntax_locations(payload["documents"]))
    # Missing or invalid expected captures already have a boundary finding.
    # Check coordinates only when their bytes remain usable, and keep rejecting
    # references to files outside the recorded capture.
    errors.extend(source_locations((
        (subject, location) for subject, location in records
        if FileSelection(location["repository"], location["path"]) in usable
        or (location["repository"], location["path"]) not in expected
    ), usable, coordinates=coordinates))
    definitions = payload["definitions"]
    for key in ("repositories", "files", "areas", "registries"):
        if any(item not in payload["inputs"][key] for item in definitions["inputs"][key]):
            fault("Definitions must identify captured Semantic Area inputs.", f"/definitions/inputs/{key}")
    releases = {item["id"]: item["version"] for item in payload["inputs"]["areas"]}
    for index, area in enumerate(definitions["definitions"]):
        if releases.get(area["id"]) != area["version"]:
            fault("Definitions must retain the selected area release.", f"/definitions/definitions/{index}/version")
        for explanation in area["explanations"]:
            binding = (explanation["source"]["repository"], explanation["source"]["path"])
            try:
                matches = explanation["markdown"].encode("utf-8") == captures.get(binding)
            except UnicodeError:
                matches = False
            if not matches:
                fault("Definition explanations must match captured content.", f"/definitions/definitions/{index}/explanations")
    availability = payload["availability"]
    by_id = {item["perspective"]: item for item in availability}
    if len(by_id) != len(availability):
        fault("Availability must identify each Perspective once.", "/availability")
    if not any(item["available"] for item in availability):
        fault("A consumer snapshot requires at least one qualified Perspective.", "/availability")
    for index, item in enumerate(availability):
        blocked = {p for p in item["dependencies"] if p not in by_id or not by_id[p]["available"]}
        if set(item["blocked_dependencies"]) != blocked or (item["available"] and blocked):
            fault("Availability must preserve unavailable dependencies.", f"/availability/{index}/blocked_dependencies")
        if item["available"] and sum(n["id"] == item["perspective"] and n["node_kind"] == "perspective"
                                      for n in graph["nodes"]) != 1:
            fault("An available Perspective requires one retained graph declaration.", f"/availability/{index}/perspective")
    return ordered_diagnostics(errors)


def _registry_context_errors(payload, coordinates):
    """Reject definition extents outside their registered, retained source context."""
    errors = []
    documents = {(doc["source"]["repository"], doc["source"]["path"]): doc for doc in payload["documents"]}
    registered = {(source["repository"], source["path"]) for source in payload["inputs"]["registries"]}
    areas = {area["id"]: area for area in payload["inputs"]["areas"]}
    for index, record in enumerate(payload["graph"]["registries"]):
        binding = record["location"]["repository"], record["location"]["path"]
        pointer = f"/graph/registries/{index}"
        if "area" in record:
            area = areas.get(record["area"])
            if area is None or not any((m["repository"], m["path"]) == binding for m in area["members"]):
                _fault(errors, "Registry ownership must identify the captured area supplying its source.", pointer + "/area")
        location = record.get("context_location")
        if location is None:
            continue
        document = documents.get(binding)
        if binding not in registered or document is None:
            _fault(errors, "Definition context requires a captured registered Markdown source.", pointer + "/context_location")
            continue
        source = coordinates.get(FileSelection(*binding))
        if source is None:
            continue  # The document's captured-byte prerequisite already failed.
        try:
            expected = definition_context_location(document, record, coordinates=source)
            valid = expected is not None and expected == location
            source.span_offsets(location["span"])
        except (KeyError, ValueError):
            valid = False
        if not valid:
            _fault(errors, "Definition context must match its retained defining section or declaration.", pointer + "/context_location")
    return errors


def _report_errors(graph, report):
    errors = []
    def fault(message, pointer):
        _fault(errors, message, pointer)
    evidence = report.get("execution", {}).get("projection")
    expected = None if graph is None else {
        "complete": graph["complete"],
        **{name: len(graph[name]) for name in ("nodes", "claims", "structural_edges", "content_references")},
    }
    if evidence != expected:
        fault("Validation evidence must describe the retained projection.", "/validation_result/execution/projection")
    if report["coverage"] == "complete" and (graph is None or not graph["complete"]):
        fault("Complete validation requires a complete projection.", "/validation_result/coverage")
    availability = report.get("perspectives", [])
    by_id = {item["perspective"]: item for item in availability}
    if len(by_id) != len(availability) or set(by_id) != set(report["scope"]["perspectives"]):
        fault("Availability must cover each requested Perspective once.", "/validation_result/perspectives")
    files = {tuple(sorted(item.items())) for item in report["scope"]["files"]}
    for index, item in enumerate(availability):
        pointer = f"/validation_result/perspectives/{index}"
        covered = set(item["scope"]["perspectives"])
        if item["perspective"] not in covered or not set(item["dependencies"]) <= covered:
            fault("A Perspective's validation scope must retain itself and its dependencies.", pointer + "/scope/perspectives")
        if not {tuple(sorted(binding.items())) for binding in item["scope"]["files"]} <= files:
            fault("Perspective files must belong to the captured validation scope.", pointer + "/scope/files")
        blocked = {p for p in item["dependencies"] if p not in by_id or not by_id[p]["available"]}
        if set(item["blocked_dependencies"]) != blocked:
            fault("Blocked dependencies must agree with the retained availability evidence.", pointer + "/blocked_dependencies")
        if item["available"]:
            required = {"source": {"source-structure"}, "graph": {check.name for check in GRAPH_CHECKS}}
            edges = graph["structural_edges"] if graph else []
            areas = {edge["target"] for edge in edges
                     if edge["predicate"] == "applies" and edge["source"] in covered}
            pending = list(areas)
            while pending:
                identity = pending.pop()
                targets = {edge["target"] for edge in edges
                           if edge["predicate"] == "depends-on" and edge["source"] == identity}
                pending.extend(targets - areas)
                areas.update(targets)
            for policy in report.get("execution", {}).get("policies", []):
                if policy["owner"] == "corpus" or "area:" + policy["owner"] in areas:
                    required[policy["phase"]].add(policy["entrypoint"])
            for phase in ("source", "graph"):
                if not required[phase] <= set(item[phase]["completed"]):
                    fault("Available Perspectives require evidence that all applicable checks executed.", pointer + f"/{phase}/completed")
            if sum(n["id"] == item["perspective"] and n["node_kind"] == "perspective" for n in (graph["nodes"] if graph else [])) != 1:
                fault("An available Perspective requires one retained graph declaration.", pointer + "/perspective")
    return errors


def validate_build_result(payload: dict, *, tooling_root: Path) -> list[dict]:
    """Qualify one build, preserving diagnostic graphs without usable snapshots."""
    errors = validate_payload(tooling_root, "corpus-build-result", payload)
    if errors:
        return errors
    def fault(message, pointer):
        _fault(errors, message, pointer)
    report, graph, snapshot = payload["validation_result"], payload["graph_facts"], payload["snapshot"]
    qualification = payload.get("qualification")
    if graph is not None:
        if qualification is None and graph["inputs"] != report["inputs"]:
            fault("Graph and validation evidence must identify the same inputs.", "/graph_facts/inputs")
        if payload["compilation"] != ("complete" if graph["complete"] else "partial"):
            fault("Compilation outcome must agree with the candidate graph.", "/compilation")
    if qualification is None:
        errors.extend(_report_errors(graph, report))
    else:
        health = qualification["validation"]
        if (any(report.get(key) != health[key] for key in ("outcome", "coverage", "source_revision", "model_storage"))
                or report.get("execution", {}).get("software_release") != health["software_release"]):
            fault("Recorded qualification must agree with its retained validation report.", "/qualification/validation")
    if snapshot is not None:
        errors.extend(validate_snapshot(snapshot, tooling_root=tooling_root))
        if snapshot["build_id"] != payload["id"]:
            fault("Snapshot and evidence must identify the same build.", "/snapshot/build_id")
        inputs = report["inputs"] if qualification is None else graph["inputs"] if graph else None
        if snapshot["inputs"] != inputs:
            fault("Snapshot and evidence must identify the same captured inputs.", "/snapshot/inputs")
        if graph is None or snapshot["graph"] != {key: graph[key] for key in GRAPH_RECORDS}:
            fault("The snapshot must retain the graph records described by this build.", "/snapshot/graph")
        if snapshot.get("qualification") != qualification:
            fault("Snapshot and build must retain the same qualification basis.", "/snapshot/qualification")
        if qualification is None and snapshot["availability"] != query_availability(report):
            fault("Consumer availability must agree with the retained check evidence.", "/snapshot/availability")
        if qualification is not None:
            if payload["loading"] != "complete" or payload["compilation"] != "complete":
                fault("Recorded qualification requires successful current preparation before serving a snapshot.", "/snapshot")
            expected = {node["id"] for node in snapshot["graph"]["nodes"] if node["node_kind"] == "perspective"}
            if (expected != set(report["scope"]["perspectives"])
                    or expected != {item["perspective"] for item in snapshot["availability"]}
                    or not all(item["available"] for item in snapshot["availability"])):
                fault("Recorded whole-model health must cover every prepared Perspective.", "/snapshot/availability")
    elif qualification is None and any(item["available"] for item in report.get("perspectives", [])):
        fault("Available scopes require their associated snapshot.", "/snapshot")
    return ordered_diagnostics(errors)
