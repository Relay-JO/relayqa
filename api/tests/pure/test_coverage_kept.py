"""The comparison of two coverage runs: the old tests against their rewrite."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("coverage_kept", ROOT / "tools" / "coverage_kept.py")
coverage_kept = importlib.util.module_from_spec(spec)
spec.loader.exec_module(coverage_kept)


def _report(files: dict, *, branch: bool = True) -> dict:
    """Return a coverage.py JSON report: for each path, its executed lines and its executed branches."""
    return {"meta": {"branch_coverage": branch},
            "files": {path: {"executed_lines": lines, "executed_branches": branches}
                      for path, (lines, branches) in files.items()}}


def test_a_rewrite_that_reaches_the_same_code_loses_nothing():
    run = _report({"app/rounds.py": ([1, 2, 5], [[2, 5], [2, -1]])})
    assert coverage_kept.lost(run, run) == []


def test_a_line_the_rewrite_no_longer_reaches_is_named():
    before = _report({"app/rounds.py": ([1, 2, 5, 9], [])})
    after = _report({"app/rounds.py": ([1, 2, 5], [])})
    assert coverage_kept.lost(before, after) == ["app/rounds.py:9"]


def test_a_branch_the_rewrite_no_longer_takes_is_named():
    # Mutation: drop the `executed_branches` line of coverage_kept.reached; this fails while the line test passes.
    before = _report({"app/rounds.py": ([1, 2, 5], [[2, 5], [2, -1]])})
    after = _report({"app/rounds.py": ([1, 2, 5], [[2, 5]])})
    assert coverage_kept.lost(before, after) == ["app/rounds.py:2->-1"]


def test_a_report_made_on_windows_names_the_same_file_as_one_made_on_linux():
    # Mutation: drop `.replace("\\", "/")` in coverage_kept.reached; the line reads as lost.
    before = _report({"app\\rounds\\rounds.py": ([3], [])})
    after = _report({"app/rounds/rounds.py": ([3], [])})
    assert coverage_kept.lost(before, after) == []


def test_lost_lines_are_ordered_by_their_number():
    before = _report({"app/a.py": ([9, 10], [])})
    after = _report({"app/a.py": ([], [])})
    assert coverage_kept.lost(before, after) == ["app/a.py:9", "app/a.py:10"]


def test_a_report_made_without_branches_is_refused():
    with pytest.raises(ValueError, match="--cov-branch"):
        coverage_kept.lost(_report({}, branch=False), _report({}))


def test_the_tool_prints_each_lost_place_and_exits_1(tmp_path, capsys):
    before, after = tmp_path / "before.json", tmp_path / "after.json"
    before.write_text(json.dumps(_report({"app/a.py": ([1, 2], [])})), encoding="utf-8")
    after.write_text(json.dumps(_report({"app/a.py": ([1], [])})), encoding="utf-8")
    assert coverage_kept.main([str(before), str(after)]) == 1
    assert capsys.readouterr().out.splitlines() == ["app/a.py:2"]


def test_the_tool_exits_0_when_the_rewrite_reaches_everything(tmp_path, capsys):
    report = tmp_path / "run.json"
    report.write_text(json.dumps(_report({"app/a.py": ([1, 2], [])})), encoding="utf-8")
    assert coverage_kept.main([str(report), str(report)]) == 0
    assert capsys.readouterr().out == ""
