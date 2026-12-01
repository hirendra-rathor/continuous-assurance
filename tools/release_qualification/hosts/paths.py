"""Print the native executable directories supplied by the pinned npm packages for this runner."""

import os
from pathlib import Path
import platform
import sys


def main():
    os_name, triple = {
        "darwin": ("darwin", "apple-darwin"), "linux": ("linux", "unknown-linux-musl"),
        "win32": ("win32", "pc-windows-msvc"),
    }[sys.platform]
    arm = platform.machine().lower() in {"arm64", "aarch64"}
    target = os_name + ("-arm64" if arm else "-x64")
    vendor = ("aarch64" if arm else "x86_64") + "-" + triple
    suffix = ".exe" if os.name == "nt" else ""
    packages = Path(__file__).resolve().parent / "node_modules"
    codex = packages / "@openai" / ("codex-" + target) / "vendor" / vendor / "bin" / ("codex" + suffix)
    claude = packages / "@anthropic-ai" / ("claude-code-" + target) / ("claude" + suffix)
    for binary in (codex, claude):
        if not binary.is_file():
            raise SystemExit(f"Missing pinned native plugin manager: {binary}")
        print(binary.parent)


if __name__ == "__main__":
    main()
