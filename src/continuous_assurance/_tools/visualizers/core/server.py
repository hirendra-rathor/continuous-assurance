"""Server binding behavior shared by local visualizer entrypoints."""

from __future__ import annotations

import errno
from collections.abc import Callable
from typing import Any, TypeVar

from .web import VisualizerServer


ServerType = TypeVar("ServerType", bound=VisualizerServer)


def create_server_with_port_fallback(
    server_class: Callable[[tuple[str, int], Any], ServerType],
    host: str,
    port: int,
    config: Any,
    *,
    allow_port_fallback: bool = True,
    fallback_attempts: int = 20,
    failure_message: str = "could not bind visualizer server",
) -> ServerType:
    """Bind ``server_class``, advancing only when a port is already occupied."""

    if fallback_attempts < 1:
        raise ValueError("fallback_attempts must be positive")
    attempts = fallback_attempts if allow_port_fallback else 1
    last_error: OSError | None = None
    for candidate_port in range(port, port + attempts):
        try:
            return server_class((host, candidate_port), config)
        except OSError as exc:
            if exc.errno != errno.EADDRINUSE:
                raise
            last_error = exc
    if last_error is None:
        raise RuntimeError("port fallback exhausted without a bind error")
    final_port = port + attempts - 1
    address_range = (
        f"{host}:{port}"
        if final_port == port
        else f"{host}:{port}-{final_port}"
    )
    raise OSError(
        errno.EADDRINUSE,
        f"{failure_message}: no available address in {address_range}",
    ) from last_error
