"""Qualify the developer timing session with real small compiler/OPA inputs.

These integration cases verify retained-stage reuse and production-equivalent
qualification. Timer cases exercise interruption and child cleanup rather than
policy semantics, which remain covered by the integrity suites.
Policy export cases replay real OPA inputs and preserve the destination on
evaluator prerequisite failures.
"""

import os
from dataclasses import replace
import io
import json
import signal
import subprocess
import sys

import pytest

from continuous_assurance.corpus_snapshots import build_corpus
from continuous_assurance.contract_validation.schemas import payload_validation_scope
from continuous_assurance.contract_validation import policy_process, policy_runtime
from tools.corpus_timing.measure import BudgetExpired, Recorder, deadline
from tools.corpus_timing.session import TimingSession
from tests.integration.runtime.workspace_support import prepare_workspace_inputs


def test_stages_reuse_capture_and_qualify_real_evidence(validation_inputs, monkeypatch, tmp_path):
    inputs = prepare_workspace_inputs(validation_inputs)
    events = []
    session = TimingSession(source_root=inputs.corpus, tooling_root=inputs.tooling, emit=events.append)
    with payload_validation_scope():
        session.batch(["workspace", "capture", "parse", "policies", "prepare", "compile", "source", "graph", "availability", "snapshot"])
    original = build_corpus(session.selection, tooling_root=inputs.tooling)
    assert session.values["snapshot"].graph_facts == original.graph_facts
    assert session.values["snapshot"].validation_result == original.validation_result
    assert session.values["snapshot"].snapshot is not None
    handle = session.run("access")
    assert handle.graph.snapshot_id == session.values["snapshot"].snapshot.id
    assert handle.selection_context == session.values["workspace"].context
    assert any(event.get("name") == "opa-process" for event in events)

    # A selected policy is diagnostic-only and leaves complete phase evidence intact.
    graph = session.values["graph"]
    session.policy("data.corpus.integrity.relationships.diagnostics")
    assert session.values["graph"] is graph
    assert session.policy("data.corpus.integrity.relationships.diagnostics", perspective="queue-system:architecture").complete
    replay = tmp_path / "policy-replay"
    entrypoint = "data.corpus.integrity.relationships.diagnostics"
    opa = policy_runtime.opa_executable()
    with policy_runtime.opa_execution_scope(str(tmp_path / "absent-opa")):
        with pytest.raises(policy_runtime.PolicyEvaluatorError, match="set OPA"):
            session.export_policy(entrypoint, replay)
    assert not replay.exists()
    with policy_runtime.opa_execution_scope(opa):
        session.export_policy(entrypoint, replay)
    command = json.loads((replay / "replay.json").read_text())["command"]
    assert command[0] == opa
    result = json.loads(subprocess.check_output(command))
    assert result["result"][0]["expressions"][0]["value"] == []
    compiled = session.values["compile"]
    session.values["compile"] = replace(compiled, scopes=())
    with pytest.raises(ValueError, match="dependency scopes completely"):
        session.policy_input("data.corpus.integrity.relationships.diagnostics", "queue-system:architecture")
    session.values["compile"] = compiled

    # Snapshot assembly reuses completed upstream values, including availability.
    from continuous_assurance.corpus_snapshots import preparation
    def forbidden(*args, **kwargs):
        raise AssertionError("Snapshot assembly repeated an upstream stage")
    monkeypatch.setattr(preparation, "compile_sources", forbidden)
    session.run("snapshot")
    assert session.values["snapshot"].snapshot is not None

    session.run("parse")
    assert set(session.values) == {"workspace", "capture", "parse", "policies"}
    with pytest.raises(ValueError, match="prerequisite"):
        session.run("snapshot")


def test_budget_failure_discards_target_and_dependents_but_retains_inputs(tmp_path):
    events = []
    session = TimingSession(source_root=tmp_path, tooling_root=tmp_path, emit=events.append)
    session.values.update(capture=object(), parse=object(), prepare=object(), compile=object())
    def interrupted():
        raise BudgetExpired("bounded")
    session._parse = interrupted
    with pytest.raises(BudgetExpired):
        session.run("parse")
    assert list(session.values) == ["capture"]
    assert events[-1]["status"] == "budget-exceeded"


def test_deadline_kills_and_reaps_subprocess(monkeypatch):
    processes = []
    popen = subprocess.Popen

    def start(*args, **kwargs):
        process = popen(*args, **kwargs)
        processes.append(process)
        communicate = process.communicate

        def interrupt(*args, **kwargs):
            # Arm the short deadline only after Popen has returned a PID and
            # subprocess.run has entered its exception-cleanup boundary.
            signal.setitimer(signal.ITIMER_REAL, 0.05)
            return communicate(*args, **kwargs)

        process.communicate = interrupt
        return process

    monkeypatch.setattr(subprocess, "Popen", start)
    with pytest.raises(BudgetExpired):
        with deadline(30):
            subprocess.run([sys.executable, "-c", "import time; time.sleep(60)"], check=True)
    assert len(processes) == 1
    assert processes[0].returncode is not None
    with pytest.raises(ProcessLookupError):
        os.kill(processes[0].pid, 0)


def test_missing_opa_does_not_consume_evidence_path(tmp_path, monkeypatch, capsys):
    from tools.corpus_timing.__main__ import main

    # Contributor setup supplies OPA explicitly without extending shell PATH.
    monkeypatch.setenv("OPA", policy_runtime.opa_executable())
    monkeypatch.setenv("PATH", "")
    output = tmp_path / "evidence.jsonl"
    arguments = ["corpus-timing", "--source-root", str(tmp_path), "--output", str(output)]
    monkeypatch.setattr(sys, "argv", [*arguments, "--opa", str(tmp_path / "missing-opa")])
    with pytest.raises(SystemExit) as failure:
        main()
    assert failure.value.code == 2
    assert "Cannot inspect OPA executable" in capsys.readouterr().err
    assert not output.exists()

    monkeypatch.setattr(sys, "argv", arguments)
    monkeypatch.setattr(sys, "stdin", io.StringIO("quit\n"))
    main()
    records = [json.loads(line) for line in output.read_text().splitlines()]
    assert records[0]["event"] == "environment"
    assert records[0]["opa_version"]
    contents = output.read_bytes()
    with pytest.raises(FileExistsError):
        main()
    assert output.read_bytes() == contents


def test_recorder_preserves_nested_parent_and_failure():
    events = []
    recorder = Recorder(events.append)
    with pytest.raises(ValueError, match="failure"):
        recorder.call("outer", lambda: recorder.call("inner", lambda: (_ for _ in ()).throw(ValueError("failure"))))
    finishes = [event for event in events if event["event"] == "finish"]
    assert finishes[0]["parent"] == finishes[1]["id"]
    assert all(item["status"] == "error" and item["seconds"] >= 0 for item in finishes)


@pytest.mark.parametrize("failure", ["exit", "timeout", "output"])
def test_opa_process_events_preserve_production_limits_and_failures(monkeypatch, failure):
    events = []
    recorder = Recorder(events.append)
    command = [policy_runtime.opa_executable(), "eval", "--format=json", "--strict-builtin-errors",
               "1 / 0" if failure == "exit" else "1"]
    payload = '{"label":"é"}'
    if failure == "timeout":
        monkeypatch.setattr(policy_process, "POLICY_PROCESS_SECONDS", 0.001)
    elif failure == "output":
        monkeypatch.setattr(policy_process, "POLICY_STDOUT_BYTES", 32)
    with recorder.policies():
        def evaluate():
            return policy_runtime.run_policy(command, input=payload)
        if failure == "exit":
            assert recorder.call("parent", evaluate).returncode != 0
        else:
            with pytest.raises(policy_process.PolicyResourceError):
                recorder.call("parent", evaluate)
    starts = [event for event in events if event["event"] == "start"]
    assert [event["name"] for event in starts] == ["parent", "opa-process"]
    assert starts[1]["parent"] == starts[0]["id"]
    assert starts[1]["operation"] == "eval" and starts[1]["entrypoint"] == command[-1]
    assert starts[1]["input_bytes"] == len(payload.encode("utf-8"))
    error, = (event for event in events if event["event"] == "opa-error")
    if failure == "exit":
        assert error["returncode"] != 0 and (error["stdout"] or error["stderr"])
    else:
        assert error["error_type"] == "PolicyResourceError"
        assert ("time limit" if failure == "timeout" else "output byte limit") in error["message"]
    finish, = (event for event in events if event["event"] == "finish" and event["name"] == "opa-process")
    assert finish["status"] == ("complete" if failure == "exit" else "error")


@pytest.mark.parametrize("seconds", [0, -1, float("inf"), float("nan")])
def test_deadline_rejects_unbounded_or_nonpositive_budgets(seconds):
    with pytest.raises(ValueError, match="positive"):
        with deadline(seconds):
            pytest.fail("Invalid budgets must not run a probe")
