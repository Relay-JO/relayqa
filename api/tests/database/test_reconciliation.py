"""The reconciliation: `rebuild-state` and its `--check` see and repair the stored stability patterns.

The drift is made past the commands, by deleting the stored patterns: the state no command makes, and the CLI's subject.
"""
import pytest
from sqlalchemy import text

from app import cli


@pytest.fixture
def three_failing_rounds(build):
    """Fail the project's one check in three rounds on one environment, closing each; the patterns follow."""
    build.check(build.section().id)
    environment = build.environment("Web")
    for _ in range(3):
        round_id = build.round(environments=[environment]).id
        build.result(round_id, "USR-001", "fail", severity="major")
        build.close(round_id)


def _patterns(raw_db) -> int:
    return raw_db.execute(text("SELECT count(*) FROM check_patterns")).scalar_one()


def _drift(raw_db) -> int:
    """Delete every stored pattern, as a write that forgot them would leave the table; return how many went."""
    gone = raw_db.execute(text("DELETE FROM check_patterns")).rowcount
    raw_db.commit()
    return gone


def test_the_check_of_a_project_that_follows_its_history_finds_nothing(three_failing_rounds, capsys):
    assert cli.main(["rebuild-state", "--check"]) == 0
    assert "differ from the history: 0 states, 0 balances and 0 patterns" in capsys.readouterr().out


def test_the_check_counts_the_patterns_that_drifted_and_changes_nothing(three_failing_rounds, raw_db, capsys):
    # Mutations: `reconciliation.differences` leaves the patterns out, or `--check` writes too; this test fails by name.
    gone = _drift(raw_db)
    assert gone >= 1
    assert cli.main(["rebuild-state", "--check"]) == 1
    assert f"0 balances and {gone} patterns" in capsys.readouterr().out
    assert _patterns(raw_db) == 0
    assert cli.main(["rebuild-state"]) == 0  # the test's end compares the stored rows with the rules


def test_the_rebuild_writes_the_patterns_again(three_failing_rounds, raw_db, capsys):
    # Mutation: `reconciliation.rebuild` leaves the patterns out; this test fails by name.
    gone = _drift(raw_db)
    assert cli.main(["rebuild-state"]) == 0
    assert f"rebuilt: 0 states, 0 balances and {gone} patterns differed from the history" in capsys.readouterr().out
    assert _patterns(raw_db) == gone
