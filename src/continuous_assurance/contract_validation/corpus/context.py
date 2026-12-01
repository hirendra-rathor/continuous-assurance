"""Validate captured context metadata before interpreting system declarations."""

from copy import deepcopy
from pathlib import Path, PurePosixPath

import yaml

from ...diagnostics import diagnostic
from ...yaml_loader import decode_context_yaml
from ...source_models import FileSelection
from ..schemas import validate_payload


def context_location(source, marks, pointer=""):
    """Locate a context diagnostic at its authored YAML value when available."""
    while pointer not in marks and pointer:
        pointer = pointer.rpartition("/")[0]
    if pointer in marks:
        start, end = marks[pointer]
        span = {
            "start": {"line": start.line + 1, "column": start.column + 1},
            "end": {"line": end.line + 1, "column": end.column + 1},
        }
    else:
        span = {"start": {"line": 1, "column": 1}, "end": {"line": 1, "column": 1}}
    return {**source.binding(), "span": span}


def read_context(repository, entrypoint):
    """Validate captured context before discovery or semantic interpretation."""
    try:
        value, marks = decode_context_yaml(entrypoint.content.decode("utf-8"))
    except (ValueError, TypeError, yaml.YAMLError, RecursionError) as exc:
        return None, {}, [diagnostic(
            "corpus.context-invalid", str(exc)[:512],
            location=context_location(entrypoint.source, {}),
        )]
    errors = [{**error, "location": context_location(entrypoint.source, marks, error.get("pointer", ""))}
              for error in validate_context(repository, value)]
    return value, marks, errors


def validate_context(repository: Path, value: object) -> list[dict]:
    """Aggregate schema faults; the layout reader owns layout support checks."""
    return validate_payload(repository, "corpus-context", value)


def metadata_members(source, context):
    """Locate the fixed source and evidence members of a lifecycle layout."""
    root = PurePosixPath(source.path).parent
    return {name: FileSelection(source.repository, str(root / (name + ".yaml")))
            for name in ("source", "source-references")}


def read_system_context(repository, entrypoint, captured, *, decoded=None, check_identities=True):
    """Compose validated captured members without losing declaration provenance.

    The wire context remains source-free. The returned internal view supplies
    existing graph consumers with one identity set and normalized null counters.
    No file is read here; capture ownership remains with the caller.
    Preparation supplies its decoded context and defers identity uniqueness to
    the inventory of all selected roots. Runtime callers retain strict checks.
    """

    value, marks, errors = read_context(repository, entrypoint) if decoded is None else decoded
    locations = {pointer: context_location(entrypoint.source, marks, pointer) for pointer in marks}
    if errors:
        return value, locations, errors
    value = deepcopy(value)
    for name, source in metadata_members(entrypoint.source, value).items():
        member = captured.get(source)
        if member is None:
            if name == "source":
                errors.append(diagnostic("corpus.context-invalid", "The selected layout requires model/source.yaml.",
                                         location=context_location(source, {})))
            continue
        try:
            supplied, member_marks = decode_context_yaml(member.content.decode("utf-8"))
            invalid = validate_payload(repository, "model-source" if name == "source" else name, supplied)
        except (ValueError, TypeError, yaml.YAMLError, RecursionError) as exc:
            supplied, member_marks = None, {}
            invalid = [diagnostic("corpus.context-invalid", str(exc)[:512])]
        errors.extend({**error, "location": context_location(source, member_marks, error.get("pointer", ""))}
                      for error in invalid)
        if invalid:
            continue
        field = "repository" if name == "source" else "source_reference"
        value[field] = supplied[field]
        locations.update({pointer: context_location(source, member_marks, pointer)
                          for pointer in member_marks if pointer.startswith("/" + field)})
        if name == "source":
            value["source_binding"] = supplied["binding"]
            identities = [item["id"] for item in supplied["repository"]]
            selected = [item for item in value.get("modeled_system", []) if item["id"] == value["system"]]
            if ((check_identities and len(identities) != len(set(identities)))
                    or supplied["binding"]["repository"] not in identities
                    or (check_identities and len(selected) != 1)
                    or any(supplied["binding"]["repository"] not in item["repositories"] for item in selected)):
                errors.append(diagnostic("corpus.context-invalid",
                    "Declare each Repository once and bind one Repository of the selected Modeled System.",
                    location=context_location(source, member_marks, "/binding/repository")))
    value.setdefault("documents", [])
    if check_identities:
        seen = set()
        for field in ("repository", "modeled_system", "source_reference", "perspective", "semantic_area"):
            for index, record in enumerate(value.get(field, [])):
                if record["id"] in seen:
                    errors.append(diagnostic("corpus.context-invalid", "Context identities must be unique: " + record["id"],
                                             location=locations[f"/{field}/{index}"]))
                seen.add(record["id"])
    return value, locations, errors
