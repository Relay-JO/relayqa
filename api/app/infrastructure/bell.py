"""The notifications engine: the one write path into the bell, and what a person reads from it.

`notify` is the only function that inserts a row (`test_nothing_writes_notifications_but_notify` proves it), so a
command tells a person something by calling it, never by building a row. `detail` writes a line's facts as the bell's
type reads them. Time is passed in (`now`), never read here.
"""
import json
from datetime import datetime

from sqlalchemy import Select, update
from sqlalchemy.orm import Session

from app.infrastructure.catalog import (NOTIFICATION_KINDS, POOL_LINE_KINDS, TICKET_LINE_KINDS)
from app.infrastructure.models import Notification
from app.infrastructure.shapes import NotificationFacts

# The kinds whose `subject_id` is a person: the one whose account the admin suspended or removed from the project.
ABOUT_A_PERSON = ("account_suspended", "account_suspended_removed", "account_removed")
# The kinds a person reads without being a member of the line's project: an invitation and an owner grant offered to
# them (the admin names anyone by email), and a grant's answer to its granter (the admin's naming has no granter in the
# project). Every other line of a project shows only to its members (`shown`).
OUTSIDE_A_MEMBERSHIP = ("invitation", "owner_grant", "owner_grant_accepted", "owner_grant_declined")
# The kinds whose `detail` is facts as JSON: the pools' lines, the tickets' lines, and the tool's own line of an agent's
# stall.
FACT_LINE_KINDS = (*POOL_LINE_KINDS, *TICKET_LINE_KINDS, "agent_stalled")
# What the bell holds: every unread line, and the read ones of this many days (What's New's span) ...
KEPT_DAYS = 7
# ... at most this many, newest first.
MOST_LINES = 200
# The longest `detail` the column keeps; a longer text is cut, never refused.
DETAIL_MAX = 300


def notify(session: Session, kind: str, person_id: int, *, done_by: int, project_id: int | None = None,
           subject_id: int | None = None, detail: str | None = None, at: datetime) -> None:
    """Add one line to a person's notifications, in the caller's transaction: it stands or falls with the act it tells.

    Args:
        kind: one of `catalog.NOTIFICATION_KINDS`.
        person_id: who reads it.
        done_by: the person who did it.
        subject_id: the invitation or the owner grant the line asks an answer for; for a kind of `ABOUT_A_PERSON`, the
            person the line is about; for a kind of `catalog.TICKET_SUBJECT_KINDS`, the ticket.
        detail: a short text, such as the roles.

    Raises:
        ValueError: when the kind is not in the catalog, a bug of the caller and never a person's error.
    """
    if kind not in NOTIFICATION_KINDS:
        raise ValueError(f"unknown notification kind: {kind!r}")
    session.add(Notification(person_id=person_id, kind=kind, project_id=project_id, done_by=done_by,
                             subject_id=subject_id, detail=detail[:DETAIL_MAX] if detail else None, created_at=at))


def detail(**facts) -> str:
    """Return facts as JSON that fits `detail`; a long reason, excerpt or place is cut and ends with "…".

    The facts are built as the bell's type first, so a fact or a value it does not name fails the act that writes the
    line, in the suite, and never the bell's read.

    Raises:
        ValidationError: a fact, or a `what` or `why`, that `NotificationFacts` does not name: a bug of the caller.
    """
    NotificationFacts(**facts)
    text = json.dumps(facts, ensure_ascii=False)
    # Escaped place titles also need room: notify's final column limit must never cut JSON syntax.
    key = next((name for name in ("reason", "excerpt", "place") if facts.get(name)), "excerpt")
    free = facts.get(key)
    while len(text) > DETAIL_MAX and free:
        # the overflow in characters, plus one for the "…"; an escaped character makes the JSON longer, so it may loop
        free = free[:max(len(free) - (len(text) - DETAIL_MAX) - 1, 0)]
        text = json.dumps({**facts, key: free + "…"}, ensure_ascii=False)
    return text


def taken_while_away(session: Session, project_id: int, holder_id: int, done_by: int, at: datetime, *,
                     checks: int = 0, place: str | None = None, round: int | None = None,
                     round_id: int | None = None, node_id: int | None = None, code: str | None = None) -> None:
    """Tell an away holder that another person took checks or a ticket from their queue."""
    if holder_id != done_by:
        facts = {"checks": checks, "place": place, "round": round, "round_id": round_id, "node_id": node_id,
                 "code": code}
        notify(session, "taken_while_away", holder_id, done_by=done_by, project_id=project_id, at=at,
               detail=detail(**{name: value for name, value in facts.items() if value}))


def shown(member_of: Select):
    """Return the condition of a shown line: a line of a project shows only while its reader is a member of it.

    A ticket's line reads the ticket as it is now, and every line opens a page of its project. Once the reader's
    membership ends, those pages refuse them, so the line is not shown, not counted and not marked read.
    A line with no project and a kind of `OUTSIDE_A_MEMBERSHIP` always show. The row
    stays and shows again if the person joins again. `member_of` is the reader's projects, which the caller takes from
    the memberships (`memberships.member_project_ids`): the bell reads no membership itself. One subquery inside the
    caller's statement.
    """
    return (Notification.project_id.is_(None) | Notification.kind.in_(OUTSIDE_A_MEMBERSHIP)
            | Notification.project_id.in_(member_of))


def mark_read(session: Session, person_id: int, ids: list[int] | None, now: datetime, member_of: Select) -> None:
    """Mark the person's own unread notifications read: the ones named, or every one the bell shows when none is named.

    The ids of another person's lines change nothing; `member_of` is the person's projects (`shown`).
    """
    query = update(Notification).where(Notification.person_id == person_id, Notification.read_at.is_(None),
                                       shown(member_of))
    if ids is not None:
        query = query.where(Notification.id.in_(ids))
    session.execute(query.values(read_at=now))
