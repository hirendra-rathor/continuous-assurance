"""Hand a local file to the desktop and serve until the operator interrupts."""

import logging
import os
import shutil
import subprocess
import sys
from threading import Thread

from continuous_assurance.cli.terminal import terminal_text


class TerminalFormatter(logging.Formatter):
    """Escape exception details as well as messages when writing to the CLI."""

    def format(self, record):
        return terminal_text(super().format(record))


def configure_logging():
    handler = logging.StreamHandler()
    handler.setFormatter(TerminalFormatter("%(levelname)s %(name)s %(message)s"))
    logging.basicConfig(handlers=[handler])


def open_desktop(path):
    try:
        if os.name == "nt":
            os.startfile(path)
            return
        if sys.platform == "darwin":
            opener = "/usr/bin/open"
        elif os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"):
            # Never resolve a desktop launcher relative to the selected checkout.
            paths = os.pathsep.join(path for path in os.get_exec_path() if os.path.isabs(path))
            opener = shutil.which("xdg-open", path=paths or os.defpath)
            if opener is None:
                return
        else:
            return
        subprocess.run([opener, str(path)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, check=True)
    except (OSError, subprocess.SubprocessError):
        print("Open the launch file shown in the terminal to start the browser.", file=sys.stderr, flush=True)


def serve(server, *, open_browser):
    with server, server.access.launch_file() as path:
        print(f"Design Explorer serving {server.access.origin}", flush=True)
        print("Launch file: " + terminal_text(str(path)), flush=True)
        try:
            if open_browser:
                Thread(target=open_desktop, args=(path,), daemon=True).start()
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nDesign Explorer stopped.", flush=True)
    return 0
