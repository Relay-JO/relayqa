"""Hot spots: each section's tickets, failures and swings, read through the command."""
from datetime import timedelta

import pytest

from app.reports import commands as commands_reports
from app.infrastructure.db import utcnow
from tests.build import SECTION_TITLE


@pytest.fixture
def hot_spots_section(build):
    return build.section(SECTION_TITLE, "USR", checks=("أول", "ثان"))


def _results(build, round_id, results):
    """Record the round's results, a fail with its severity, then close it."""
    for code, result in results:
        build.result(round_id, code, result, severity="major" if result == "fail" else None)
    build.close(round_id)


def _round(build, results, environment=None, release=None):
    """Start a round, record its results, close it; return its id."""
    round_id = build.round(environments=(environment,) if environment else (), release=release).id
    _results(build, round_id, results)
    return round_id


def _report(world, release_id=None, environment_id=None, days=90):
    with world("owner") as ctx:
        return commands_reports.report_hot_spots(ctx, release_id, environment_id, days)


def _row(report, title):
    return next(s for s in report.sections if s.title == title)


def test_a_tickets_branch_counts_for_its_section(build, world, hot_spots_section):
    screen = build.branch(hot_spots_section.id, "الدخول")
    build.ticket(node=screen.id)
    assert _row(_report(world), SECTION_TITLE).tickets == 1


def test_a_ticket_in_no_section_counts_for_none(build, world, hot_spots_section):
    build.ticket()
    assert [s.tickets for s in _report(world).sections] == [0]


def test_only_bugs_count(build, world, hot_spots_section):
    build.ticket(kind="enhancement", node=hot_spots_section.id)
    assert _row(_report(world), SECTION_TITLE).tickets == 0
    build.ticket(node=hot_spots_section.id)
    assert _row(_report(world), SECTION_TITLE).tickets == 1


def test_outside_counts_a_bug_opened_by_hand(build, world, hot_spots_section):
    build.ticket(node=hot_spots_section.id)
    row = _row(_report(world), SECTION_TITLE)
    assert (row.tickets, row.outside) == (1, 1)


def test_a_bug_from_a_result_counts_in_tickets_not_outside(build, world, hot_spots_section):
    _round(build, [("USR-001", "fail")])
    row = _row(_report(world), SECTION_TITLE)
    assert (row.tickets, row.outside) == (1, 0)


def test_failures_come_from_the_rounds_of_the_period(build, world, hot_spots_section, monkeypatch):
    long_ago = utcnow() - timedelta(days=100)
    with monkeypatch.context() as patch:
        patch.setattr("app.rounds.rounds.utcnow", lambda: long_ago)
        old = build.round()  # started 100 days back: outside the 90 days
    _results(build, old.id, [("USR-001", "fail")])
    _round(build, [("USR-001", "fail"), ("USR-002", "fail")])
    assert _row(_report(world), SECTION_TITLE).failures == 2
    assert _row(_report(world, days=180), SECTION_TITLE).failures == 3


def test_swings_count_every_pattern_and_agree_with_stability(build, world, hot_spots_section):
    web = build.environment("Web")
    for first, second in (("pass", "fail"), ("fail", "fail"), ("pass", "fail")):
        _round(build, [("USR-001", first), ("USR-002", second)], web)
    with world("owner") as ctx:
        stability = commands_reports.report_stability(ctx, None, None)
    assert sum(stability.counts.values()) == 2
    assert _row(_report(world), SECTION_TITLE).swings == 2


def test_heat_is_the_four_added_up(build, world, hot_spots_section):
    build.ticket(node=hot_spots_section.id)
    row = _row(_report(world), SECTION_TITLE)
    assert row.heat == 2 == row.tickets + row.failures + row.swings + row.outside


def test_every_active_section_shows_even_with_nothing(build, world, hot_spots_section):
    build.section("الفواتير", "INV")
    assert {s.title for s in _report(world).sections} == {SECTION_TITLE, "الفواتير"}


def test_a_disabled_section_does_not_show(build, world, hot_spots_section):
    other = build.section("الفواتير", "INV")
    build.node_active(other.id, False, who="owner")
    assert {s.title for s in _report(world).sections} == {SECTION_TITLE}


def test_the_hottest_comes_first(build, world, hot_spots_section):
    other = build.section("الفواتير", "INV")
    build.ticket(node=other.id)
    assert [s.title for s in _report(world).sections] == ["الفواتير", SECTION_TITLE]


def test_the_branch_named_fails_most(build, world, hot_spots_section):
    quiet, loud = build.branch(hot_spots_section.id, "الملف"), build.branch(hot_spots_section.id, "الدخول")
    build.check(quiet.id, "ثالث")
    for element in ("رابع", "خامس"):
        build.check(loud.id, element)
    _round(build, [("USR-003", "fail"), ("USR-004", "fail"), ("USR-005", "fail")])
    assert _row(_report(world), SECTION_TITLE).branch == "الدخول"


def test_failures_on_the_section_itself_name_no_branch(build, world, hot_spots_section):
    _round(build, [("USR-001", "fail")])
    row = _row(_report(world), SECTION_TITLE)
    assert (row.failures, row.branch) == (1, None)


def test_the_filters_narrow_failures_and_tickets(build, world, hot_spots_section):
    web, mobile = build.environment("Web"), build.environment("Mobile")
    release = build.release("2.4")
    _round(build, [("USR-001", "fail")], web, release)
    _round(build, [("USR-002", "fail")], mobile)
    build.ticket(node=hot_spots_section.id, found_in_release_id=release)
    assert (_row(_report(world), SECTION_TITLE).failures, _row(_report(world), SECTION_TITLE).tickets) == (2, 3)
    by_web = _row(_report(world, environment_id=web), SECTION_TITLE)
    assert (by_web.failures, by_web.tickets) == (1, 1)
    by_release = _row(_report(world, release_id=release), SECTION_TITLE)
    assert (by_release.failures, by_release.tickets) == (1, 2)
