"""Join a checked native build inventory with the same checkout's exported runtime wheels."""

import argparse
import json
from pathlib import Path
import re
import tomllib
from urllib.parse import unquote, urlsplit

from packaging.utils import canonicalize_name, parse_wheel_filename
from packaging.version import Version


def install_manifest(candidate, lock):
    if lock.get("lock-version") != "1.0" or candidate["package"] != "continuous-assurance":
        raise ValueError("Expected a project candidate and a PEP 751 runtime lock.")
    dependencies = []
    for package in lock["packages"]:
        if package.get("index") != "https://pypi.org/simple" or package["name"] == candidate["package"]:
            raise ValueError(f"Expected a locked runtime dependency from PyPI: {package['name']}")
        wheels = {}
        for artifact in package.get("wheels", []):
            filename = unquote(urlsplit(artifact["url"]).path.rsplit("/", 1)[-1])
            name, version, _, _ = parse_wheel_filename(filename)
            digest = artifact["hashes"]["sha256"]
            if (name != canonicalize_name(package["name"]) or version != Version(package["version"])
                    or not re.fullmatch(r"[0-9a-f]{64}", digest) or filename in wheels):
                raise ValueError(f"Invalid dependency wheel identity or hash: {filename}")
            wheels[filename] = digest
        if not wheels:
            raise ValueError(f"No dependency wheel hashes for {package['name']}")
        entry = {"name": package["name"], "version": package["version"], "wheels": wheels}
        if "marker" in package:
            entry["marker"] = package["marker"]
        dependencies.append(entry)
    return {key: candidate[key] for key in ("package", "version", "source", "wheels")} | {"dependencies": dependencies}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("lock", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    result = install_manifest(json.loads(args.candidate.read_bytes()), tomllib.loads(args.lock.read_text("utf-8")))
    args.destination.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
