"""Report the installed software and governing resource versions without a model."""

from importlib.metadata import distribution
import json
import re
import sys
from urllib.parse import unquote, urlsplit, urlunsplit

from ..repository_files import InputError, software_release
from ..repository_sources import load_areas
from ..repository_sources.modelers import resolve_modeler
from ..source_layouts.versions import CURRENT_LIFECYCLE_LAYOUT


def add_command(commands):
    parser = commands.add_parser("version", help="Show installation source and package, Semantic Area, corpus layout, and modeler versions.")
    parser.set_defaults(run=run)


def installation_source():
    """Describe recorded installation metadata without inspecting a live checkout.

    Reporting is best-effort: damaged origin metadata must not hide the package
    and resource versions. Upgrade admission owns its stricter mutation rules.
    """
    try:
        installed = distribution("continuous-assurance")
        recorded = installed.read_text("direct_url.json")
        if recorded is None:
            # read_text also suppresses permission and directory errors. Locate
            # the metadata directory through the installed file manifest so a
            # direct read can distinguish absent origin metadata from unreadable.
            metadata = next((path for path in installed.files or []
                             if path.name == "METADATA" and path.parent.name.endswith(".dist-info")), None)
            if metadata is None:
                return ["Installation: Unknown (installation metadata unreadable)"]
            recorded = (metadata.locate().parent / "direct_url.json").read_text(encoding="utf-8")
    except FileNotFoundError:
        recorded = None
    except (OSError, UnicodeError):
        return ["Installation: Unknown (installation metadata unreadable)"]
    if recorded is None:
        # Index installations do not record their index URL in direct_url.json.
        return ["Installation: Package (source not recorded)"]
    try:
        origin = json.loads(recorded)
        if not isinstance(origin, dict) or not isinstance(origin.get("url"), str):
            raise ValueError("Missing source URL")
        kinds = [key for key in ("dir_info", "vcs_info", "archive_info") if key in origin]
        if len(kinds) != 1 or not isinstance(origin[kinds[0]], dict):
            raise ValueError("Ambiguous source kind")
        kind = kinds[0]
        info = origin[kind]
        url = urlsplit(origin["url"])
        if not url.scheme or (url.scheme == "file" and not url.path.startswith("/")) or (
                url.scheme != "file" and not url.hostname):
            raise ValueError("Invalid source URL")
        if kind == "dir_info":
            if url.scheme != "file" or type(info.get("editable", False)) is not bool:
                raise ValueError("Invalid local directory")
            label = "Local directory" + (" (editable)" if info.get("editable") else "")
        elif kind == "vcs_info":
            vcs = info.get("vcs")
            if not isinstance(vcs, str) or not vcs:
                raise ValueError("Missing version control system")
            label = "GitHub" if vcs == "git" and url.hostname == "github.com" else f"Version control ({vcs})"
        else:
            label = "Package (local archive)" if url.scheme == "file" else "Package (URL)"
        if url.scheme == "file":
            location = unquote(url.path)
            if url.netloc and url.hostname != "localhost":
                location = "//" + url.netloc.rsplit("@", 1)[-1] + location
        else:
            # Metadata normally strips credentials; never echo authentication or
            # signed query parameters even if an installer retained them.
            location = urlunsplit((url.scheme, url.netloc.rsplit("@", 1)[-1], url.path, "", ""))
        lines = [f"Installation: {label}", f"Source: {location}"]
        commit = info.get("commit_id")
        if kind == "vcs_info" and info["vcs"] == "git" and isinstance(commit, str) and re.fullmatch(
                r"[0-9a-fA-F]{40}|[0-9a-fA-F]{64}", commit):
            lines.append(f"Git commit: {commit}")
        # Keep metadata on its own lines even when a path contains control characters.
        return ["".join(char if char.isprintable() else f"\\u{ord(char):04x}" for char in line) for line in lines]
    except ValueError:
        return ["Installation: Unknown (invalid direct URL metadata)"]


def run(options, *, tooling_root):
    try:
        modeler = resolve_modeler(tooling_root / "modelers/compact", tooling_root=tooling_root)
        sources = load_areas(modeler.area_root, tooling_root=tooling_root)
        if sources.diagnostics:
            raise InputError("version.resources-unavailable", "; ".join(d["message"] for d in sources.diagnostics))
    except InputError as exc:
        print(f"Version resources unavailable: {exc}", file=sys.stderr)
        return 2
    print(f"Package: continuous-assurance {software_release()}")
    for line in installation_source():
        print(line)
    print("Semantic areas:")
    for area in sorted(sources.areas, key=lambda item: item.id):
        print(f"  {area.id}: {area.version}")
    print(f"Corpus layout: {CURRENT_LIFECYCLE_LAYOUT}")
    print(f"Modeler: {modeler.id.capitalize()} modeler, revision {modeler.revision}")
    return 0
