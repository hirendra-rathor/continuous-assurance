"""Check the connection status in Claude Code's report for the registered server."""

from pathlib import Path
import re
import sys


def check_status(report):
    statuses = [line.strip() for line in report.splitlines() if line.lstrip().startswith(b"Status:")]
    # The Windows host may print a check mark or √ (0xfb in code page 437).
    positive = r"Status:[ \t]+(?:(?:✓|✔|√|\xfb)[ \t]+)?Connected".encode()
    if len(statuses) != 1 or not re.fullmatch(positive, statuses[0]):
        raise ValueError(f"Expected one connected Claude MCP registration, found {statuses!r}")


if __name__ == "__main__":
    check_status(Path(sys.argv[1]).read_bytes())
