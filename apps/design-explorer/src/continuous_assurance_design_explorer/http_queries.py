"""Parse bounded HTTP queries and enforce the published scalar parameters."""

import re
from urllib.parse import parse_qs

from jsonschema import Draft202012Validator

from continuous_assurance.yaml_loader import load_yaml

_BAD_PERCENT_ESCAPE = re.compile(r"%(?![0-9A-Fa-f]{2})")


class InvalidQuery(ValueError):
    """A request cannot be dispatched with these query parameters."""


def query_parameters(raw_query: str) -> dict[str, str]:
    """Fail fast on malformed or oversized input before workspace access."""
    if len(raw_query) > 16_384:
        raise InvalidQuery("The query exceeds 16384 characters.")
    if _BAD_PERCENT_ESCAPE.search(raw_query):
        raise InvalidQuery("The query contains an invalid percent escape.")
    try:
        parsed = parse_qs(raw_query, keep_blank_values=True, strict_parsing=True,
                          max_num_fields=32, errors="strict")
    except ValueError as exc:
        raise InvalidQuery("The query must contain at most 32 well-formed UTF-8 parameters.") from exc
    for name, values in parsed.items():
        if not name or len(values) != 1 or not values[0]:
            raise InvalidQuery("Select one non-empty value for each query parameter.")
        for value in (name, values[0]):
            if len(value) > 8192:
                raise InvalidQuery("Query names and values must not exceed 8192 characters.")
            if any(ord(character) < 32 or ord(character) == 127 for character in value):
                raise InvalidQuery("Query names and values must not contain control characters.")
    return {name: values[0] for name, values in parsed.items()}


class QueryContract:
    """Use OpenAPI parameter schemas for names, required values, and scalar bounds.

    Operation-dependent combinations remain with the route that dispatches them.
    Validators use only bundled scalar schemas and never resolve remote schemas.
    """

    def __init__(self, document):
        self._operations = {}
        for path, methods in document["paths"].items():
            for method, operation in methods.items():
                parameters = {}
                for parameter in operation.get("parameters", []):
                    if "$ref" in parameter:
                        reference = parameter["$ref"]
                        prefix = "#/components/parameters/"
                        if not reference.startswith(prefix):
                            raise ValueError("Query parameters require local component references")
                        parameter = document["components"]["parameters"][reference.removeprefix(prefix)]
                    schema = parameter["schema"]
                    if parameter["in"] != "query" or schema.get("type") not in {"string", "integer", "boolean"} or "$ref" in schema:
                        raise ValueError("Query parameters require inline scalar schemas")
                    Draft202012Validator.check_schema(schema)
                    parameters[parameter["name"]] = (parameter.get("required", False), schema, Draft202012Validator(schema))
                self._operations[path, method] = parameters

    @classmethod
    def load(cls, path):
        return cls(load_yaml(path))

    def validate(self, path, params, *, method="get"):
        parameters = self._operations[path, method]
        if params.keys() - parameters.keys():
            raise InvalidQuery("The request contains unsupported query parameters.")
        for name, (required, schema, validator) in parameters.items():
            if name not in params:
                if required:
                    raise InvalidQuery(f"Select {name}.")
                continue
            value = params[name]
            message = f"Invalid {name} selection."
            if schema["type"] == "integer":
                message = f"Invalid {name} bound."
                maximum = schema.get("maximum")
                if (re.fullmatch(r"[1-9][0-9]*", value) is None
                        or (maximum is not None and len(value) > len(str(maximum)))):
                    raise InvalidQuery(message)
                try:
                    value = int(value)
                except ValueError as exc:
                    raise InvalidQuery(message) from exc
            elif schema["type"] == "boolean":
                if value not in {"true", "false"}:
                    raise InvalidQuery(message)
                value = value == "true"
            if not validator.is_valid(value):
                raise InvalidQuery(message)
