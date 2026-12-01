"""Run skill commands with the prepared environment belonging to this checkout."""

from pathlib import Path
import sys

from continuous_assurance._tools.skill_packages import main as runtime_main
from continuous_assurance.runtime_resources import runtime_root


def main(argv=None):
    repository = Path(__file__).resolve().parents[1]
    if not runtime_root().samefile(repository):
        print("skill.source: checkout commands require this checkout's prepared Python environment; "
              f"use {repository / '.venv/bin/python'} instead of another installed runtime.", file=sys.stderr)
        return 2
    return runtime_main(argv)


if __name__ == "__main__":
    raise SystemExit(main())
