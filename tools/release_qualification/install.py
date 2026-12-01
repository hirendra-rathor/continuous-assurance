"""Coordinate candidate installation and optional smoke checks with durable evidence."""

from __future__ import annotations

import json
from pathlib import Path, PurePath

from packaging.version import Version

from .acquisition import INDEX_URLS, download, identify, pip_command
from .contracts import QualificationError, validate, write_document
from .installed_probe import namespaces
from .plan import validate_plan
from .package_smoke import explorer_namespace, smoke_checks, run_smoke_checks
from .sandbox import Sandbox, check_host

# Metadata and locations establish installation identity, not runtime smoke behavior.
INSTALL_PROBE = r"""
import importlib.metadata as md, importlib.util, json, pathlib, site, sys

def location(path):
    return str(pathlib.Path(path).resolve())

package = md.distribution("continuous-assurance")
modules = {}
for name in sys.argv[1:]:
    spec = importlib.util.find_spec(name)
    if spec is None:
        raise RuntimeError("Missing installed namespace: " + name)
    modules[name] = location(spec.origin or next(iter(spec.submodule_search_locations)))
all_packages = list(md.distributions())
print(json.dumps(dict(version=package.version, distribution_root=location(package.locate_file("")), module_paths=modules,
 dependencies=sorted([dict(name=p.metadata["Name"],version=p.version) for p in all_packages], key=lambda p:p["name"].lower()),
 python=sys.executable, pip_version=md.version("pip"), prefix=location(sys.prefix), base_prefix=location(sys.base_prefix),
 user_site=site.ENABLE_USER_SITE, sys_path=[location(path) for path in sys.path],
 package_roots=[location(p.locate_file("")) for p in all_packages],
 editable=json.loads(package.read_text("direct_url.json") or "{}").get("dir_info",{}).get("editable",False))))
"""


def observe_installation(sandbox, version):
    expected = namespaces(explorer_namespace(version))
    return json.loads(sandbox.run("installed-identity", [sandbox.python, "-I", "-c", INSTALL_PROBE, *expected]))


def _live_path(value):
    return Path(value).resolve()


def verify_installation(observed: dict, request: dict, venv: PurePath, *, path_for_check=_live_path) -> dict:
    root = path_for_check(venv)
    base = path_for_check(observed["base_prefix"])
    if (
        Version(observed["version"]) != Version(request["version"])
        or path_for_check(observed["prefix"]) != root
        or base == root
        or observed["user_site"]
        or observed["editable"]
    ):
        raise QualificationError(
            "installation-identity",
            "Candidate version or virtual-environment identity disagrees with the run.",
        )
    paths = [
        observed["distribution_root"],
        *observed["module_paths"].values(),
        *observed["package_roots"],
    ]
    if any(not path_for_check(path).is_relative_to(root) for path in paths):
        raise QualificationError(
            "installation-leakage",
            "An installed package or application namespace resolves outside the fresh environment.",
        )
    for item in observed["sys_path"]:
        path = path_for_check(item)
        if path.is_relative_to(root):
            continue
        if (
            not path.is_relative_to(base)
            or "site-packages" in path.parts
            or "dist-packages" in path.parts
        ):
            raise QualificationError(
                "installation-leakage", f"Unexpected interpreter search path: {path}"
            )
    return {
        key: observed[key]
        for key in (
            "version",
            "distribution_root",
            "module_paths",
            "dependencies",
            "python",
            "pip_version",
        )
    }


def install_case(
    plan: dict,
    case_id: str,
    *,
    interpreter: str,
    output: Path,
    timeout: int = 300,
    keep_workspace: bool = False,
    smoke: bool = False,
) -> tuple[Path, dict]:
    validate_plan(plan)
    case = next((item for item in plan["cases"] if item["id"] == case_id), None)
    if case is None:
        raise QualificationError("unknown-case", case_id)
    sandbox = Sandbox(output, timeout)
    write_document(sandbox.root / "plan.json", plan)
    result = {
        "scope": "runtime-smoke" if smoke else "installation",
        "plan_id": plan["plan_id"],
        "case": case,
        "run_id": sandbox.root.name,
        "outcome": "running",
        "stage": "environment",
        "workspace": str(sandbox.workspace),
    }

    def save(stage):
        result["stage"] = stage
        validate("result", result)
        write_document(sandbox.root / "result.json", result)

    if smoke:
        def progress(checks):
            result["checks"] = checks
            save("smoke")

        checker = smoke_checks(sandbox, case=case, progress=progress)
        result.update(checks=checker.checks, release_qualified=False)

    try:
        save("environment")
        if not case["wheel_platforms"]:
            raise QualificationError(
                "unavailable-target",
                "The requested target has no declared packaged wheel. Complete its packaging support first.",
            )
        host = sandbox.create_environment(interpreter)
        result["environment"] = host
        check_host(case, host)
        save("download")
        wheel = download(sandbox, plan["request"])
        save("identity")
        result["artifact"] = identify(wheel, plan["request"], case, host)
        save("install")
        sandbox.run(
            "install",
            pip_command(
                sandbox,
                "install",
                "--index-url",
                INDEX_URLS["pypi"],
                "--report",
                sandbox.root / "pip-install.json",
                wheel.as_uri() + "#sha256=" + result["artifact"]["sha256"],
            ),
        )
        save("verify")
        observed = observe_installation(sandbox, plan["request"]["version"])
        result["installed"] = verify_installation(observed, plan["request"], sandbox.venv)
        if smoke:
            save("smoke")
            run_smoke_checks(sandbox, plan["request"], case, checker=checker)
            failed = [item["id"] for item in checker.checks if item["outcome"] != "passed"]
            if failed:
                raise QualificationError("smoke-failed", "Smoke checks did not pass: " + ", ".join(failed))
        save("cleanup")
        if not keep_workspace:
            sandbox.cleanup()
        result["outcome"] = "passed" if smoke else "installed"
        save("complete")
    except (
        QualificationError,
        OSError,
        ValueError,
        RuntimeError,
        KeyboardInterrupt,
    ) as exc:
        result["outcome"] = "failed"
        code = (
            exc.code
            if isinstance(exc, QualificationError)
            else (
                "release-qualification.interrupted"
                if isinstance(exc, KeyboardInterrupt)
                else "release-qualification.stage-failed"
            )
        )
        result["diagnostic"] = {
            "code": code,
            "message": str(exc) or "Interrupted by the operator.",
        }
        save(result["stage"])
    return sandbox.root / "result.json", result
