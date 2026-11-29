"""Close reasons and monitoring: a close carries one reason from a fixed list that must suit the ticket's kind, a
duplicate points at its original (and the original lists it), reopening wipes the reason, a fixed verdict closes as
«fixed»; ticket rows carry how often a ticket was reopened and how long it has sat idle; the tickets monitor counts, per
kind, what is open, idle, reopened, how long fixes take and why tickets closed in the last 30 days.
Time is moved by the `clock` fixture, which stamps the writes back: the timeline itself is append-only."""
import pytest

from tests.commands.conftest import read_board, read_check, read_lookups, read_ticket, read_tickets, refused

OPENED = "BUG-001"


def test_a_close_needs_a_known_reason_that_suits_the_kind(build, items_section):
    # the positive twin is `test_a_close_with_a_reason_that_suits_the_kind_is_recorded`
    bug = build.ticket(kind="bug", node=items_section.id)
    enhancement = build.ticket(kind="enhancement", node=items_section.id)
    assert refused(build.act, bug, "close", who="owner").code == "CLOSE_REASON_REQUIRED"
    assert refused(build.act, bug, "close", who="owner", close_reason="lost").code == "CLOSE_REASON_UNKNOWN"
    assert refused(build.act, bug, "close", who="owner", close_reason="wont_do").code == "CLOSE_REASON_KIND"
    assert refused(build.act, enhancement, "close", who="owner", close_reason="by_design").code == "CLOSE_REASON_KIND"


def test_a_close_with_a_reason_that_suits_the_kind_is_recorded(build, world, items_section):
    bug = build.ticket(kind="bug", node=items_section.id)
    build.act(bug, "close", who="owner", close_reason="cannot_reproduce", resolution="جرّبت ٣ مرات")
    closed = read_ticket(world, bug)
    assert (closed.status, closed.close_reason, closed.resolution) == ("closed", "cannot_reproduce", "جرّبت ٣ مرات")
    assert closed.events[-1].body == "Cannot reproduce\nجرّبت ٣ مرات"


def test_a_duplicate_names_its_original(build, items_section):
    build.ticket(kind="bug", node=items_section.id, title="أصل")
    copy = build.ticket(kind="bug", node=items_section.id, title="نسخة")
    assert refused(build.act, copy, "close", who="owner", close_reason="duplicate").code == "DUPLICATE_OF_REQUIRED"
    assert refused(build.act, copy, "close", who="owner", close_reason="duplicate",
                   duplicate_of=copy).code == "DUPLICATE_OF_SELF"


def test_a_duplicate_points_at_its_original_and_the_original_lists_it(build, world, items_section):
    original = build.ticket(kind="bug", node=items_section.id, title="أصل")
    copy = build.ticket(kind="bug", node=items_section.id, title="نسخة")
    build.act(copy, "close", who="owner", close_reason="duplicate", duplicate_of=original.lower())
    closed = read_ticket(world, copy)
    assert closed.duplicate_of.code == original
    assert closed.events[-1].body == f"Duplicate · {original}"
    assert [d.code for d in read_ticket(world, original).duplicates] == [copy]


def test_reopen_wipes_the_reason_and_the_link_but_the_timeline_keeps_them(build, world, items_section):
    original = build.ticket(kind="bug", node=items_section.id)
    copy = build.ticket(kind="bug", node=items_section.id)
    build.act(copy, "close", who="owner", close_reason="duplicate", duplicate_of=original)
    build.act(copy, "reopen", who="owner", body="ليس مكرراً")
    reopened = read_ticket(world, copy)
    assert (reopened.close_reason, reopened.duplicate_of) == (None, None)
    assert read_ticket(world, original).duplicates == []
    assert "Duplicate" in reopened.events[-2].body


def test_a_fixed_verdict_closes_as_fixed(build, world):
    build.section(checks=["كلمة المرور"])
    rnd = build.round()
    build.result(rnd.id, "USR-001", "fail", severity="major")
    build.act(OPENED, "start_fix")
    build.act(OPENED, "ready_for_retest", commit_ref="a1b2c3d")
    build.act(OPENED, "fixed", who="owner", build="2.4.1")
    ticket = read_ticket(world, OPENED)
    assert (ticket.status, ticket.close_reason) == ("closed", "fixed")
    (on_the_check,) = read_check(world, "USR-001").tickets
    assert (on_the_check.status, on_the_check.close_reason) == ("closed", "fixed")  # the section table's status badge


def test_bootstrap_sends_each_reason_with_the_kinds_it_suits(world):
    reasons = {r.code: r.kinds for r in read_lookups(world).close_reasons}
    assert reasons == {"fixed": ["bug"], "done": ["enhancement", "feature"], "by_design": ["bug"],
                       "cannot_reproduce": ["bug"], "duplicate": ["bug", "enhancement", "feature"],
                       "wont_do": ["enhancement", "feature"], "wrong_kind": ["bug", "enhancement", "feature"]}


def test_a_row_carries_how_often_its_ticket_was_reopened(build, world, items_section):
    bug = build.ticket(kind="bug", node=items_section.id)
    for _ in range(2):
        build.act(bug, "close", who="owner", close_reason="fixed")
        build.act(bug, "reopen", who="owner", body="عاد")
    (row,) = read_tickets(world, kind="bug", status="all").rows
    assert (row.reopen_count, row.stale_days) == (2, None)


def test_an_open_ticket_carries_the_days_it_has_sat_idle(build, world, items_section, clock):
    with clock(hours=9 * 24):
        bug = build.ticket(kind="bug", node=items_section.id)
    (row,) = read_tickets(world, kind="bug", status="all").rows
    assert (row.code, row.stale_days) == (bug, 9)


def test_a_closed_ticket_is_never_idle(build, world, items_section, clock):
    # Mutation: `views.rows` gives `stale_days` with no `OPEN_STATUSES` condition; this goes red by name.
    with clock(hours=9 * 24):
        done = build.ticket(kind="bug", node=items_section.id)
        build.act(done, "close", who="owner", close_reason="fixed")
    (row,) = read_tickets(world, kind="bug", status="all").rows
    assert (row.code, row.stale_days) == (done, None)


def _a_tracker_at_work(build, section):
    """Open and close tickets of the three kinds as a tracker does; answer the idle bug's and the bounced bug's codes.

    The idle bug is a blocker nobody touched; the bounced bug was closed and reopened. Of the other bugs one closes as
    fixed and one by design; the enhancements close as won't do and as done.
    """
    idle = build.ticket(kind="bug", node=section.id, severity="blocker")
    bounced = build.ticket(kind="bug", node=section.id)
    build.act(bounced, "close", who="owner", close_reason="fixed")
    build.act(bounced, "reopen", who="owner", body="عاد")
    for reason in ("fixed", "by_design"):
        build.act(build.ticket(kind="bug", node=section.id), "close", who="owner", close_reason=reason)
    build.act(build.ticket(kind="enhancement", node=section.id), "close", who="owner", close_reason="wont_do")
    build.act(build.ticket(kind="enhancement", node=section.id), "close", who="owner", close_reason="done")
    return idle, bounced


def test_the_monitor_counts_what_is_open_urgent_and_reopened_per_kind(build, world, items_section):
    _idle, bounced = _a_tracker_at_work(build, items_section)
    monitor = read_board(world).monitor
    assert set(monitor) == {"bug", "enhancement", "feature"}
    bug = monitor["bug"]
    assert (bug.open, bug.urgent, bug.stale, bug.reopened) == (2, 1, 0, 1)
    assert bug.reopened_top.model_dump() == {"code": bounced, "n": 1}


def test_the_monitor_counts_the_closed_by_reason_and_the_fix_days_per_kind(build, world, items_section):
    _a_tracker_at_work(build, items_section)
    monitor = read_board(world).monitor
    assert monitor["bug"].closed == {"fixed": 1, "by_design": 1}
    assert monitor["bug"].fix_days == 0.0
    assert monitor["enhancement"].closed == {"wont_do": 1, "done": 1}
    assert monitor["enhancement"].fix_days == 0.0  # "done" is the enhancement's "fixed": it counts in the mean


def test_the_monitor_counts_the_open_tickets_idle_for_8_days(build, world, items_section, clock):
    with clock(hours=8 * 24):
        idle, _bounced = _a_tracker_at_work(build, items_section)
    bug = read_board(world).monitor["bug"]
    assert bug.stale == 2
    assert bug.stale_oldest.model_dump() == {"code": idle, "n": 8}


def test_the_monitor_leaves_out_what_closed_31_days_ago(build, world, items_section, clock):
    with clock(hours=31 * 24):
        _a_tracker_at_work(build, items_section)
    assert read_board(world).monitor["bug"].closed == {}  # outside the 30-day window


@pytest.fixture
def one_check(build):
    """A section with one check, USR-001, and a running round over it."""
    build.section(checks=["كلمة المرور"])
    return build.round()


def test_a_note_needs_the_kind_the_owner_picks(build, one_check):
    assert refused(build.result, one_check.id, "USR-001", "note", note="x").code == "RESULT_TICKET_KIND_REQUIRED"


def test_a_fail_is_always_a_bug(build, world, one_check):
    assert refused(build.result, one_check.id, "USR-001", "fail", severity="major",
                   ticket_kind="enhancement").code == "RESULT_FAIL_IS_BUG"
    build.result(one_check.id, "USR-001", "fail", severity="major")
    assert read_ticket(world, OPENED).kind == "bug"


def test_a_note_opens_the_kind_the_owner_picks(build, world, one_check):
    opened = build.result(one_check.id, "USR-001", "note", severity="minor", note="تعطيل الكل = لا مستخدم",
                          ticket_kind="enhancement")
    assert [change.model_dump() for change in opened.ticket_changes] == [{"code": "ENH-001", "change": "opened"}]
    enhancement = read_ticket(world, "ENH-001")
    assert (enhancement.kind, enhancement.severity, enhancement.check_code) == ("enhancement", "minor", "USR-001")


def test_a_note_opens_a_bug_with_the_severity_it_names(build, world, one_check):
    build.result(one_check.id, "USR-001", "note", severity="minor", ticket_kind="bug")
    assert read_ticket(world, OPENED).severity == "minor"


def test_a_second_note_on_a_check_with_an_open_ticket_reuses_it(build, one_check):
    # the case already has an open ticket: a second note re-uses it, so no kind is needed
    build.result(one_check.id, "USR-001", "note", severity="minor", note="x", ticket_kind="enhancement")
    assert build.result(one_check.id, "USR-001", "note", note="ما زال").ticket_changes == []
