"""The tickets' commands and reads: open a ticket, act on one, read its page, list a tab, set the fixer-does-not-judge setting, tell the stalls.

A command answers with what changed (`TicketOut`), never with a page; the entry composes the page from `ticket_page`.
"""
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from app.projects import registry
from app.projects.world import InProject
from app.infrastructure.sessions import across_projects
from app.infrastructure import permissions
from app.infrastructure.db import utcnow
from app.infrastructure.errors import DomainError
from app.tickets.models import Ticket
from app.checks.models import Check
from app.projects.models import Project
from app.tickets.shapes import (
    Board, ClosedTickets, FixerDoesNotJudge, FixerDoesNotJudgeOut, TicketAction, TicketCreate, TicketDetail,
    TicketList, TicketOut,
)
from app.tickets import tickets as engine
from app.tickets.transitions import verdict_action
from app.tickets import work_lines, ball, stalls, ticket_lines
from app.checks.checks import get_check
from app.tickets.found import get_ticket
from app.projects.team import NO_TEAM, Team, ball_out, only_team, team_of, teams
from app.infrastructure.catalog import OPEN_STATUSES
from app.checks.tree import get_node
from app.projects.team import project_has_two_people


@dataclass(frozen=True)
class TicketFilters:
    """What the tickets table shows: one kind's tab, narrowed by status and by the optional filters."""
    kind: str = "bug"
    status: str = "open"
    root_node_id: int | None = None
    priority: str | None = None
    severity: str | None = None
    opened_by: str | None = None
    scope: str = "all"


def _ticket_out(ctx: InProject, ticket: Ticket, team: Team) -> TicketOut:
    """Return the ticket after the change: what it is now and who has the ball, by the project's `team`."""
    return TicketOut(code=ticket.code, kind=ticket.kind, status=ticket.status,
                   ball=ball_out(ball.ball_of(ctx.session, ticket, team)), assignee_id=ticket.assignee_id,
                   priority=ticket.priority, severity=ticket.severity, close_reason=ticket.close_reason)


def _page(ctx: InProject, ticket: Ticket) -> TicketDetail:
    """Return the ticket page with the board's lanes for its strip; an agent's read has none."""
    by_project = teams(ctx.session)
    waiting = {t.id for t, _, _ in ball.tickets_waiting_for(ctx.session, ctx.person, by_project)}
    return engine.ticket_detail(ctx.session, ticket, ctx.person, only_team(by_project), ctx.lang).model_copy(
        update={"lanes": engine.lanes(ctx.session, ctx.person, mine=waiting)})


def _placement(session: Session, data: TicketCreate) -> tuple[int | None, Check | None, Ticket | None]:
    """Resolve where a new ticket goes: its section, its check and its parent, in the order the errors are reported.

    A ticket from a check takes the check's section; one by hand names its section or none, and not both.

    Raises:
        DomainError: TICKET_NODE_WITH_CHECK.
    """
    check = get_check(session, data.check_code) if data.check_code else None
    parent = get_ticket(session, data.parent_code) if data.parent_code else None
    if check and data.node_id is not None:
        raise DomainError("TICKET_NODE_WITH_CHECK", check_code=check.code)
    if check:
        return check.node_id, check, parent
    return (get_node(session, data.node_id).id if data.node_id is not None else None), None, parent


def create_ticket(ctx: InProject, data: TicketCreate) -> TicketOut:
    """Open a ticket by hand and answer the ticket as it is now."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "create_ticket")
    node_id, check, parent = _placement(ctx.session, data)
    ticket = engine.create_ticket(ctx.session, ctx.person, data.model_dump(), node_id=node_id, check=check,
                                  parent=parent)
    return _ticket_out(ctx, ticket, team_of(ctx.session))


def act_on_ticket(ctx: InProject, code: str, data: TicketAction) -> TicketOut:
    """Apply an action to a ticket and answer the ticket as it is after it."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "act_on_ticket")
    ticket = engine.apply_action(ctx.session, ctx.person, get_ticket(ctx.session, code), data, lang=ctx.lang)
    return _ticket_out(ctx, ticket, team_of(ctx.session))


def retest_verdict(ctx: InProject, code: str, fixed: bool, build: str, note: str | None = None) -> TicketOut:
    """Give the retest verdict on a ticket awaiting it, on the build checked, and answer the ticket as it is after it.

    Fixed (or done, for an enhancement or a feature) closes it; not fixed (or not done) reopens it to its developer, and
    then `note` is required. The ticket's kind picks the lifecycle's row (`transitions.verdict_action`); the row's own
    locks and requirements decide the rest, as for any act.
    """
    permissions.require(ctx.person, ctx.roles_under_lock(), "retest_verdict")
    ticket = get_ticket(ctx.session, code)
    action = verdict_action(ticket.kind, fixed)
    given = {"build": build, **({"body": note} if note else {})}
    engine.apply_action(ctx.session, ctx.person, ticket, TicketAction(action=action, **given), lang=ctx.lang)
    return _ticket_out(ctx, ticket, team_of(ctx.session))


def ticket_page(ctx: InProject, code: str) -> TicketDetail:
    """Return the ticket page."""
    permissions.require(ctx.person, ctx.roles, "ticket_page")
    return _page(ctx, get_ticket(ctx.session, code))


def follow_ticket(ctx: InProject, code: str) -> TicketDetail:
    """Make the person follow the ticket with no comment, and return its page (the ticket's bell)."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "follow_ticket")
    ticket = get_ticket(ctx.session, code)
    ticket_lines.follow(ctx.session, ticket, [ctx.person], utcnow())
    return _page(ctx, ticket)


def unfollow_ticket(ctx: InProject, code: str) -> TicketDetail:
    """Stop the person following the ticket, and return its page."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "unfollow_ticket")
    ticket = get_ticket(ctx.session, code)
    ticket_lines.unfollow(ctx.session, ticket, ctx.person)
    return _page(ctx, ticket)


def ticket_read(ctx: InProject, code: str) -> TicketDetail:
    """Return the ticket as its agent reads it, with no board's lanes.

    Note the moment when the reader is an agent whose owner holds the ticket.
    """
    permissions.require(ctx.person, ctx.roles, "ticket_read")
    ticket = get_ticket(ctx.session, code)
    engine.note_agent_read(ticket, ctx.person)
    # the fixer-does-not-judge setting and the ball read the team of an open ticket alone (the budget's agent read_ticket)
    team = team_of(ctx.session) if ticket.status in OPEN_STATUSES else NO_TEAM
    return engine.ticket_detail(ctx.session, ticket, ctx.person, team, ctx.lang)


def ticket_list(ctx: InProject, filters: TicketFilters) -> TicketList:
    """Return one kind's tab in the tickets table, with its filters and counters."""
    permissions.require(ctx.person, ctx.roles, "ticket_list")
    return engine.list_tickets(ctx.session, filters.kind, filters.status, filters.root_node_id, filters.priority,
                             filters.severity, filters.opened_by, person=ctx.person, scope=filters.scope, lang=ctx.lang)


def board(ctx: InProject) -> Board:
    """Return the tickets' board: the open tickets, the closed of 30 days and the deferred, with the counts and the monitor."""
    permissions.require(ctx.person, ctx.roles, "board")
    return engine.board(ctx.session, ctx.person, lang=ctx.lang)


def closed_tickets(ctx: InProject, before_id: int | None) -> ClosedTickets:
    """Return a page of the closed tickets, newest first, behind the board's "All closed"."""
    permissions.require(ctx.person, ctx.roles, "closed_tickets")
    return engine.closed_tickets(ctx.session, ctx.person, before_id, lang=ctx.lang)


def tell_agent_stalls(*, now: datetime | None = None) -> int:
    """Tell each owner, once, that an agent of theirs has not acted on a ticket it took for a day. The server runs it.

    It spans every project and acts for no person, in the session that sees every project; it returns how many lines
    it wrote.
    """
    permissions.require(None, permissions.NO_ROLES, "tell_agent_stalls")
    with across_projects() as session:
        return stalls.tell_agent_stalls(session, now or utcnow())


def set_fixer_does_not_judge(ctx: InProject, data: FixerDoesNotJudge, *, now: datetime | None = None) -> FixerDoesNotJudgeOut:
    """Turn the fixer-does-not-judge setting on or off for the project. For its owners.

    Raises:
        DomainError: FIXER_SETTING_NEEDS_TWO_PEOPLE.
    """
    # under the lock: a verdict and a mark ready wait for the switch, and it for them
    permissions.require(ctx.person, ctx.roles_under_lock(), "set_fixer_does_not_judge")
    project = ctx.session.get(Project, ctx.project_id)
    if project.fixer_does_not_judge == data.on:
        return FixerDoesNotJudgeOut(retests_moved=0)
    if data.on and not project_has_two_people(ctx.session):
        raise DomainError("FIXER_SETTING_NEEDS_TWO_PEOPLE")
    moved = ball.retests_the_fixer_holds(ctx.session) if data.on else 0
    registry.set_fixer_does_not_judge(ctx.session, ctx.project_id, data.on)
    if moved:
        work_lines.retests_to_assign(ctx.session, ctx.project_id, moved, ctx.person, now or utcnow())
    return FixerDoesNotJudgeOut(retests_moved=moved)
