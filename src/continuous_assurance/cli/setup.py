"""Install the Continuous Assurance MCP plugin in Claude Code or Codex."""

from contextlib import contextmanager, suppress
import json
import os
from pathlib import Path
import sys
from threading import Event, Thread
from time import monotonic

from ..assistant_config import profile
from ..assistant_setup import install, refresh, repair_command
from ..shell_commands import shell_command
from .presentation import (ASSISTANTS, ArgumentParser, failure, output_options,
                           paragraph, render_refresh, status_rows)


def write_progress(message):
    stream = sys.stderr
    if stream is None:
        return
    # Only progress is optional. A buffered write to a broken pipe can fail
    # again at interpreter shutdown and replace a successful exit status.
    with suppress(OSError, ValueError):
        if stream is sys.__stderr__ and not stream.isatty():
            os.write(stream.fileno(), (message + "\n").encode(stream.encoding, "backslashreplace"))
        else:
            print(message, file=stream, flush=True)


def report_wait(done, start):
    while not done.wait(30):
        elapsed = int(monotonic() - start)
        write_progress(f"Setup is still running ({elapsed} seconds elapsed).")


@contextmanager
def setup_progress(output_format):
    if output_format == "json":
        yield None
        return

    def report(assistant, action):
        write_progress(f"{action} in {ASSISTANTS[assistant]}...")

    done = Event()
    reporter = Thread(target=report_wait, args=(done, monotonic()), daemon=True)
    reporter.start()
    try:
        yield report
    finally:
        done.set()
        reporter.join()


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
    output_options(parser)
    options = parser.parse_args(argv)
    if options.refresh and (options.profile_root or options.default_profile):
        option = "--profile-root" if options.profile_root else "--default-profile"
        parser.error(f"{option} requires --assistant")
    selected = None
    try:
        with setup_progress(options.format) as progress:
            if options.refresh:
                result = refresh(progress=progress)
            else:
                selected = profile(options.assistant, options.profile_root,
                                   default_profile=options.default_profile)
                result = install(options.assistant, selection=selected, progress=progress)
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
        paragraph(f"Continuous Assurance MCP is {result['status']} in {name}. "
                  f"The plugin supplies four Design Graph skills and the MCP server.")
        if options.verbose:
            print(f"\nMarketplace: {result['marketplace']}\nProfile: {result['profile_root']}\nPython: {result['python']}")
            status_rows([("Package version", result["software_release"])])
        if result["status"] == "enabled":
            print(f"\nStart a new {name} session in your project, then ask:")
            print('  "Create a Design Graph for this project."')
    return 0 if result["outcome"] == "ready" else 2
