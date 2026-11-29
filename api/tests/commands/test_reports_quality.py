"""The project and its quality, read through the command."""
from datetime import timedelta

import pytest

from app.reports import commands as commands_reports
from app.infrastructure.db import utcnow
from tests.build import SECTION_TITLE


@pytest.fixture
def quality_section(build):
    return build.section(SECTION_TITLE, "USR", checks=("أول", "ثان", "ثالث"))


def _round(build, environment=None, results=(), release=None, close=True):
    """Start a round, record its results, and close it unless told; return its id."""
    round_id = build.round(environments=(environment,) if environment else (), release=release).id
    for code, result in results:
        if result == "note":
            build.result(round_id, code, result, severity="minor", note="ملاحظة", ticket_kind="enhancement")
        else:
            build.result(round_id, code, result, severity="major" if result == "fail" else None)
    if close:
        build.close(round_id)
    return round_id


def _report(world, release_id=None, environment_id=None, rounds=8):
    with world("owner") as ctx:
        return commands_reports.report_quality(ctx, release_id, environment_id, rounds)


def _by_id(report):
    return {r.id: r for r in report.rounds}


def _release(build, monkeypatch, name, days_ago=None):
    """Create a release; with `days_ago`, give it the verdict "ready" and mark it released that many days back."""
    release = build.release(name)
    if days_ago is not None:
        at = utcnow() - timedelta(days=days_ago)
        build.verdict(release)
        with monkeypatch.context() as patch:
            patch.setattr("app.releases.releases.utcnow", lambda: at)
            build.mark_released(release)
    return release


def _released_now(build, release):
    """Give the release the verdict "ready" and mark it released now."""
    build.verdict(release)
    build.mark_released(release)


def _after(report):
    return [(row.code, row.release, row.approximate) for row in report.found_after_release]


def test_the_report_holds_closed_rounds_oldest_first(build, world, quality_section):
    first = _round(build, results=[("USR-001", "pass")])
    second = _round(build, results=[("USR-001", "pass")])
    running = _round(build, results=[("USR-001", "pass")], close=False)
    assert [r.id for r in _report(world).rounds] == [first, second]
    # the twin: closing it brings it in
    build.close(running)
    assert [r.id for r in _report(world).rounds] == [first, second, running]


def test_the_counts_are_the_rounds_own(build, world, quality_section):
    stopper = build.ticket(node=quality_section.id)
    round_id = _round(build, results=[("USR-001", "pass"), ("USR-002", "note")], close=False)
    build.result(round_id, "USR-003", "blocked", blocked_by=stopper)
    build.close(round_id)
    _round(build, results=[("USR-001", "fail")])
    row = _by_id(_report(world))[round_id]
    with world("owner") as ctx:
        counts = commands_reports.round_report(ctx, round_id).round.counts
    assert (row.passed, row.failed, row.noted, row.blocked) == (counts.passed, counts.failed, counts.noted,
                                                                  counts.blocked)
    assert (row.passed, row.noted, row.blocked, row.not_checked) == (1, 1, 1, 0)


def test_a_regression_agrees_with_the_rounds_report(build, world, quality_section):
    chrome = build.environment("Chrome")
    _round(build, chrome, [("USR-001", "pass"), ("USR-002", "pass"), ("USR-003", "fail")])
    last = _round(build, chrome, [("USR-001", "fail"), ("USR-002", "note"), ("USR-003", "pass")])
    report = _report(world)
    with world("owner") as ctx:
        regressions = commands_reports.round_report(ctx, last).regressions
    assert _by_id(report)[last].regressions == len(regressions) == 2
    assert [r.code for r in report.regressions] == [r.code for r in regressions] == ["USR-001", "USR-002"]
    assert {(r.section, r.round_number, r.environment) for r in report.regressions} == {(SECTION_TITLE, 2, "Chrome")}


def test_the_first_round_on_an_environment_has_no_regressions(build, world, quality_section):
    first = _round(build, build.environment("Chrome"), [("USR-001", "fail")])
    report = _report(world)
    assert _by_id(report)[first].regressions == 0 and report.regressions == []


# Mutation: in `regressions_by_round`, join the earlier round as any round but this one; Chrome's second round finds
# Firefox's pass and counts a regression.
def test_each_environment_compares_with_its_own_round_before(build, world, quality_section):
    chrome, firefox = build.environment("Chrome"), build.environment("Firefox")
    _round(build, firefox, [("USR-001", "pass")])
    first_on_chrome = _round(build, chrome, [("USR-001", "fail")])
    second_on_chrome = _round(build, chrome, [("USR-001", "fail")])
    second_on_firefox = _round(build, firefox, [("USR-001", "fail")])
    rows = _by_id(_report(world))
    # Chrome's first round has none before it; its second compares with it, fail to fail, not with Firefox's pass;
    # Firefox's second compares with Firefox's first
    assert [rows[r].regressions for r in (first_on_chrome, second_on_chrome, second_on_firefox)] == [0, 0, 1]


def test_the_filters_narrow_the_rounds(build, world, quality_section, monkeypatch):
    chrome, firefox = build.environment("Chrome"), build.environment("Firefox")
    old, new = _release(build, monkeypatch, "2.4"), _release(build, monkeypatch, "2.5")
    a = _round(build, chrome, release=old)
    b = _round(build, firefox, release=old)
    c = _round(build, chrome, release=new)
    assert [r.id for r in _report(world).rounds] == [a, b, c]
    assert [r.id for r in _report(world, release_id=old).rounds] == [a, b]
    assert [r.id for r in _report(world, environment_id=chrome).rounds] == [a, c]
    assert [r.id for r in _report(world, release_id=old, environment_id=chrome).rounds] == [a]


def test_the_choices_list_the_releases_newest_first_and_the_environments(build, world, monkeypatch):
    build.environment("Chrome")
    build.environment("Firefox")
    _release(build, monkeypatch, "2.4")
    _release(build, monkeypatch, "2.5")
    choices = _report(world).choices
    assert ([r.name for r in choices.releases], [e.name for e in choices.environments]) == (["2.5", "2.4"],
                                                                                            ["Chrome", "Firefox"])


def test_the_newest_rounds_are_kept_by_the_count(build, world, quality_section):
    made = [_round(build) for _ in range(9)]
    assert [r.id for r in _report(world).rounds] == made[1:]
    assert [r.id for r in _report(world, rounds=16).rounds] == made


def test_tickets_opened_counts_those_a_rounds_results_opened(build, world, quality_section):
    two = _round(build, results=[("USR-001", "fail"), ("USR-002", "fail")])
    none = _round(build, results=[("USR-001", "pass")])
    build.ticket(node=quality_section.id)  # by hand: no round opened it
    rows = _by_id(_report(world))
    assert (rows[two].opened_tickets, rows[none].opened_tickets) == (2, 0)


def test_a_bug_naming_a_release_and_opened_after_it_is_exact(build, world, quality_section, monkeypatch):
    release = _release(build, monkeypatch, "2.4", days_ago=3)
    code = build.ticket(node=quality_section.id, found_in_release_id=release)
    report = _report(world)
    assert _after(report) == [(code, "2.4", False)]
    assert (report.found_after_release[0].days_after, report.found_after_release[0].section) == (3, SECTION_TITLE)
    assert (report.found_after_release_total, report.found_after_release_approximate) == (1, 0)


def test_a_bug_naming_a_release_and_opened_before_it_is_not_found_after(build, world, quality_section, monkeypatch):
    release = _release(build, monkeypatch, "2.4")
    build.ticket(node=quality_section.id, found_in_release_id=release)
    _released_now(build, release)
    assert _after(_report(world)) == []


def test_a_bug_naming_nothing_opened_after_a_release_is_approximate(build, world, quality_section, monkeypatch):
    _release(build, monkeypatch, "2.3", days_ago=10)
    _release(build, monkeypatch, "2.4", days_ago=2)
    code = build.ticket(node=quality_section.id)
    assert _after(_report(world)) == [(code, "2.4", True)]


def test_a_bug_naming_nothing_opened_before_any_release_is_out(build, world, quality_section, monkeypatch, clock):
    with clock(24):  # the release came after the bug
        build.ticket(node=quality_section.id)
    _release(build, monkeypatch, "2.4", days_ago=0)
    assert _after(_report(world)) == []


def test_a_ticket_a_result_opened_is_not_found_after_release(build, world, quality_section, monkeypatch):
    _release(build, monkeypatch, "2.4", days_ago=2)
    _round(build, results=[("USR-001", "fail")])  # BUG-001, opened by a result
    assert _after(_report(world)) == []
    # the twin: one opened by hand at the same time is found after the release
    code = build.ticket(node=quality_section.id)
    assert _after(_report(world)) == [(code, "2.4", True)]


def test_a_release_of_another_project_matches_no_bug_of_this_one(build, world, quality_section, monkeypatch):
    # Mutation: return at the top of `scope._add_project_criteria`; beta's release matches
    # alpha's bug and this goes red.
    _release(build.project("beta", "Beta"), monkeypatch, "9.0", days_ago=5)
    build.ticket(node=quality_section.id)
    assert _after(_report(world)) == []
    # the twin: a release of its own matches it
    _release(build, monkeypatch, "2.4", days_ago=2)
    assert [row[1:] for row in _after(_report(world))] == [("2.4", True)]


def test_a_feature_is_not_found_after_release(build, world, quality_section, monkeypatch):
    _release(build, monkeypatch, "2.4", days_ago=2)
    build.ticket(kind="feature", node=quality_section.id)
    assert _after(_report(world)) == []


def test_a_filter_by_release_narrows_found_after_release(build, world, quality_section, monkeypatch):
    old, new = _release(build, monkeypatch, "2.3", days_ago=10), _release(build, monkeypatch, "2.4", days_ago=2)
    first = build.ticket(node=quality_section.id, found_in_release_id=old)
    second = build.ticket(node=quality_section.id, found_in_release_id=new)
    assert [row.code for row in _report(world).found_after_release] == [second, first]
    assert [row.code for row in _report(world, release_id=old).found_after_release] == [first]


def test_the_pass_rate_is_the_rounds_pages(build, world, quality_section):
    mixed = _round(build, results=[("USR-001", "pass"), ("USR-002", "fail"), ("USR-003", "note")])
    noted = _round(build, results=[("USR-001", "note")])
    rows = _by_id(_report(world))
    assert (rows[mixed].pass_rate, rows[noted].pass_rate) == (50, None)


def test_the_lists_hold_fifty_and_their_totals(build, world, quality_section, monkeypatch):
    release = _release(build, monkeypatch, "2.4", days_ago=2)
    build.ticket(node=quality_section.id, found_in_release_id=release)
    for _ in range(50):
        build.ticket(node=quality_section.id)
    report = _report(world)
    assert len(report.found_after_release) == 50
    assert (report.found_after_release_total, report.found_after_release_approximate) == (51, 50)


# Mutation: in `quality`, read each round's id by a query of its own; the counts differ.
def test_the_report_costs_the_same_with_three_closed_rounds_or_eight(build, world, quality_section, monkeypatch,
                                                                     count_queries):
    def statements():
        with count_queries(build.slug) as counted, world("owner") as ctx:
            commands_reports.report_quality(ctx, None, None, 8)
        return len(counted)

    chrome = build.environment("Chrome")
    released, open_one = _release(build, monkeypatch, "2.3", days_ago=2), _release(build, monkeypatch, "2.4")
    for _ in range(3):
        _round(build, chrome, [("USR-001", "pass"), ("USR-002", "fail")], release=open_one)
    build.ticket(node=quality_section.id)
    three = statements()
    for _ in range(5):
        _round(build, chrome, [("USR-001", "fail"), ("USR-002", "pass")], release=open_one)
        build.ticket(node=quality_section.id, found_in_release_id=released)
    assert three and statements() == three
