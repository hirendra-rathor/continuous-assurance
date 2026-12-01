from __future__ import annotations

import argparse
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError, ValidationError
from referencing.exceptions import Unresolvable

from continuous_assurance.contract_validation.formats import FORMAT_CHECKER
from continuous_assurance.contract_validation.schema_references import (
    ARRAY_SCHEMA_KEYWORDS,
    MAPPING_SCHEMA_KEYWORDS,
    SINGLE_SCHEMA_KEYWORDS,
    iter_schema_refs,
)
from continuous_assurance.yaml_loader import YamlLoadError, load_trusted_yaml
from continuous_assurance.contract_validation.schema_uris import (
    CONTRACTS_ROOT,
    DOMAIN_TAXONOMY_ROOT,
    SCHEMA_ID_PREFIX,
    TAXONOMY_ROOT,
    local_schema_resolver,
    schema_id_for_path,
)


SCHEMA_ROOTS = (TAXONOMY_ROOT, CONTRACTS_ROOT)
SINGLE_EXAMPLE_ROOT = CONTRACTS_ROOT / "subsystem-security-study/schemas"
SCHEMA_GLOB = "*.schema.yaml"
DRAFT_2020_12_URI = "https://json-schema.org/draft/2020-12/schema"
STUDY_ENTITY_SCHEMA_NAMES = frozenset(
    {
        "agent-work-record.schema.yaml",
        "answer-claim.schema.yaml",
        "answer-gap.schema.yaml",
        "evidence-assessment.schema.yaml",
        "evidence-record.schema.yaml",
        "fact-graph-feedback.schema.yaml",
        "fact-reference.schema.yaml",
        "scenario-graph-reference.schema.yaml",
        "study-answer.schema.yaml",
        "study-question-set.schema.yaml",
        "study-question.schema.yaml",
        "subsystem-frame.schema.yaml",
        "subsystem-security-study.schema.yaml",
    }
)
STUDY_OPERATIONAL_SCHEMA_NAMES = frozenset(
    {
        "assurance-contract-collection.schema.yaml",
        "causal-scenario-predicates.schema.yaml",
        "causal-scenario-records.schema.yaml",
        "causal-scenarios.schema.yaml",
        "package.schema.yaml",
    }
)
STUDY_COMPOSED_ROOT_EXAMPLE_DEFS = {
    "causal-scenarios.schema.yaml": "rootEnvelope",
    "investigations.schema.yaml": "rootEnvelope",
}
STUDY_COMPOSED_SCHEMA_NAMES = frozenset(
    {
        "investigation-entities.schema.yaml",
        "investigation-relationships.schema.yaml",
        "investigations.schema.yaml",
    }
)
STUDY_TOP_LEVEL_EXAMPLE_EXEMPTIONS = frozenset()


def _display_path(repo_root: Path, path: Path) -> str:
    try:
        return str(path.relative_to(repo_root))
    except ValueError:
        return str(path)


def _instance_path(error: ValidationError) -> str:
    parts = list(error.absolute_path)
    if not parts:
        return "<root>"
    result = str(parts[0])
    for part in parts[1:]:
        result += f"[{part}]" if isinstance(part, int) else f".{part}"
    return result


def _format_path(parts: tuple[str | int, ...]) -> str:
    if not parts:
        return "<root>"
    result = str(parts[0])
    for part in parts[1:]:
        result += f"[{part}]" if isinstance(part, int) else f".{part}"
    return result


def _package_directory_names(repo_root: Path, relative_root: Path) -> set[str]:
    package_root = repo_root / relative_root
    if not package_root.is_dir():
        return set()
    return {
        path.name
        for path in package_root.iterdir()
        if path.is_dir()
    }


def validate(
    repo_root: Path,
    schema_roots: Iterable[Path] = SCHEMA_ROOTS,
) -> list[str]:
    repo_root = repo_root.resolve()
    selected_schema_roots = tuple(schema_roots)
    resolved_schema_roots = tuple(
        (
            schema_root
            if schema_root.is_absolute()
            else repo_root / schema_root
        ).resolve()
        for schema_root in selected_schema_roots
    )
    single_example_root = repo_root / SINGLE_EXAMPLE_ROOT
    errors: list[str] = []

    contract_packages = _package_directory_names(repo_root, CONTRACTS_ROOT)
    taxonomy_packages = _package_directory_names(
        repo_root,
        DOMAIN_TAXONOMY_ROOT,
    )
    for package in sorted(contract_packages & taxonomy_packages):
        errors.append(
            f"schema package {package!r} must have one governance owner; found "
            f"both {CONTRACTS_ROOT / package} and "
            f"{DOMAIN_TAXONOMY_ROOT / package}"
        )

    schema_paths = sorted(
        path
        for schema_root in resolved_schema_roots
        for path in schema_root.rglob(SCHEMA_GLOB)
    )
    if not schema_paths:
        roots = ", ".join(str(path) for path in selected_schema_roots)
        errors.append(f"{roots}: no schema files found")
        return errors

    study_schema_inventory_selected = single_example_root.is_dir() and any(
        single_example_root == schema_root
        or single_example_root.is_relative_to(schema_root)
        for schema_root in resolved_schema_roots
    )
    if study_schema_inventory_selected:
        actual_study_schema_names = {
            path.name
            for path in single_example_root.glob(SCHEMA_GLOB)
        }
        actual_entity_schema_names = actual_study_schema_names - (
            STUDY_OPERATIONAL_SCHEMA_NAMES | STUDY_COMPOSED_SCHEMA_NAMES
        )
        for name in sorted(
            STUDY_ENTITY_SCHEMA_NAMES - actual_entity_schema_names
        ):
            errors.append(f"{SINGLE_EXAMPLE_ROOT}: missing entity schema {name}")
        for name in sorted(
            actual_entity_schema_names - STUDY_ENTITY_SCHEMA_NAMES
        ):
            errors.append(
                f"{SINGLE_EXAMPLE_ROOT}: unexpected entity schema {name}"
            )
        for name in sorted(
            STUDY_COMPOSED_SCHEMA_NAMES - actual_study_schema_names
        ):
            errors.append(f"{SINGLE_EXAMPLE_ROOT}: missing composed schema {name}")

    schemas: dict[Path, dict[str, Any]] = {}
    ids: dict[str, Path] = {}

    for path in schema_paths:
        display_path = _display_path(repo_root, path)
        try:
            loaded = load_trusted_yaml(path)
        except (OSError, YamlLoadError) as exc:
            errors.append(f"{display_path}: could not load schema: {exc}")
            continue
        if not isinstance(loaded, dict):
            errors.append(f"{display_path}: schema root must be an object")
            continue

        if loaded.get("$schema") != DRAFT_2020_12_URI:
            errors.append(
                f"{display_path}: $schema must be {DRAFT_2020_12_URI}"
            )

        schema_id = loaded.get("$id")
        try:
            expected_id = schema_id_for_path(repo_root, path)
        except ValueError as exc:
            errors.append(str(exc))
            expected_id = None
        if not isinstance(schema_id, str) or not schema_id:
            errors.append(f"{display_path}: schema must declare a non-empty $id")
        else:
            if expected_id is not None and schema_id != expected_id:
                errors.append(
                    f"{display_path}: $id must match its canonical repository "
                    f"mapping: {expected_id}"
                )
            if schema_id in ids:
                errors.append(
                    f"{display_path}: duplicate $id {schema_id!r}; already declared by "
                    f"{_display_path(repo_root, ids[schema_id])}"
                )
            else:
                ids[schema_id] = path

        try:
            Draft202012Validator.check_schema(loaded)
        except SchemaError as exc:
            errors.append(f"{display_path}: invalid Draft 2020-12 schema: {exc.message}")
            continue

        schemas[path] = loaded

    registry = local_schema_resolver(repo_root)

    for path, schema in schemas.items():
        display_path = _display_path(repo_root, path)
        schema_id = schema.get("$id")
        if isinstance(schema_id, str) and schema_id and ids.get(schema_id) == path:
            for ref_path, ref, base_uri in iter_schema_refs(schema, schema_id):
                if not ref.startswith("#") and not ref.startswith(SCHEMA_ID_PREFIX):
                    errors.append(
                        f"{display_path}:{_format_path(ref_path)}: external $ref "
                        f"must use a canonical absolute schema ID under "
                        f"{SCHEMA_ID_PREFIX}: {ref!r}"
                    )
                    continue
                resolver = registry.resolver(base_uri=base_uri)
                try:
                    resolver.lookup(ref)
                except Unresolvable as exc:
                    errors.append(
                        f"{display_path}:{_format_path(ref_path)}: unresolved $ref {ref!r}: {exc}"
                    )

        has_top_level_examples = "examples" in schema
        examples = schema.get("examples")
        example_schema = schema
        example_location = "examples"
        composed_root_example_def = (
            STUDY_COMPOSED_ROOT_EXAMPLE_DEFS.get(path.name)
            if path.is_relative_to(single_example_root)
            else None
        )
        if composed_root_example_def is not None:
            if has_top_level_examples:
                errors.append(
                    f"{display_path}: composed root must omit top-level examples; "
                    f"place its root-owned projection at "
                    f"$defs.{composed_root_example_def}.examples"
                )
            definition = schema.get("$defs", {}).get(
                composed_root_example_def
            )
            if not isinstance(definition, dict):
                errors.append(
                    f"{display_path}: composed root must define "
                    f"$defs.{composed_root_example_def}"
                )
                continue
            examples = definition.get("examples")
            example_schema = definition
            example_location = (
                f"$defs.{composed_root_example_def}.examples"
            )

        requires_single_example = (
            path.is_relative_to(single_example_root)
            and path.name not in STUDY_TOP_LEVEL_EXAMPLE_EXEMPTIONS
        )
        if requires_single_example and (
            not isinstance(examples, list) or len(examples) != 1
        ):
            count = len(examples) if isinstance(examples, list) else 0
            if example_location == "examples":
                errors.append(
                    f"{display_path}: expected exactly one top-level example, "
                    f"found {count}"
                )
            else:
                errors.append(
                    f"{display_path}: expected exactly one {example_location} "
                    f"entry, found {count}"
                )

        if examples is None:
            continue
        if not isinstance(examples, list):
            if example_location == "examples":
                errors.append(f"{display_path}: examples must be an array")
            else:
                errors.append(
                    f"{display_path}: {example_location} must be an array"
                )
            continue

        validator = Draft202012Validator(
            schema,
            registry=registry,
            format_checker=FORMAT_CHECKER,
        )
        if example_schema is not schema:
            validator = validator.evolve(schema=example_schema)
        for index, example in enumerate(examples):
            try:
                example_errors = sorted(
                    validator.iter_errors(example),
                    key=lambda item: (
                        tuple(str(part) for part in item.absolute_path),
                        item.message,
                    ),
                )
            except Unresolvable as exc:
                errors.append(
                    f"{display_path}:{example_location}[{index}]: "
                    f"unresolved $ref: {exc}"
                )
                continue
            for error in example_errors:
                errors.append(
                    f"{display_path}:{example_location}[{index}]."
                    f"{_instance_path(error)}: {error.message}"
                )

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate repository JSON Schemas and their embedded examples."
    )
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument(
        "--schema-root",
        dest="schema_roots",
        action="append",
        type=Path,
        help=(
            "schema directory to validate, relative to the repository root; "
            "repeat to select more than one directory"
        ),
    )
    args = parser.parse_args(argv)

    errors = validate(
        args.repo_root,
        args.schema_roots if args.schema_roots is not None else SCHEMA_ROOTS,
    )
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 1
    print("validated repository schemas and embedded examples")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
