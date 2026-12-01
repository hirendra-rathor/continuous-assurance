"""Bind native wheel bytes to immutable GitHub Actions artifacts before verification."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import tomllib


ROOT = Path(__file__).resolve().parents[1]


def declared_wheels(root):
    # uv records the normalized Python version used in wheel filenames. The
    # artifact collection jobs run before any Python packages are installed.
    with (root / "uv.lock").open("rb") as stream:
        lock = tomllib.load(stream)
    projects = [entry for entry in lock.get("package", []) if entry.get("source", {}).get("editable") == "."]
    if len(projects) != 1:
        raise ValueError('wheel-lock: uv.lock must contain exactly one package with source = { editable = "." } '
                         f'(found {len(projects)}).')
    project = projects[0]
    targets = json.loads((root / "distribution/opa/release.json").read_text())["targets"]
    package = project["name"].replace("-", "_")
    return {
        target: {
            "filename": f"{package}-{project['version']}-py3-none-{spec['platform']}.whl",
            "platform": spec["platform"],
            "version": project["version"],
        }
        for target, spec in targets.items()
    }


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def one_wheel(directory, filename):
    if list(directory.glob("*.whl")) != [directory / filename]:
        raise ValueError(f"wheel-set: expected only {filename} in {directory}")
    path = directory / filename
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"wheel-set: expected a regular wheel file: {filename}")
    return path


def original_name(target, attempt, directory, root=ROOT):
    wheel = one_wheel(directory, declared_wheels(root)[target]["filename"])
    return f"original-wheel-{attempt}-{target}-{digest(wheel)}"


def original_inventory(artifacts, attempt, root=ROOT):
    """Match the builder names and immutable IDs for one complete attempt."""
    declared = declared_wheels(root)
    prefix = f"original-wheel-{attempt}-"
    wheels = {}
    ids = set()
    for artifact in artifacts:
        name = artifact["name"]
        if not name.startswith(prefix):
            continue
        target, _, checksum = name.removeprefix(prefix).rpartition("-")
        artifact_id = artifact["id"]
        if (target not in declared or target in wheels or not re.fullmatch("[0-9a-f]{64}", checksum)
                or type(artifact_id) is not int or artifact_id < 1 or artifact_id in ids
                or artifact.get("expired", False) is not False):
            raise ValueError(f"builder-artifact: unexpected, duplicate, invalid or expired original: {name}")
        wheels[target] = {**declared[target], "artifact_id": artifact_id, "sha256": checksum}
        ids.add(artifact_id)
    if wheels.keys() != declared.keys():
        raise ValueError(f"builder-set: missing original wheels for {sorted(declared.keys() - wheels.keys())}")
    return {"run_attempt": attempt, "wheels": wheels}


def wheels_for_attempt(originals, attempt):
    if originals["run_attempt"] != attempt:
        raise ValueError("builder-attempt: rerun all builds and verification jobs together")
    return originals["wheels"]


def verify_download(directory, originals, attempt, root=ROOT, target=None):
    wheels = wheels_for_attempt(originals, attempt)
    declared = declared_wheels(root)
    if wheels.keys() != declared.keys():
        raise ValueError("builder-set: require every declared platform")
    ids = set()
    for key, declaration in declared.items():
        record = wheels[key]
        if (any(record[field] != value for field, value in declaration.items())
                or type(record["artifact_id"]) is not int or record["artifact_id"] < 1
                or record["artifact_id"] in ids or not re.fullmatch("[0-9a-f]{64}", record["sha256"])):
            raise ValueError(f"builder-artifact: invalid identity for {key}")
        ids.add(record["artifact_id"])

    selected = {target: wheels[target]} if target else wheels
    expected = {record["filename"] for record in selected.values()}
    if {path.name for path in directory.iterdir()} != expected:
        raise ValueError("wheel-set: downloaded filenames differ from the selected platform set")
    for record in selected.values():
        path = directory / record["filename"]
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"wheel-set: expected a regular wheel: {path.name}")
        if digest(path) != record["sha256"]:
            raise ValueError(f"builder-digest: {path.name} differs from build artifact {record['artifact_id']}")
    return selected


def main(argv=None, *, root=ROOT):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    name = commands.add_parser("name")
    name.add_argument("target")
    name.add_argument("attempt", type=int)
    name.add_argument("directory", type=Path)
    builders = commands.add_parser("builders")
    builders.add_argument("attempt", type=int)
    inventory = commands.add_parser("inventory")
    inventory.add_argument("listing", type=Path)
    inventory.add_argument("attempt", type=int)
    verify = commands.add_parser("verify")
    verify.add_argument("--target")
    verify.add_argument("attempt", type=int)
    verify.add_argument("directory", type=Path)
    args = parser.parse_args(argv)
    if args.operation == "name":
        print(original_name(args.target, args.attempt, args.directory, root))
    elif args.operation in {"builders", "inventory"}:
        if args.operation == "builders":
            # Each matrix child sets only its own output after upload. A partial
            # rerun can supply an older job output, whose attempt must disagree.
            outputs = json.loads(os.environ["BUILD_OUTPUTS"])
            artifacts = (json.loads(value) for value in outputs.values() if value)
        else:
            pages = json.loads(args.listing.read_text(encoding="utf-8"))
            artifacts = (item for page in pages for item in page["artifacts"])
        print(json.dumps(original_inventory(artifacts, args.attempt, root), sort_keys=True, separators=(",", ":")))
    else:
        originals = json.loads(os.environ["BUILDER_ORIGINALS"])
        verify_download(args.directory, originals, args.attempt, root, target=args.target)


if __name__ == "__main__":
    main()
