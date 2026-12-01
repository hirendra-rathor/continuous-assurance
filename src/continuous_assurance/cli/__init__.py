"""Shared command-line entry point; each command has its own adapter module."""

from __future__ import annotations

from pathlib import Path
import sys

from continuous_assurance.repository_files import ToolingConfigurationError, software_release
from continuous_assurance.runtime_resources import runtime_root
from .presentation import ArgumentParser


WELCOME = """Continuous Assurance
Create and explore a Design Graph of your software.

Get started with your coding assistant:
  ca setup --assistant codex   # Codex
  ca setup --assistant claude  # Claude Code

Already have a Design Graph? Open it from your project:
  ca browse

See all commands:
  ca --help
"""

HELP = """Continuous Assurance
Create and explore a Design Graph of your software.

Usage: ca <command> [options]

Get started
  ca setup --assistant codex   # Codex
  ca setup --assistant claude  # Claude Code

Everyday commands
  setup           Set up your coding assistant
  browse          Explore an existing Design Graph
  associate-model Register this clone's model for use
                  across your assistant sessions
  validate-model  Check a Design Graph for errors
  upgrade         Update the package and assistant setup

Check your setup
  ca modeler doctor --assistant codex   # Codex
  ca modeler doctor --assistant claude  # Claude Code

Advanced commands
  modeler         Run modeling operations
  check           Check committed model files
  validate        Validate a committed model
  skills          Export an assistant plugin
  mcp             Run the MCP server
  resources       Locate installed resources
  version         Show versions and installation source

Options
  -h, --help      Show help
  --version       Show only the package version

For installation details: ca version
For command details: ca <command> --help
"""


def main(argv: list[str] | None = None, *, tooling_root: Path | None = None) -> int:
    try:
        return _dispatch(sys.argv[1:] if argv is None else argv, tooling_root)
    except ToolingConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 2


def _dispatch(args, tooling_root):
    if not args:
        print(WELCOME, end="")
        return 0
    if args[0] == "help":
        args = [*args[1:], "--help"]
    # Each application owns its options and loads only for its own invocation.
    if args[:1] == ["setup"]:
        from .setup import main as setup_main
        return setup_main(args[1:])

    if args[:1] == ["upgrade"]:
        from .upgrade import main as upgrade_main
        return upgrade_main(args[1:])

    if args[:1] == ["browse"]:
        from continuous_assurance_design_explorer.server import main as browse
        return browse(args[1:])

    if args[:1] == ["modeler"]:
        from .modeler import main as modeler_main
        return modeler_main(args[1:], tooling_root=tooling_root)

    if args[:2] == ["mcp", "serve"]:
        from corpus_mcp.stdio import main as serve_main
        return serve_main(args[2:], prog="ca mcp serve", default_tooling_root=tooling_root or runtime_root())

    from . import check, skills, validate, validate_files, version, workspace
    parser = ArgumentParser(prog="ca", description="Create, explore, and check Design Graphs.")
    parser.overview = HELP
    parser.add_argument("--version", action="version", version=software_release(),
                        help="Print only the package version and exit; use 'ca version' for installation details.")
    commands = parser.add_subparsers(dest="command", required=True)
    version.add_command(commands)
    workspace.add_association(commands)
    commands.add_parser("browse", help="Open the selected checkout’s model in Design Explorer.")
    commands.add_parser("setup", help="Install skills and the MCP registration for an assistant.")
    commands.add_parser("upgrade", help="Upgrade this installation from its release or development source.")
    commands.add_parser("modeler", help="Check prerequisites and run modeling workflow operations.")
    mcp = commands.add_parser("mcp", help="Connect an assistant to the model over stdio.")
    mcp.add_subparsers(required=True).add_parser("serve", help="Start the stdio MCP server for registered models.")
    check.add_command(commands)
    validate.add_command(commands)
    validate_files.add_model_command(commands)
    skills.add_commands(commands)
    options = parser.parse_args(args)
    # Supply one resource root beside the running code, independent of the
    # caller's current directory. Loaders do not inspect installation mode.
    return options.run(options, tooling_root=tooling_root or runtime_root())
