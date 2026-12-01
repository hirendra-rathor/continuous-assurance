"""Common command-line and process lifecycle for local visualizers."""

from __future__ import annotations

from .web import VisualizerServer


def serve(
    server: VisualizerServer,
    *,
    label: str,
    repo_root: object,
) -> int:
    host, actual_port = server.server_name, server.server_port
    authority = f"[{host}]" if ":" in host else host
    print(
        f"{label} serving {repo_root} at http://{authority}:{actual_port}",
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print(f"\n{label} stopped.", flush=True)
    finally:
        server.server_close()
    return 0
