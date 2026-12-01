"""Decode code spans and JSON values in registry tables."""

import json

from .parser import markdown_parser


def _json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"JSON key {key!r} occurs more than once.")
        result[key] = value
    return result


def _nonfinite(value):
    raise ValueError(f"{value} is not a JSON number.")


def code_span(text: str) -> str:
    """Decode one complete code span without exposing parser tokens."""
    tokens = markdown_parser().parseInline(text.strip())[0].children
    if len(tokens) != 1 or tokens[0].type != "code_inline":
        raise ValueError("Supply one value enclosed in a Markdown code span.")
    return tokens[0].content


def json_cell(text: str):
    try:
        content = code_span(text)
    except ValueError:
        raise ValueError(
            "Supply one JSON value enclosed in a Markdown code span."
        ) from None
    try:
        return json.loads(
            content, object_pairs_hook=_json_object, parse_constant=_nonfinite
        )
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"Supply valid JSON inside the Markdown code span: {exc.msg}."
        ) from None
