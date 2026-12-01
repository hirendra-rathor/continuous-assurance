"""Launch a suspended Windows child with private pipes and a kill-on-close job."""

import _winapi
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
import errno
import msvcrt
import os
from pathlib import Path
import subprocess
from threading import Lock
import time

import pywintypes
import win32con
import win32event
import win32job
import win32process


def _pipe(resources):
    read, write = os.pipe()
    return (resources.enter_context(os.fdopen(read, "rb", buffering=0)),
            resources.enter_context(os.fdopen(write, "wb", buffering=0)))


@contextmanager
def _launch(command, env, cwd, streams, memory):
    executable = Path(command[0])
    if not executable.is_absolute() or executable.suffix.lower() != ".exe":
        raise OSError("Windows process supervision requires an absolute path to an .exe file.")
    with ExitStack() as resources:
        # pywin32 takes a Unicode string for the name. An empty name creates a fresh job.
        job = win32job.CreateJobObject(None, "")
        resources.callback(job.Close)
        kind = win32job.JobObjectExtendedLimitInformation
        limits = win32job.QueryInformationJobObject(job, kind)
        basic = limits["BasicLimitInformation"]
        basic["LimitFlags"] |= (win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
                                | win32job.JOB_OBJECT_LIMIT_DIE_ON_UNHANDLED_EXCEPTION)
        if memory is not None:
            basic["LimitFlags"] |= win32job.JOB_OBJECT_LIMIT_JOB_MEMORY
            limits["JobMemoryLimit"] = memory
        win32job.SetInformationJobObject(job, kind, limits)

        handles = [msvcrt.get_osfhandle(stream.fileno()) for stream in streams]
        startup = subprocess.STARTUPINFO(dwFlags=subprocess.STARTF_USESTDHANDLES,
                                         hStdInput=handles[0], hStdOutput=handles[1], hStdError=handles[2],
                                         lpAttributeList={"handle_list": handles})
        try:
            for handle in handles:
                os.set_handle_inheritable(handle, True)
            # Popen discards the primary thread handle. Use CPython's binding
            # so we can restrict inheritance AND resume only after assignment.
            process, thread, _, _ = _winapi.CreateProcess(
                command[0], subprocess.list2cmdline(command), None, None, True,
                win32con.CREATE_SUSPENDED | subprocess.CREATE_NO_WINDOW, env, os.fspath(cwd) if cwd is not None else None, startup)
        finally:
            for stream in streams:
                stream.close()
        resources.callback(_winapi.CloseHandle, process)
        resources.callback(_winapi.CloseHandle, thread)
        try:
            win32job.AssignProcessToJobObject(job, process)
        except BaseException:
            # The suspended process is still outside our job.
            _winapi.TerminateProcess(process, 1)
            _winapi.WaitForSingleObject(process, _winapi.INFINITE)
            raise
        try:
            win32process.ResumeThread(thread)
            yield process
        finally:
            job.Close()
            _winapi.WaitForSingleObject(process, _winapi.INFINITE)


def _write_input(stream, data):
    with stream:
        pending = memoryview(data)
        try:
            while pending:
                pending = pending[stream.write(pending[:65536]):]
        except OSError as exc:
            # The Windows CRT can report EINVAL when the child closes stdin.
            if exc.errno not in (errno.EPIPE, errno.EINVAL):
                raise


def _read_output(stream, name, output, lock):
    while chunk := stream.read(65536):
        with lock:
            output.append(name, chunk)


def run_windows(command, input, env, cwd, deadline, timeout, output, memory):
    try:
        with ExitStack() as resources, ThreadPoolExecutor(max_workers=3) as workers:
            if input:
                child_input, writer = _pipe(resources)
            else:
                child_input = resources.enter_context(open(os.devnull, "rb"))
            stdout, child_output = _pipe(resources)
            stderr, child_error = _pipe(resources)
            failed = win32event.CreateEvent(None, True, False, None)
            resources.callback(failed.Close)

            def wake_on_error(future):
                if future.exception() is not None:
                    win32event.SetEvent(failed)

            with _launch(command, env, cwd, (child_input, child_output, child_error), memory) as process:
                lock = Lock()
                futures = [workers.submit(_read_output, stdout, "stdout", output, lock),
                           workers.submit(_read_output, stderr, "stderr", output, lock)]
                if input:
                    futures.append(workers.submit(_write_input, writer, input))
                for future in futures:
                    future.add_done_callback(wake_on_error)
                while True:
                    left = deadline - time.monotonic()
                    if left <= 0:
                        raise subprocess.TimeoutExpired(command, timeout)
                    # Return to Python regularly so Ctrl+C can unwind the job.
                    event = win32event.WaitForMultipleObjects(
                        (failed, process), False, max(1, min(100, int(left * 1000))))
                    if event == win32event.WAIT_OBJECT_0:
                        for future in futures:
                            if future.done():
                                future.result()
                    if event == win32event.WAIT_OBJECT_0 + 1:
                        returncode = _winapi.GetExitCodeProcess(process)
                        break
            # Closing the job first releases inherited handles in descendants.
            # Readers can now finish draining the bounded kernel pipe buffers.
            for future in futures:
                future.result()
            return output.result(command, returncode)
    except pywintypes.error as exc:
        raise OSError(f"Windows process supervision failed in {exc.funcname}: {exc.strerror}") from exc
