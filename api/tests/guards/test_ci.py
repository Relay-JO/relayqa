"""CI's workflow and the server's shards: each test in one shard, each job held by gate."""
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from tests import conftest

ROOT = Path(__file__).resolve().parents[3]
WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"
NODEIDS = [f"tests/test_example.py::test_{number}" for number in range(200)]


def _kept(chosen: str | None) -> set[str]:
    """Return the node ids of NODEIDS that `--shard <chosen>` keeps."""
    tests = [SimpleNamespace(nodeid=nodeid) for nodeid in NODEIDS]
    config = SimpleNamespace(getoption=lambda _name: chosen, hook=SimpleNamespace(pytest_deselected=lambda **_: None))
    conftest.pytest_collection_modifyitems(config, tests)
    return {test.nodeid for test in tests}


def test_every_test_is_kept_by_exactly_one_shard():
    # Mutation: `% total + 1` becomes `% total` in conftest.shard_of; shard 5 keeps nothing, and one shard's tests
    # run nowhere.
    shards = [_kept(f"{index}/5") for index in range(1, 6)]
    assert all(shards), "a shard keeps no test"
    assert sorted(nodeid for shard in shards for nodeid in shard) == sorted(NODEIDS)


def test_no_shard_keeps_every_test():
    # the twin: with no --shard the run keeps everything
    assert _kept(None) == set(NODEIDS)


def test_a_shard_past_the_total_is_refused():
    with pytest.raises(pytest.UsageError):
        _kept("6/5")


def test_gate_needs_every_other_job():
    # Mutation: drop `web` from gate's `needs` in ci.yml; this fails naming it.
    text = WORKFLOW.read_text(encoding="utf-8")
    jobs = set(re.findall(r"^  ([a-z][a-z-]*):\s*$", text.split("\njobs:\n", 1)[1], re.MULTILINE))
    assert {"guards", "api", "web", "gate"} <= jobs, f"the guard read no job: {jobs}"
    needs = re.search(r"^  gate:\n(?:    .*\n)*?    needs: \[([^\]]*)\]", text, re.MULTILINE)
    assert needs, "gate has no needs line"
    assert {name.strip() for name in needs.group(1).split(",")} == jobs - {"gate"}


def _job(text: str, name: str) -> str:
    """Return the lines of one job of the workflow."""
    return re.search(rf"^  {name}:\n((?:    .*\n|\s*\n)*)", text, re.MULTILINE).group(1)


def test_the_guards_job_runs_the_folders_the_api_job_leaves_out():
    # Mutation: drop `--ignore=tests/pure` from the api job in ci.yml; tests/pure would run twice, and this fails.
    # Mutation: drop `--ignore=tests/performance`; the large project's folder would run on CI, and this fails.
    # Mutation: add a second `pytest` command to the guards job in ci.yml; this fails.
    # Mutation: add a `-m` expression to the api job; the job would select by a mark too; this fails.
    text = WORKFLOW.read_text(encoding="utf-8")
    guards = re.findall(r"-m pytest (.*)$", _job(text, "guards"), re.MULTILINE)
    api = re.findall(r"-m pytest (.*)$", _job(text, "api"), re.MULTILINE)
    assert len(guards) == 1 and len(api) == 1, (guards, api)
    folders = set(guards[0].split())
    assert folders == {"tests/guards", "tests/pure"}
    # the large project's folder runs nowhere on CI: on the owner's machine alone
    assert set(re.findall(r"--ignore=(\S+)", api[0])) == folders | {"tests/performance"}
    # the api job selects by folder alone: pytest.ini holds `-m "not performance"`, and the folder is left out by path
    assert "-m" not in api[0].split()
