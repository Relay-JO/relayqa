"""The lifecycle through the commands: the one road to "closed", a new row as the only change a new action needs, a
refused act that leaves the ticket as it was, and a deferral's return point."""
import typing
from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.tickets import transitions
from app.tickets.transitions import TicketField, Transition
from app.infrastructure.sessions import outside_projects
from app.tickets import commands as commands_tickets
from app.infrastructure.db import utcnow
from app.identity.models import Person
from app.tickets.models import TimelineEvent
from app.infrastructure import permissions
from app.infrastructure.permissions import PERMISSIONS, PROJECT, Permission
from app.tickets.shapes import ticket_action_shape
from app.tickets import lifecycle
from app.tickets.found import get_ticket
from app.identity.accounts import today_of
from tests.build import AGENT_KEY, person_id, proven
from tests.commands.conftest import read_ticket, refused
from app.views import commands as commands_views

COMMIT = "a1b2c3d"


@pytest.fixture
def bare_section(build):
    """Return the id of the section the tickets open in."""
    return build.section().id


def _awaiting_retest(build, node):
    """Open a bug from a failed result in a new round and bring it to its retest; return its code."""
    round_id = build.round().id
    check = build.check(node, "الأول").code
    ticket = build.result(round_id, check, "fail", severity="major", note="سقط").ticket_changes[0].code
    build.act(ticket, "start_fix")
    build.act(ticket, "ready_for_retest", commit_ref=COMMIT)
    return ticket


def test_a_fixed_verdict_still_closes_when_the_reason_fits(build, world, bare_section):
    ticket = _awaiting_retest(build, bare_section)
    assert build.act(ticket, "fixed", who="owner", build="2.4.1").status == "closed"
    page = read_ticket(world, ticket)
    assert (page.status, page.close_reason, page.ball.model_dump()) == ("closed", "fixed", {"people": [], "owners": False})


def test_a_fixed_verdict_keeps_the_note_the_ticket_had(build, world, bare_section):
    # Proven by mutation: in lifecycle._closing, give a row that does not carry the note None in place of the ticket's
    # note; this goes red.
    ticket = _awaiting_retest(build, bare_section)
    build.act(ticket, "close", who="owner", close_reason="by_design", resolution="مقصود في الإصدار 1")
    build.act(ticket, "reopen", who="owner", body="عاد")
    build.act(ticket, "start_fix")
    build.act(ticket, "ready_for_retest", commit_ref=COMMIT)
    assert build.act(ticket, "fixed", who="owner", build="2.4.1").status == "closed"
    page = read_ticket(world, ticket)
    assert (page.status, page.close_reason, page.resolution) == ("closed", "fixed", "مقصود في الإصدار 1")


def test_a_fixed_verdict_empties_the_holder_of_the_ticket_it_closes(build, world, bare_section):
    ticket = _awaiting_retest(build, bare_section)
    assert read_ticket(world, ticket).assignee_id == person_id("dev")  # the twin: held while it waits for the retest
    build.act(ticket, "fixed", who="owner", build="2.4.1")
    page = read_ticket(world, ticket)
    assert (page.status, page.assignee_id) == ("closed", None)


# The matrix shares a ticket between its refused cells on this. Two mechanisms hold it: lifecycle.transition checks
# every requirement before it writes, and sessions.transaction rolls a refused command back. Proven by mutation: in
# transition, write the event before the requirements, and in sessions.transaction, commit on an error; this goes red. Either
# alone keeps it green, as the other still holds.
def test_a_refused_act_leaves_the_ticket_as_it_was(build, world, bare_section):
    ticket = build.ticket(node=bare_section)
    build.act(ticket, "start_fix")
    before = read_ticket(world, ticket)
    assert refused(build.act, ticket, "pause", body="استراحة").code == "TICKET_REACHED_REQUIRED"
    assert read_ticket(world, ticket) == before


def test_the_same_act_accepted_changes_the_ticket(build, world, bare_section):
    ticket = build.ticket(node=bare_section)
    build.act(ticket, "start_fix")
    before = read_ticket(world, ticket)
    build.act(ticket, "pause", body="استراحة", reached="نصف الطريق")
    assert [e.event_type for e in read_ticket(world, ticket).events] == [e.event_type for e in before.events] + ["paused"]


@pytest.fixture
def park(monkeypatch):
    """Add the action "park" to the tables for the test, and return the wire shape built from them.

    The owner puts a new enhancement aside with a reason, and says when to come back to it, a field no row carried
    before. The lifecycle table gets one row and the permissions table its row; the row names the line it owes,
    "closed".
    """
    come_back = TicketField("come_back", 40, sets="resolution")
    row = Transition("parked", "park", ("new",), "deferred", ("enhancement",), requires=("body",),
                     carries=(come_back, *transitions.TRANSITIONS["defer"].carries), line="closed")
    monkeypatch.setitem(transitions.TRANSITIONS, "park", row)
    # the assembled table takes no share once sealed, so the test reads a copy that holds the row
    monkeypatch.setattr(permissions, "PERMISSIONS", {**PERMISSIONS, "park": Permission(PROJECT, ("owner",))})
    # the list of event types is derived from the table at import, so a row added here at run time is added to it too
    monkeypatch.setattr(lifecycle, "TICKET_EVENT_TYPES", (*transitions.TICKET_EVENT_TYPES, "parked"))
    return ticket_action_shape(transitions.TRANSITIONS)


# Proven by mutation: in tickets/shapes.ticket_action_shape, leave out the fields of the rows; this goes red. In
# lifecycle._move, skip writing the fields; this goes red. In lifecycle.transition, skip the row's line; this goes red.
def test_one_row_is_all_a_new_action_needs(build, world, bare_section, park):
    assert "park" in typing.get_args(park.model_fields["action"].annotation)
    ticket = build.ticket(kind="enhancement", node=bare_section)
    build.act(ticket, "comment", body="following")  # a human who comments follows the ticket
    with world("owner") as ctx:
        out = commands_tickets.act_on_ticket(ctx, ticket, park(action="park", body="لاحقاً", come_back="  v2  "))
        # read in the world, not through the page: the page's wire shape holds the event types of the import, and
        # "parked" joins at run time
        written = get_ticket(ctx.session, ticket)
        event = ctx.session.scalars(select(TimelineEvent).where(TimelineEvent.ticket_id == written.id)
                                    .order_by(TimelineEvent.id.desc())).first()
        assert (out.status, written.resolution) == ("deferred", "v2")
        assert (event.event_type, event.from_status, event.to_status, event.body) == ("parked", "new", "deferred", "لاحقاً")
    assert [line.facts.code for line in commands_views.my_notifications(proven("dev")).notifications
            if line.kind == "ticket_closed"] == [ticket]


@pytest.mark.parametrize(("kind", "acts", "body", "code"), [
    ("bug", (), "x", "TICKET_ACTION_KIND"),
    ("enhancement", ("start_fix",), "x", "TICKET_ACTION_NOT_ALLOWED"),
    ("enhancement", (), None, "TICKET_BODY_REQUIRED"),
], ids=["bug", "in_progress", "no_body"])
def test_a_new_row_refuses_what_it_does_not_allow(build, world, bare_section, park, kind, acts, body, code):
    ticket = build.ticket(kind=kind, node=bare_section)
    for act in acts:
        build.act(ticket, act)
    with world("owner") as ctx:
        assert refused(commands_tickets.act_on_ticket, ctx, ticket,
                       park(action="park", body=body, come_back="v2")).code == code


def test_an_event_of_an_unlisted_type_is_refused(build, world, bare_section):
    ticket = build.ticket(node=bare_section)
    with world("owner") as ctx, pytest.raises(ValueError, match="nope"):
        lifecycle.add_event(ctx.session, get_ticket(ctx.session, ticket), ctx.person, "nope")


@pytest.mark.parametrize("old_name", ["retest_passed", "retest_failed", "ticket_linked"])
def test_an_event_under_an_old_name_is_refused(build, world, bare_section, old_name):
    # Mutation: add the name back to `transitions.TICKET_EVENT_TYPES`; its case is accepted and fails.
    ticket = build.ticket(node=bare_section)
    with world("owner") as ctx, pytest.raises(ValueError, match=old_name):
        lifecycle.add_event(ctx.session, get_ticket(ctx.session, ticket), ctx.person, old_name)


def test_an_event_of_a_listed_type_is_written(build, world, bare_section):
    ticket = build.ticket(node=bare_section)
    with world("owner") as ctx:
        assert lifecycle.add_event(ctx.session, get_ticket(ctx.session, ticket), ctx.person, "comment",
                                   body="ok").event_type == "comment"


# ── a deferral's return point ──


def _tomorrow():
    """Return tomorrow's date in UTC."""
    return utcnow().date() + timedelta(days=1)


def _in_zone(build, zone):
    """Put the owner's account in this time zone, through their profile."""
    build.profile("owner", name="ليث", lang="en", stall_days=7, time_zone=zone)


def test_a_deferral_names_a_release(build, world, bare_section):
    ticket, release = build.ticket(kind="enhancement", node=bare_section), build.release("2.5")
    build.act(ticket, "defer", who="owner", body="لاحقاً", return_release_id=release)
    page = read_ticket(world, ticket)
    assert (page.status, page.return_release, page.return_date) == ("deferred", "2.5", None)


def test_a_deferral_names_no_released_release(build, world, bare_section):
    # Proven by mutation: drop `or release.status != "open"` in _a_return_point and the defer is accepted.
    ticket, release = build.ticket(kind="enhancement", node=bare_section), build.release("2.4")
    build.verdict(release)
    build.mark_released(release)
    assert refused(build.act, ticket, "defer", who="owner", body="لاحقاً",
                   return_release_id=release).code == "RETURN_RELEASE_NOT_OPEN"
    assert read_ticket(world, ticket).status == "new"


def test_a_deferral_names_a_date_ahead(build, world, bare_section):
    ticket = build.ticket(kind="enhancement", node=bare_section)
    build.act(ticket, "defer", who="owner", body="لاحقاً", return_date=_tomorrow())
    page = read_ticket(world, ticket)
    assert (page.return_release, page.return_date) == (None, _tomorrow())


def test_a_deferral_to_today_is_refused(build, bare_section):
    ticket = build.ticket(kind="enhancement", node=bare_section)
    assert refused(build.act, ticket, "defer", who="owner", body="لاحقاً",
                   return_date=utcnow().date()).code == "RETURN_DATE_PAST"


# 11:00 UTC on the 10th is already the 11th at UTC+14: the same day is past there and ahead in UTC.
AT_ELEVEN = datetime(2026, 10, 10, 11, 0, tzinfo=timezone.utc)


def test_a_return_day_that_is_today_where_the_person_is_is_refused(build, bare_section, monkeypatch):
    monkeypatch.setattr(lifecycle, "utcnow", lambda: AT_ELEVEN)
    ticket = build.ticket(kind="enhancement", node=bare_section)
    _in_zone(build, "Pacific/Kiritimati")
    assert refused(build.act, ticket, "defer", who="owner", body="لاحقاً",
                   return_date=date(2026, 10, 11)).code == "RETURN_DATE_PAST"


@pytest.mark.parametrize(("zone", "day"), [("Pacific/Kiritimati", date(2026, 10, 12)), ("UTC", date(2026, 10, 11))])
def test_a_return_day_after_the_persons_own_today_is_kept(build, world, bare_section, monkeypatch, zone, day):
    monkeypatch.setattr(lifecycle, "utcnow", lambda: AT_ELEVEN)
    ticket = build.ticket(kind="enhancement", node=bare_section)
    _in_zone(build, zone)
    build.act(ticket, "defer", who="owner", body="لاحقاً", return_date=day)
    assert read_ticket(world, ticket).return_date == day


def test_an_agents_today_is_its_owners(build):
    # No act of an agent reaches it yet, as a deferral is the owner's; the messages' tickets will.
    _in_zone(build, "Pacific/Kiritimati")
    with outside_projects() as session:
        agent = session.get(Person, person_id(AGENT_KEY))
        assert today_of(session, agent, AT_ELEVEN) == date(2026, 10, 11)


def test_a_deferral_names_one_point(build, bare_section):
    ticket, release = build.ticket(kind="enhancement", node=bare_section), build.release("2.5")
    assert refused(build.act, ticket, "defer", who="owner", body="لاحقاً", return_release_id=release,
                   return_date=_tomorrow()).code == "RETURN_POINT_TWO"


def test_a_new_deferral_replaces_the_point(build, world, bare_section):
    # Proven by mutation: learn only the point named in _a_return_point, no null for the other, and the old release stays.
    ticket, release = build.ticket(kind="enhancement", node=bare_section), build.release("2.5")
    build.act(ticket, "defer", who="owner", body="لاحقاً", return_release_id=release)
    build.act(ticket, "reopen", who="owner", body="عاد")
    build.act(ticket, "defer", who="owner", body="مرة أخرى")
    page = read_ticket(world, ticket)
    assert (page.status, page.return_release, page.return_date) == ("deferred", None, None)


def test_the_defer_form_offers_the_open_releases(build, world, bare_section):
    ticket = build.ticket(kind="enhancement", node=bare_section)
    older, gone, newer = build.release("2.4"), build.release("2.5"), build.release("2.6")
    build.verdict(gone)
    build.mark_released(gone)
    assert [(r.id, r.name) for r in read_ticket(world, ticket).return_releases] == [(newer, "2.6"), (older, "2.4")]


def test_the_defer_form_of_a_closed_ticket_offers_no_release(build, world, bare_section):
    ticket = build.ticket(kind="enhancement", node=bare_section)
    build.release("2.4")
    build.act(ticket, "close", who="owner", close_reason="wont_do")
    assert read_ticket(world, ticket).return_releases == []
