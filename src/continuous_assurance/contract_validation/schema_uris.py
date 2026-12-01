from __future__ import annotations

import re
from functools import lru_cache
from hashlib import sha256
from pathlib import Path, PurePosixPath
from urllib.parse import urldefrag

from referencing import Registry, Resource
from referencing.exceptions import NoSuchResource

from continuous_assurance.yaml_loader import YamlLoadError, load_trusted_yaml_bytes


TAXONOMY_ROOT = Path("taxonomy")
CONTRACTS_ROOT = Path("contracts")
DOMAIN_TAXONOMY_ROOT = TAXONOMY_ROOT / "domain"
CORE_SCHEMA_PACKAGE = "continuous-assurance"
SCHEMA_ID_PREFIX = "https://hirendra-rathor.github.io/continuous-assurance/schema/"
SCHEMA_SUFFIX = ".schema.yaml"
SCHEMA_SEGMENT_PATTERN = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")


def schema_id(resource: str, *, package: str = CORE_SCHEMA_PACKAGE) -> str:
    """Return a canonical ID from semantic names, without a repository path."""

    package = _validated_schema_segment(package, description="schema package")
    resource = _validated_schema_segment(resource, description="schema resource")
    suffix = resource if package == CORE_SCHEMA_PACKAGE else f"{package}/{resource}"
    return f"{SCHEMA_ID_PREFIX}{suffix}"


def schema_id_for_repo_path(repo_relative_path: Path | str) -> str:
    """Return the canonical ID for a repository-relative schema path."""

    package, resource = _schema_coordinates_for_repo_path(repo_relative_path)
    return schema_id(resource, package=package)


def schema_id_for_path(repo_root: Path, path: Path) -> str:
    """Return the canonical ID for an absolute or repository-relative schema path."""

    root = repo_root.resolve()
    absolute_path = path.resolve() if path.is_absolute() else (root / path).resolve()
    try:
        repo_relative = absolute_path.relative_to(root)
    except ValueError as exc:
        raise ValueError(
            f"schema path must be under repository root {root}: {absolute_path}"
        ) from exc
    return schema_id_for_repo_path(repo_relative)


def schema_path_for_id(repo_root: Path, schema_id: str) -> Path:
    """Map a canonical schema URI, with an optional fragment, to its local file."""

    base_uri, _ = urldefrag(schema_id)
    if not base_uri.startswith(SCHEMA_ID_PREFIX):
        raise ValueError(f"schema ID must start with {SCHEMA_ID_PREFIX}: {schema_id}")

    package, resource = _validated_schema_id_suffix(
        base_uri.removeprefix(SCHEMA_ID_PREFIX)
    )
    root = repo_root.resolve()
    filename = f"{resource}{SCHEMA_SUFFIX}"
    candidates = (
        root / CONTRACTS_ROOT / package / "schemas" / filename,
        root / DOMAIN_TAXONOMY_ROOT / package / "schemas" / filename,
    )
    resolved_candidates: list[Path] = []
    for candidate in candidates:
        resolved = candidate.resolve()
        try:
            resolved.relative_to(root)
        except ValueError as exc:
            raise ValueError(f"schema ID escapes {root}: {schema_id}") from exc
        resolved_candidates.append(resolved)

    matches = [path for path in resolved_candidates if path.is_file()]
    if not matches:
        raise ValueError(f"schema ID has no local schema file: {base_uri}")
    if len(matches) > 1:
        locations = ", ".join(str(path) for path in matches)
        raise ValueError(f"schema ID maps to multiple local schema files: {locations}")
    return matches[0]


@lru_cache(maxsize=None)
def _schema_resource(
    path_value: str,
    base_uri: str,
    content_digest: str,
    content: bytes,
) -> Resource:
    # Exact content participates in the cache key. This preserves parse reuse
    # while observing same-size replacements even when filesystem timestamps
    # collide or are deliberately restored.
    if sha256(content).hexdigest() != content_digest:
        raise ValueError(f"schema content digest does not match {path_value}")
    schema = load_trusted_yaml_bytes(content)
    if not isinstance(schema, dict) or schema.get("$id") != base_uri:
        raise ValueError(f"schema $id does not match {base_uri}")
    return Resource.from_contents(schema)


def local_schema_resolver(repo_root: Path) -> Registry:
    """Return a lazy JSON Schema resolver backed only by the URI/path mapping."""

    root = repo_root.resolve()

    def retrieve(uri: str) -> Resource:
        base_uri, _ = urldefrag(uri)
        try:
            path = schema_path_for_id(root, base_uri)
            content = path.read_bytes()
            return _schema_resource(
                path.as_posix(),
                base_uri,
                sha256(content).hexdigest(),
                content,
            )
        except (ValueError, OSError, YamlLoadError) as exc:
            raise NoSuchResource(ref=uri) from exc
        except Exception as exc:
            raise NoSuchResource(ref=uri) from exc

    return Registry(retrieve=retrieve)


def _validated_posix_path(
    value: Path | PurePosixPath | str,
    *,
    description: str,
) -> PurePosixPath:
    raw = value.as_posix() if isinstance(value, (Path, PurePosixPath)) else value
    path = PurePosixPath(raw)
    if (
        not raw
        or raw.startswith("/")
        or "\\" in raw
        or path.as_posix() != raw
        or any(part in {"", ".", ".."} for part in path.parts)
    ):
        raise ValueError(f"invalid {description}: {raw}")
    return path


def _validated_schema_segment(value: str, *, description: str) -> str:
    if SCHEMA_SEGMENT_PATTERN.fullmatch(value) is None:
        raise ValueError(f"invalid {description}: {value}")
    return value


def _validated_schema_id_suffix(value: str) -> tuple[str, str]:
    path = _validated_posix_path(value, description="canonical schema ID suffix")
    if len(path.parts) == 1:
        package, resource = CORE_SCHEMA_PACKAGE, path.parts[0]
    elif len(path.parts) == 2 and path.parts[0] != CORE_SCHEMA_PACKAGE:
        package, resource = path.parts
    else:
        raise ValueError(
            "canonical schema ID suffix must be <resource> for the core package "
            "or <package>/<resource> for another package: "
            f"{value}"
        )
    return (
        _validated_schema_segment(package, description="schema package"),
        _validated_schema_segment(resource, description="schema resource"),
    )


def _schema_coordinates_for_repo_path(
    value: Path | PurePosixPath | str,
) -> tuple[str, str]:
    path = _validated_posix_path(value, description="repository schema path")
    parts = path.parts
    if (
        len(parts) == 4
        and parts[0] == CONTRACTS_ROOT.as_posix()
        and parts[2] == "schemas"
    ):
        package = parts[1]
        filename = parts[3]
    elif (
        len(parts) == 5
        and parts[:2] == tuple(DOMAIN_TAXONOMY_ROOT.parts)
        and parts[3] == "schemas"
    ):
        package = parts[2]
        filename = parts[4]
    else:
        raise ValueError(
            "schema path must match "
            "contracts/<package>/schemas/<resource>.schema.yaml or "
            "taxonomy/domain/<package>/schemas/<resource>.schema.yaml: "
            f"{value}"
        )

    if not filename.endswith(SCHEMA_SUFFIX):
        raise ValueError(f"repository schema path must end with {SCHEMA_SUFFIX}: {value}")
    resource = filename.removesuffix(SCHEMA_SUFFIX)
    return package, resource
