"""Check explicit review conclusions without deriving judgments from prose.

A current assessment carries its live conclusion origins in one Markdown table.
The unfinished attempt retains the previous table only until supersession commits.
"""
from html import unescape
from hashlib import sha256
import json

from continuous_assurance.model_lifecycle.receipts import resource_key
from ..errors import ToolError

COLUMNS = ("Conclusion", "Origin reviewer", "Origin candidate", "Origin scope", "Origin resources",
           "Origin independence", "Disposition", "Current judgment")


def scope_label(attempt):
    scope = attempt["scope"]
    if isinstance(scope, dict):
        # A table cell can carry the exact origin even when a path contains a pipe.
        scope = "Named coverage " + sha256(json.dumps(scope, sort_keys=True).encode()).hexdigest()
    return scope + " [" + ", ".join(attempt["groups"]) + "]"


def conclusions(text):
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if tuple(c.strip() for c in line.strip().strip("|").split("|")) == COLUMNS:
            rows = []
            for line in lines[index + 2:]:
                if not line.strip().startswith("|"):
                    break
                cells = [unescape(c.strip()) for c in line.strip().strip("|").split("|")]
                if len(cells) != len(COLUMNS) or not all(cells):
                    raise ToolError("lifecycle.review-origin-invalid", "Each conclusion requires every origin and current judgment cell.")
                rows.append(dict(zip(COLUMNS, cells, strict=True)))
            if len({r["Conclusion"] for r in rows}) != len(rows):
                raise ToolError("lifecycle.review-origin-invalid", "Conclusion handles must be unique.")
            return rows
    raise ToolError("lifecycle.review-origin-invalid", "Retain the review conclusion table, including original basis and current reuse judgments.")


def labeled_values(text, name):
    """Read each explicit label without making line endings or spacing significant."""
    return [line[len(name) + 1:].strip() for line in text.splitlines() if line.startswith(name + ":")]


def check(text, attempt, decision, prior_identity):
    expected = {"Review identity": decision["review_identity"], "Supersedes": prior_identity or "none"}
    for name, value in expected.items():
        if labeled_values(text, name) != [value]:
            raise ToolError("lifecycle.review-identity-conflict", f"The assessment must declare one {name}: {value}.")
    rows = conclusions(text)
    if not rows:
        raise ToolError("lifecycle.review-origin-invalid", "Record at least the bounded aggregate conclusion, including its limits.")
    old = {r["Conclusion"]: r for r in attempt.get("prior_review", [])}
    current = {r["Conclusion"]: r for r in rows}
    if not old.keys() <= current.keys():
        raise ToolError("lifecycle.review-origin-lost", "Retain a disposition for each prior conclusion, including withdrawal or replacement.")
    for identity, row in current.items():
        if identity in old:
            if any(row[key] != old[identity][key] for key in COLUMNS[:6]):
                raise ToolError("lifecycle.review-origin-lost", f"Preserve the original reviewer and basis for {identity}.")
        elif any(row[key] != expected for key, expected in {
            "Origin reviewer": decision["producer"]["id"], "Origin candidate": attempt["checkpoint"]["candidate"],
            "Origin scope": scope_label(attempt), "Origin resources": resource_key(attempt["checkpoint"]["resources"]),
            "Origin independence": decision["producer"]["independence"]}.items()):
            raise ToolError("lifecycle.review-origin-invalid", f"New conclusion {identity} must identify the current review's captured basis.")
        if row["Disposition"] not in {"current", "reused", "withdrawn", "replaced"}:
            raise ToolError("lifecycle.review-origin-invalid", "Use current, reused, withdrawn, or replaced and explain the current judgment.")
