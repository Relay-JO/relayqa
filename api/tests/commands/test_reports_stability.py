"""The checks' stability, called in-process: no HTTP between the test and the command."""
from datetime import timedelta

import pytest

from app.reports import commands as commands_reports
from app.tickets import commands as commands_tickets
from app.infrastructure.db import utcnow
from tests.build import SECTION_TITLE
from tests.commands.conftest import FIRST, SECOND

# The texts the old file wrote, each copied byte for byte from its old line.
THIRD = "ثالث"              # the third check's element (old lines 263, 279)
UNCLEAR_NOTE = "غير واضح"   # an unclear result's note (old line 47)
CAME_BACK = "عاد"           # the reopen's body (old line 92)


def _round(build, environment, result=None, release=None, close=True, code="USR-001"):
    """Start a round on an environment, record one result on a check, and close it unless told; return its id."""
    rnd = build.round(environments=(environment,), release=release)
    if result:
        _record(build, rnd.id, code, result)
    if close:
        build.close(rnd.id)
    return rnd.id


def _record(build, round_id, code, result):
    """Record a result as the owner: a fail carries a severity, an unclear a note."""
    severity = "major" if result == "fail" else None
    note = UNCLEAR_NOTE if result == "unclear" else None
    build.result(round_id, code, result, severity=severity, note=note)


def _rounds(build, environment, results, **kw):
    """Run one closed round a result, in order, on the environment."""
    return [_round(build, environment, result, **kw) for result in results]


def _report(world, release_id=None, environment_id=None, **page):
    """Read the stability report as the owner."""
    with world("owner") as ctx:
        return commands_reports.report_stability(ctx, release_id, environment_id, **page)


def _patterns(report):
    """Return each check's pattern in the report, by code."""
    return {check.code: check.pattern for check in report.checks}


def _close_tickets(build, world, reason):
    """Close every open bug with this reason, as its owner does: every ticket here is a fail's bug."""
    with world("owner") as ctx:
        codes = [row.code for row in commands_tickets.ticket_list(ctx, commands_tickets.TicketFilters()).rows]
    for code in codes:
        build.act(code, "close", who="owner", close_reason=reason)


def test_a_fix_that_failed_again_did_not_hold(build, world, section):
    web = build.environment("Web")
    _rounds(build, web, ["pass", "fail"])
    _close_tickets(build, world, "fixed")
    _rounds(build, web, ["pass", "fail"])
    assert _patterns(_report(world)) == {"USR-001": "fix_did_not_hold"}


def test_a_reopened_fix_is_no_fix_any_more(build, world, section):
    web = build.environment("Web")
    _rounds(build, web, ["pass", "fail"])
    _close_tickets(build, world, "fixed")
    _rounds(build, web, ["pass", "fail"])
    # the first fail opened BUG-001, which closed "fixed"; the second fail opened BUG-002
    build.act("BUG-001", "reopen", who="owner", body=CAME_BACK)
    assert _patterns(_report(world)) == {"USR-001": "swing"}


def test_a_ticket_closed_by_design_is_no_fix(build, world, section):
    web = build.environment("Web")
    _rounds(build, web, ["pass", "fail"])
    _close_tickets(build, world, "by_design")
    _rounds(build, web, ["pass", "fail"])
    assert _patterns(_report(world)) == {"USR-001": "swing"}


def test_a_fix_for_another_environment_is_not_this_ones(build, world, section):
    web, mobile = build.environment("Web"), build.environment("Mobile")
    _round(build, web, "pass")
    _round(build, mobile, "fail")  # its ticket was found on Mobile
    _close_tickets(build, world, "fixed")
    _rounds(build, web, ["fail", "pass", "fail"])
    assert _patterns(_report(world)) == {"USR-001": "swing"}


def test_three_passes_then_a_fail_broke(build, world, section):
    _rounds(build, build.environment("Web"), ["pass", "pass", "pass", "fail"])
    assert _patterns(_report(world)) == {"USR-001": "broke_after_stable"}


def test_two_passes_then_a_fail_is_not_broken_after_stable(build, world, section):
    _rounds(build, build.environment("Web"), ["pass", "pass", "fail"])
    assert _patterns(_report(world)) == {}


def test_three_fails_are_chronic(build, world, section):
    _rounds(build, build.environment("Web"), ["fail", "fail", "fail"])
    assert _patterns(_report(world)) == {"USR-001": "chronic_failure"}


def test_two_fails_are_not_chronic(build, world, section):
    _rounds(build, build.environment("Web"), ["fail", "fail"])
    assert _patterns(_report(world)) == {}


def test_two_changes_are_a_swing(build, world, section):
    _rounds(build, build.environment("Web"), ["pass", "fail", "pass"])
    assert _patterns(_report(world)) == {"USR-001": "swing"}


def test_one_change_is_not_a_swing(build, world, section):
    _rounds(build, build.environment("Web"), ["pass", "fail"])
    assert _patterns(_report(world)) == {}


def test_one_release_that_passes_in_one_environment_and_fails_in_another_differs(build, world, section):
    release = build.release("2.4")
    _round(build, build.environment("Web"), "pass", release=release)
    _round(build, build.environment("Mobile"), "fail", release=release)
    assert _patterns(_report(world)) == {"USR-001": "differs_by_environment"}


def test_the_same_two_results_in_two_releases_do_not_differ(build, world, section):
    _round(build, build.environment("Web"), "pass", release=build.release("2.4"))
    _round(build, build.environment("Mobile"), "fail", release=build.release("2.5"))
    assert _patterns(_report(world)) == {}


def test_two_testers_disagreeing_in_a_round_conflict(build, world, section):
    web = build.environment("Web")
    rnd = build.round(environments=(web,))
    build.person("tester", "tester")
    build.result(rnd.id, "USR-001", "pass", who="tester")
    build.give_back(rnd.id, "USR-001", who="tester")
    _record(build, rnd.id, "USR-001", "fail")
    build.close(rnd.id)
    assert _patterns(_report(world)) == {"USR-001": "conflict_in_round"}


def test_the_same_tester_twice_is_no_conflict(build, world, section):
    web = build.environment("Web")
    rnd = build.round(environments=(web,))
    _record(build, rnd.id, "USR-001", "pass")
    _record(build, rnd.id, "USR-001", "fail")
    build.close(rnd.id)
    assert _patterns(_report(world)) == {}


def test_a_fix_between_two_results_is_no_conflict(build, world, section):
    web = build.environment("Web")
    rnd = build.round(environments=(web,))
    build.person("tester", "tester")
    _record(build, rnd.id, "USR-001", "fail")
    _close_tickets(build, world, "fixed")
    build.give_back(rnd.id, "USR-001")
    build.result(rnd.id, "USR-001", "pass", who="tester")
    build.close(rnd.id)
    assert _patterns(_report(world)) == {}


def test_unclear_in_two_rounds_is_unclear_again(build, world, section):
    _rounds(build, build.environment("Web"), ["unclear", "unclear"])
    assert _patterns(_report(world)) == {"USR-001": "unclear_again"}


def test_unclear_once_is_not_unclear_again(build, world, section):
    _rounds(build, build.environment("Web"), ["unclear", "pass"])
    assert _patterns(_report(world)) == {}


def test_a_check_takes_its_gravest_pattern_alone(build, world, section):
    # a swing (fail to pass to fail) and chronic (the 3 newest fail): chronic is the graver
    _rounds(build, build.environment("Web"), ["fail", "pass", "fail", "fail", "fail"])
    report = _report(world)
    assert [(c.code, c.pattern) for c in report.checks] == [("USR-001", "chronic_failure")]


def test_a_running_round_is_left_out(build, world, section):
    web = build.environment("Web")
    _rounds(build, web, ["fail", "fail"])
    _round(build, web, "fail", close=False)
    assert _patterns(_report(world)) == {}


def test_a_disabled_check_is_left_out(build, world, section):
    _rounds(build, build.environment("Web"), ["fail", "fail", "fail"])
    build.check_active("USR-001", False)
    assert _patterns(_report(world)) == {}


def test_a_filter_narrows_the_windows(build, world, section):
    web, mobile = build.environment("Web"), build.environment("Mobile")
    _rounds(build, web, ["fail", "fail", "fail"])
    _rounds(build, mobile, ["pass"])
    assert _patterns(_report(world, environment_id=web)) == {"USR-001": "chronic_failure"}
    assert _patterns(_report(world, environment_id=mobile)) == {}


def test_the_strip_holds_five_with_gaps_first(build, world, section):
    _rounds(build, build.environment("Web"), ["fail", "fail", "fail"])
    (check,) = _report(world).checks
    assert [(s.environment, s.cells) for s in check.strips] == [("Web", [None, None, "fail", "fail", "fail"])]


def test_fewer_than_five_rounds_is_not_enough(build, world, section):
    web = build.environment("Web")
    _rounds(build, web, ["pass"] * 4)
    report = _report(world)
    assert (report.enough, report.closed_rounds) == (False, 4)
    _round(build, web, "pass")
    report = _report(world)
    assert (report.enough, report.closed_rounds) == (True, 5)


def test_the_upkeep_lists_the_most_versions_and_its_commonest_reason(build, world, section):
    for element, reason in (("أ", "wording"), ("ب", "unclear"), ("ج", "unclear")):
        build.edit_check("USR-002", element=element, change_reason=reason)
    build.edit_check("USR-001", element="د", change_reason="wording")
    report = _report(world)
    assert [(u.code, u.element, u.versions, u.reason) for u in report.upkeep] == [
        ("USR-002", "ج", 4, "unclear"), ("USR-001", "د", 2, "wording")]


def test_an_old_check_is_untaken_and_a_recent_one_is_not(build, world, monkeypatch):
    long_ago = utcnow() - timedelta(days=200)
    with monkeypatch.context() as clock:
        clock.setattr("app.checks.checks.utcnow", lambda: long_ago)
        section = build.section(SECTION_TITLE, "USR", checks=(FIRST, SECOND))  # USR-001 and USR-002, 200 days ago
    _round(build, build.environment("Web"), "pass", code="USR-002")
    build.check(section.id, THIRD)  # USR-003, written today: not 120 days yet
    report = _report(world)
    assert [(u.code, u.last_tested_at) for u in report.untaken] == [("USR-001", None)]
    assert report.untaken_total == 1


def test_an_untaken_check_shows_its_newest_result(build, world, monkeypatch):
    # Each listed check's newest state is read by its index. Mutation: in
    # report_stability._untaken, `CheckState.tested_at.desc()` becomes `.asc()`; this fails.
    web, now = build.environment("Web"), utcnow()
    older, newer = now - timedelta(days=190), now - timedelta(days=150)
    with monkeypatch.context() as clock:
        clock.setattr("app.checks.checks.utcnow", lambda: now - timedelta(days=200))
        build.section(SECTION_TITLE, "USR", checks=(FIRST,))  # USR-001, 200 days ago
    for moment in (older, newer):
        with monkeypatch.context() as clock:
            clock.setattr("app.rounds.results.utcnow", lambda moment=moment: moment)
            clock.setattr("app.rounds.rounds.utcnow", lambda moment=moment: moment)
            _round(build, web, "pass")
    report = _report(world)
    assert [(u.code, u.last_tested_at) for u in report.untaken] == [("USR-001", newer)]


def test_a_release_filter_reads_that_releases_window(build, world, section):
    web, release = build.environment("Web"), build.release("2.4")
    _rounds(build, web, ["fail", "fail", "fail"], release=release)
    _rounds(build, web, ["pass", "pass", "pass"])
    assert _patterns(_report(world)) == {}
    assert _patterns(_report(world, release_id=release)) == {"USR-001": "chronic_failure"}
    assert _patterns(_report(world, release_id=release, environment_id=web)) == {"USR-001": "chronic_failure"}


def test_a_page_holds_the_checks_asked_and_counts_them_all(build, world, section):
    build.check(section.id, THIRD)
    web = build.environment("Web")
    for _ in range(3):
        round_id = _round(build, web, close=False)
        for code in ("USR-001", "USR-002", "USR-003"):
            _record(build, round_id, code, "unclear" if code == "USR-003" else "fail")
        build.close(round_id)
    report = _report(world, offset=1, limit=1)
    assert ([c.code for c in report.checks], report.total) == (["USR-002"], 3)
    assert (report.counts["chronic_failure"], report.counts["unclear_again"]) == (2, 1)
    narrowed = _report(world, pattern="unclear_again")
    assert ([c.code for c in narrowed.checks], narrowed.total) == (["USR-003"], 1)


def test_a_round_leaving_the_window_moves_a_check_it_held(build, world, section):
    # USR-002 is unclear in the first two rounds and in none after: the sixth round leaves the first out
    web = build.environment("Web")
    _rounds(build, web, ["unclear", "unclear"], code="USR-002")
    _rounds(build, web, ["pass"] * 3)
    assert _patterns(_report(world)) == {"USR-002": "unclear_again"}
    _round(build, web, "pass")
    assert _patterns(_report(world)) == {}


def test_a_window_that_starts_after_a_fix_no_longer_reads_it(build, world, section):
    # USR-001's fix falls inside the window until its start moves past it; USR-001 has no result in the round that
    # comes in, nor in the one that leaves
    web = build.environment("Web")
    _round(build, web, "fail")
    _round(build, web, "pass", code="USR-002")
    _close_tickets(build, world, "fixed")
    _rounds(build, web, ["pass"] * 3, code="USR-002")
    _round(build, web, "fail")
    assert _patterns(_report(world)) == {"USR-001": "fix_did_not_hold"}
    _round(build, web, "pass", code="USR-002")
    assert _patterns(_report(world)) == {}
