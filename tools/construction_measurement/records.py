"""Validate measurement exchanges and summarize retained execution evidence."""

from __future__ import annotations

import json
from copy import deepcopy
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterator

from jsonschema import Draft202012Validator
import yaml

from continuous_assurance.yaml_loader import load_yaml


PACKAGE = Path(__file__).resolve().parents[2] / "evaluations/system-model"
MARKER = "CONSTRUCTION_ACTIVITY "
WORKER_EFFORT = "xhigh"


class MeasurementError(ValueError):
    """An actionable, fail-fast measurement boundary failure."""

    def __init__(self, code: str, detail: str):
        self.code = code
        super().__init__(f"{code}: {detail}")


@lru_cache
def validator(definition: str) -> Draft202012Validator:
    schema = load_yaml(PACKAGE / "measurement.schema.yaml")
    selected = {"$ref": f"#/$defs/{definition}", "$defs": schema["$defs"]}
    return Draft202012Validator(selected)


def validate(value: Any, definition: str) -> None:
    errors = sorted(validator(definition).iter_errors(value), key=lambda e: str(e.path))
    if errors:
        error = errors[0]
        raise MeasurementError("invalid-record", f"{definition} {list(error.path)}: {error.message}")


def write_yaml(path: Path, value: Any) -> None:
    """Replace one operator-owned record atomically; callers own overwrite policy."""
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(yaml_text(value), encoding="utf-8")
    temporary.replace(path)


def yaml_text(value: Any) -> str:
    """Emit explicit JSON-shaped values readable by the untrusted YAML loader."""
    return yaml.safe_dump(json.loads(json.dumps(value)), sort_keys=False)


def analysis_summary(analysis: dict) -> dict:
    """Keep aggregates and diagnostics; detailed observations stay in analysis.yaml."""
    summary = {key: deepcopy(analysis[key]) for key in
               ("thread_id", "turn_ids", "warnings", "limitations")}
    summary["usage"] = {key: deepcopy(analysis["usage"][key]) for key in
                        ("views", "conflicts", "unique_response_records", "counting")}
    items = analysis["items"]
    summary["items"] = {key: deepcopy(items[key]) for key in
                        ("source", "counts", "interval_union_seconds", "marker_bytes", "self_reported_activity_spans")}
    summary["items"].update(activity_marker_count=len(items["activity_markers"]),
                            repeated_retrieval_distinct_commands=items["repeated_retrieval_commands"]["distinct_fingerprints"])
    if "tool_outputs" in analysis:
        summary["tool_outputs"] = {key: deepcopy(value) for key, value in analysis["tool_outputs"].items()
                                   if key not in ("responses", "command_previews")}
    if "construction" in analysis:
        detail = analysis["construction"]
        summary["construction"] = {
            "context": deepcopy(detail["context"]["summary"]),
            "attribution": deepcopy(detail["attribution"]),
            "by_purpose": deepcopy(detail["completion"]["by_purpose"]),
            "timing": {key: deepcopy(value) for key, value in detail["completion"]["timing"].items()
                       if key not in ("intervals", "lifecycle", "turn_bounds")},
            "artifacts": deepcopy(detail.get("artifacts", {}).get("summary", {})),
            "validation": deepcopy(detail["validation"]["summary"]),
            "analysis_seconds": detail["analysis_seconds"],
            "gap_codes": sorted({g["code"] for g in detail["gaps"]}),
        }
    validate(summary, "analysis_summary")
    return summary


def read_events(path: Path | None, warnings: list[dict]) -> Iterator[tuple[int, dict]]:
    if path is None:
        return
    if not path.is_file():
        warnings.append({"code": "missing-log", "path": str(path)})
        return
    with path.open(encoding="utf-8", errors="replace") as stream:
        for number, line in enumerate(stream, 1):
            try:
                value = json.loads(line)
                if not isinstance(value, dict):
                    raise ValueError("event is not an object")
            except ValueError:
                warnings.append({"code": "invalid-event", "path": str(path), "line": number})
                continue
            yield number, value


def union_seconds(intervals: list[tuple[float, float]]) -> float:
    end = float("-inf")
    duration = 0.0
    for start, stop in sorted(intervals):
        if stop < start:
            continue
        duration += max(0.0, stop - max(start, end))
        end = max(end, stop)
    return round(duration, 6)
