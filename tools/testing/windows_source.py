"""Run the Windows source selection and account for every case on the runner's test volume."""

from collections import Counter, defaultdict
from html import escape
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from continuous_assurance.yaml_loader import load_yaml
from .inventory import ROOT

SELECTION = Path(__file__).with_name("windows-source.yaml")
SPELLINGS = {"case": ("Model", "MODEL"), "unicode": ("Caf\u00e9", "Cafe\u0301")}
# A test can also skip because a dependency or permission fixture is missing.
# Only a spelling prerequisite confirmed on this volume qualifies as inapplicable.
SHARED_SPELLING_SKIPS = {
    "Filesystem does not alias these case or Unicode spellings",
    "Requires filesystem spelling aliases",
    *(f"Requires a filesystem that aliases these {kind} spellings"
      for kind in ("file", "directory", "root", "storage")),
}
SPELLING_SKIPS = {
    "case": SHARED_SPELLING_SKIPS | {"Requires a case-insensitive filesystem", "Requires case-insensitive filesystem",
                                     "Requires case-insensitive directory lookup", "Filesystem does not alias case spellings"},
    "unicode": SHARED_SPELLING_SKIPS | {"Requires normalization-insensitive filesystem"},
}


def selected_cases():
    groups = load_yaml(SELECTION)
    if groups.keys() != {"windows", *SPELLINGS} or not all(groups.values()):
        raise ValueError("Expected nonempty Windows, case and Unicode test selections.")
    selected = {}
    for group, nodes in groups.items():
        for node in nodes:
            if node in selected:
                raise ValueError(f"Duplicate Windows source test: {node}")
            selected[node] = group
    return selected


def spelling_support(directory):
    observed = {}
    for group, (original, alternate) in SPELLINGS.items():
        kinds = {}
        for kind, suffix in (("file", ".txt"), ("directory", "")):
            entry = directory / (original + suffix)
            if kind == "file":
                entry.touch()
            else:
                entry.mkdir()
            alias = directory / (alternate + suffix)
            kinds[kind] = alias.exists() and alias.samefile(entry)
        observed[group] = kinds
    return observed


def case_result(matches, group, aliases):
    if not matches:
        return "not-run", "No pytest result"
    if len(matches) != 1:
        return "failed", "Multiple pytest results (see JUnit)"
    case = matches[0]
    if case.find("error") is not None or case.find("failure") is not None:
        return "failed", "See the pytest traceback in JUnit"
    skip = case.find("skipped")
    if skip is None:
        return "passed", ""
    reason = skip.get("message", "")
    if (skip.get("type") == "pytest.skip" and group in aliases and not any(aliases[group].values())
            and reason in SPELLING_SKIPS[group]):
        return "inapplicable", f"{reason}. Alternate spelling did not resolve to the existing file or directory."
    return "failed", f"Unexpected pytest skip: {reason}"


def reconcile(selected, junit, aliases):
    reported = defaultdict(list)
    if junit.is_file():
        for case in ElementTree.parse(junit).iter("testcase"):
            reported[case.get("classname"), case.get("name")].append(case)
    results = []
    for node, group in selected.items():
        filename, name = node.split("::", 1)
        classname = filename.removesuffix(".py").replace("/", ".")
        outcome, reason = case_result(reported.pop((classname, name), []), group, aliases)
        results.append(dict(node=node, group=group, outcome=outcome, reason=reason))
    extras = [f"{classname}::{name}" for classname, name in reported]
    return results, extras


def write_report(output, report):
    (output / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    counts = Counter(case["outcome"] for case in report["cases"])
    heading = ", ".join(f"{counts[outcome]} {outcome}" for outcome in ("passed", "failed", "inapplicable", "not-run"))
    lines = ["## Windows source validation", "", heading, "",
             f"{report['host']} · Python {report['python']} · {report['filesystem']} · `{report['revision']}`", "",
             "| Group | Pytest case | Result | Reason |", "| --- | --- | --- | --- |"]
    for case in report["cases"]:
        node = escape(case["node"]).replace("|", "&#124;")
        reason = escape(case["reason"]).replace("|", "&#124;").replace("\n", " ")
        lines.append(f"| {case['group']} | <code>{node}</code> | {case['outcome']} | {reason} |")
    if report["unexpected"]:
        lines.extend(["", "Unexpected pytest results are listed in results.json."])
    summary = "\n".join(lines) + "\n"
    (output / "summary.md").write_text(summary, encoding="utf-8")
    if "GITHUB_STEP_SUMMARY" in os.environ:
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as stream:
            stream.write(summary)
    print(heading, flush=True)


def ntfs_volume(root):
    if os.name != "nt":
        raise SystemExit("Run Windows source validation on a native Windows host.")
    import win32api

    filesystem = win32api.GetVolumeInformation(root.anchor)[-1]
    if filesystem != "NTFS":
        raise SystemExit(f"The selected Windows regressions require NTFS. Observed {filesystem} at {root}.")
    return filesystem


def main(output):
    selected = selected_cases()
    ntfs_volume(ROOT)
    with TemporaryDirectory() as temp:
        root = Path(temp)
        filesystem = ntfs_volume(root)
        output.mkdir(parents=True)
        junit = output / "windows-source.xml"
        aliases = spelling_support(root)
        args = root / "selection.txt"
        args.write_text("\n".join(selected) + "\n", encoding="utf-8")
        run = subprocess.run([sys.executable, "-m", "pytest", "-ra", f"--basetemp={root / 'pytest'}",
                              f"--junitxml={junit}", f"@{args}"], cwd=ROOT, env={**os.environ, "PYTEST_ADDOPTS": ""})
        # Open handles or directory permissions can prevent cleanup after pytest finishes.
        cases, extras = reconcile(selected, junit, aliases)
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        host = f"Windows {platform.win32_edition()} {platform.version()} ({platform.machine()})"
        write_report(output, dict(revision=revision, host=host, image=os.environ.get("ImageOS"),
                                  image_version=os.environ.get("ImageVersion"), python=platform.python_version(),
                                  filesystem=filesystem, aliases=aliases, cases=cases, unexpected=extras,
                                  pytest_exit=run.returncode))
    return run.returncode or int(bool(extras) or any(c["outcome"] not in {"passed", "inapplicable"} for c in cases))


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]).resolve()))
