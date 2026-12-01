"""Shared shape validation; semantic and cross-file checks have separate owners."""

from __future__ import annotations

import json
from collections import OrderedDict
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import reprlib
from threading import current_thread
from typing import Any
from urllib.parse import urldefrag, urljoin

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError, best_match
from referencing import Registry, Resource
from referencing.exceptions import Unresolvable
from referencing.jsonschema import DRAFT202012

from continuous_assurance.contract_validation.schema_uris import schema_id_for_path, schema_path_for_id
from continuous_assurance.contract_validation.schema_references import iter_schema_refs
from continuous_assurance.yaml_loader import YamlLoadError, load_trusted_yaml_bytes
from ..json_values import JsonCapacityError, check_json_structure
from ..diagnostics import diagnostic
from ..repository_files import ToolingFiles
from .formats import FORMAT_CHECKER
from .schema_dispatch import dispatch_validator


SCHEMA_ROOT = Path("contracts/continuous-assurance/schemas")

# Each entry retains a fixed-size payload fingerprint and its prepared validator.
_VALIDATION_CACHE_ENTRIES = 64
_validation_cache: ContextVar[_ValidationCache | None] = ContextVar(
    "payload_validation_cache", default=None
)


class _ValidationCache:
    def __init__(self):
        self.entries = OrderedDict()
        self.owner = current_thread()

    def contains(self, validator, fingerprint: bytes) -> bool:
        key = (id(validator), fingerprint)
        if key not in self.entries:
            return False
        self.entries.move_to_end(key)
        return True

    def remember(self, validator, fingerprint: bytes) -> None:
        if _VALIDATION_CACHE_ENTRIES < 1:
            return
        key = (id(validator), fingerprint)
        while len(self.entries) >= _VALIDATION_CACHE_ENTRIES:
            self.entries.popitem(last=False)
        # Retain the validator so its identity cannot be recycled while cached.
        self.entries[key] = validator


def _current_validation_cache() -> _ValidationCache | None:
    cache = _validation_cache.get()
    # Context propagation can carry the same mutable cache into another thread.
    # Only its owner may access it; an explicit scope there creates a new cache.
    return cache if cache is not None and cache.owner is current_thread() else None


@contextmanager
def payload_validation_scope():
    """Reuse successful shape checks within one synchronous build or phase.

    Nested compiler and integrity calls share the enclosing scope. Other calls
    and threads start independently. The scope retains payload fingerprints and
    their validators. Repository schemas remain fixed for the process lifetime.
    """
    if _current_validation_cache() is not None:
        yield
        return
    token = _validation_cache.set(_ValidationCache())
    try:
        yield
    finally:
        _validation_cache.reset(token)


class SchemaConfigurationError(RuntimeError):
    """A repository schema or one of its references is unusable."""


@lru_cache(maxsize=64)
def _checked_resource(uri: str, content: bytes):
    schema = load_trusted_yaml_bytes(content)
    if not isinstance(schema, dict) or schema.get("$id") != uri:
        raise ValueError(f"schema identity does not match {uri}")
    if schema.get("$schema") != Draft202012Validator.META_SCHEMA["$id"]:
        raise ValueError(f"schema {uri} must declare the JSON Schema 2020-12 dialect")
    Draft202012Validator.check_schema(schema)
    return Resource.from_contents(schema), tuple(iter_schema_refs(schema, uri))


def schema_validator(
    repository: Path, name: str, *, definition: str | None = None
) -> Draft202012Validator:
    """Reuse up to 64 prepared repository/schema selections in this process.

    Repository resources must remain unchanged while the process runs. Prepare
    references on a cache miss; hits perform no file reads. Callers must not
    mutate the shared validator or its schema resources.
    """
    try:
        uri = schema_id_for_path(repository, SCHEMA_ROOT / f"{name}.schema.yaml")
        if definition is not None:
            uri += f"#/$defs/{definition}"
        return schema_validator_uri(repository, uri)
    except (OSError, ValueError) as exc:
        raise SchemaConfigurationError(f"Cannot prepare {name} schema: {exc}") from exc


def schema_validator_uri(repository: Path, uri: str) -> Draft202012Validator:
    """Prepare a complete declared URI, preserving its package and fragment.

    Uses the same checked resources and process-lifetime cache as named schemas.
    Repository resources must remain unchanged while the process runs.
    """
    return _prepare_validator(repository.resolve(), uri)


@lru_cache(maxsize=64)
def _prepare_validator(repository: Path, selected_uri: str):
    try:
        uri, fragment = urldefrag(selected_uri)
        tooling_files = ToolingFiles(repository)
        resources = {}
        pending = [uri]
        while pending:
            current = pending.pop()
            if current in resources:
                continue
            path = (
                schema_path_for_id(repository, current)
                .relative_to(repository)
                .as_posix()
            )
            _, content, _ = tooling_files.read(path)
            resources[current] = _checked_resource(current, content)
            _, references = resources[current]
            pending.extend(
                urldefrag(urljoin(base, ref))[0] for _, ref, base in references
            )
        # Resources were checked against 2020-12 above. Omitting that redundant
        # declaration in the private runtime copy lets referenced documents
        # inherit our equivalent validator instead of switching to the base
        # library class. Authored schemas and cached resources remain untouched.
        runtime_resources = {
            key: DRAFT202012.create_resource({
                name: value for name, value in resource.contents.items() if name != "$schema"
            }) for key, (resource, _) in resources.items()
        }
        registry = Registry().with_resources(runtime_resources.items())
        for _, (_, references) in sorted(resources.items()):
            for _, reference, base in references:
                registry.resolver(base_uri=base).lookup(reference)
        schema = runtime_resources[uri].contents
        if fragment:
            registry.resolver(base_uri=uri).lookup(selected_uri)
            # Keep the complete document registered under its own identity.
            schema = {"$ref": selected_uri}
        return dispatch_validator()(schema, registry=registry, format_checker=FORMAT_CHECKER)
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        YamlLoadError,
        SchemaError,
        Unresolvable,
        RecursionError,
    ) as exc:
        raise SchemaConfigurationError(f"Cannot prepare {selected_uri} schema: {exc}") from exc


def _check_json_value(value: Any) -> str:
    check_json_structure(value)
    # Preserve lone surrogates: ASCII escaping would alias a surrogate pair
    # with the corresponding Unicode scalar when fingerprinting the payload.
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def _field_errors(error):
    """Retain independent faults in the best-matching alternative's branch."""
    if not error.context:
        yield error
        return
    # Prefer a unique type or explicit discriminator before using best_match's
    # heuristic. Equal-depth field faults can otherwise hide a declared form.
    matches = []
    for index, candidate in enumerate(error.validator_value):
        if not isinstance(candidate, dict):
            continue
        selector = {
            key: candidate[key] for key in ("type", "const", "enum") if key in candidate
        }
        selector["properties"] = {
            name: {key: value[key] for key in ("const", "enum") if key in value}
            for name, value in candidate.get("properties", {}).items()
            if isinstance(value, dict)
        }
        if Draft202012Validator(selector).is_valid(error.instance):
            matches.append(index)
    if len(matches) == 1:
        for child in error.context:
            if child.relative_schema_path[0] == matches[0]:
                yield from _field_errors(child)
        return
    selected = best_match([error])
    if selected is error:
        yield error
        return
    while selected.parent is not error:
        selected = selected.parent
    branch = selected.relative_schema_path[0]
    for child in error.context:
        if child.relative_schema_path[0] == branch:
            yield from _field_errors(child)


def _message(error) -> str:
    # Keep the reason after a bounded instance representation, then cap the
    # whole message in case a schema or an authored property name is large.
    message = error.message.replace(
        repr(error.instance), reprlib.repr(error.instance), 1
    )
    return message if len(message) <= 512 else message[:509] + "..."


def validate_payload(
    repository: Path, name: str, payload: Any, *, definition: str | None = None
) -> list[dict[str, str]]:
    """Aggregate shape errors, stopping when the payload is not a JSON value.

    Invalid repository schemas raise SchemaConfigurationError before payload
    checks. Payload nesting beyond the evaluator's capacity returns a diagnostic.
    """
    validator = schema_validator(repository, name, definition=definition)
    return _validate_payload(validator, payload)


def validate_payload_uri(repository: Path, uri: str, payload: Any) -> list[dict[str, str]]:
    """Validate self-described YAML/JSON through the shared schema safeguards."""
    return _validate_payload(schema_validator_uri(repository, uri), payload)


def _validate_payload(validator, payload):
    try:
        encoded = _check_json_value(payload)
    except JsonCapacityError as exc:
        return [diagnostic("corpus.validation-size-exceeded", str(exc))]
    except (TypeError, ValueError) as exc:
        return [diagnostic("corpus.non-json-value", str(exc))]
    except RecursionError:
        return [
            diagnostic(
                "corpus.validation-depth-exceeded",
                "Payload nesting exceeds the validator's capacity.",
            )
        ]
    cache = _current_validation_cache()
    fingerprint = (
        sha256(encoded.encode("utf-8", "surrogatepass")).digest()
        if cache is not None else None
    )
    del encoded
    if cache is not None and cache.contains(validator, fingerprint):
        return []
    errors = []
    try:
        # Keep Python string/mapping representations and diagnostic paths the
        # same with or without reuse. Callers must not mutate during validation.
        for parent in validator.iter_errors(payload):
            for error in _field_errors(parent):
                pointer = "".join(
                    "/" + str(part).replace("~", "~0").replace("/", "~1")
                    for part in error.absolute_path
                )
                errors.append(
                    diagnostic(
                        "corpus.schema-invalid", _message(error), pointer=pointer
                    )
                )
    except RecursionError:
        errors.append(
            diagnostic(
                "corpus.validation-depth-exceeded",
                "Payload nesting exceeds the validator's capacity.",
            )
        )
    unique = {(item["pointer"], item["message"]): item for item in errors}
    if cache is not None and not errors:
        cache.remember(validator, fingerprint)
    return [unique[key] for key in sorted(unique)]
