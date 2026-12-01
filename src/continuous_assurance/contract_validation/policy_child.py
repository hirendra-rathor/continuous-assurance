"""Set child-only kernel limits before exec, without a parent preexec_fn hook."""

import os
import resource
import sys


def restrict(kind, target):
    """Preserve stricter inherited soft and hard bounds in the child."""
    inherited = resource.getrlimit(kind)
    resource.setrlimit(kind, tuple(target if value == resource.RLIM_INFINITY else min(target, value)
                                  for value in inherited))


def main():
    try:
        memory, output = map(int, sys.argv[1:3])
        restrict(resource.RLIMIT_CORE, 0)
        restrict(resource.RLIMIT_FSIZE, output)
        if sys.platform.startswith("linux"):
            restrict(resource.RLIMIT_AS, memory)
    except (OSError, ValueError):
        return 125
    try:
        os.execv(sys.argv[3], sys.argv[3:])
    except OSError as exc:
        print(f"Cannot execute OPA: {exc}", file=sys.stderr)
        return 126


if __name__ == "__main__":
    sys.exit(main())
