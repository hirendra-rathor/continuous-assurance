"""Qualify policy resource enforcement with bounded real child processes.

The shared runner is exercised with finite allocations, small output floods and
short sleepers. Real OPA compatibility is covered by the neighboring policy
runtime and maintained-policy suites. Linux and Windows exercise kernel memory
enforcement. The plan-build probe checks the platform null device with real OPA.
"""

from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
import os
from pathlib import Path
import selectors
import signal
import subprocess
import sys
import time

import pytest

from continuous_assurance.contract_validation import policy_process as process
from continuous_assurance.contract_validation.policy_executable import PolicyEvaluatorError, opa_executable


def python(code):
    return [sys.executable, "-I", "-c", code]


@pytest.mark.parametrize("stream", ["stdout", "stderr"])
def test_output_limit_stops_and_reaps_the_process(monkeypatch, stream):
    monkeypatch.setattr(process, "POLICY_STDOUT_BYTES", 1024)
    monkeypatch.setattr(process, "POLICY_STDERR_BYTES", 1024)
    with pytest.raises(process.PolicyResourceError, match="output byte limit"):
        process.run_policy(python(f'import sys; sys.{stream}.write("x" * 100000)'))


@pytest.mark.skipif(os.name == "nt", reason="POSIX process groups")
def test_exiting_group_permission_race_preserves_the_resource_failure(monkeypatch):
    monkeypatch.setattr(process, "POLICY_STDOUT_BYTES", 1024)
    original = os.killpg
    calls = []

    def exiting_group(pid, signal):
        calls.append(pid)
        if len(calls) == 1:
            raise PermissionError("Exiting process group")
        return original(pid, signal)

    monkeypatch.setattr(os, "killpg", exiting_group)
    with pytest.raises(process.PolicyResourceError, match="output byte limit"):
        process.run_policy(python('print("x" * 100000)'))
    assert len(calls) == 2 and calls[0] == calls[1]


@pytest.mark.skipif(os.name == "nt", reason="POSIX pipe selectors")
def test_output_overflow_after_the_child_exits_preserves_the_resource_failure(monkeypatch):
    class LateRead(selectors.DefaultSelector):
        def select(self, timeout=None):
            time.sleep(0.5)
            return super().select(timeout)

    monkeypatch.setattr(selectors, "DefaultSelector", LateRead)
    monkeypatch.setattr(process, "POLICY_STDOUT_BYTES", 1024)
    with pytest.raises(process.PolicyResourceError, match="output byte limit"):
        process.run_policy(python('import os; os.write(1, b"x" * 2048)'))


def test_aggregate_budget_spans_commands_and_nested_scopes(monkeypatch):
    monkeypatch.setattr(process, "POLICY_TOTAL_SECONDS", 0.25)
    with process.policy_execution_scope() as budget:
        first = process.run_policy(python('print("first")'))
        assert first.stdout.splitlines() == ["first"] and 0 < budget.remaining < 0.25
        with process.policy_execution_scope() as nested:
            assert nested is budget
            with pytest.raises(process.PolicyResourceError, match="aggregate"):
                process.run_policy(python('import time; time.sleep(2)'))
        with pytest.raises(process.PolicyResourceError, match="aggregate"):
            process.run_policy(python('raise AssertionError("must not launch")'))
    assert process.run_policy(python('print("independent")')).returncode == 0


def test_copied_context_cannot_share_mutable_budget_across_threads():
    with process.policy_execution_scope() as parent:
        context = copy_context()
        def child():
            with process.policy_execution_scope() as own:
                assert own is not parent
                own.deadline = time.monotonic()
        with ThreadPoolExecutor(max_workers=1) as pool:
            pool.submit(context.run, child).result()
        assert parent.remaining == process.POLICY_TOTAL_SECONDS


def test_timeout_cleans_up_a_descendant_with_inherited_pipes(tmp_path, monkeypatch):
    marker = tmp_path / "late-child"
    ready = tmp_path / "started-child"
    monkeypatch.setattr(process, "POLICY_PROCESS_SECONDS", 1)
    child = (f'import time; from pathlib import Path; Path({str(ready)!r}).touch(); '
             f'time.sleep(2); Path({str(marker)!r}).touch()')
    script = f'import subprocess,sys,time; subprocess.Popen([sys.executable,"-I","-c",{child!r}]); time.sleep(4)'
    with pytest.raises(process.PolicyResourceError, match="per-process"):
        process.run_policy(python(script))
    time.sleep(1.2)
    assert ready.exists() and not marker.exists()


@pytest.mark.skipif(os.name == "nt", reason="POSIX interval signals")
def test_real_interruption_reaps_the_child_and_stops_its_descendant(tmp_path, monkeypatch):
    ready, marker, pid_file = (tmp_path / name for name in ("ready", "late", "pid"))
    descendant = (f'from pathlib import Path; import time; Path({str(ready)!r}).touch(); '
                  f'time.sleep(1); Path({str(marker)!r}).touch()')
    child = (f'import os,subprocess,sys,time; from pathlib import Path; '
             f'Path({str(pid_file)!r}).write_text(str(os.getpid())); '
             f'subprocess.Popen([sys.executable,"-I","-c",{descendant!r}]); time.sleep(5)')

    class InterruptWhenReady(selectors.DefaultSelector):
        armed = False

        def select(self, timeout=None):
            if ready.exists() and not self.armed:
                self.armed = True
                signal.setitimer(signal.ITIMER_REAL, 0.05)
            return super().select(min(timeout, 0.05))

    def interrupt(*_):
        raise KeyboardInterrupt

    assert signal.getitimer(signal.ITIMER_REAL) == (0.0, 0.0)
    previous = signal.signal(signal.SIGALRM, interrupt)
    monkeypatch.setattr(selectors, "DefaultSelector", InterruptWhenReady)
    try:
        with pytest.raises(KeyboardInterrupt):
            process.run_policy(python(child))
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)
    with pytest.raises(ChildProcessError):
        os.waitpid(int(pid_file.read_text()), os.WNOHANG)
    time.sleep(1.1)
    assert ready.exists() and not marker.exists()


@pytest.mark.skipif(os.name == "nt", reason="POSIX file limits")
def test_file_limit_and_environment_isolation(tmp_path, monkeypatch):
    monkeypatch.setenv("OPA_UNDECLARED_TEST_STATE", "private")
    monkeypatch.setattr(process, "POLICY_FILE_BYTES", 8192)
    path = tmp_path / "bounded-file"
    result = process.run_policy(python(
        f'import os; from pathlib import Path; assert "OPA_UNDECLARED_TEST_STATE" not in os.environ; '
        f'Path({str(path)!r}).write_bytes(b"x" * 65536)'))
    assert result.returncode != 0 and path.stat().st_size <= 8192


@pytest.mark.parametrize("kind", ["RLIMIT_FSIZE", "RLIMIT_AS"])
@pytest.mark.skipif(os.name == "nt", reason="POSIX resource limits")
def test_launcher_preserves_stricter_inherited_limits(kind):
    if kind == "RLIMIT_AS" and not sys.platform.startswith("linux"):
        pytest.skip("Address-space limits are enforced on Linux only")
    soft, hard = (4096, 8192) if kind == "RLIMIT_FSIZE" else (128 * 1024**2, 256 * 1024**2)
    check = f'import resource; assert resource.getrlimit(resource.{kind}) == ({soft}, {hard}); print("preserved")'
    launcher = [sys.executable, "-I", str(Path(process.__file__).with_name("policy_child.py")),
                str(process.POLICY_MEMORY_BYTES), str(process.POLICY_FILE_BYTES), *python(check)]
    wrapper = (f'import os, resource; resource.setrlimit(resource.{kind}, ({soft}, {hard})); '
               f'os.execv({sys.executable!r}, {launcher!r})')
    result = subprocess.run(python(wrapper), capture_output=True, text=True, timeout=5)
    assert result.returncode == 0, result.stderr
    assert result.stdout == "preserved\n"


@pytest.mark.skipif(sys.platform not in ("linux", "win32"), reason="No qualified hard memory bound on this host")
def test_actual_kernel_memory_limit_rejects_a_finite_allocation(monkeypatch):
    monkeypatch.setattr(process, "POLICY_MEMORY_BYTES", 64 * 1024 * 1024)
    result = process.run_policy(python('bytearray(96 * 1024 * 1024)'))
    assert result.returncode != 0 and "MemoryError" in result.stderr


def test_real_opa_runs_with_production_resource_settings():
    result = process.run_policy([opa_executable(), "eval", "count(numbers.range(1, 10000))"])
    assert result.returncode == 0 and '10000' in result.stdout


def test_policy_environment_and_input_are_isolated(monkeypatch):
    monkeypatch.setenv("OPA_UNDECLARED_TEST_STATE", "private")
    probe = ('import os, sys; assert "OPA_UNDECLARED_TEST_STATE" not in os.environ; '
             'sys.stdout.buffer.write(sys.stdin.buffer.read())')
    completed = process.run_policy(python(probe), input="héllo")
    assert (completed.returncode, completed.stdout) == (0, "héllo")


def test_real_opa_builds_valid_entrypoint_to_null_device_and_rejects_missing_one(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    module = tmp_path / "entry point.rego"
    module.write_text("package probe\nvalue := 1\n", encoding="utf-8")
    command = [opa_executable(), "build", "--target=plan", "--output", os.devnull, str(module), "--entrypoint"]
    good = process.run_policy([*command, "probe/value"])
    assert good.returncode == 0, good.stderr
    bad = process.run_policy([*command, "probe/missing"])
    assert bad.returncode and "does not refer to a rule" in bad.stderr + bad.stdout
    assert list(tmp_path.iterdir()) == [module]


@pytest.mark.parametrize("exit_code", [0, 7])
def test_child_exit_stops_descendant_holding_pipes(tmp_path, exit_code):
    marker = tmp_path / "late"
    descendant = f'import time; from pathlib import Path; time.sleep(1); Path({str(marker)!r}).touch()'
    child = (f'import subprocess, sys; subprocess.Popen([sys.executable, "-I", "-c", {descendant!r}]); '
             f'print("done"); sys.exit({exit_code})')
    result = process.run_policy(python(child))
    assert (result.stdout.splitlines(), result.returncode) == (["done"], exit_code)
    time.sleep(1.1)
    assert not marker.exists()


@pytest.mark.skipif(os.name != "nt", reason="Windows job assignment")
def test_overlapping_launches_use_independent_windows_jobs(monkeypatch):
    import win32job

    assign = win32job.AssignProcessToJobObject
    outer_process = None

    def check_job(job, child):
        nonlocal outer_process
        assign(job, child)
        if outer_process is None:
            outer_process = child
            assert process.run_policy(python("pass")).returncode == 0
        else:
            assert not win32job.IsProcessInJob(outer_process, job)

    monkeypatch.setattr(win32job, "AssignProcessToJobObject", check_job)
    assert process.run_policy(python("pass")).returncode == 0
    assert outer_process is not None


@pytest.mark.skipif(os.name != "nt", reason="Windows job exception handling")
def test_windows_job_suppresses_fault_dialogs_before_child_runs(monkeypatch):
    import win32job

    assign = win32job.AssignProcessToJobObject
    flags = []

    def check_job(job, child):
        assign(job, child)
        limits = win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation)
        flags.append(limits["BasicLimitInformation"]["LimitFlags"])

    monkeypatch.setattr(win32job, "AssignProcessToJobObject", check_job)
    assert process.run_policy(python("pass")).returncode == 0
    assert len(flags) == 1 and flags[0] & win32job.JOB_OBJECT_LIMIT_DIE_ON_UNHANDLED_EXCEPTION


@pytest.mark.skipif(os.name != "nt", reason="Windows process creation")
@pytest.mark.parametrize("name", ["opa.cmd", "opa.bat", "opa.exe"])
def test_windows_launcher_requires_absolute_native_executable(tmp_path, name):
    path = tmp_path / name
    marker = tmp_path / "started"
    path.write_text(f'@echo off\necho ran > "{marker}"\n')
    command = name if path.suffix == ".exe" else str(path)
    with pytest.raises(PolicyEvaluatorError, match="absolute path to an .exe"):
        process.run_policy([command])
    assert not marker.exists()


@pytest.mark.skipif(os.name != "nt", reason="Windows job assignment")
def test_windows_job_assignment_failure_never_runs_child(tmp_path, monkeypatch):
    import pywintypes
    import win32job
    marker = tmp_path / "started"

    def denied(*_):
        raise pywintypes.error(5, "AssignProcessToJobObject", "Access denied")

    monkeypatch.setattr(win32job, "AssignProcessToJobObject", denied)
    with pytest.raises(PolicyEvaluatorError, match="AssignProcessToJobObject"):
        process.run_policy(python(f"from pathlib import Path; Path({str(marker)!r}).touch()"))
    assert not marker.exists()


@pytest.mark.skipif(os.name != "nt", reason="Windows job cleanup on interruption")
def test_windows_interruption_stops_child_and_descendant(tmp_path, monkeypatch):
    import win32event
    marker, ready = tmp_path / "late", tmp_path / "ready"
    descendant = (f'from pathlib import Path; import time; Path({str(ready)!r}).touch(); '
                  f'time.sleep(1); Path({str(marker)!r}).touch()')
    child = (f'import subprocess, sys, time; subprocess.Popen([sys.executable, "-I", "-c", {descendant!r}]); '
             'time.sleep(10)')
    wait = win32event.WaitForMultipleObjects

    def interrupt_when_ready(*args):
        if ready.exists():
            raise KeyboardInterrupt
        return wait(*args)

    monkeypatch.setattr(win32event, "WaitForMultipleObjects", interrupt_when_ready)
    with pytest.raises(KeyboardInterrupt):
        process.run_policy(python(child))
    time.sleep(1.1)
    assert ready.exists() and not marker.exists()

@pytest.mark.skipif(os.name != "nt", reason="Windows environment block")
def test_missing_system_root_is_an_evaluator_error(monkeypatch):
    monkeypatch.delenv("SystemRoot")
    with pytest.raises(PolicyEvaluatorError, match="SystemRoot"):
        process.run_policy(python("pass"))
