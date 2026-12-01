"""Serve registered models through connection-owned immutable captures."""

from dataclasses import dataclass, field
from functools import partial
import os
from pathlib import Path
import re
from types import SimpleNamespace
from uuid import uuid4

import anyio

from continuous_assurance.corpus_runtime.selected import capture_selected
from continuous_assurance.graph_access import GraphAccessError
from continuous_assurance.model_workspace.registry import RegisteredBinding, registered_binding
from continuous_assurance.repository_files import InputError
from .workspace import WorkspaceService


def reject(code, message):
    return GraphAccessError("scope-unavailable", f"{code}: {message}")


def candidate(value):
    path = Path(value)
    if not path.is_absolute() or (os.name == "nt" and not re.fullmatch(r"[A-Za-z]:", path.drive)):
        raise reject("workspace-path-invalid", "Provide an absolute directory path.")
    return path.resolve(strict=False)


async def _acquire(source, model, **options):
    # Join the worker even if the requesting task is cancelled. A running
    # capture continues to occupy its reservation until its thread exits.
    capture = failure = None

    async def run():
        nonlocal capture, failure
        try:
            capture = await anyio.to_thread.run_sync(partial(capture_selected, source, model, **options))
        except Exception as exc:
            failure = exc

    async with anyio.create_task_group() as tasks:
        tasks.start_soon(run)
    if isinstance(failure, (InputError, OSError, ValueError, RuntimeError)):
        raise reject(getattr(failure, "code", "workspace-invalid"),
                     "The selected model could not be captured. Check its binding and reopen the workspace.") from failure
    if failure is not None:
        raise failure
    return capture


@dataclass
class Connection:
    session: object
    captures: dict[str, tuple[WorkspaceService, RegisteredBinding]] = field(default_factory=dict)
    opening: int = 0


def registry_error(exc):
    if exc.code.startswith("corpus.workspace-registry-"):
        return reject(exc.code, "Check ~/.continuous-assurance/config.json with the CA CLI for details.")
    if exc.code in {"corpus.workspace-unassociated", "corpus.workspace-layout-unsupported", "corpus.workspace-ambiguous"}:
        return reject(exc.code, str(exc))
    return reject(exc.code, "Check the registered worktree and model directories, then reopen the workspace.")


async def binding_is_current(binding):
    try:
        return await anyio.to_thread.run_sync(binding.current)
    except InputError as exc:
        raise registry_error(exc) from exc


class WorkspaceSessions:
    def __init__(self, tooling_root, *, modeler_root=None):
        self.config = SimpleNamespace(tooling_root=Path(tooling_root).resolve(strict=True))
        self.modeler_root = modeler_root
        self.connections = {}

    def connection(self, context):
        # Each stdio lifespan owns its handles across the SDK's per-request proxies.
        identity = context.request_context.lifespan_context
        return self.connections.setdefault(identity, Connection(identity))

    async def open(self, context, source_root):
        connection = self.connection(context)
        # At capacity, reclaim retired captures before reserving another slot.
        if len(connection.captures) + connection.opening >= 16:
            for handle, (_, binding) in list(connection.captures.items()):
                if not await binding_is_current(binding):
                    connection.captures.pop(handle, None)
        if len(connection.captures) + connection.opening >= 16:
            raise reject("workspace-limit", "Close a workspace before opening another. This connection supports 16 captures, including opens in progress.")
        connection.opening += 1
        try:
            binding = await anyio.to_thread.run_sync(registered_binding, candidate(source_root))
            selection = binding.selection
            capture = await _acquire(selection.source, selection.model, selection=selection,
                                     authorized_roots=binding.directories, tooling_root=self.config.tooling_root,
                                     modeler_root=self.modeler_root)
            if (not await binding_is_current(binding)
                    or self.connections.get(connection.session) is not connection):
                raise reject("workspace-access-revoked", "The registered binding changed during capture. Reopen the workspace.")
            service = WorkspaceService.from_capture(capture)
            handle = str(uuid4())
            result = {"workspace_id": handle, "status": service.status()}
            connection.captures[handle] = service, binding
            return result
        except GraphAccessError:
            raise
        except InputError as exc:
            raise registry_error(exc) from exc
        except (OSError, ValueError, RuntimeError) as exc:
            raise reject("workspace-path-invalid", "Check the registered worktree and model directories, then reopen the workspace.") from exc
        finally:
            connection.opening -= 1

    async def select(self, context, *, workspace_id=None, snapshot_id=None):
        connection = self.connection(context)
        for handle, (service, binding) in connection.captures.items():
            if handle != workspace_id and (snapshot_id is None or service._handle is None
                                           or service._handle.graph.snapshot_id != snapshot_id):
                continue
            if not await binding_is_current(binding):
                connection.captures.pop(handle, None)
            elif handle in connection.captures and self.connections.get(connection.session) is connection:
                return service
            break
        raise GraphAccessError("snapshot-mismatch", "This handle is closed, stale, or belongs to another connection. Call open_workspace to begin again.")

    async def close(self, context, workspace_id):
        connection = self.connection(context)
        if connection.captures.pop(workspace_id, None) is None:
            raise GraphAccessError("snapshot-mismatch", "This workspace handle does not belong to the connection or is already closed.")
        return {"workspace_id": workspace_id, "closed": True}

    def disconnect(self, session):
        self.connections.pop(session, None)
