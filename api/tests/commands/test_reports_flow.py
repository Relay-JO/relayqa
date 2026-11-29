"""The tickets' flow, read through the command."""
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from app.reports import commands as commands_reports
from app.infrastructure.db import utcnow
from tests.build import PEOPLE


@pytest.fixture
def flow_section(build):
    return build.section()


def _report(world, release_id=None, environment_id=None, days=90):
    with world("owner") as ctx:
        return commands_reports.report_flow(ctx, release_id, environment_id, days)


def _to_retest(build, code):
    build.act(code, "start_fix")
    build.act(code, "ready_for_retest", commit_ref="a1b2c3d")


def _fixed(build, node, kind="bug", severity="major"):
    """Open a ticket and walk it to a fix that held; return its code."""
    code = build.ticket(kind=kind, severity=severity, node=node)
    _to_retest(build, code)
    build.act(code, "fixed" if kind == "bug" else "done", who="owner", build="2.4.1")
    return code


def _came_back(build, node, kind="bug"):
    code = build.ticket(kind=kind, node=node)
    _to_retest(build, code)
    build.act(code, "not_fixed" if kind == "bug" else "not_done", who="owner", build="2.4.1", body="ما زال")
    return code


def _walked(build, clock, node, steps, kind="bug", release=None):
    """Open a ticket at the first step's hour, then act at each next one; return its code."""
    with clock(steps[0]):
        code = build.ticket(kind=kind, node=node, found_in_release_id=release)
    for hours, action, who, body in steps[1:]:
        with clock(hours):
            build.act(code, action, who=who, **body)
    return code


# A bug's walk to a fix that held: 2 hours new, 6 in progress, 2 awaiting its retest.
FIXED_IN_10_HOURS = [10, (8, "start_fix", "dev", {}), (2, "ready_for_retest", "dev", {"commit_ref": "a1b2c3d"}),
                     (0, "fixed", "owner", {"build": "2.4.1"})]


def _lasted(build, clock, node, days, severity="major"):
    """Walk a bug to a fix that held, opened `days` days before it closed at the clock's now; return its code."""
    with clock(days * 24):
        code = build.ticket(severity=severity, node=node)
        _to_retest(build, code)
    with clock(0):
        build.act(code, "fixed", who="owner", build="2.4.1")
    return code


def _shares(report):
    return {s.status: s.share_percent for s in report.statuses if s.share_percent}


def test_a_tickets_time_is_shared_among_the_statuses_it_was_in(build, world, flow_section, clock):
    _walked(build, clock, flow_section.id, FIXED_IN_10_HOURS)
    assert _shares(_report(world)) == {"new": 20, "in_progress": 60, "awaiting_retest": 20}


def test_a_tickets_time_in_deferred_is_left_out(build, world, flow_section, clock):
    # Proven by mutation: count every status's stretch in `_shares` and deferred's 10 hours weigh in.
    _walked(build, clock, flow_section.id, [
        20, (18, "defer", "owner", {"body": "لاحقًا", "return_date": str((utcnow() + timedelta(days=30)).date())}),
        (8, "reopen", "owner", {"body": "الآن"}), (6, "start_fix", "dev", {}),
        (4, "ready_for_retest", "dev", {"commit_ref": "a1b2c3d"}), (0, "done", "owner", {"build": "2.4.1"})],
        "enhancement")
    assert _shares(_report(world)) == {"new": 20, "reopened": 20, "in_progress": 20, "awaiting_retest": 40}


def test_only_tickets_closed_in_the_period_share(build, world, flow_section, clock):
    _walked(build, clock, flow_section.id,
            [300 * 24, (200 * 24, "close", "owner", {"close_reason": "by_design", "body": "مقصود"})])
    _walked(build, clock, flow_section.id, FIXED_IN_10_HOURS)
    assert _shares(_report(world)) == {"new": 20, "in_progress": 60, "awaiting_retest": 20}
    # the twin: a year's period takes the old one in, and its 100 days in "new" weigh
    assert _shares(_report(world, days=365))["new"] > 90


def test_came_back_counts_not_fixed_and_not_done(build, world, flow_section):
    _fixed(build, flow_section.id)
    held = _report(world)
    assert (held.came_back, held.judged, held.came_back_percent, held.weeks[-1].came_back_percent) == (0, 1, 0, 0)
    _came_back(build, flow_section.id)
    _came_back(build, flow_section.id, "enhancement")
    back = _report(world)
    assert (back.came_back, back.judged, back.came_back_percent, back.weeks[-1].came_back_percent) == (2, 3, 67, 67)


def test_a_week_is_the_readers(build, world, flow_section, clock):
    # Proven by mutation: place a row by its UTC day and Amman's week holds nothing.
    today = utcnow().date()
    sunday = today - timedelta(days=today.weekday() + 8)  # the Sunday two weeks back
    with clock(at=datetime.combine(sunday, time(23, 30), timezone.utc)):
        build.ticket(node=flow_section.id)
    by_week = lambda report: {w.start: w.opened for w in report.weeks if w.opened}  # noqa: E731
    assert by_week(_report(world)) == {sunday - timedelta(days=6): 1}
    build.profile("owner", name=PEOPLE[0][1], lang="en", stall_days=7, time_zone="Asia/Amman")
    amman = _report(world)
    assert datetime.combine(sunday, time(23, 30), timezone.utc).astimezone(ZoneInfo("Asia/Amman")).weekday() == 0
    assert by_week(amman) == {sunday + timedelta(days=1): 1}


def test_a_week_with_no_verdict_has_no_percent(build, world, flow_section):
    _fixed(build, flow_section.id)
    assert [w.came_back_percent for w in _report(world).weeks] == [None] * 7 + [0]


def test_the_weeks_start_on_monday(world):
    weeks = _report(world).weeks
    assert len({w.start.weekday() for w in weeks}) == 1 and weeks[0].start.weekday() == 0


def test_the_median_and_p90_are_by_severity(build, world, flow_section, clock):
    # Proven by mutation: drop the close reason in `_severities` and the duplicate's 40 days move the median and P90.
    _lasted(build, clock, flow_section.id, 2)
    _lasted(build, clock, flow_section.id, 4)
    _lasted(build, clock, flow_section.id, 1, severity="minor")
    report = _report(world)
    assert [(s.severity, s.median_days, s.p90_days) for s in report.severities] == [("major", 3.0, 3.8),
                                                                                     ("minor", 1.0, 1.0)]
    # the twin: a ticket closed as a duplicate in the period moves neither
    with clock(40 * 24):
        first = build.ticket(node=flow_section.id)
        duplicate = build.ticket(node=flow_section.id)
    with clock(0):
        build.act(duplicate, "close", who="owner", close_reason="duplicate", duplicate_of=first, body="مكررة")
    assert _report(world).severities == report.severities


def _cards(report):
    """Return what each card shows of a report, the filter's whole effect."""
    return {"closed": report.closed_count, "judged": report.judged, "opened": sum(w.opened for w in report.weeks),
            "closed_by_week": sum(w.closed for w in report.weeks), "shares": _shares(report),
            "open_now": sum(s.open_now for s in report.statuses), "medians": [s.median_days for s in report.severities],
            "oldest": {t.code for t in report.oldest}}


def test_the_filters_read_where_a_ticket_was_found(build, world, flow_section, clock):
    # Proven by mutation: read the found round's release alone and the bug that names its release is lost; drop the
    # filter from any one card's read and its line below differs.
    named = build.release("2.4")
    of_round = build.release("2.5")
    environment = build.environment("Staging")
    # a fix in 10 hours found in 2.4, and one in 40 hours found nowhere
    _walked(build, clock, flow_section.id, FIXED_IN_10_HOURS, release=named)
    _walked(build, clock, flow_section.id, [40, (39, "start_fix", "dev", {}),
                                            (38, "ready_for_retest", "dev", {"commit_ref": "a1b2c3d"}),
                                            (0, "fixed", "owner", {"build": "2.4.1"})])
    by_field = build.ticket(node=flow_section.id, found_in_release_id=named)
    rnd = build.round(environments=(environment,), release=of_round)
    check = build.check(flow_section.id, element="الأول").code
    by_round = build.result(rnd.id, check, "fail", severity="major", note="سقط").ticket_changes[0].code
    by_hand = build.ticket(node=flow_section.id)
    assert _cards(_report(world)) == {
        "closed": 2, "judged": 2, "opened": 5, "closed_by_week": 2,
        "shares": {"new": 6, "in_progress": 14, "awaiting_retest": 80}, "open_now": 3, "medians": [1.0],
        "oldest": {by_field, by_round, by_hand}}
    assert _cards(_report(world, release_id=named)) == {
        "closed": 1, "judged": 1, "opened": 2, "closed_by_week": 1,
        "shares": {"new": 20, "in_progress": 60, "awaiting_retest": 20}, "open_now": 1, "medians": [0.4],
        "oldest": {by_field}}
    assert _report(world, release_id=of_round).oldest[0].code == by_round
    assert _cards(_report(world, environment_id=environment)) == {
        "closed": 0, "judged": 0, "opened": 1, "closed_by_week": 0, "shares": {}, "open_now": 1, "medians": [],
        "oldest": {by_round}}


def test_the_oldest_are_the_open_ones_oldest_first_at_most_50(build, world, flow_section, clock):
    codes = []
    for i in range(51):
        with clock((51 - i) * 24):  # codes[0] 51 days back, the newest a day back
            codes.append(build.ticket(node=flow_section.id))
    with clock(60 * 24):
        closed = build.ticket(node=flow_section.id)
    build.act(closed, "close", who="owner", close_reason="by_design", body="مقصود")
    oldest = _report(world).oldest
    # the closed one is the oldest of all and is left out; the newest open one is past the 50
    assert [t.code for t in oldest] == codes[:50]
    assert [t.age_days for t in oldest[:2]] == [51, 50]


def test_no_closed_ticket_answers_zero(build, world, flow_section):
    code = build.ticket(node=flow_section.id)
    assert _report(world).closed_count == 0
    build.act(code, "close", who="owner", close_reason="by_design", body="مقصود")
    assert _report(world).closed_count == 1


# A fix that held, given 40 days back: inside a 90-day period, outside a 30-day one.
FIXED_40_DAYS_AGO = [963, (962, "start_fix", "dev", {}), (961, "ready_for_retest", "dev", {"commit_ref": "a1b2c3d"}),
                     (960, "fixed", "owner", {"build": "2.4.1"})]


def test_came_back_counts_the_verdicts_of_the_period(build, world, flow_section, clock):
    # Proven by mutation: count every verdict of the 8 weeks in the head, and the 30 days hold one.
    _walked(build, clock, flow_section.id, FIXED_40_DAYS_AGO)
    assert (_report(world).judged, _report(world, days=30).judged) == (1, 0)
    # the line still draws it: the 8 weeks are fixed, whatever the period
    assert [w.came_back_percent for w in _report(world, days=30).weeks].count(0) == 1


def test_the_oldest_keep_their_order_when_opened_at_once(build, world, flow_section, clock):
    # Proven by mutation: order by the opening time alone, and 60 tickets of one time come out of the cut in another order.
    with clock(48):  # all sixty at one moment
        codes = [build.ticket(node=flow_section.id) for _ in range(60)]
    # the first is written last, so the table holds it after the others: each act writes its ticket's row again
    # (`updated_at`, tickets/lifecycle.py:771), newest code first
    for code in reversed(codes):
        build.act(code, "comment", who="owner", body="x")
    assert [t.code for t in _report(world).oldest] == codes[:50]
