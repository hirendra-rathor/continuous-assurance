"""Serve registered workspace captures on the assistant's stdio connection."""

import argparse
import asyncio
from contextlib import redirect_stdout
from importlib import metadata
import logging
from pathlib import Path
import shlex
import sys

from continuous_assurance.contract_validation.schemas import SchemaConfigurationError
from continuous_assurance.repository_files import InputError, ToolingConfigurationError



def _missing_dependency_hint():
    command = [sys.executable, "-I", "-m", "continuous_assurance", "upgrade"]
    action = "To update the package and repair them"
    try:
        installed = metadata.distribution("continuous-assurance")
        if installed.read_text("direct_url.json") is None:
            command.extend(["--version", installed.version])
            action = f"To restore dependencies for version {installed.version}"
    except (OSError, ValueError, metadata.PackageNotFoundError):
        pass
    print(f"Required MCP dependencies are missing. {action}, run:\n  "
          + shlex.join(command) + "\nThe command automatically selects PyPI or GitHub from the installation.",
          file=sys.stderr)


def main(argv=None, *, prog=None, default_tooling_root=None):
    parser = argparse.ArgumentParser(prog=prog, description="Read models registered for your Git clones over stdio MCP.")
    parser.add_argument("--tooling-root", required=default_tooling_root is None, default=default_tooling_root, type=Path, help="Installed Continuous Assurance resources.")
    parser.add_argument("--modeler-root", type=Path, help="Optional installed modeler package override.")
    parser.add_argument("--expected-release", help="Reject a portable plugin from another runtime release.")
    arguments = parser.parse_args(argv)
    if arguments.expected_release:
        from continuous_assurance.repository_files import software_release
        if arguments.expected_release != software_release():
            print(f"mcp.release-mismatch: Plugin requires {arguments.expected_release}; this runtime provides {software_release()}.", file=sys.stderr)
            return 2
    try:
        __import__("mcp")  # Diagnose missing dependencies before importing adapters.
        from .sessions import WorkspaceSessions
        from .session_mcp import create_session_mcp
    except ModuleNotFoundError as exc:
        if exc.name not in {"mcp", "anyio"}:
            raise
        _missing_dependency_hint()
        return 2
    logging.basicConfig(stream=sys.stderr, level=logging.WARNING)
    try:
        # No preparation output may enter the protocol stream. While serving,
        # the SDK owns stdio framing and diverts ordinary output to stderr.
        with redirect_stdout(sys.stderr):
            sessions = WorkspaceSessions(arguments.tooling_root, modeler_root=arguments.modeler_root)
            server = create_session_mcp(sessions)
            # Prepare every advertised input/output contract before accepting
            # initialize, even when the selected model has no readable content.
            asyncio.run(server.list_tools())
        server.run(transport="stdio")
    except InputError as exc:
        print(f"{exc.code}: {exc}", file=sys.stderr)
        return 1
    except (OSError, ValueError, ToolingConfigurationError, SchemaConfigurationError) as exc:
        print(f"corpus.startup-failed: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
