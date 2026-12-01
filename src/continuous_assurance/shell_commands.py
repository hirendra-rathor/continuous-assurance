"""Render copyable commands for the operator's native shell."""

import os
import shlex
import subprocess


def _cmd_argument(value):
    rendered = subprocess.list2cmdline([value])
    if '"' in rendered or not any(char in value for char in "&()^|<>"):
        return rendered
    # cmd also needs quotes around operators in unspaced paths. The Windows
    # argument parser needs doubled trailing backslashes before a closing quote.
    trailing = value[len(value.rstrip("\\")):]
    return '"' + value + trailing + '"'


def shell_command(arguments):
    if os.name == "nt":
        return " ".join(_cmd_argument(argument) for argument in arguments)
    return shlex.join(arguments)
