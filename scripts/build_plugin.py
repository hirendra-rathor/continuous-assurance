"""Build and verify the skills-only plugin from the files in this worktree."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile, ZipInfo


PLUGIN = Path("plugins/continuous-assurance")
CATALOG = Path(".claude-plugin/marketplace.json")
MANIFEST = ".claude-plugin/plugin.json"
NAME = "continuous-assurance"
SKILLS = ("design-proposal", "explore-design")
PACKAGE_FILES = {MANIFEST, "plugin.json", "LICENSE", "README.md"}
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


def validate_package(files):
    missing = PACKAGE_FILES - files.keys()
    if missing:
        raise ValueError(f"Missing plugin files: {', '.join(sorted(missing))}")
    folders = ("assets/", *(f"skills/{name}/" for name in SKILLS))
    for path in files:
        if path not in PACKAGE_FILES and not path.startswith(folders):
            raise ValueError(f"Unexpected file in the skills-only plugin: {path}")
    manifest = json.loads(files[MANIFEST])
    if manifest["name"] != NAME:
        raise ValueError(f"Expected plugin name {NAME} in {PLUGIN / MANIFEST}")
    metadata = {"name", "version", "displayName", "description", "author", "license", "repository",
                "homepage", "keywords"}
    extra = manifest.keys() - metadata
    if extra:
        raise ValueError(f"Unexpected fields in skills-only plugin metadata: {', '.join(sorted(extra))}")
    portable = {key: value for key, value in manifest.items() if key != "displayName"}
    portable["$schema"] = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
    portable["extensions"] = {"com.openai": {"interface": {"displayName": manifest["displayName"]}}}
    if json.loads(files["plugin.json"]) != portable:
        raise ValueError(f"{PLUGIN}/plugin.json must match the portable metadata in {MANIFEST}")
    version = manifest["version"]
    version_format = r"[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?"
    if not isinstance(version, str) or not re.fullmatch(version_format, version):
        raise ValueError(f"Invalid plugin version in {PLUGIN / MANIFEST}: {version!r}")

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
