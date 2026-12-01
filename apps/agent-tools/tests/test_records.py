"""Check bounded diagnostic reads from saved corpus validation reports.

These unit tests use saved report fixtures and the real CLI parser. The model
lifecycle suite covers current validation and record production.
"""
import json
import pytest
from agent_tools.construction.context import validator
from agent_tools.errors import ToolError


def test_diagnostic_pages_deliver_every_message_and_location_with_bounded_fragments(tmp_path):
    from agent_tools.validation_reports import diagnostic_page
    from agent_tools.files import encoded

    items = [{"code": f"fixture-{i}", "severity": "warning" if i == 0 else "error",
              "message": "é🙂" * (2000 if i == 1 else 20), "location": f"model/example.md#/{i}"}
             for i in range(5)]
    path = tmp_path / "report.json"
    path.write_text(json.dumps({"outcome": "fail", "coverage": "partial", "diagnostics": items}))
    cursor, received, fragments = None, [], ""
    for _ in range(200):
        page = diagnostic_page(path, max_bytes=1024, limit=2, cursor=cursor)
        validator("diagnostic_page", "records").validate(page)
        assert len((encoded(page) + "\n").encode()) <= 1024
        received.extend(page["diagnostics"])
        for part in page["fragments"]:
            assert part["offset"] == len(fragments)
            fragments += part["text"]
            if part["complete"]:
                received.append(json.loads(fragments))
                fragments = ""
        if page["complete"]:
            assert page["next_cursor"] is None
            break
        assert page["next_cursor"] != cursor
        cursor = page["next_cursor"]
    else:
        pytest.fail("Diagnostic reader did not finish")
    expected = sorted(items, key=lambda item: item["severity"] != "error")
    assert received == expected and not fragments

@pytest.mark.parametrize("change", ["content", "path"])
def test_diagnostic_cursor_rejects_changed_reports(tmp_path, change):
    from agent_tools.validation_reports import diagnostic_page

    path = tmp_path / "report.json"
    value = {"outcome": "fail", "coverage": "complete", "diagnostics": [
        {"code": "fixture", "severity": "error", "message": "Repair."}] * 3}
    path.write_text(json.dumps(value))
    cursor = diagnostic_page(path, limit=1)["next_cursor"]
    if change == "content":
        value["diagnostics"] = value["diagnostics"][:2]
    else:
        path = tmp_path / "other.json"
    path.write_text(json.dumps(value))
    with pytest.raises(ToolError, match="invalid-cursor"):
        diagnostic_page(path, cursor=cursor)

@pytest.mark.parametrize("kind,code", [
    ("report", "invalid-validation-report"), ("limit", "invalid-limit"),
    ("cursor", "invalid-cursor"), ("budget", "invalid-budget"),
])
def test_diagnostic_reader_rejects_invalid_requests(tmp_path, kind, code):
    from agent_tools.validation_reports import diagnostic_page

    path = tmp_path / "report.json"
    path.write_text("{}" if kind == "report" else json.dumps({"outcome": "pass", "coverage": "complete", "diagnostics": []}))
    args = {"limit": 0} if kind == "limit" else {"cursor": "bad"} if kind == "cursor" else {"max_bytes": 1} if kind == "budget" else {}
    with pytest.raises(ToolError, match=code):
        diagnostic_page(path, **args)


def test_validation_decoder_exhaustion_returns_coded_cli_failure(tmp_path, capsys, exhaust_json_decoder):
    from agent_tools import validation_reports
    from agent_tools.cli import main

    report = tmp_path / "report.json"
    report.write_text("{}")
    exhaust_json_decoder(validation_reports)
    assert main(["validation", "diagnostics", "--report", str(report)]) == 2
    output = capsys.readouterr()
    assert not output.out and json.loads(output.err)["error"]["code"] == "invalid-validation-report"


@pytest.mark.parametrize("grows", [False, True])
def test_cli_refuses_report_over_the_whole_file_limit(tmp_path, monkeypatch, capsys, grows):
    from continuous_assurance import repository_files
    from agent_tools import validation_reports
    from agent_tools.cli import main

    report = tmp_path / "report.json"
    report.write_bytes(b"{}" if grows else b" " * 65)
    monkeypatch.setattr(repository_files, "DEFAULT_CAPTURE_LIMITS", repository_files.CaptureLimits(file_bytes=64))
    real_open = validation_reports.open_member
    reads = []

    class GrowingReport:
        def __enter__(self):
            self.stream = real_open(report.parent, report.name)
            return self

        def __exit__(self, *exc):
            self.stream.close()

        def fileno(self):
            return self.stream.fileno()

        def read(self, size):
            reads.append(size)
            # Model growth after fstat without requiring write sharing on Windows.
            return b" " * size

    monkeypatch.setattr(validation_reports, "open_member", lambda root, name: GrowingReport())
    assert main(["validation", "diagnostics", "--report", str(report)]) == 2
    assert json.loads(capsys.readouterr().err)["error"]["code"] == "corpus.input-limit-exceeded"
    assert reads == ([65] if grows else [])
