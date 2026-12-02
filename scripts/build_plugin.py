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
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile, ZipInfo


PLUGIN = Path("plugins/continuous-assurance")
CATALOG = Path(".claude-plugin/marketplace.json")
MANIFEST = ".claude-plugin/plugin.json"
NAME = "continuous-assurance"
SKILLS = ("design-proposal", "explore-design")
PACKAGE_FILES = {MANIFEST, "plugin.json", "LICENSE", "README.md", "PRIVACY.md"}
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


def validate_directory_listing(listing, manifest, files):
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
    for field in ("privacyPolicyURL", "supportURL"):
        value = listing.get(field)
        url = urlsplit(value) if isinstance(value, str) else None
        if not url or url.scheme != "https" or not url.hostname or url.username is not None:
            raise ValueError(f"OpenAI {field} must be an HTTPS URL without embedded credentials")

    icon = manifest.get("icon")
    if not isinstance(icon, str) or not icon.startswith("./") or icon[2:] not in files:
        raise ValueError("The Claude icon must reference a packaged PNG using a ./ path")
    if listing.get("logo") != icon or listing.get("composerIcon") != icon:
        raise ValueError("OpenAI logo and composerIcon must reference the shared Claude icon")
    data = files[icon[2:]]
    if (not data.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
            or not data.endswith(b"\x00\x00\x00\x00IEND\xaeB\x60\x82")):
        raise ValueError("The shared icon must be a PNG with a header and an end chunk")
    width = int.from_bytes(data[16:20], "big")
    height = int.from_bytes(data[20:24], "big")
    if width != height or not 512 <= width <= 2048 or len(data) >= 2_000_000:
        raise ValueError("The shared icon must be square, 512 to 2048 pixels wide, and under 2 MB")


def validate_manifests(files):
    manifest = json.loads(files[MANIFEST])
    if manifest["name"] != NAME:
        raise ValueError(f"Expected plugin name {NAME} in {PLUGIN / MANIFEST}")
    metadata = {"name", "version", "displayName", "description", "author", "license", "repository",
                "homepage", "keywords", "icon"}
    extra = manifest.keys() - metadata
    if extra:
        raise ValueError(f"Unexpected fields in skills-only plugin metadata: {', '.join(sorted(extra))}")
    portable = json.loads(files["plugin.json"])
    expected = {key: value for key, value in manifest.items() if key not in {"displayName", "icon"}}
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
        raise ValueError("The skills-only plugin must have only the com.openai.interface extension settings")
    validate_directory_listing(listing, manifest, files)
    version = manifest["version"]
    version_format = r"[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?"
    if not isinstance(version, str) or not re.fullmatch(version_format, version):
        raise ValueError(f"Invalid plugin version in {PLUGIN / MANIFEST}: {version!r}")
    return manifest


def validate_package(files):
    """Reject the first invalid build input before staging any files."""
    missing = PACKAGE_FILES - files.keys()
    if missing:
        raise ValueError(f"Missing plugin files: {', '.join(sorted(missing))}")
    folders = ("assets/", *(f"skills/{name}/" for name in SKILLS))
    for path in files:
        if path not in PACKAGE_FILES and not path.startswith(folders):
            raise ValueError(f"Unexpected file in the skills-only plugin: {path}")
    manifest = validate_manifests(files)
    for name in SKILLS:
        prefix = f"skills/{name}/"
        for required in ("SKILL.md", "agents/openai.yaml"):
            if prefix + required not in files:
                raise ValueError(f"Missing {prefix}{required}")
    for guide in ("software-system-language.md", "using-source-evidence.md"):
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
