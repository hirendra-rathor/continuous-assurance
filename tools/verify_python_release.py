"""Check the published wheel set, then install and run one wheel in isolation."""

import argparse
from http.client import HTTPException
import json
import os
from pathlib import Path
import sys
from time import sleep
from urllib.error import HTTPError

from .python_release import INDEX_HOSTS, missing_artifacts, published_release
from .release_qualification.acquisition import download, identify, install_wheel
from .release_qualification.contracts import QualificationError
from .release_qualification.package_smoke import PACKAGE_CHECKS, SmokeChecks, cli_checks
from .release_qualification.plan import make_plan
from .release_qualification.sandbox import Sandbox, check_host

INDEX_RETRIES = 6
RETRY_DELAY = 15


def wait_for_wheels(request):
    """Check all published hashes and return the retries left for pip's index."""
    index = request["index"]
    for attempt in range(INDEX_RETRIES + 1):
        if attempt:
            sleep(RETRY_DELAY)
        try:
            release = published_release(request["version"], index=index)
        except (OSError, HTTPException) as exc:
            if isinstance(exc, HTTPError) and exc.code != 429 and exc.code < 500:
                raise
            if attempt == INDEX_RETRIES:
                raise
            continue
        missing = missing_artifacts(request, release, index=index)
        if not missing:
            return INDEX_RETRIES - attempt
    raise ValueError(f"publication-incomplete: {index} is missing {', '.join(missing)}")


def download_when_listed(sandbox, request, retries):
    """The simple index used by pip can lag behind the release JSON."""
    unavailable = f"No matching distribution found for {request['package']}=={request['version']}"
    while True:
        try:
            return download(sandbox, request)
        except QualificationError as exc:
            if not retries or exc.code != "release-qualification.command-failed":
                raise
            log = sandbox.root / sandbox.commands[-1]["stderr"]
            if unavailable not in log.read_text(encoding="utf-8", errors="replace"):
                raise
            retries -= 1
            sleep(RETRY_DELAY)


def check_installation(request, case, output, *, retries):
    sandbox = Sandbox(output, timeout=180)
    try:
        host = sandbox.create_environment(sys.executable)
        check_host(case, host)
        wheel = download_when_listed(sandbox, request, retries)
        artifact = identify(wheel, request, case, host)
        install_wheel(sandbox, wheel, artifact["sha256"])
        checks = SmokeChecks(sandbox, {key: PACKAGE_CHECKS[key] for key in ("ca-help", "ca-version")})
        cli_checks(checks, request, ("ca",))
        for check in checks.checks:
            if check["outcome"] != "passed":
                raise ValueError(check["diagnostic"]["message"])
        return wheel.name
    finally:
        sandbox.cleanup()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", required=True, choices=INDEX_HOSTS)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        candidate = json.loads(os.environ["RELEASE_REQUEST"])
        plan = make_plan({
            "package": candidate["package"], "version": candidate["version"],
            "expected_artifacts": candidate["expected_artifacts"], "index": args.index,
            "targets": ["Linux-x86_64"], "python_versions": ["3.11"],
        })
        request = plan["request"]
        retries = wait_for_wheels(request)
        count = len(request["expected_artifacts"])
        wheel = check_installation(request, plan["cases"][0], args.output, retries=retries)
        report = (
            f"## Verified {request['package']} {request['version']} on {args.index}\n\n"
            f"All {count} published wheel filenames and SHA-256 hashes match the build.\n\n"
            f"Installed `{wheel}` in a fresh environment. "
            "`ca --version` matched the release and `ca --help` reported usage.\n"
        )
        print(report)
        if path := os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(path, "a") as stream:
                stream.write(report)
    except (KeyError, TypeError, ValueError, OSError, HTTPException, RuntimeError) as exc:
        print(f"Post-publication verification failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
