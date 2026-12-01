"""Validate the shared snapshot and reading responses at the HTTP boundary."""

from __future__ import annotations

from dataclasses import dataclass
from http import HTTPStatus
import logging
from pathlib import Path
from typing import Any, Mapping

from jsonschema import Draft202012Validator
from continuous_assurance.yaml_loader import load_yaml
from continuous_assurance.contract_validation.formats import FORMAT_CHECKER
from continuous_assurance.contract_validation.schemas import validate_payload
from ...resources import DEFAULT_OPENAPI_CONTRACT
from ...http_queries import QueryContract


SYSTEM_ROUTE = "/api/design-explorer/continuous-assurance/system"
ROUTE_PREFIX = "/api/design-explorer/continuous-assurance/"
LOGGER = logging.getLogger(__name__)
RESPONSE_SCHEMAS = {
    "continuous-assurance-snapshot-status": "SystemResult",
    "continuous-assurance-reading": "ReadingResult",
    "continuous-assurance-map": "MapResult",
    "continuous-assurance-api-error": "ApiError",
}


@dataclass(frozen=True, slots=True)
class HttpResult:
    status: HTTPStatus
    payload: dict[str, object]


class _InvalidResponse(RuntimeError):
    pass


class _ApiContract:
    def __init__(self, document: Mapping[str, Any]) -> None:
        components = document.get("components")
        if not isinstance(components, dict):
            raise ValueError("OpenAPI contract has no components object")
        self._components = components
        self._validators: dict[str, Draft202012Validator] = {}
        schemas = components.get("schemas")
        required = {*RESPONSE_SCHEMAS.values(), "WorkspaceResult"}
        if not isinstance(schemas, dict) or not required <= schemas.keys():
            raise ValueError("OpenAPI contract must define " + ", ".join(sorted(required)))
        for schema in schemas.values():
            Draft202012Validator.check_schema(schema)
        self._check_references(document, document, set())
        self.queries = QueryContract(document)

    @staticmethod
    def _check_references(value, document, visited):
        if not isinstance(value, (dict, list)) or id(value) in visited:
            return
        visited.add(id(value))
        if isinstance(value, dict):
            reference = value.get("$ref")
            if reference is not None:
                if not isinstance(reference, str) or not reference.startswith("#/"):
                    raise ValueError("OpenAPI response schemas require local references")
                target = document
                try:
                    for token in reference[2:].split("/"):
                        target = target[token.replace("~1", "/").replace("~0", "~")]
                except (KeyError, TypeError) as exc:
                    raise ValueError(f"Unresolved OpenAPI reference: {reference}") from exc
            value = value.values()
        for child in value:
            _ApiContract._check_references(child, document, visited)

    @classmethod
    def load(cls, path: Path) -> "_ApiContract":
        payload = load_yaml(path)
        if not isinstance(payload, dict):
            raise ValueError("OpenAPI contract must be an object")
        return cls(payload)

    def validate(self, schema_name: str, payload: Mapping[str, Any]) -> None:
        validator = self._validators.get(schema_name)
        if validator is None:
            schema = {
                "$schema": "https://json-schema.org/draft/2020-12/schema",
                "components": self._components,
                "$ref": f"#/components/schemas/{schema_name}",
            }
            Draft202012Validator.check_schema(schema)
            validator = Draft202012Validator(
                schema,
                format_checker=FORMAT_CHECKER,
            )
            self._validators[schema_name] = validator
        errors = tuple(
            sorted(
                validator.iter_errors(payload),
                key=lambda error: (
                    tuple(str(value) for value in error.absolute_path),
                    error.message,
                ),
            )
        )
        if errors:
            first = errors[0]
            path = "$" + "".join(
                f"[{value}]" if isinstance(value, int) else f".{value}"
                for value in first.absolute_path
            )
            raise _InvalidResponse(
                f"{schema_name} failed validation at {path}: {first.message}"
            )


class HttpResponses:
    """Check transport envelopes without owning corpus loading or query state."""

    def __init__(self, application_root: Path) -> None:
        self._application_root = Path(application_root).resolve()
        try:
            self._contract = _ApiContract.load(DEFAULT_OPENAPI_CONTRACT)
        except Exception:
            LOGGER.exception("Continuous Assurance OpenAPI contract could not be loaded")
            self._contract = None

    def validate_query(self, path, params, *, method="get"):
        if self._contract is None:
            raise _InvalidResponse("The API contract is unavailable")
        self._contract.queries.validate(path, params, method=method)

    def validate_response(self, schema_name: str, result: HttpResult) -> HttpResult:
        """Reject malformed wrappers and shared evidence at the HTTP boundary."""
        if self._contract is None:
            return self.invalid_response()
        try:
            self._contract.validate(schema_name, result.payload)
            if result.payload.get("kind") == "continuous-assurance-snapshot-status":
                evidence = [result.payload]
                if "replacement_attempt" in result.payload:
                    evidence.append(result.payload["replacement_attempt"])
                for build in evidence:
                    if validate_payload(self._application_root, "validation-result", build["validation"]):
                        raise _InvalidResponse("The validation report violates its shared contract")
                    if build["qualification"] is not None and validate_payload(
                            self._application_root, "corpus-snapshot", build["qualification"], definition="recordedQualification"):
                        raise _InvalidResponse("The recorded qualification violates its shared contract")
                    if build.get("reported_validation") is not None and validate_payload(
                            self._application_root, "model-lifecycle-common", build["reported_validation"], definition="qualification"):
                        raise _InvalidResponse("The author-reported validation violates its shared contract")
                    for scope in build["availability"]:
                        if validate_payload(self._application_root, "corpus-snapshot", scope, definition="availability"):
                            raise _InvalidResponse("The current availability violates its shared contract")
                if "reading" in result.payload and validate_payload(
                    self._application_root,
                    "design-explorer-reading",
                    result.payload["reading"],
                    definition="overview",
                ):
                    raise _InvalidResponse(
                        "The snapshot reader links violate their shared contract"
                    )
            if result.payload.get("kind") == "continuous-assurance-reading":
                if validate_payload(
                    self._application_root, "design-explorer-reading", result.payload
                ):
                    raise _InvalidResponse("The reader response violates its shared contract")
            if result.payload.get("kind") == "continuous-assurance-map":
                if validate_payload(self._application_root, "design-explorer-map", result.payload):
                    raise _InvalidResponse("The map response violates its shared contract")
        except Exception:
            LOGGER.exception("Continuous Assurance response validation failed")
            return self.invalid_response()
        return result

    def error(self, status: HTTPStatus, code: str, message: str) -> HttpResult:
        return self.validate_response(
            "ApiError", HttpResult(status, _error_payload(code, message))
        )

    def not_found(self) -> HttpResult:
        return self.error(
            HTTPStatus.NOT_FOUND,
            "resource-not-found",
            "The selected Continuous Assurance resource is not available.",
        )

    def invalid_response(self) -> HttpResult:
        """Return a sanitized fallback even when the contract cannot be loaded."""
        return HttpResult(
            HTTPStatus.INTERNAL_SERVER_ERROR,
            _error_payload(
                "invalid-response",
                "The server could not produce a valid Continuous Assurance response.",
            ),
        )


def _error_payload(code: str, message: str) -> dict[str, object]:
    return {
        "kind": "continuous-assurance-api-error",
        "error": {
            "code": code,
            "message": message,
            "system_api_href": SYSTEM_ROUTE,
        },
    }
