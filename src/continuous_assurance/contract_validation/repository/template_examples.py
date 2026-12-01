"""Compose the authored sample sections for a reusable Facet's repository check.

Production corpus files are already complete. Only the reusable-template check
needs a composed example and a way to report faults against the original files.
"""

from copy import deepcopy

from ...corpus_markdown.section_content import without_declarations
from ...source_markdown import parse_document
from ...source_markdown.headings import document_headings
from ...source_markdown.positions import markdown_lines
from ...source_markdown.structure import structural_name
from ...source_models import CapturedFile, FileSelection


def template_example(document, examples):
    """Return the sample Facet and a mapper from its locations to authored headings."""
    source = document["source"]
    text = without_declarations(document["text"])
    if not examples:
        instance = deepcopy(document)
        instance["text"] = text
        return instance, lambda location: {**location, "path": source["path"]}

    lines = markdown_lines(text)
    headings = [h for h in document_headings(document) if h["level"] == 2]
    insert_before = set()
    for index, heading in enumerate(headings):
        if structural_name(heading["text"]) != "relationships":
            following = headings[index + 1:index + 2]
            insert_before.add(following[0]["span"]["start"]["line"] if following else len(lines) + 1)

    chunks, origins = [], {}
    for line in range(1, len(lines) + 2):
        if line in insert_before:
            for label, body, location in examples:
                fragment = markdown_lines(f"\n### {label}\n\n{body}\n\n")
                for part in fragment:
                    origins[len(chunks) + 1] = location
                    chunks.append(part)
        origins[len(chunks) + 1] = line
        if line <= len(lines):
            chunks.append(lines[line - 1].rstrip("\r\n") + "\n")

    def authored_location(location):
        span = location["span"]
        start = origins[span["start"]["line"]]
        if isinstance(start, dict):
            return deepcopy(start)
        end = origins[span["end"]["line"]]
        return {**source, "span": {
            "start": {**span["start"], "line": start},
            "end": {**span["end"], "line": end} if isinstance(end, int) else {**span["start"], "line": start},
        }}

    captured = CapturedFile(FileSelection(source["repository"], source["path"]), "".join(chunks).encode())
    return parse_document(captured), authored_location
