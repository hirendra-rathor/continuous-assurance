"""Match explicit repository-relative inventory policy without shell expansion."""

from functools import lru_cache
from pathlib import PurePosixPath

from continuous_assurance.model_workspace.scope import contains, roots
from continuous_assurance.repository_files import InputError, checked_path
from ..errors import ToolError

SELECTORS = ("paths", "directories", "globs")


def literal(value, scope=".", *, root=False):
    try:
        if value != "." or not root:
            checked_path(value)
        if isinstance(scope, str):
            admitted = scope == "." or PurePosixPath(value).is_relative_to(scope)
        else:
            selected = roots(scope)
            admitted = contains(selected, value) or root and any(PurePosixPath(p).is_relative_to(value) for p in selected)
        if not admitted:
            raise ValueError("path lies outside source scope")
    except (InputError, ValueError, TypeError) as exc:
        raise ToolError("invalid-inventory-path", f"{value}: {exc}") from exc
    return value


@lru_cache(maxsize=1024)
def pattern(value):
    """Validate once and separate component wildcards from directory wildcards."""
    literal(value)
    if any(char in value for char in "[]{}!\\") or any("**" in part and part != "**" for part in value.split("/")):
        raise ToolError("invalid-inventory-glob", f"Unsupported pattern: {value}")
    return tuple(value.split("/"))


def _wildcards(tokens, items, star, equal):
    """Track reachable input prefixes. Each token visits each prefix at most once."""
    if star not in tokens:
        return len(tokens) == len(items) and all(equal(t, i) for t, i in zip(tokens, items, strict=True))
    reachable = [True] + [False] * len(items)
    for token in tokens:
        if token == star:
            for end in range(1, len(reachable)):
                reachable[end] = reachable[end] or reachable[end - 1]
        else:
            for end in range(len(items), 0, -1):
                reachable[end] = reachable[end - 1] and equal(token, items[end - 1])
            reachable[0] = False
    return reachable[-1]


def _component(pattern, name):
    if "*" not in pattern and "?" not in pattern:
        return pattern == name
    return _wildcards(pattern, name, "*", lambda token, char: token == "?" or token == char)


def validate_selectors(rule, scope, *, prune=False):
    names = ("directories", "globs") if prune else SELECTORS
    if not any(rule.get(name) for name in names):
        raise ToolError("invalid-inventory-selector", "Supply at least one explicit selector")
    for name in names:
        for value in rule.get(name, []):
            if name == "globs":
                pattern(value)
            else:
                literal(value, scope, root=name == "directories")
    if not prune and type(rule.get("priority", 0)) is not int:
        raise ToolError("invalid-inventory-priority", "Selector priority must be an integer")


def matches(rule, path):
    if path in rule.get("paths", ()):
        return 2
    parts = path.split("/")
    broad = any(parent == "." or path == parent or path.startswith(parent + "/")
                for parent in rule.get("directories", ())) or any(
                    _wildcards(pattern(value), parts, "**", _component) for value in rule.get("globs", ()))
    return int(broad)


def select(rules, path, fields):
    candidates = [(matches(rule, path), rule.get("priority", 0), rule) for rule in rules]
    candidates = [item for item in candidates if item[0]]
    if not candidates:
        return None
    exact = any(item[0] == 2 for item in candidates)
    candidates = [item for item in candidates if item[0] == (2 if exact else 1)]
    # Conflicting exact-file exceptions remain unresolved regardless of priority.
    if not exact:
        priority = max(item[1] for item in candidates)
        candidates = [item for item in candidates if item[1] == priority]
    outcomes = [{key: rule[key] for key in fields if key in rule} for _, _, rule in candidates]
    if any(value != outcomes[0] for value in outcomes[1:]):
        return {"selection": "unresolved", "selection_reason": "Conflicting selectors require an explicit policy decision."}
    return outcomes[0]
