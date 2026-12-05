"""Build and verify the skills-only plugin from the files in this worktree."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from xml.etree import ElementTree
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile, ZipInfo


PLUGIN = Path("plugins/continuous-assurance")
CATALOG = Path(".claude-plugin/marketplace.json")
MANIFEST = ".claude-plugin/plugin.json"
ICON = ".claude-plugin/icon.png"
NAME = "continuous-assurance"
SKILLS = ("design-proposal", "explore-design")
PACKAGE_FILES = {MANIFEST, ICON, "plugin.json", "LICENSE", "README.md", "PRIVACY.md"}
DIST = Path("dist")


def read_inputs():
    inputs = [Path("LICENSE"), CATALOG, PLUGIN]
    changes = subprocess.check_output([
        "git", "status", "--porcelain", "--untracked-files=all", "--",
        ".gitattributes", "Makefile", "scripts/build_plugin.py", *inputs,
    ])
    if changes:
        raise ValueError("Commit or set aside changes to the packaging inputs.\n"
                         + os.fsdecode(changes).rstrip())

    tracked = subprocess.check_output(["git", "ls-files", "-z", "--error-unmatch", "--", *inputs])
    contents = {}
    for filename in tracked.split(b"\0")[:-1]:
        path = Path(os.fsdecode(filename))
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Expected an ordinary file at {path}")
        contents[path] = path.read_bytes()

    if contents.pop(Path("LICENSE")) != contents[PLUGIN / "LICENSE"]:
        raise ValueError(f"{PLUGIN}/LICENSE must match the repository LICENSE")
    catalog = contents.pop(CATALOG)
    return {path.relative_to(PLUGIN).as_posix(): data for path, data in contents.items()}, catalog


def validate_catalog(data):
    catalog = json.loads(data)
    entries = [(entry["name"], entry["source"]) for entry in catalog["plugins"]]
    if catalog["name"] != "continuous-assurance-plugins" or entries != [(NAME, f"./{PLUGIN.as_posix()}")]:
        raise ValueError(f"{CATALOG} must list only {NAME} from ./{PLUGIN.as_posix()}")


def validate_listing_entries(listing, field, max_entries, max_length):
    entries = listing.get(field, [])
    if field == "defaultPrompt" and isinstance(entries, str):
        entries = [entries]
    if not isinstance(entries, list):
        expected = "a string or an array of strings" if field == "defaultPrompt" else "an array of strings"
        raise ValueError(f"OpenAI {field} must be {expected}")
    if len(entries) > max_entries:
        raise ValueError(f"OpenAI {field} accepts at most {max_entries} text entries")
    for entry in entries:
        if (not isinstance(entry, str) or not entry.strip() or entry.splitlines() != [entry]
                or len(entry) > max_length):
            raise ValueError(f"OpenAI {field} entries must be nonblank, single-line strings "
                             f"of at most {max_length} characters")


def validate_https_url(label, value):
    url = urlsplit(value) if isinstance(value, str) else None
    if not url or url.scheme != "https" or not url.hostname or url.username is not None:
        raise ValueError(f"{label} must be an HTTPS URL without embedded credentials")


def validate_claude_listing(manifest):
    for field in ("homepage", "documentationUrl", "termsOfServiceUrl"):
        if field in manifest:
            validate_https_url(f"Claude {field}", manifest[field])
    if "keywords" in manifest:
        keywords = manifest["keywords"]
        if (not isinstance(keywords, list) or not keywords
                or not all(isinstance(keyword, str) and keyword.strip() for keyword in keywords)):
            raise ValueError("Plugin keywords must be a nonempty array of nonblank strings")
    if "classification" in manifest:
        classification = manifest["classification"]
        if not isinstance(classification, dict) or not classification:
            raise ValueError("Claude classification must be a nonempty object")
        # This plugin supplies classification to identify its department in the directory.
        department = classification.get("work_department")
        if not isinstance(department, str) or not department.strip():
            raise ValueError("Claude classification.work_department must be a nonblank string")


def validate_directory_listing(listing, manifest):
    if listing.get("displayName") != manifest["displayName"]:
        raise ValueError("The OpenAI and Claude displayName must match")
    limits = {"displayName": 30, "shortDescription": 30, "longDescription": 4000, "developerName": 80}
    for field, limit in limits.items():
        value = listing.get(field)
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            raise ValueError(f"OpenAI {field} must be nonblank and at most {limit} characters")
        if field != "longDescription" and value.splitlines() != [value]:
            raise ValueError(f"OpenAI {field} must fit on one line")
    if not isinstance(listing.get("category"), str) or not listing["category"].strip():
        raise ValueError("The OpenAI listing needs a category")
    validate_listing_entries(listing, "defaultPrompt", 3, 128)
    validate_listing_entries(listing, "capabilities", 20, 120)
    for field in ("websiteURL", "privacyPolicyURL", "supportURL", "termsOfServiceURL"):
        if field in ("websiteURL", "termsOfServiceURL") and field not in listing:
            continue
        value = listing.get(field)
        validate_https_url(f"OpenAI {field}", value)
        if len(value) > 1024:
            raise ValueError(f"OpenAI {field} must be at most 1024 characters")
    if "homepage" in manifest and "websiteURL" in listing and manifest["homepage"] != listing["websiteURL"]:
        raise ValueError("OpenAI websiteURL must match the plugin homepage when both are present")
    shared_links = (
        ("privacyPolicyUrl", "privacyPolicyURL"),
        ("supportUrl", "supportURL"),
        ("termsOfServiceUrl", "termsOfServiceURL"),
    )
    for claude, openai in shared_links:
        if (claude in manifest) != (openai in listing) or manifest.get(claude) != listing.get(openai):
            raise ValueError(f"Claude {claude} must match OpenAI {openai}")


def png_dimensions(path, data):
    if (not data.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
            or not data.endswith(b"\x00\x00\x00\x00IEND\xaeB\x60\x82")):
        raise ValueError(f"{path} must be a PNG with a header and an end chunk")
    return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")


def validate_shared_icon(listing, manifest, files):
    icon = f"./{ICON}"
    if manifest.get("icon") != icon:
        raise ValueError(f"The Claude icon must reference {icon}")
    if listing.get("logo") != icon or listing.get("composerIcon") != icon:
        raise ValueError("OpenAI logo and composerIcon must reference the shared Claude icon")
    data = files[ICON]
    width, height = png_dimensions(ICON, data)
    # Claude Code 2.1.332 recommends these bounds in the ICON_MISSING finding from
    # `claude plugin validate --profile directory`. Use them for the shared PNG.
    if width != height or not 512 <= width <= 2048 or len(data) >= 2_000_000:
        raise ValueError("The shared PNG must meet Claude's icon guidance "
                         "(square, 512 to 2048 pixels, under 2 MB)")


def validate_manifests(files):
    manifest = json.loads(files[MANIFEST])
    if manifest["name"] != NAME:
        raise ValueError(f"Expected plugin name {NAME} in {PLUGIN / MANIFEST}")
    shared_metadata = {"name", "version", "description", "author", "license", "repository",
                       "homepage", "keywords"}
    claude_listing = {"displayName", "icon", "classification", "documentationUrl", "privacyPolicyUrl",
                      "supportUrl", "termsOfServiceUrl"}
    extra = manifest.keys() - shared_metadata - claude_listing
    if extra:
        raise ValueError(f"Unexpected fields in skills-only plugin metadata: {', '.join(sorted(extra))}")
    validate_claude_listing(manifest)
    portable = json.loads(files["plugin.json"])
    expected = {key: value for key, value in manifest.items() if key in shared_metadata}
    expected["$schema"] = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
    extensions = portable.pop("extensions", None) if isinstance(portable, dict) else None
    if portable != expected:
        raise ValueError(f"{PLUGIN}/plugin.json must match the portable metadata in {MANIFEST}")
    # Only the listing varies by provider. Other extension settings can declare runtime components.
    try:
        listing = extensions["com.openai"]["interface"]
    except (KeyError, TypeError):
        listing = None
    if not isinstance(listing, dict) or extensions != {"com.openai": {"interface": listing}}:
        raise ValueError('Provider settings for the skills-only plugin must be under extensions["com.openai"].interface')
    validate_directory_listing(listing, manifest)
    validate_shared_icon(listing, manifest, files)
    version = manifest["version"]
    version_format = r"[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?"
    if not isinstance(version, str) or not re.fullmatch(version_format, version):
        raise ValueError(f"Invalid plugin version in {PLUGIN / MANIFEST}: {version!r}")
    return manifest


def validate_diagram_assets(files, skill):
    for diagram in ("expanded-summary", "collaboration"):
        stem = f"skills/{skill}/assets/{diagram}"
        svg, png = f"{stem}.svg", f"{stem}.png"
        if svg not in files:
            raise ValueError(f"Missing {svg}")
        if png in files:
            raise ValueError(f"Unexpected PNG copy of the example diagram at {png}")
        try:
            root = ElementTree.fromstring(files[svg])
        except ElementTree.ParseError as error:
            raise ValueError(f"Could not parse {svg} as SVG ({error})") from error
        if root.tag != "{http://www.w3.org/2000/svg}svg":
            raise ValueError(f"{svg} must have an SVG root element")


def validate_package(files):
    """Reject the first invalid build input before staging any files."""
    missing = PACKAGE_FILES - files.keys()
    if missing:
        raise ValueError(f"Missing plugin files: {', '.join(sorted(missing))}")
    folders = tuple(f"skills/{name}/" for name in SKILLS)
    for path in files:
        if path not in PACKAGE_FILES and not path.startswith(folders):
            raise ValueError(f"Unexpected file in the skills-only plugin: {path}")
    manifest = validate_manifests(files)
    for name in SKILLS:
        prefix = f"skills/{name}/"
        for required in ("SKILL.md", "agents/openai.yaml"):
            if prefix + required not in files:
                raise ValueError(f"Missing {prefix}{required}")
        validate_diagram_assets(files, name)
    for guide in ("software-system-language.md", "using-source-evidence.md", "diagrams.md"):
        if len({files[f"skills/{name}/references/{guide}"] for name in SKILLS}) != 1:
            raise ValueError(f"The two exported copies of {guide} differ")
    return manifest


def stage(archive, marketplace, files, catalog):
    with ZipFile(archive, "w") as output:
        for name in sorted(files):
            entry = ZipInfo(name)  # Fixed timestamp and permissions across builds.
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            output.writestr(entry, files[name], compress_type=ZIP_DEFLATED)

    with ZipFile(archive) as candidate:
        if candidate.namelist() != sorted(files):
            raise ValueError("Archive members differ from the selected packaging inputs")
        for name, expected in files.items():
            if candidate.read(name) != expected:
                raise ValueError(f"Archive member differs from its worktree file: {name}")
        candidate.extractall(marketplace / PLUGIN)

    listing = marketplace / CATALOG
    listing.parent.mkdir()
    listing.write_bytes(catalog)


def build():
    os.chdir(Path(__file__).resolve().parents[1])
    files, catalog = read_inputs()
    validate_catalog(catalog)
    manifest = validate_package(files)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    destination = DIST / "marketplace"
    DIST.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=DIST) as temporary:
        scratch = Path(temporary)
        archive = scratch / f"{NAME}-plugin-{manifest['version']}.zip"
        marketplace = scratch / "marketplace"
        stage(archive, marketplace, files, catalog)
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()

        # Replace the whole generated catalog so removed files cannot survive a rebuild.
        previous = scratch / "previous-marketplace"
        if destination.exists():
            destination.rename(previous)
        try:
            marketplace.rename(destination)
            archive.replace(DIST / archive.name)
        except OSError:
            if not marketplace.exists():
                destination.rename(marketplace)
            if previous.exists():
                previous.rename(destination)
            raise

    print(f"Built {DIST / archive.name} from {commit}")
    print(f"SHA-256 {digest}")
    print(f"Local marketplace {destination.resolve()}")


if __name__ == "__main__":
    try:
        build()
    except (OSError, ValueError, KeyError, TypeError, BadZipFile, subprocess.CalledProcessError) as error:
        sys.exit(f"Plugin build failed: {error}")
