"""Adapt structural inspection results to existing located corpus diagnostics."""

import yaml

from ..diagnostics import diagnostic
from ..yaml_loader import decode_context_yaml
from ..repository_files import InputError, checked_path


def input_failure_code(error, fallback):
    """Preserve shared capture capacity failures through the layout boundary."""
    return ("layout.input-limit-exceeded"
            if isinstance(error, InputError) and error.code == "corpus.input-limit-exceeded"
            else fallback)


def located_diagnostics(result, repository, code, *, document=None, fallback_path=None):
    """Keep each reader fault's rule, code, and source position at the boundary."""
    spans, pointers, cell_pointers = {}, {}, {}

    def span_key(span):
        return tuple(
            span[edge][axis]
            for edge in ("start", "end")
            for axis in ("line", "column")
        )

    if document is not None:
        for index, fact in enumerate(document["facts"]):
            spans.setdefault(fact["span"]["start"]["line"], fact["span"])
            pointers.setdefault(fact["span"]["start"]["line"], f"/facts/{index}")
            for row_index, row in enumerate(fact.get("rows", [])):
                spans[row["span"]["start"]["line"]] = row["span"]
                pointers[row["span"]["start"]["line"]] = f"/facts/{index}/rows/{row_index}"
                for cell_index, cell in enumerate(row["cells"]):
                    cell_pointers[span_key(cell["span"])] = (
                        f"/facts/{index}/rows/{row_index}/cells/{cell_index}"
                    )
    errors = []
    for fault in result["diagnostics"]:
        line = fault.get("line", 1)
        point = {"line": line, "column": 1}
        span = fault.get("span", spans.get(line, {"start": point, "end": point}))
        rule = f" [{fault['rule']}]" if fault.get("rule") else ""
        path = fault["path"]
        detail = fault["detail"]
        diagnostic_code = "corpus.input-limit-exceeded" if fault["code"] == "layout.input-limit-exceeded" else code
        try:
            checked_path(path)
        except InputError as exc:
            # Invalid filenames and a repository root cannot enter source locations.
            detail = f"{path!r}: {detail}"
            if path == ".":
                path = fallback_path
            else:
                path, diagnostic_code = None, exc.code
        pointer = cell_pointers.get(span_key(span), pointers.get(line, ""))
        errors.append(
            diagnostic(
                diagnostic_code, f"{fault['code']}{rule}: {detail}",
                pointer=fault.get("pointer", pointer),
                location={"repository": repository, "path": path, "span": span} if path else None,
            )
        )
    return errors


def selection_diagnostic(error, code):
    from ..contract_validation.corpus.context import context_location

    pointer = "/layout_version" if error.code.startswith("layout.version-") else ""
    try:
        _, marks = decode_context_yaml(error.entrypoint.content.decode("utf-8"))
    except (ValueError, yaml.YAMLError, RecursionError):
        marks = {}
    return diagnostic(
        code, f"{error.code}: {error}", pointer=pointer,
        location=context_location(error.source, marks, pointer),
    )
