"""Supervise a command and its descendants with bounded stream handling."""

from contextlib import ExitStack, suppress
import os
import select
import selectors
import signal
import subprocess
import sys
import time


class OutputLimitError(RuntimeError):
    """A child exceeded one of its output byte limits."""


class Output:
    """Retain only bytes admitted by the per-stream and combined budgets."""

    def __init__(self, stdout_limit, stderr_limit, total_limit):
        self.streams = {"stdout": bytearray(), "stderr": bytearray()}
        self.remaining = {"stdout": stdout_limit, "stderr": stderr_limit}
        self.total = stdout_limit + stderr_limit if total_limit is None else total_limit

    def append(self, name, chunk):
        if len(chunk) > min(self.remaining[name], self.total):
            raise OutputLimitError(f"Subprocess {name} exceeded its byte limit.")
        self.streams[name].extend(chunk)
        self.remaining[name] -= len(chunk)
        self.total -= len(chunk)

    def result(self, command, returncode):
        return subprocess.CompletedProcess(command, returncode,
                                           bytes(self.streams["stdout"]), bytes(self.streams["stderr"]))


def _watch_exit(pid, selector, resources):
    """Observe exit without reaping. Keep the group ID reserved through cleanup."""
    if sys.platform == "darwin":
        events = select.kqueue()
        resources.callback(events.close)
        watch = select.kevent(pid, filter=select.KQ_FILTER_PROC, flags=select.KQ_EV_ADD | select.KQ_EV_ONESHOT,
                              fflags=select.KQ_NOTE_EXIT)
        try:
            events.control([watch], 0, 0)
        except ProcessLookupError:
            return True  # Already exited before registration.
        selector.register(events, selectors.EVENT_READ, "exit")
    elif hasattr(os, "pidfd_open"):
        try:
            descriptor = os.pidfd_open(pid)
        except OSError:
            return False  # Older kernels can still observe exit with waitid.
        resources.callback(os.close, descriptor)
        selector.register(descriptor, selectors.EVENT_READ, "exit")
    return False


def _kill_group(pid):
    try:
        os.killpg(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except PermissionError:
        # Signal the child and retry before reaping, while the group ID
        # still belongs to us. Darwin can report EPERM for an exiting group.
        with suppress(ProcessLookupError):
            os.kill(pid, signal.SIGKILL)
        try:
            os.killpg(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        except PermissionError:
            if sys.platform != "darwin":
                raise


def _run_posix(command, input, env, cwd, deadline, timeout, output, inherit_session):
    with subprocess.Popen(command, env=env, cwd=cwd, start_new_session=not inherit_session,
                          stdin=subprocess.PIPE if input else subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as process:
        group_stopped = False
        try:
            pending = memoryview(input or b"")
            with ExitStack() as resources, selectors.DefaultSelector() as selector:
                exited = _watch_exit(process.pid, selector, resources)
                poll_exit = not exited and not selector.get_map()
                for name in output.streams:
                    stream = getattr(process, name)
                    os.set_blocking(stream.fileno(), False)
                    selector.register(stream, selectors.EVENT_READ, name)
                if input:
                    os.set_blocking(process.stdin.fileno(), False)
                    selector.register(process.stdin, selectors.EVENT_WRITE, "stdin")
                while selector.get_map() or not exited:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise subprocess.TimeoutExpired(command, timeout)
                    if poll_exit and not exited:
                        exited = bool(os.waitid(os.P_PID, process.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT))
                        remaining = min(remaining, 0.02)
                    if exited and not inherit_session and not group_stopped:
                        _kill_group(process.pid)
                        group_stopped = True
                    if exited and not selector.get_map():
                        break
                    for key, _ in selector.select(remaining):
                        if key.data == "exit":
                            selector.unregister(key.fileobj)
                            exited = True
                        elif key.data == "stdin":
                            try:
                                pending = pending[os.write(key.fd, pending[:65536]):]
                            except BrokenPipeError:
                                pending = pending[:0]
                            if not pending:
                                selector.unregister(key.fileobj)
                                key.fileobj.close()
                        else:
                            chunk = os.read(key.fd, 65536)
                            if chunk:
                                output.append(key.data, chunk)
                            else:
                                selector.unregister(key.fileobj)
                                key.fileobj.close()
        finally:
            if inherit_session:
                # We own only the direct child in the caller's foreground group.
                process.kill()
            elif not group_stopped:
                _kill_group(process.pid)
            process.wait()
        return output.result(command, process.returncode)


def run_bounded(command, *, input=None, env=None, cwd=None, timeout, stdout_limit, stderr_limit,
                total_limit=None, windows_job_memory=None, posix_inherit_session=False):
    """Bound runtime and captured output. POSIX terminal clients can keep their caller's group."""
    deadline = time.monotonic() + timeout
    output = Output(stdout_limit, stderr_limit, total_limit)
    if os.name == "nt":
        try:
            from .windows_process import run_windows
        except ImportError as exc:
            raise OSError("Windows process supervision requires pywin32.") from exc
        return run_windows(command, input, env, cwd, deadline, timeout, output, windows_job_memory)
    return _run_posix(command, input, env, cwd, deadline, timeout, output, posix_inherit_session)
