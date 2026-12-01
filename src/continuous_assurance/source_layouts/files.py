"""Discover layout members and read their structural declarations.

Independent member failures aggregate. An unusable root stops discovery; an
unreadable file does not suppress usable siblings. Callers keep local inputs
unchanged during a read. This module never compiles graphs or rewrites sources.
"""

from __future__ import annotations

from pathlib import Path
from urllib.parse import urldefrag

from continuous_assurance.contract_validation.schemas import (
    SchemaConfigurationError, schema_validator_uri, validate_payload_uri,
)
from continuous_assurance.repository_files import checked_path, LocalFiles, InputError
from continuous_assurance.contract_validation.schema_uris import schema_path_for_id
from continuous_assurance.yaml_loader import YamlLoadError

from .definitions import validate_grammar
from .tree import inspect_source_tree
from .markdown import read_markdown
from .metadata import read_metadata
from .results import input_failure_code


def _has_symlink(path: Path, base: Path) -> bool:
    return any(parent.is_symlink() for parent in (path, *path.parents)
               if parent == base or base in parent.parents)


class _FilesystemTree:
    """Adapt the standalone convenience interface to the common interpreter."""

    def __init__(self, base):
        self.base = base.absolute()
        self.reader = LocalFiles("repo:layout", self.base)

    def entry_info(self, relative):
        path = self.base / relative
        target = path.resolve(strict=True)
        if not target.is_relative_to(self.base.resolve()):
            raise ValueError("The entry leaves the selected base.")
        kind = "directory" if path.is_dir() else "file" if path.is_file() else "other"
        return target.relative_to(self.base.resolve()).as_posix(), kind, _has_symlink(path, self.base)

    def directory_entries(self, relative):
        # This standalone API permits absolute links to contained targets.
        # Resolve that spelling before using the stricter capture reader.
        target = (self.base / relative).resolve(strict=True)
        return self.reader.directory_entries(target.relative_to(self.reader.root).as_posix())


def inspect_tree(layout: dict, base: Path) -> dict:
    """Discover local roles using the same rules as production source readers."""
    return inspect_source_tree(layout, _FilesystemTree(base), layout["tree"]["path"])


def _member_path(layout: dict, base: Path, relative: str) -> Path:
    """Recheck containment at read time, including directory symlinks."""
    path = base / checked_path(relative)
    root = base / layout['tree']['path']
    path.relative_to(root)
    boundary = root.resolve(strict=True)
    if not boundary.is_relative_to(base.resolve()):
        raise ValueError('The tree root leaves the selected base.')
    if not path.resolve(strict=True).is_relative_to(boundary) or not path.is_file():
        raise ValueError('The member is not a regular file within the selected root.')
    if layout['tree']['symlinks'] == 'reject':
        if _has_symlink(path, base):
            raise ValueError('The symlink policy rejects this member.')
    return path


def read_members(repository: Path, layout: dict, base: Path, inventory: dict, *, facet_grammar=None) -> dict:
    """Read classified files; YAML interpretation belongs to their declared schemas.

    Rego and explanatory assets are opaque here. An external Facet grammar must
    be supplied explicitly; this reader never infers a selected area from YAML.
    The caller supplies the facet grammar of the selected Semantic Area Layout;
    combining different area layout versions in one read is not supported.
    """
    if facet_grammar is not None:
        validate_grammar(repository, facet_grammar)
    base = base.absolute()
    reader = LocalFiles("repo:layout", base)
    result = {'records': [], 'diagnostics': list(inventory['diagnostics'])}
    for entry in inventory['entries']:
        content = entry.get('content', {})
        if not content or content.get('reader') == 'opaque':
            continue
        try:
            path = _member_path(layout, base, entry['path'])
            captured_path = path.resolve(strict=True).relative_to(reader.root).as_posix()
        except (OSError, RuntimeError, ValueError) as exc:
            result['diagnostics'].append({'code': 'layout.path-invalid', 'path': entry['path'], 'detail': str(exc)})
            continue
        if content['format'] == 'yaml':
            try:
                payload = read_metadata(reader.read(captured_path)[1])
                if not isinstance(payload, dict) or not isinstance(payload.get('schema'), str):
                    raise ValueError('A YAML member must declare its schema.')
                schema_path_for_id(repository, payload['schema'])
                base_uri, fragment = urldefrag(payload['schema'])
                if fragment:
                    # Establish that the installed resource and its references are
                    # usable before classifying an authored fragment as invalid.
                    schema_validator_uri(repository, base_uri)
                    try:
                        errors = validate_payload_uri(repository, payload['schema'], payload)
                    except SchemaConfigurationError as exc:
                        result['diagnostics'].append({
                            'code': 'layout.yaml-invalid', 'path': entry['path'],
                            'pointer': '/schema', 'detail': str(exc)[:512],
                        })
                        continue
                else:
                    errors = validate_payload_uri(repository, payload['schema'], payload)
                result['diagnostics'].extend({
                    'code': 'layout.yaml-invalid', 'path': entry['path'],
                    'pointer': fault['pointer'], 'detail': fault['message'],
                } for fault in errors)
            except (OSError, YamlLoadError, ValueError, TypeError, RecursionError) as exc:
                result['diagnostics'].append({'code': input_failure_code(exc, 'layout.yaml-invalid'), 'path': entry['path'], 'detail': str(exc)[:512]})
            continue
        grammar = facet_grammar if content['grammar'] == '@facet-profile' else layout['markdown'][content['grammar']]
        if grammar is None:
            result['diagnostics'].append({'code': 'layout.grammar-unavailable', 'path': entry['path'], 'detail': 'Supply the selected area grammar.'})
            continue
        try:
            parsed = read_markdown(grammar, reader.read(captured_path)[1].decode('utf-8'), entry['path'])
        except (InputError, OSError, UnicodeError) as exc:
            result['diagnostics'].append({'code': input_failure_code(exc, 'layout.content-unreadable'), 'path': entry['path'], 'detail': str(exc)})
            continue
        result['records'].extend({**record, 'captures': dict(entry['captures'])} for record in parsed['records'])
        result['diagnostics'].extend(parsed['diagnostics'])
    return result
