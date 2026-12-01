"""Validate skill packages and replace only recognized skill installations."""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import shutil
import sys
import tempfile
from urllib.parse import unquote, urlsplit

from markdown_it import MarkdownIt

from continuous_assurance.yaml_loader import YamlLoadError, load_yaml, load_yaml_bytes
from continuous_assurance.runtime_resources import runtime_root
from continuous_assurance._tools.runtime_checks import host_skill_root


SKILL_RESOURCE_PATH = 'plugins/continuous-assurance-mcp/skills'
SOURCE_ROOT = runtime_root() / SKILL_RESOURCE_PATH
SKILLS = ('design-graph', 'design-proposal', 'explore-design', 'trace-modeling')
REQUIRED_UI_METADATA = frozenset(SKILLS)
PREVIOUS_NAMES = {
    'design-proposal': ('ca-design-proposal', 'ca-plan-change', 'proposal'),
    'explore-design': ('ca-explore-design', 'ca-explore-system', 'explore-system'),
    'design-graph': ('ca-design-graph', 'ca-model-system', 'system-model', 'system-model-operation'),
    'trace-modeling': ('ca-trace-modeling', 'ca-trace-agent-workflow'),
}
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


def installation_destination(install_root: str, source: Path, name: str) -> Path:
    """Check destination identity and ownership without changing files."""
    root = Path(install_root)
    if (not root.is_absolute() or root.name != 'skills'
            or any(part in ('.', '..') for part in install_root.split('/'))):
        raise SkillPackageError('skill.destination: use an absolute root ending in /skills without . or .. segments')
    destination = root / name
    if root.is_symlink() or destination.is_symlink():
        raise SkillPackageError('skill.destination: the install root and destination must not be symbolic links')
    source, resolved = source.resolve(), destination.resolve()
    if source.is_relative_to(resolved) or resolved.is_relative_to(source):
        raise SkillPackageError('skill.destination: installation must not overlap the source package')
    if destination.exists():
        if not destination.is_dir() or (destination / 'SKILL.md').is_symlink():
            raise SkillPackageError(f'skill.ownership: refusing to replace {destination}')
        _metadata(destination, name)
        marker = destination / OWNER
        if marker.is_symlink() or not marker.is_file() or marker.read_text() != f'{name}:v1\n':
            raise SkillPackageError(f'skill.ownership: unrecognized installation at {destination}')
    return destination


def _check_runtime_replacement(source: Path, destination: Path) -> None:
    """Keep a standalone source install from stripping an installed runtime binding."""
    binding = destination / 'runtime.json'
    if (binding.exists() or binding.is_symlink()) and not (source / 'runtime.json').is_file():
        raise SkillPackageError(
            f'skill.runtime: refusing to replace runtime-bound installation at {destination} '
            'with an unbound package; use ca setup --assistant codex or claude for the release bundle, '
            'or select an isolated --install-root for source development')


def install_skill(name: str, install_root: str, source_root: Path = SOURCE_ROOT) -> Path:
    """Replace one recognized installation through the bundle transaction."""
    return install_skills((name,), install_root, source_root)[name]


def install_skills(names: tuple[str, ...], install_root: str,
                   source_root: Path = SOURCE_ROOT) -> dict[str, Path]:
    """Replace a bundle after preflight, restoring every member on failure.

    Installation requires one writer per destination. Filesystem renames are
    sequential; callers must not load the bundle while it is being replaced.
    """
    if not names or len(set(names)) != len(names):
        raise SkillPackageError('skill.name: a bundle requires distinct skill names')
    destinations = {}
    for name in names:
        validate_package(source_root / name, name)
        destinations[name] = installation_destination(install_root, source_root / name, name)
        _check_runtime_replacement(source_root / name, destinations[name])
    root = Path(install_root)
    root.mkdir(parents=True, exist_ok=True)
    label = names[0] if len(names) == 1 else 'skills'
    transaction = Path(tempfile.mkdtemp(prefix=f'.{label}.install.', dir=root))
    staged, previous = transaction / 'staged', transaction / 'previous'
    staged.mkdir()
    previous.mkdir()
    retain = False
    try:
        for name in names:
            target = staged / name
            shutil.copytree(source_root / name, target, symlinks=True)
            validate_package(target, name)
            marker = target / OWNER
            if not marker.exists():
                marker.write_bytes(f'{name}:v1\n'.encode())
        # Retire only previous names carrying this installer's ownership marker.
        # Unrelated skills can legitimately use the same generic names.
        retired = {}
        for name in names:
            destination = installation_destination(install_root, source_root / name, name)
            _check_runtime_replacement(source_root / name, destination)
            for old_name in PREVIOUS_NAMES.get(name, ()):
                old = root / old_name
                if old.is_symlink() or not old.is_dir():
                    continue
                if (old / OWNER).exists():
                    retired[old_name] = installation_destination(install_root, source_root / name, old_name)
                    _check_runtime_replacement(source_root / name, retired[old_name])
        replacements = {**destinations, **retired}
        try:
            for name, destination in replacements.items():
                if destination.exists():
                    destination.rename(previous / name)
                if name in destinations:
                    (staged / name).rename(destination)
        except BaseException as installation_error:
            retain = True
            failures = []
            interruption = None
            for name, destination in reversed(tuple(replacements.items())):
                backup = previous / name
                restoring = backup.exists()
                try:
                    if restoring:
                        if destination.exists():
                            shutil.rmtree(destination)
                        backup.rename(destination)
                    elif name in destinations and not (staged / name).exists() and destination.exists():
                        shutil.rmtree(destination)
                except BaseException as exc:
                    if backup.exists():
                        action = f'restore {backup} to {destination}, replacing any partial destination'
                    elif restoring:
                        action = f'verify the completed restore at {destination}'
                    else:
                        action = f'remove the new destination {destination} if it remains'
                    failures.append(f'{action} ({type(exc).__name__}: {exc})')
                    if not isinstance(exc, Exception) and interruption is None:
                        interruption = exc
            if failures:
                diagnostic = (f'skill.recovery: retained transaction {transaction}; '
                              f'before retrying, {"; ".join(failures)}')
                if interruption is not None:
                    interruption.add_note(diagnostic)
                    raise interruption from installation_error
                raise SkillPackageError(diagnostic) from installation_error
            retain = False
            raise
    finally:
        # Keep the backup if recovery itself is interrupted or otherwise fails.
        if not retain:
            shutil.rmtree(transaction)
    return destinations


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('validate', 'install'))
    parser.add_argument('name', choices=SKILLS)
    parser.add_argument('--source-root', type=Path, default=SOURCE_ROOT)
    parser.add_argument('--install-root', default=str(host_skill_root('codex')))
    args = parser.parse_args(argv)
    try:
        if args.operation == 'validate':
            validate_package(args.source_root / args.name, args.name)
            print(f'Validated {args.name}')
        else:
            if args.name == 'design-graph':
                raise SkillPackageError(
                    'skill.runtime: design-graph requires the release bundle; use ca setup --assistant codex or claude')
            print(f'Installed {args.name} at {install_skill(args.name, args.install_root, args.source_root)}')
    except (SkillPackageError, OSError, UnicodeError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
