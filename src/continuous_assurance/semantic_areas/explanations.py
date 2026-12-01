"""Read the model's title, purpose and competency questions with locations.

Independent explanatory sections are checked together. Malformed rows are
reported rather than silently omitted from an otherwise usable explanation.
"""

from copy import deepcopy

from ..diagnostics import diagnostic
from ..source_markdown.headings import document_headings
from ..source_markdown.normalization import document_source
from ..source_markdown.structure import column_name, structural_name


def section(document, name, *, headings=None):
    headings = document_headings(document) if headings is None else headings
    heading = next(
        (h for h in headings if h["level"] == 2 and structural_name(h["text"]) == name),
        None,
    )
    if heading is None:
        return None, "", None
    source = document_source(document)
    end = next(
        (
            h["span"]["start"]
            for h in headings
            if h["level"] <= 2
            and h["span"]["start"]["line"] > heading["span"]["start"]["line"]
        ),
        source.position(len(source.text)),
    )
    start = heading["span"]["end"]
    span = {"start": start, "end": end}
    return heading, source.slice(span).strip(), {**document["source"], "span": span}


def read_explanation(document):
    headings = document_headings(document)
    errors = []

    def reject(message, fact=None):
        fact = fact or (headings[0] if headings else None)
        location = {**document["source"], "span": fact["span"]} if fact else None
        errors.append(
            diagnostic("corpus.model-definition-invalid", message, location=location)
        )

    titles = [h for h in headings if h["level"] == 1]
    if len(titles) != 1:
        reject("A Semantic Model requires one model title.")
    for name in ("purpose-and-scope", "competency-questions"):
        matching = [
            h
            for h in headings
            if h["level"] == 2 and structural_name(h["text"]) == name
        ]
        if len(matching) != 1:
            reject(f"A Semantic Model requires one {name} section.")
    _, purpose, purpose_location = section(
        document, "purpose-and-scope", headings=headings
    )
    if not purpose:
        reject("A Semantic Model requires a populated purpose and scope.")
    heading = next(
        (
            h
            for h in headings
            if h["level"] == 2 and structural_name(h["text"]) == "competency-questions"
        ),
        None,
    )
    tables = [
        f
        for f in document["facts"]
        if heading is not None
        and f["kind"] == "table"
        and f["heading_path"]
        and f["heading_path"][-1] == heading["id"]
    ]
    questions = []
    if (
        len(tables) != 1
        or tuple(column_name(c["text"]) for c in tables[0]["columns"])
        != ("question", "concepts-and-relationships-used-to-answer-it")
        or not tables[0]["rows"]
    ):
        reject(
            "Competency questions require one populated table with questions and answering concepts.",
            heading,
        )
    else:
        for row in tables[0]["rows"]:
            if len(row["cells"]) != 2 or not all(
                cell["text"].strip() for cell in row["cells"]
            ):
                reject("Each competency question requires two populated cells.", row)
                continue
            questions.append(
                {
                    "question": row["cells"][0]["text"].strip(),
                    "answering_concepts": row["cells"][1]["text"].strip(),
                    "location": {**document["source"], "span": deepcopy(row["span"])},
                }
            )
    return {
        "label": titles[0]["text"] if titles else "",
        "purpose": purpose,
        "purpose_location": purpose_location,
        "competency_questions": questions,
    }, errors
