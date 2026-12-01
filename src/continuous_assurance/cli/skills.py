"""CLI adapters for runtime discovery and public Design Graph skill destinations."""

import sys
from pathlib import Path

from continuous_assurance import skill_distribution
from continuous_assurance.repository_files import software_release
from continuous_assurance._tools.skill_packages import SkillPackageError


def add_commands(commands):
    resources = commands.add_parser("resources", help="Print this installation's resource directory")
    resources.add_argument("--expected-release", help="Reject a skill from another software release")
    resources.set_defaults(run=run_resources)
    skills = commands.add_parser("skills", help="Export the four Design Graph skills and MCP registration as a plugin")
    operations = skills.add_subparsers(dest="operation", required=True)
    export = operations.add_parser("export-plugin", help="Create a portable Codex and Claude plugin")
    export.add_argument("--output", type=Path, required=True, help="New absolute plugin directory")
    export.set_defaults(run=run_export)


def run_resources(options, *, tooling_root):
    if options.expected_release and options.expected_release != software_release():
        print(f"skill.runtime: expected release {options.expected_release}; "
              f"this interpreter provides {software_release()}", file=sys.stderr)
        return 2
    print(tooling_root)
    return 0


def run_export(options, *, tooling_root):
    return _run(lambda: skill_distribution.export_plugin(options.output))


def _run(operation):
    try:
        print(operation())
        return 0
    except (SkillPackageError, OSError, UnicodeError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
