"""Check the published wheel set, then install and run one wheel in isolation."""

import argparse
import json
import os
from pathlib import Path
import sys
import time
from urllib.error import HTTPError, URLError

from .python_release import INDEX_HOSTS, missing_artifacts, published_release
from .release_qualification.acquisition import download, identify, install_wheel
from .release_qualification.package_smoke import PACKAGE_CHECKS, SmokeChecks, cli_checks
from .release_qualification.plan import make_plan
from .release_qualification.sandbox import Sandbox, check_host


def wait_for_wheels(request):
    """Allow index propagation delays, but stop immediately on conflicting bytes."""
    index = request["index"]
    for attempt in range(7):
        if attempt:
            time.sleep(15)
        try:
            release = published_release(request["version"], index=index)
        except (URLError, TimeoutError) as exc:
            if isinstance(exc, HTTPError) and exc.code != 429 and exc.code < 500:
                raise
            if attempt == 6:
                raise
            continue
        missing = missing_artifacts(request, release, index=index)
        if not missing:
            return
    raise ValueError(f"publication-incomplete: {index} is missing {', '.join(missing)}")


def check_installation(request, case, output):
    sandbox = Sandbox(output, timeout=180)
    try:
        host = sandbox.create_environment(sys.executable)
        check_host(case, host)
        wheel = download(sandbox, request)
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
        wait_for_wheels(request)
        count = len(request["expected_artifacts"])
        wheel = check_installation(request, plan["cases"][0], args.output)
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
    except (KeyError, TypeError, ValueError, OSError, RuntimeError) as exc:
        print(f"Post-publication verification failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
