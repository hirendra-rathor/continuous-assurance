"""Set up Design Graph skills and the Continuous Assurance MCP server."""

import json
from pathlib import Path
import sys

from ..assistant_config import profile
from ..assistant_setup import install, refresh, repair_command
from ..shell_commands import shell_command
from .presentation import (ASSISTANTS, ArgumentParser, failure, output_options,
                           paragraph, render_refresh, status_rows)


def main(argv=None):
    parser = ArgumentParser(prog="ca setup", description=__doc__, epilog=(
        "Examples:\n  ca setup --assistant codex\n  ca setup --assistant claude\n"
        "\nStart a new assistant session after setup."))
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--assistant", type=str.lower, choices=ASSISTANTS, metavar="ASSISTANT", help="Codex (codex) or Claude Code (claude).")
    choice.add_argument("--refresh", action="store_true", help="Update assistants configured for this installation.")
    location = parser.add_mutually_exclusive_group()
    location.add_argument("--profile-root", type=Path, metavar="PATH", help="Use a separate assistant profile directory.")
    location.add_argument("--default-profile", action="store_true", help="Use the assistant's default user profile.")
    parser.add_argument("--skills-root", type=Path, metavar="PATH", help="Use a separate skills directory with a Codex --profile-root.")
    output_options(parser)
    options = parser.parse_args(argv)
    if options.refresh and (options.profile_root or options.default_profile):
        option = "--profile-root" if options.profile_root else "--default-profile"
        parser.error(f"{option} requires --assistant")
    if options.skills_root and (options.assistant != "codex" or options.profile_root is None):
        parser.error("--skills-root requires --assistant codex and --profile-root")
    selected = None
    try:
        if options.refresh:
            result = refresh()
        else:
            selected = profile(options.assistant, options.profile_root,
                               default_profile=options.default_profile, skills_root=options.skills_root)
            result = install(options.assistant, selection=selected)
    except (OSError, ValueError, ImportError) as exc:
        retry = repair_command(selected) if selected is not None else (
            shell_command([sys.executable, "-I", "-m", "continuous_assurance", "setup", "--refresh"])
            if options.refresh else None)
        failure("Setup did not complete.", exc,
                retry=retry)
        return 2
    if options.format == "json":
        print(json.dumps(result, indent=2))
    elif options.refresh:
        render_refresh(result, verbose=options.verbose)
    else:
        name = ASSISTANTS[options.assistant]
        print(f"Setup complete for {name}.\n")
        print(f"Installed {len(result['skills'])} Design Graph skills.")
        paragraph(f"Configured the Continuous Assurance MCP server in {name}.")
        if options.verbose:
            print(f"\nSettings: {result['config_file']}\nSkills: {result['skills_root']}\nPython: {result['python']}")
            status_rows([("Package version", result["software_release"])])
        print(f"\nStart a new {name} session in your project, then ask:")
        print('  "Create a Design Graph for this project."')
    return 0 if result["outcome"] == "ready" else 2
