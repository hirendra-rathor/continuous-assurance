"""Check Windows source-test accounting against retained pytest results at component scope."""

from collections import Counter
from xml.etree import ElementTree

import pytest

from tools.testing.windows_source import case_result, reconcile, selected_cases


def test_windows_selection_and_junit_reconcile_each_parameter_once(tmp_path):
    selected = selected_cases()
    assert Counter(selected.values()) == {"windows": 36, "case": 42, "unicode": 10}
    junit = tmp_path / "results.xml"
    selection = {"tests/test_example.py::test_case[a.py]": "case", "tests/test_example.py::test_other": "windows"}
    junit.write_text('<testsuite><testcase classname="tests.test_example" name="test_case[a.py]"/>'
                     '<testcase classname="tests.test_example" name="unplanned"/></testsuite>')
    results, extras = reconcile(selection, junit, {})
    assert [(r["node"], r["outcome"]) for r in results] == list(zip(selection, ["passed", "not-run"], strict=True))
    assert extras == ["tests.test_example::unplanned"]


@pytest.mark.parametrize("group,file_alias,dir_alias,kind,reason,expected", [
    ("unicode", False, False, "pytest.skip", "Requires normalization-insensitive filesystem", "inapplicable"),
    ("unicode", True, False, "pytest.skip", "Requires normalization-insensitive filesystem", "failed"),
    ("case", True, True, "pytest.skip", "Requires case-insensitive filesystem", "failed"),
    ("windows", False, False, "pytest.skip", "Requires a case-insensitive filesystem", "failed"),
    ("unicode", False, False, "pytest.skip", "Missing runtime", "failed"),
    ("unicode", False, False, "pytest.skip", "Requires case-insensitive filesystem", "failed"),
    ("unicode", False, False, "pytest.xfail", "Requires normalization-insensitive filesystem", "failed"),
])
def test_only_a_measured_spelling_prerequisite_can_excuse_a_skip(group, file_alias, dir_alias, kind, reason, expected):
    case = ElementTree.Element("testcase")
    ElementTree.SubElement(case, "skipped", type=kind, message=reason)
    aliases = {"case": {"file": file_alias, "directory": dir_alias},
               "unicode": {"file": file_alias, "directory": dir_alias}}
    outcome, diagnostic = case_result([case], group, aliases)
    assert outcome == expected and reason in diagnostic


@pytest.mark.parametrize("element", ["failure", "error", "duplicate"])
def test_unsuccessful_and_duplicate_results_cannot_pass(element):
    case = ElementTree.Element("testcase")
    if element == "duplicate":
        matches = [case, case]
    else:
        ElementTree.SubElement(case, element)
        matches = [case]
    assert case_result(matches, "windows", {})[0] == "failed"
