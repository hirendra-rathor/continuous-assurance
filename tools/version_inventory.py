"""Render the repository's supported versions from validated release declarations.

The Markdown template owns explanatory prose. Existing layout, modeler and area
readers own contract validation; this tool aggregates independent inventory
faults and never writes output when any source or template is invalid.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from string import Template
import sys
from urllib.parse import quote

from continuous_assurance.contract_validation.schemas import SchemaConfigurationError
from continuous_assurance.repository_files import InputError, ToolingConfigurationError, atomic_write
from continuous_assurance.repository_sources.areas import load_areas
from continuous_assurance.repository_sources.modelers import resolve_modeler
from continuous_assurance.source_layouts import LayoutDefinitionError, load_layout
from continuous_assurance.source_layouts.selection import layout_path
from continuous_assurance.source_layouts.versions import CURRENT_LIFECYCLE_LAYOUT, LIFECYCLE_LAYOUTS
from continuous_assurance.yaml_loader import YamlLoadError, load_yaml

ROOT = Path(__file__).resolve().parents[1]
PLACEHOLDERS = {"layout_rows", "modeler_rows", "area_rows"}


class InventoryError(ValueError):
    """The declarations or template cannot produce a trustworthy inventory."""


def link(root: Path, path: Path, label: str) -> str:
    return f"[{label}]({quote(path.relative_to(root).as_posix(), safe='/')})"


def inventory(root: Path) -> dict[str, str]:
    """Check supported layouts and every supplied modeler, collecting usable faults."""
    errors: list[str] = []
    layouts: dict[str, dict] = {}
    layout_rows, modeler_rows, area_rows = [], [], []
    for family, label in (("corpus-layout", "Corpus Layout"), ("semantic-area-layout", "Semantic Area Layout")):
        path = layout_path(root, family)
        try:
            layout = load_layout(root, path)
            layouts[family] = layout
            layout_rows.append(f"| {label} | `{layout['version']}` | {link(root, path, 'Layout declaration')} |")
        except (OSError, LayoutDefinitionError, SchemaConfigurationError) as exc:
            errors.append(f"{path.relative_to(root)}: {exc}")

    if "corpus-layout" in layouts:
        version = layouts["corpus-layout"]["version"]
        if CURRENT_LIFECYCLE_LAYOUT != version or set(LIFECYCLE_LAYOUTS) != {version}:
            errors.append("Lifecycle layout constants disagree with the supported Corpus Layout declaration.")
        try:
            schema = load_yaml(root / "contracts/continuous-assurance/schemas/model-lifecycle-common.schema.yaml")
            selector = schema["$defs"]["releasedResources"]["properties"]["corpus_layout"]
            if not isinstance(selector, dict) or selector.get("const") != version:
                errors.append("Lifecycle receipt schema disagrees with the supported Corpus Layout declaration.")
        except (OSError, YamlLoadError, KeyError, TypeError) as exc:
            errors.append(f"Cannot verify lifecycle receipt layout: {exc}")

    # A reserved package directory has no modeler.yaml. Area manifests without a
    # package declaration indicate an incomplete release, rather than a reservation.
    packages = root / "modelers"
    try:
        candidates = sorted(path for path in packages.iterdir() if path.is_dir() and not path.name.startswith('.'))
    except OSError as exc:
        errors.append(f"Cannot discover supplied modelers: {exc}")
        raise InventoryError("\n".join(errors)) from exc
    identities: set[str] = set()
    for package in candidates:
        if package.is_symlink():
            errors.append(f"{package.relative_to(root)}: modeler package directories must not be symlinks.")
            continue
        manifest = package / "modeler.yaml"
        if not manifest.exists() and not manifest.is_symlink():
            if any((package / "semantic-areas").glob("*/manifest.yaml")):
                errors.append(f"{package.relative_to(root)} supplies areas without modeler.yaml.")
            continue
        try:
            modeler = resolve_modeler(package, tooling_root=root)
        except (InputError, OSError, SchemaConfigurationError) as exc:
            errors.append(f"{manifest.relative_to(root)}: {exc}")
            continue
        if modeler.id in identities:
            errors.append(f"Duplicate supplied modeler identity: {modeler.id}.")
        identities.add(modeler.id)
        if package.name != modeler.id:
            errors.append(f"{manifest.relative_to(root)} must declare modeler id {package.name!r} for default resolution.")
        modeler_rows.append(f"| `{modeler.id}` | `{modeler.revision}` | {link(root, manifest, 'Package declaration')} |")
        if "semantic-area-layout" not in layouts:
            continue  # The unavailable layout prevents meaningful area selection.
        try:
            supplied = load_areas(modeler.area_root, tooling_root=root)
        except (ToolingConfigurationError, SchemaConfigurationError, OSError) as exc:
            errors.append(f"{package.relative_to(root)}: {exc}")
            continue
        errors.extend(f"{package.relative_to(root)}: {fault['code']}: {fault['message']}" for fault in supplied.diagnostics)
        for area in supplied.areas:
            declaration = modeler.area_root / area.manifest.path
            area_rows.append(f"| `{modeler.id}` | `{area.id}` | `{area.version}` | `{area.definition['layout_version']}` | {link(root, declaration, 'Area manifest')} |")
    if not identities:
        errors.append("No supplied modeler packages were found.")
    if errors:
        raise InventoryError("\n".join(errors))
    return {"layout_rows": "\n".join(layout_rows), "modeler_rows": "\n".join(modeler_rows), "area_rows": "\n".join(area_rows)}


def render(root: Path) -> str:
    values = inventory(root)
    try:
        template = Template((root / "tools/version_inventory.template.md").read_text(encoding="utf-8"))
    except (OSError, UnicodeError) as exc:
        raise InventoryError(f"Cannot read the version guide template: {exc}") from exc
    if not template.is_valid() or set(template.get_identifiers()) != PLACEHOLDERS:
        raise InventoryError("Version guide template must contain exactly the layout_rows, modeler_rows and area_rows placeholders.")
    return template.substitute(values)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--check", action="store_true", help="Report invalid declarations or a stale VERSIONS.md without writing.")
    action.add_argument("--write", action="store_true", help="Regenerate VERSIONS.md after validating declarations and template.")
    parser.add_argument("--root", type=Path, default=ROOT, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    root = args.root.resolve()
    output = root / "VERSIONS.md"
    try:
        expected = render(root)
        if args.write:
            atomic_write(output, expected.encode("utf-8"), replace=True)
            print("Wrote VERSIONS.md from checked declarations and template.")
            return 0
        try:
            actual = output.read_text(encoding="utf-8") if output.exists() else None
        except UnicodeError as exc:
            raise InventoryError(f"Cannot read VERSIONS.md as UTF-8: {exc}") from exc
        if actual != expected:
            print("VERSIONS.md is stale or missing; run uv run --locked python -m tools.version_inventory --write.", file=sys.stderr)
            return 1
    except (InventoryError, OSError) as exc:
        print(f"Version inventory invalid: {exc}", file=sys.stderr)
        return 2
    print("VERSIONS.md matches supported layouts and supplied releases.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
