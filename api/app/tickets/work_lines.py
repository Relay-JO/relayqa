"""Decide which bell line a ticket act owes and whom it tells, and name the line each lifecycle row owes.

Each kind goes through `bell.notify`. A line carries its facts as JSON in `detail`, and the UI words it.
No line tells a person of their own act.
"""
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.identity.models import Person
from app.infrastructure.bell import detail, notify, taken_while_away
from app.projects.team import Team, teams
from app.projects.work import worker_id
from app.tickets import ball
from app.tickets.models import Ticket


@dataclass(frozen=True)
class RowTaken:
    """A lifecycle row just taken on a ticket, as the line it owes reads it.

    `status_was` and `holder_was` are the ticket's status and its fix's holder before the row; `mention_ids` are the
    members the row mentions, checked, the person who did it not among them; `team` is the project's as the act read it
    after the wait for the write lock and before the row's writes: the person who did it may show away in it still.
    """
    ticket: Ticket
    done_by: Person
    body: str | None
    attachments: int
    status_was: str
    holder_was: int | None
    mention_ids: list[int]
    at: datetime
    team: Team


def ticket_assigned(session: Session, ticket: Ticket, what: str, assignee_id: int, done_by: Person,
                    at: datetime) -> None:
    """Tell a person that the fix, the question or the retest of a ticket was assigned to them (`what` says which)."""
    if assignee_id != done_by.id:
        notify(session, "ticket_assigned", assignee_id, done_by=done_by.id, project_id=ticket.project_id, at=at,
               subject_id=ticket.id, detail=detail(code=ticket.code, what=what))


def ticket_given_back(session: Session, ticket: Ticket, pool_owner_id: int, reason: str, done_by: Person,
                      at: datetime) -> None:
    """Tell a ticket pool's owner that a developer gave a ticket back to it, with the reason."""
    if pool_owner_id != done_by.id:
        notify(session, "ticket_given_back", pool_owner_id, done_by=done_by.id, project_id=ticket.project_id, at=at,
               subject_id=ticket.id, detail=detail(code=ticket.code, reason=reason))


def ticket_paused(session: Session, ticket: Ticket, pool_owner_id: int, reason: str, done_by: Person,
                  at: datetime) -> None:
    """Tell a ticket pool's owner that the holder paused a ticket in progress, with the reason."""
    if pool_owner_id != worker_id(done_by):
        notify(session, "ticket_paused", pool_owner_id, done_by=done_by.id, project_id=ticket.project_id, at=at,
               subject_id=ticket.id, detail=detail(code=ticket.code, reason=reason))


def ticket_resumed(session: Session, ticket: Ticket, pool_owner_id: int, done_by: Person, at: datetime) -> None:
    """Tell a ticket pool's owner that the holder resumed a paused ticket."""
    if pool_owner_id != worker_id(done_by):
        notify(session, "ticket_resumed", pool_owner_id, done_by=done_by.id, project_id=ticket.project_id, at=at,
               subject_id=ticket.id, detail=detail(code=ticket.code))


def ticket_in_your_pool(session: Session, ticket: Ticket, pool_owner_id: int, done_by: Person, at: datetime) -> None:
    """Tell a ticket pool's owner that another person opened a ticket into it, which awaits their assignment."""
    if pool_owner_id != done_by.id:
        notify(session, "ticket_in_your_pool", pool_owner_id, done_by=done_by.id, project_id=ticket.project_id, at=at,
               subject_id=ticket.id, detail=detail(code=ticket.code))


def ticket_back(session: Session, ticket: Ticket, developer_id: int, why: str, done_by: Person, at: datetime) -> None:
    """Tell a developer that a ticket is back with them: judged not fixed or not done, or reopened (`why`)."""
    if developer_id != done_by.id:
        notify(session, "ticket_back", developer_id, done_by=done_by.id, project_id=ticket.project_id, at=at,
               subject_id=ticket.id, detail=detail(code=ticket.code, why=why))


# What a ticket's assignment is of, by the status it was made in; the fix's statuses are the rest.
_ASSIGNED_WHAT = {"needs_info": "question", "awaiting_retest": "retest"}


def retests_to_assign(session: Session, project_id: int, retests: int, done_by: Person, at: datetime) -> None:
    """Tell the project's other owners that turning the fixer-does-not-judge setting on left them retests to assign."""
    team = teams(session).get(project_id)
    for owner_id in sorted((team.owners if team else frozenset()) - {done_by.id}):
        notify(session, "retests_to_assign", owner_id, done_by=done_by.id, project_id=project_id, at=at,
               detail=detail(tickets=retests))


def _pool_owner_id(session: Session, ticket: Ticket) -> int | None:
    """Return the owner of the pool the ticket waits in."""
    return session.scalar(select(ball.ticket_pool_owner()).where(Ticket.id == ticket.id))


def _assigned(session: Session, taken: RowTaken) -> None:
    """Tell an assignment's assignee: of the fix, the question or the retest, by the status it was made in."""
    what = _ASSIGNED_WHAT.get(taken.ticket.status, "fix")
    assignee_id = taken.ticket.assignee_id if what == "fix" else taken.ticket.answer_assignee_id
    ticket_assigned(session, taken.ticket, what, assignee_id, taken.done_by, taken.at)


def _given_back(session: Session, taken: RowTaken) -> None:
    """Tell the pool's owner that the ticket's fix was given back, with its reason."""
    ticket_given_back(session, taken.ticket, _pool_owner_id(session, taken.ticket), taken.body or "", taken.done_by,
                      taken.at)


def _paused(session: Session, taken: RowTaken) -> None:
    """Tell the pool's owner that the ticket was paused, with its reason."""
    ticket_paused(session, taken.ticket, _pool_owner_id(session, taken.ticket), taken.ticket.pause_reason,
                  taken.done_by, taken.at)


def _resumed(session: Session, taken: RowTaken) -> None:
    """Tell the pool's owner that the ticket was resumed."""
    ticket_resumed(session, taken.ticket, _pool_owner_id(session, taken.ticket), taken.done_by, taken.at)


def _taken_from_the_away(session: Session, taken: RowTaken) -> None:
    """Tell the holder before a take or a start of the fix that it was taken, when that holder was another person.

    A locked row passes only when the holder is the person who did it or away, so another holder here is away.
    """
    if taken.holder_was is not None and taken.holder_was != worker_id(taken.done_by):
        taken_while_away(session, taken.ticket.project_id, taken.holder_was, taken.done_by.id, taken.at,
                         code=taken.ticket.code)


def _back(why: str):
    """Return the line that tells a ticket's developer it is back with them, for this reason (`ticket_back`)."""
    def write(session: Session, taken: RowTaken) -> None:
        if taken.ticket.assignee_id is not None:
            ticket_back(session, taken.ticket, taken.ticket.assignee_id, why, taken.done_by, taken.at)
    return write


# The pools' lines a lifecycle row may owe, by the name its row gives (`transitions.Transition.line`), each written after
# the row's event.
ROW_LINES = {"assigned": _assigned, "given_back": _given_back, "paused": _paused, "resumed": _resumed,
             "taken_while_away": _taken_from_the_away, "back_not_fixed": _back("not_fixed"),
             "back_not_done": _back("not_done"), "back_reopened": _back("reopened")}
