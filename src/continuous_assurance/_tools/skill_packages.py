"""Validate the contents and references of the toolkit’s four plugin skills."""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit

from markdown_it import MarkdownIt

from continuous_assurance.yaml_loader import YamlLoadError, load_yaml, load_yaml_bytes
from continuous_assurance.runtime_resources import runtime_root


SKILL_RESOURCE_PATH = 'plugins/continuous-assurance-mcp/skills'
SOURCE_ROOT = runtime_root() / SKILL_RESOURCE_PATH
SKILLS = ('design-graph', 'design-proposal', 'explore-design', 'trace-modeling')
REQUIRED_UI_METADATA = frozenset(SKILLS)
OWNER = '.continuous-assurance-install-owner'


class SkillPackageError(ValueError):
    """An invalid package or destination prevents installation."""


def _metadata(package: Path, name: str) -> dict:
    try:
        text = (package / 'SKILL.md').read_text(encoding='utf-8')
        if not text.startswith('---\n') or '\n---\n' not in text[4:]:
            raise ValueError('SKILL.md requires YAML frontmatter')
        metadata = load_yaml_bytes(text[4:].split('\n---\n', 1)[0].encode())
        if not isinstance(metadata, dict) or metadata.get('name') != name:
            raise ValueError(f'SKILL.md must declare name: {name}')
        if not isinstance(metadata.get('description'), str) or not metadata['description'].strip():
            raise ValueError('SKILL.md requires a nonblank description')
        return metadata
    except (OSError, UnicodeError, YamlLoadError, ValueError) as exc:
        raise SkillPackageError(f'skill.metadata: {package}: {exc}') from exc


def _heading_anchors(path: Path) -> set[str]:
    """Resolve Markdown heading fragments used by the portable reference guides."""
    tokens = MarkdownIt('commonmark').parse(path.read_text(encoding='utf-8'))
    anchors = set()
    for index, token in enumerate(tokens):
        if token.type != 'heading_open':
            continue
        text = ''.join(child.content for child in tokens[index + 1].children or ()
                       if child.type in ('text', 'code_inline'))
        stem = re.sub(r'[^\w\- ]', '', text.lower()).replace(' ', '-')
        anchor, suffix = stem, 0
        while anchor in anchors:
            suffix += 1
            anchor = f'{stem}-{suffix}'
        anchors.add(anchor)
    return anchors


def validate_markdown_references(path: Path, root: Path) -> None:
    """Check local files and heading fragments inside the supplied review boundary."""
    root = root.resolve()
    parser = MarkdownIt('commonmark')
    for token in parser.parse(path.read_text(encoding='utf-8')):
        for child in token.children or ():
            if child.type not in ('link_open', 'image'):
                continue
            reference = child.attrGet('href' if child.type == 'link_open' else 'src')
            url = urlsplit(reference or '')
            if url.scheme or url.netloc or not (url.path or url.fragment):
                continue
            target = (path.parent / unquote(url.path) if url.path else path).resolve()
            if not target.is_relative_to(root) or not target.is_file():
                raise SkillPackageError(f'skill.reference: {path}: unavailable bundled file {reference!r}')
            if (url.fragment and target.suffix == '.md'
                    and unquote(url.fragment) not in _heading_anchors(target)):
                raise SkillPackageError(f'skill.anchor: {path}: unavailable heading {reference!r}')


def validate_package(package: Path, name: str) -> None:
    """Fail fast if the package cannot be copied and used on its own."""
    if name not in SKILLS:
        raise SkillPackageError(f'skill.name: unsupported skill {name!r}')
    if package.is_symlink() or not package.is_dir():
        raise SkillPackageError(f'skill.package: expected a regular directory: {package}')
    members = sorted(package.rglob('*'))
    for path in members:
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise SkillPackageError(f'skill.package: links and special files are not supported: {path}')
    marker = package / OWNER
    if marker.exists():
        owner = f'{name}:v1'.encode()
        if not marker.is_file() or marker.read_bytes() not in (owner + b'\n', owner + b'\r\n'):
            raise SkillPackageError(f'skill.ownership: unrecognized ownership marker at {marker}')
    _metadata(package, name)
    interface_path = package / 'agents/openai.yaml'
    if name in REQUIRED_UI_METADATA or interface_path.exists():
        try:
            interface = load_yaml(interface_path)['interface']
            if not all(isinstance(interface[key], str) and interface[key].strip()
                       for key in ('display_name', 'short_description')):
                raise ValueError('UI names must be nonblank strings')
        except (OSError, YamlLoadError, KeyError, TypeError, ValueError) as exc:
            raise SkillPackageError(f'skill.interface: {package}: {exc}') from exc
    for path in members:
        if path.is_file() and path.suffix == '.md':
            validate_markdown_references(path, package)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('validate',))
    parser.add_argument('name', choices=SKILLS)
    parser.add_argument('--source-root', type=Path, default=SOURCE_ROOT)
    args = parser.parse_args(argv)
    try:
        validate_package(args.source_root / args.name, args.name)
        print(f'Validated {args.name}')
    except (SkillPackageError, OSError, UnicodeError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
