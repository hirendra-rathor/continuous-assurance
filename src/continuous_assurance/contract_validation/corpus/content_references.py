"""Check the located reference projection against typed node content.

Compilation and validation share the JSON Pointer walk. The native integrity
check and snapshot consistency check share correspondence rules; neither
decodes Markdown or treats a reference as an authored Relationship Claim.
"""

from collections import Counter, defaultdict

from ...diagnostics import diagnostic


def reference_fields(content):
    """Yield canonical pointers and targets of well-formed typed references."""
    pending = [("/content", content)]
    while pending:
        pointer, value = pending.pop()
        if isinstance(value, dict):
            if "$ref" in value:
                if set(value) == {"$ref"} and isinstance(value["$ref"], str) and value["$ref"].strip():
                    yield pointer, value["$ref"]
            else:
                pending.extend((pointer + "/" + key.replace("~", "~0").replace("/", "~1"), item)
                               for key, item in value.items())
        elif isinstance(value, list):
            pending.extend((pointer + "/" + str(i), item) for i, item in enumerate(value))


def content_reference_errors(graph):
    """Aggregate correspondence faults after graph schema validation.

    Ambiguous sources cannot establish correspondence. Partial graphs may omit
    references, but every retained record must agree with its source and field.
    Source coordinates are checked independently against the captured bytes.
    """
    nodes = defaultdict(list)
    for node in graph["nodes"]:
        nodes[node["id"]].append(node)
    expected = {identity: dict(reference_fields(values[0]["content"]))
                for identity, values in nodes.items() if len(values) == 1}
    counts = Counter((r["source"], r["pointer"]) for r in graph["content_references"])
    observed, errors = set(), []

    def fault(subject, location, pointer, message):
        errors.append(diagnostic("corpus.graph-structure-invalid", message,
                                 subject=subject, location=location, pointer=pointer))

    for reference in graph["content_references"]:
        source, pointer = reference["source"], reference["pointer"]
        observed.add((source, pointer, reference["target"]))
        if source not in expected:
            fault(source, reference["location"], pointer,
                  "A projected content reference requires one unambiguous source node.")
            continue
        if expected[source].get(pointer) != reference["target"]:
            fault(source, reference["location"], pointer,
                  "A projected content reference must match the typed reference at its source pointer.")
        if any(reference["location"][key] != nodes[source][0]["location"][key]
               for key in ("repository", "path")):
            fault(source, reference["location"], pointer,
                  "A content reference location must belong to its source node's captured file.")
        if counts[source, pointer] > 1:
            fault(source, reference["location"], pointer,
                  "A source node's content reference pointer must occur once in the projection.")
    if graph["complete"]:
        for source, fields in expected.items():
            for pointer, target in fields.items():
                if (source, pointer, target) not in observed:
                    fault(source, nodes[source][0]["location"], pointer,
                          "A complete graph must project every typed content reference.")
    return errors
