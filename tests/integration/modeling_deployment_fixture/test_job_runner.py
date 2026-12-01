"""Integration checks for the Job Runner deployment-qualification source fixture.

Exercise its public CLI, persistence, and diagnostic contract as the qualification
oracle. These tests never launch modeling hosts or validate generated models.
"""

import json
from pathlib import Path
import subprocess
import sys

import pytest

SOURCE = Path(__file__).parent / "fixtures/job_runner"


def invoke(store, *args):
    result = subprocess.run(
        [sys.executable, "-B", "-m", "job_runner", "--store", str(store), *args],
        cwd=SOURCE, text=True, capture_output=True, timeout=10,
    )
    return result.returncode, json.loads(result.stdout)


@pytest.mark.parametrize("operation,text,result", [
    ("uppercase", "Hello world", "HELLO WORLD"),
    ("sum-integers", "3, 7, -2", 8),
    ("uppercase", "a" * 200, "A" * 200),
])
def test_submit_execute_inspect(tmp_path, operation, text, result):
    store = tmp_path / "jobs.json"
    code, submitted = invoke(store, "submit", "job-1", operation, text)
    assert code == 0 and submitted["job"]["status"] == "queued"
    assert submitted["job"]["result"] is None and submitted["job"]["error"] is None
    code, executed = invoke(store, "run", "job-1")
    assert code == 0 and executed["job"]["status"] == "succeeded"
    assert executed["job"]["result"] == result
    assert invoke(store, "show", "job-1") == (0, executed)
    before = store.read_bytes()
    assert invoke(store, "run", "job-1")[1]["error"]["code"] == "job-not-queued"
    assert store.read_bytes() == before


@pytest.mark.parametrize("args,diagnostic", [
    (("submit", " ", "uppercase", "hello"), "invalid-id"),
    (("submit", "job-1", "unknown", "hello"), "unknown-operation"),
    (("submit", "job-1", "uppercase", ""), "invalid-input"),
    (("submit", "job-1", "uppercase", "a" * 201), "invalid-input"),
    (("run", "missing"), "job-not-found"),
    (("show", "missing"), "job-not-found"),
    (("submit",), "invalid-command"),
])
def test_request_rejection_does_not_create_store(tmp_path, args, diagnostic):
    store = tmp_path / "jobs.json"
    code, output = invoke(store, *args)
    assert code == 1 and output["error"]["code"] == diagnostic
    assert not store.exists()


def test_failed_execution_duplicate_and_running_are_preserved(tmp_path):
    store = tmp_path / "jobs.json"
    assert invoke(store, "submit", "bad", "sum-integers", "3, nope, 7")[0] == 0
    before = store.read_bytes()
    code, output = invoke(store, "submit", "bad", "uppercase", "hello")
    assert code == 1 and output["error"]["code"] == "duplicate-id"
    assert store.read_bytes() == before
    code, output = invoke(store, "run", "bad")
    assert code == 1 and output["job"]["status"] == "failed"
    assert output["job"]["error"]["code"] == "invalid-number-list"
    assert invoke(store, "show", "bad") == (0, output)
    before = store.read_bytes()
    assert invoke(store, "run", "bad")[1]["error"]["code"] == "job-not-queued"
    assert store.read_bytes() == before
    jobs = json.loads(before)
    jobs["bad"].update(status="running", error=None)
    store.write_text(json.dumps(jobs))
    before = store.read_bytes()
    assert invoke(store, "run", "bad")[1]["error"]["code"] == "job-not-queued"
    assert store.read_bytes() == before


def test_loaded_unavailable_operation_fails_during_execution(tmp_path):
    store = tmp_path / "jobs.json"
    store.write_text(json.dumps({"legacy": {
        "id": "legacy", "operation": "removed-operation", "input": "hello",
        "status": "queued", "result": None, "error": None,
    }}))
    code, observed = invoke(store, "show", "legacy")
    assert code == 0 and observed["job"]["operation"] == "removed-operation"
    code, executed = invoke(store, "run", "legacy")
    assert code == 1 and executed["job"]["status"] == "failed"
    assert executed["job"]["result"] is None
    assert executed["job"]["error"]["code"] == "unknown-operation"
    assert invoke(store, "show", "legacy") == (0, executed)


@pytest.mark.parametrize("content", ["{", "[]", '{"job-1": {}}'])
def test_invalid_store_is_preserved(tmp_path, content):
    store = tmp_path / "jobs.json"
    store.write_text(content)
    code, output = invoke(store, "submit", "job-1", "uppercase", "hello")
    assert code == 1 and output["error"]["code"] == "store-invalid"
    assert store.read_text() == content


def test_store_io_diagnostics(tmp_path):
    code, output = invoke(tmp_path, "show", "job-1")
    assert code == 1 and output["error"]["code"] == "store-read"
    store = tmp_path / "absent/jobs.json"
    code, output = invoke(store, "submit", "job-1", "uppercase", "hello")
    assert code == 1 and output["error"]["code"] == "store-write"
    assert not store.exists()
