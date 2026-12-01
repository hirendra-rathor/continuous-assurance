"""Explain rejected query shapes without exposing validator expressions or values."""

import logging

from .models import GraphAccessError


def pointer(parts):
    return "".join("/" + str(part).replace("~", "~0").replace("/", "~1") for part in parts)


def schema_error(error):
    """Translate the first schema fault; retain validator detail in debug logs.

    Paths are relative to the schema's input, so the same formatter handles a
    normalized core query and an MCP arguments object without parsing messages.
    """
    logging.getLogger(__name__).debug("Query schema rejection: %s", error.message)
    path = list(error.absolute_path)
    rule, value, instance = error.validator, error.validator_value, error.instance
    schema_path = list(error.absolute_schema_path)
    if "propertyNames" in schema_path:
        path.append(instance)
        message = "Registry selection accepts only area; remove this selector."
    elif rule == "required":
        missing = next(name for name in value if name not in instance)
        path.append(missing)
        message = f"Supply the required {missing} argument."
    elif rule == "dependentRequired":
        missing = next(name for key, names in value.items() if key in instance for name in names if name not in instance)
        path.append(missing)
        message = f"Supply {missing} when selecting a definition by registry_id."
    elif rule == "additionalProperties":
        unknown = next(name for name in instance if name not in error.schema.get("properties", {}))
        path.append(unknown)
        message = "This argument is not supported; remove it."
    elif error.schema is False or rule == "not":
        if rule == "not" and isinstance(value, dict):
            path.extend(value.get("required", [])[:1])
        message = "This argument is not accepted for the selected operation or argument combination; remove it."
    elif rule == "type":
        expected = ", ".join(value) if isinstance(value, list) else value
        message = f"Use a value of type {expected}."
    elif rule in {"minimum", "maximum"}:
        message = f"Use a value {'at least' if rule == 'minimum' else 'at most'} {value}."
    elif rule in {"minLength", "maxLength"}:
        message = f"Use {'at least' if rule == 'minLength' else 'at most'} {value} characters."
    elif rule == "pattern":
        message = ("Use the snapshot_id returned by corpus_snapshot." if path and path[-1] == "snapshot_id" else
                   "Use a repository-relative path without absolute, empty, dot, or backslash segments." if "source_files" in path and path[-1] == "path" else
                   "Use a full lowercase 40- or 64-character Git commit ID." if "source_files" in path and path[-1] == "revision" else
                   "Supply non-whitespace search text." if path and path[-1] == "text" else
                   "Use a canonical identity returned by discovery, not a label, URL, or filesystem path.")
    elif rule in {"enum", "const"}:
        choices = value if rule == "enum" else [value]
        message = "Use one of: " + ", ".join(str(choice) for choice in choices) + "."
    elif rule == "uniqueItems":
        message = "Remove duplicate entries."
    elif rule in {"minItems", "maxItems"}:
        message = f"Supply {'at least' if rule == 'minItems' else 'at most'} {value} entries."
    elif rule == "contains":
        message = "Dependency queries require structural categories and an empty predicate list or depends-on."
    elif rule in {"anyOf", "oneOf"}:
        types = [branch.get("type") for branch in value if isinstance(branch, dict)]
        if "search_fields" in path:
            message = 'Use title, heading, markdown, or an object containing only a nonempty content_field name.'
        elif types and all(isinstance(kind, str) for kind in types):
            message = "Use a value of type " + " or ".join(types) + "."
        elif path and path[-1] == "predicates":
            message = "Use an empty predicate list or include depends-on for dependencies."
        else:
            message = "Supply identity or a concrete selection: aspect, facet, perspective, system, area, or repository. Kind filters alone do not supply focus."
    else:
        message = "Correct this argument using the tool's input schema and operation guidance."
    return GraphAccessError("invalid-query", message, argument=pointer(path) or None)
