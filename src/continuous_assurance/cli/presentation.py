"""Human-facing CLI formatting; command adapters retain parsing and result ownership."""

import argparse
from difflib import get_close_matches
import shutil
import sys
import textwrap


ASSISTANTS = {"codex": "Codex", "claude": "Claude Code"}


def width():
    return max(40, min(88, shutil.get_terminal_size(fallback=(80, 24)).columns))


def paragraph(message, *, file=None):
    print(textwrap.fill(message, width=width()), file=file)


def status_rows(rows, *, file=None):
    """Align results with dot leaders without depending on terminal color."""
    rows = list(rows)
    if not rows:
        return
    columns = min(width() - 2, max(42, max(len(label) + len(value) + 5 for label, value in rows)))
    for label, value in rows:
        dots = "." * max(2, columns - len(label) - len(value) - 2)
        print(f"  {label} {dots} {value}", file=file)


class HelpFormatter(argparse.RawDescriptionHelpFormatter):
    def _fill_text(self, text, width, indent):
        # Wrap prose descriptions; retain line breaks in command examples.
        return "\n".join(line if line.startswith("  ") else textwrap.fill(
            line, width=width, initial_indent=indent, subsequent_indent=indent)
            for line in text.splitlines())


class ArgumentParser(argparse.ArgumentParser):
    """Keep usage compact and offer conservative suggestions on Python 3.11+."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("allow_abbrev", False)
        kwargs.setdefault("formatter_class", lambda prog: HelpFormatter(
            prog, width=width(), max_help_position=26))
        super().__init__(*args, **kwargs)
        self._optionals.title = "Options"
        self.overview = None

    def add_subparsers(self, **kwargs):
        kwargs.setdefault("title", "Commands")
        kwargs.setdefault("metavar", "<command>")
        return super().add_subparsers(**kwargs)

    def format_help(self):
        return self.overview if self.overview is not None else super().format_help()

    def _check_value(self, action, value):
        if action.choices is None or value in action.choices:
            return
        if isinstance(action, argparse._SubParsersAction):
            message = f"Unknown command: {value}"
        else:
            message = f"Invalid value for {action.option_strings[0] if action.option_strings else action.dest}: {value}"
        choices = [item for item in action.choices if isinstance(item, str)]
        matches = get_close_matches(str(value), choices, n=1, cutoff=0.7)
        if matches:
            message += f"\n\nDid you mean {matches[0]}?"
            if isinstance(action, argparse._SubParsersAction):
                message += f"\n  {self.prog} {matches[0]} --help"
        elif not isinstance(action, argparse._SubParsersAction):
            message += "\nChoose from: " + ", ".join(map(str, action.choices))
        raise argparse.ArgumentError(None, message)

    def error(self, message):
        self.exit(2, f"{message}\n\nFor help: {self.prog} --help\n")


def output_options(parser):
    parser.add_argument("--format", choices=("text", "json"), default="text", metavar="FORMAT",
                        help="text (default) or json for scripts.")
    parser.add_argument("--verbose", action="store_true", help="Show technical details.")


def failure(title, detail, *, retry=None, retry_shell=None):
    paragraph(title, file=sys.stderr)
    print(file=sys.stderr)
    # Preserve paths, diagnostic codes and any existing structured explanation.
    for line in str(detail).splitlines():
        print(line, file=sys.stderr)
    if retry:
        shell = " in " + retry_shell if retry_shell else ""
        print("\nAfter resolving the problem, retry" + shell + ":\n  " + retry, file=sys.stderr)


def render_refresh(result, *, verbose=False, package_changed=False):
    """Present observed profile changes and whether sessions need to reload."""
    if result["integrations"]:
        paragraph("Continuous Assurance MCP plugin:")
        status_rows((ASSISTANTS[entry["assistant"]], entry["status"].upper() if entry.get("status") in ("disabled", "uninstalled") else
                     ("REFRESHED" if entry.get("changed", True) else "CURRENT"))
                    for entry in result["integrations"])
    for entry in result["integrations"]:
        if verbose:
            print(f"  {ASSISTANTS[entry['assistant']]} profile: {entry['profile_root']}")
    for entry in result["forgotten"]:
        print(f"Skipped {ASSISTANTS[entry['assistant']]}: {entry['reason']}.")
        print(f"  Profile: {entry['profile_root']}")
    for entry in result["failures"]:
        failure(f"Could not update {ASSISTANTS[entry['assistant']]} setup.",
                entry["diagnostic"], retry=entry["repair"])
    if not any(result[key] for key in ("integrations", "forgotten", "failures")):
        print("No coding assistants are configured for this installation.\n")
        print("To set one up:\n  ca setup --assistant codex   # Codex\n  ca setup --assistant claude  # Claude Code")
    elif result["integrations"] and (package_changed or any(
            entry.get("changed", True) for entry in result["integrations"])):
        print("\nStart a new session in your assistant to use the updated setup.")
