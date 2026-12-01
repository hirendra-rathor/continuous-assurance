"""Expose workspace setup and every Agent Tools operation under ca modeler."""

from .presentation import ArgumentParser

from ..runtime_resources import runtime_root


def main(argv, *, tooling_root=None):
    # Keep diagnosis available when the workflow dependencies cannot import.
    if argv[:1] == ["doctor"]:
        from .doctor import main as doctor_main
        return doctor_main(argv[1:])

    from agent_tools import cli as agent_cli
    from . import workspace

    parser = ArgumentParser(prog="ca modeler", description=(
        "The Continuous Assurance Modeler uses these commands to create and maintain "
        "your Design Graph. You can also run them directly to inspect how modeling "
        "works or check your setup."))
    operations = parser.add_subparsers(dest="family", required=True)
    operations.add_parser("doctor", help="Check the installed modeling runtime and selected skills.")
    workspace.add_command(operations)
    agent_cli.add_commands(operations, include_workspace=False)
    options = parser.parse_args(argv)
    if options.family == "workspace":
        return workspace.run(options, tooling_root=tooling_root or runtime_root())
    return agent_cli.run(options)
