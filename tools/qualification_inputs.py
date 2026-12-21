"""Resolve a retained Python build and upgrade baseline before hosted qualification.

The build revision supplies data only. The current driver owns the qualification
plan, including the platforms it accepts and the version installed on each host.
"""

from http.client import HTTPException
import json
import os
from pathlib import Path
import platform
import sys
from urllib.request import Request, urlopen
from zipfile import BadZipFile

from packaging.specifiers import SpecifierSet
from packaging.tags import sys_tags
from packaging.utils import parse_wheel_filename
from packaging.version import Version

from . import python_release, wheel_artifacts
from .release_qualification.acquisition import INDEX_URLS


def retained_candidate(directory, build):
    """Recheck the build job, original artifact IDs, wheel bytes and candidate inventory."""
    run_id, attempt = map(int, build.split("/"))

    def read(name):
        return json.loads((directory / name).read_text(encoding="utf-8"))

    source = python_release.check_run(
        read("build-run.json"), run_id, attempt, read("build-main-comparison.json"), read("jobs.json")
    )
    root = directory / "source"
    artifacts = (item for page in read("artifacts.json") for item in page["artifacts"])
    originals = wheel_artifacts.original_inventory(artifacts, attempt, root)
    return python_release.verify_candidate(directory / "candidate", source, originals, root)


def _eligible_versions(listing, candidate, supported):
    """Distinguish malformed index records from a valid listing with no eligible wheels."""
    if not isinstance(listing, dict) or not isinstance(listing.get("files"), list):
        raise ValueError("Expected an index response with a list of files")
    earlier = []
    for file in listing["files"]:
        if not isinstance(file, dict) or not isinstance(file.get("filename"), str) or not file["filename"]:
            raise ValueError("Expected a file record with a filename")
        yanked = file.get("yanked", False)
        requires = file.get("requires-python")
        if not isinstance(yanked, (bool, str)) or (requires is not None and not isinstance(requires, str)):
            raise ValueError("Invalid yanked or requires-python metadata")
        if yanked is not False or not file["filename"].endswith(".whl"):
            continue
        name, release, _, tags = parse_wheel_filename(file["filename"])
        if name != "continuous-assurance" or release >= candidate or release.local or not supported.intersection(tags):
            continue
        if SpecifierSet(requires or "").contains(platform.python_version()):
            earlier.append(release)
    return earlier


def previous_version(index, version):
    """The plan job uses the same Linux x64 CPython 3.11 environment as the upgrade journey."""
    candidate = Version(version)
    linux = wheel_artifacts.declared_wheels(python_release.ROOT)["Linux-x86_64"]
    platforms = linux["platform"].split(".")
    supported = {tag for tag in sys_tags() if tag.platform in platforms}
    request = Request(INDEX_URLS[index] + "continuous-assurance/",
                      headers={"Accept": "application/vnd.pypi.simple.v1+json"})
    try:
        with urlopen(request, timeout=30) as response:
            listing = json.load(response)
        earlier = _eligible_versions(listing, candidate, supported)
    except (OSError, HTTPException, ValueError) as exc:
        raise ValueError(f"upgrade-baseline-lookup: could not look up the upgrade baseline on {index} ({exc}). "
                         "Check previous_index and retry, or set previous_version to an eligible release.") from exc
    if not earlier:
        raise ValueError(f"upgrade-baseline: no eligible release before {version} on {index}. "
                         "A non-yanked wheel must support Linux x64 Python 3.11 and match a declared platform tag "
                         f"({', '.join(platforms)}). Check previous_index. "
                         "Select first-release only if no predecessor exists.")
    return str(max(earlier))


def resolve(inputs, directory):
    """Supply the same version and publisher inventory to full and Windows-only plans."""
    selection = dict(inputs)
    record = retained_candidate(directory, selection.pop("build"))
    selection["version"] = record["version"]
    selection["expected_artifacts"] = json.dumps(record["expected_artifacts"])
    if (not selection.get("windows_smoke_only") and selection["upgrade"] == "previous-release"
            and not selection.get("previous_version", "").strip()):
        selection["previous_version"] = previous_version(selection["previous_index"], record["version"])
    return selection


if __name__ == "__main__":
    try:
        print(json.dumps(resolve(json.loads(os.environ["INPUTS_JSON"]), Path(os.environ["RUNNER_TEMP"]))))
    except (ValueError, KeyError, TypeError, OSError, HTTPException, BadZipFile) as exc:
        sys.exit(f"Could not prepare qualification inputs: {exc}")
