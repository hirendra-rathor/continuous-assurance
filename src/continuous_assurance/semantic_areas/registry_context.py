"""Select definition reading extents from retained declarations and Markdown facts.

Compilation records these extents; snapshot qualification checks the same structural
association. This module neither acquires sources nor interprets authored prose.
"""

from ..source_markdown.positions import SourceCoordinates
from ..source_markdown.structure import structural_name


def definition_context_location(document, record, *, coordinates=None):
    """Return a defining section or declaration extent, never an arbitrary file."""
    location = record["location"]
    if any(location[key] != document["source"][key] for key in ("repository", "path")):
        return None
    headings = sorted((fact for fact in document["facts"]
                       if fact["kind"] == "heading" and fact["document_level"]),
                      key=lambda fact: fact["span"]["start"]["line"])
    category = record["category"]
    # Facet inventory rows explicitly name the section containing their Aspects.
    if category == "facet-kind" and (section := record.get("section") or record.get("label")):
        matches = [h for h in headings if h["level"] == 2
                   and structural_name(h["text"]) == structural_name(section)]
        heading = matches[0] if len(matches) == 1 else None
        if heading is None:
            return None
    elif category == "aspect-kind" or len(record.get("endpoint_pairs", [])) > 1:
        line = location["span"]["start"]["line"]
        candidates = [h for h in headings if h["level"] == 2 and h["span"]["start"]["line"] <= line]
        heading = candidates[-1] if candidates else None
        if heading is None:
            return None
        pairs = record.get("endpoint_pairs", [])
        if any(any(pair["location"][key] != location[key] for key in ("repository", "path"))
               for pair in pairs):
            return None
    else:
        # Single predicate and node-kind rows, and complete value-set declarations.
        return location
    start = {**heading["span"]["start"], "column": 1}
    following = next((h for h in headings
                      if h["span"]["start"]["line"] > start["line"] and h["level"] <= heading["level"]), None)
    end = ({**following["span"]["start"], "column": 1} if following else
           (coordinates or SourceCoordinates(document["text"])).position(len(document["text"])))
    # Facet inventory rows name another section. Other definitions must reside
    # inside their selected section, including across intervening H1 boundaries.
    declarations = [] if category == "facet-kind" else [location]
    declarations.extend(pair["location"] for pair in record.get("endpoint_pairs", []))
    if any((declaration["span"]["start"]["line"], declaration["span"]["start"]["column"])
           < (start["line"], start["column"])
           or (declaration["span"]["end"]["line"], declaration["span"]["end"]["column"])
           > (end["line"], end["column"])
           for declaration in declarations):
        return None
    return {**document["source"], "span": {"start": start, "end": end}}
