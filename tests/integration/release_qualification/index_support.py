"""Supply tiny wheels and loopback indexes for release-qualification integration tests.

These distributions substitute package contents; real venv, pip, HTTP selection,
metadata, dependency resolution, and installation are exercised by the consumers.
"""

from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import hashlib
import threading
from zipfile import ZipFile


VERSION = "0.11.0"
COMMON_NAMESPACES = (
    "continuous_assurance",
    "continuous_assurance_resources",
    "corpus_mcp",
    "agent_tools",
)


def wheel(
    directory,
    *,
    name="continuous-assurance",
    version=VERSION,
    explorer="continuous_assurance_design_explorer",
    platform="any",
    requires=(),
    metadata_name=None,
    metadata_version=None,
    python=None,
    marker="candidate",
):
    directory.mkdir(parents=True, exist_ok=True)
    stem = name.replace("-", "_")
    filename = f"{stem}-{version}-py3-none-{platform}.whl"
    info = f"{stem}-{version}.dist-info/"
    metadata = f"Metadata-Version: 2.1\nName: {metadata_name or name}\nVersion: {metadata_version or version}\n"
    metadata += "".join(f"Requires-Dist: {item}\n" for item in requires)
    if python:
        metadata += f"Requires-Python: {python}\n"
    files = {
        info + "METADATA": metadata,
        info
        + "WHEEL": "Wheel-Version: 1.0\nGenerator: qualification-fixture\nRoot-Is-Purelib: true\n"
        + "".join(f"Tag: py3-none-{tag}\n" for tag in platform.split(".")),
    }
    for namespace in (*COMMON_NAMESPACES, explorer) if name == "continuous-assurance" else [stem]:
        files[namespace + "/__init__.py"] = f"ORIGIN = {marker!r}\n"
    files[info + "RECORD"] = "".join(
        f"{path},,\n" for path in [*files, info + "RECORD"]
    )
    path = directory / filename
    with ZipFile(path, "w") as archive:
        for target, content in files.items():
            archive.writestr(target, content)
    return path


def publish(root, path, project="continuous-assurance"):
    directory = root / "simple" / project
    directory.mkdir(parents=True, exist_ok=True)
    filename = path.relative_to(root).as_posix()
    checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    (directory / "index.html").write_text(
        f'<a href="/{filename}#sha256={checksum}">{path.name}</a>'
    )


@contextmanager
def index(root):
    class QuietHandler(SimpleHTTPRequestHandler):
        def log_message(self, *arguments):
            pass

    server = ThreadingHTTPServer(
        ("127.0.0.1", 0), partial(QuietHandler, directory=str(root))
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/simple/"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
