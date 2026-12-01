"""Diagnose one modeling runtime without loading or changing a model workspace."""

from contextlib import contextmanager
import json
from pathlib import Path
import sys

from continuous_assurance._tools import runtime_checks
from continuous_assurance.repository_git import offline_git_executable
from continuous_assurance.shell_commands import shell_command
from .presentation import ASSISTANTS, ArgumentParser, output_options, status_rows


@contextmanager
def check(results, name, remedy=""):
    """Report independent failures; callers gate dependent checks on their inputs."""
    try:
        yield
    except (ImportError, OSError, RuntimeError, ValueError) as exc:
        results.append({"name": name, "outcome": "fail", "detail": f"{exc} {remedy}".strip()})
    else:
        results.append({"name": name, "outcome": "pass"})


def diagnose(options):
    results = []
    report = {"operation": "modeler.doctor", "python": str(Path(sys.executable).absolute()), "checks": results}
    with check(results, "dependencies", "Repair the reported dependencies in the selected environment."):
        runtime_checks.check_dependencies(sys.executable)
    with check(results, "opa"):
        report["opa"] = runtime_checks.check_opa()
    with check(results, "git"):
        offline_git_executable(excluded_roots=(Path.cwd(),))

    wheel = None
    with check(results, "wheel"):
        wheel = runtime_checks.selected_wheel()
        report.update(software_release=wheel["release"], resource_root=wheel["resources"])

    if wheel is not None:
        with check(results, "modeler"):
            from agent_tools.modeler import inspect_package
            from agent_tools.paths import contained
            resources = Path(wheel["resources"])
            package = inspect_package(options.modeler_root or resources / "modelers/compact",
                                      tooling_root=resources)
            if not options.modeler_root and package.id != "compact":
                raise ValueError(f"The bundled compact package declares {package.id}. Reinstall the wheel.")
            for operation in ("construction", "reconciliation", "maintenance", "review"):
                entry = contained(package.root, f"workflows/system-model-{operation}/main.md")
                if not entry.is_file():
                    raise ValueError(f"Missing {entry}. Supply a complete modeler package.")
            report["modeler"] = {**package.reference, "root": str(package.root)}

        root = options.install_root
        if options.assistant:
            root = runtime_checks.host_skill_root(options.assistant)
        elif options.plugin_root:
            root = options.plugin_root / "skills"
        if root is not None:
            with check(results, "skill"):
                runtime_checks.check_bindings(root, wheel, portable=options.plugin_root is not None)
                report["skill_directory"] = str(root.absolute())

    if wheel is not None and (options.assistant or options.plugin_root):
        with check(results, "mcp"):
            if options.assistant:
                from ..assistant_setup import check as check_setup
                report["mcp"] = check_setup(options.assistant)
            else:
                from ..skill_distribution import check_plugin_registration
                report["mcp"] = check_plugin_registration(options.plugin_root)

    report["outcome"] = "pass" if all(item["outcome"] == "pass" for item in results) else "blocked"
    return report


def main(argv=None):
    parser = ArgumentParser(prog="ca modeler doctor", usage="%(prog)s [options]",
                            description="Check your installation and assistant configuration.")
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--assistant", type=str.lower, choices=runtime_checks.HOSTS, metavar="ASSISTANT", help="Check Codex (codex) or Claude Code (claude).")
    target.add_argument("--install-root", type=Path, metavar="PATH", help="Check all four public skills in this directory.")
    target.add_argument("--plugin-root", type=Path, metavar="PATH", help="Check an exported assistant plugin.")
    parser.add_argument("--modeler-root", type=Path, metavar="PATH", help="Use another modeler package (default: bundled compact).")
    output_options(parser)
    options = parser.parse_args(argv)
    report = diagnose(options)
    checks = {item["name"]: item for item in report["checks"]}
    if any(checks.get(name, {}).get("outcome") == "fail" for name in ("skill", "mcp")):
        if options.assistant:
            from ..assistant_config import profile
            from ..assistant_setup import repair_command
            try:
                report["repair"] = repair_command(profile(options.assistant))
            except (OSError, ValueError):
                pass  # The check already describes the unusable profile.
        elif options.install_root:
            report["repair"] = shell_command([sys.executable, "-I", "-m", "continuous_assurance", "setup", "--refresh"])
    if options.format == "json":
        print(json.dumps(report, sort_keys=True, indent=2))
    else:
        subject = f" for {ASSISTANTS[options.assistant]}" if options.assistant else ""
        print((f"Configuration checks passed{subject}." if report["outcome"] == "pass" else
               f"Configuration needs attention{subject}.") + "\n")
        rows = [("Package version", report.get("software_release", "UNKNOWN"))]
        groups = [("Required tools", ("dependencies", "opa", "git")),
                  ("Package resources", ("wheel", "modeler")),
                  ("Design Graph skills", ("skill",)), ("MCP server configuration", ("mcp",))]
        for label, names in groups:
            present = [checks[name] for name in names if name in checks]
            if present and (label != "Package resources" or options.verbose or
                            any(item["outcome"] == "fail" for item in present)):
                rows.append((label, "OK" if all(item["outcome"] == "pass" for item in present) else "NEEDS ATTENTION"))
        status_rows(rows)
        for item in report["checks"]:
            if item["outcome"] == "fail":
                print()
                print(f"{item['name']}: {item['detail']}")
        if "repair" in report:
            print("\nTo install or repair the skills and MCP server configuration, run:\n  " + report["repair"])
        if options.verbose:
            print(f"\nPython: {report['python']}")
            for key, label in (("resource_root", "Resources"), ("skill_directory", "Skills"), ("opa", "OPA")):
                if key in report:
                    print(f"{label}: {report[key]}")
            if "modeler" in report:
                modeler = report["modeler"]
                print(f"Modeler: {modeler['id']} revision {modeler['revision']} ({modeler['root']})")
    return 0 if report["outcome"] == "pass" else 2
