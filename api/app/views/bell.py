"""The bell's read: a person's notification lines with what each tells, and the lines a notifications message tells."""
import json
from datetime import datetime, timedelta

from sqlalchemy import Row, func, select, union
from sqlalchemy.orm import Session, aliased, joinedload

from app.infrastructure.catalog import (
    ACT_LINE_KINDS,
    LINES_READ,
    NOTIFICATION_MESSAGES_A_SCAN,
    ROLE_LINE_KINDS,
    TICKET_SUBJECT_KINDS,
    TRANSFER_DETAIL,
)
from app.identity.models import Account, Message, Person
from app.tickets.models import Ticket
from app.projects.models import Invitation, OwnerGrant, Project
from app.infrastructure.models import Notification
from app.infrastructure.shapes import NotificationFacts, NotificationOut
from app.views.shapes import Notifications
from app.projects import invitations, memberships
from app.identity.people import display_name
from app.identity.messages import MessageLines
from app.infrastructure.bell import ABOUT_A_PERSON, FACT_LINE_KINDS, KEPT_DAYS, MOST_LINES, shown


def page(session: Session, person_id: int, lang: str, now: datetime) -> Notifications:
    """Return the person's notifications across every project, newest first, and how many are unread.

    The bell holds every unread line and the read ones of the last `KEPT_DAYS` days, at most `MOST_LINES`. Four
    queries however many lines: the lines picked; the lines with what each tells (`_line_rows`); the third counts the
    unread; the fourth counts the invitations into the person's account that wait, which the account's tab shows.
    The session
    must see every project. A line of a project shows only while the person is a member of it (`shown`).
    The lines are picked first, as two reads joined, the unread and those made since `KEPT_DAYS` ago, each by its own
    index and its newest `MOST_LINES`; then read by their ids. As one condition with an OR, the read walked every line
    the person ever had; picked inside the read, the planner joined every line before it picked.
    A line made before then and read shows nowhere, however recently it was read.
    """
    mine = (Notification.person_id == person_id, shown(memberships.member_project_ids(person_id)))
    newest = Notification.id.desc()
    kept = union(
        select(Notification.id).where(*mine, Notification.read_at.is_(None)).order_by(newest).limit(MOST_LINES),
        select(Notification.id).where(*mine, Notification.created_at >= now - timedelta(days=KEPT_DAYS))
        .order_by(newest).limit(MOST_LINES)).subquery()
    picked = list(session.scalars(select(kept.c.id).order_by(kept.c.id.desc()).limit(MOST_LINES)))
    rows = _line_rows(session, Notification.id.in_(picked)) if picked else []
    unread = session.scalar(select(func.count()).where(Notification.person_id == person_id,
                                                        Notification.read_at.is_(None), shown(memberships.member_project_ids(person_id))))
    waiting = invitations.count_mine(session, person_id, now)
    return Notifications(unread=unread, invitations_waiting=waiting,
                         notifications=[_out(row, lang, now) for row in rows])


def message_lines(session: Session, message_ids: list[int], now: datetime) -> dict[int, MessageLines]:
    """Return what each notifications message tells now, by message id; a message left with nothing is not in it.

    A message's span is read again at each try: its reader's lines made after its `lines_from` and up to its making,
    still unread, shown to them and not an invitation. A reader whose notifications are off, or whose account
    is suspended, has nothing. Three queries however many messages and lines: the readers, the lines picked with their
    count, and the picked lines with what words them.
    """
    if not message_ids:
        return {}
    readers = {found.id: (account, name) for found, account, name in session.execute(
        select(Message, Account, Person.name).join(Account, Account.person_id == Message.person_id)
        .join(Person, Person.id == Message.person_id)
        .where(Message.id.in_(message_ids), Account.notify_every.is_not(None), Account.suspended_at.is_(None)))}
    if not readers:
        return {}
    ranked = (select(Notification.id.label("line_id"), Message.id.label("message_id"),
                     func.row_number().over(partition_by=Message.id, order_by=Notification.id.desc()).label("rank"),
                     func.count().over(partition_by=Message.id).label("total"))
              .join(Message, Message.person_id == Notification.person_id)
              .where(Message.id.in_(readers), Notification.created_at > Message.lines_from,
                     Notification.created_at <= Message.created_at, *_unsent())
              .subquery())
    picked = {line_id: (message_id, total) for line_id, message_id, total in session.execute(
        select(ranked.c.line_id, ranked.c.message_id, ranked.c.total).where(ranked.c.rank <= LINES_READ))}
    found: dict[int, MessageLines] = {}
    for row in _line_rows(session, Notification.id.in_(picked)) if picked else []:
        message_id, total = picked[row[0].id]
        account, name = readers[message_id]
        told = found.setdefault(message_id, MessageLines(account, name, [], total))
        told.lines.append(_out(row, account.lang, now))
    return found


def due_accounts(session: Session, since: datetime, now: datetime) -> list[Account]:
    """Return the accounts a notifications message is due to, held: their oldest waiting line is their interval old.

    The first line after a quiet time waits the interval too, so a person at work in the tool who reads it there gets
    no message; every waiting line is newer than the last message, so two messages are never closer than the interval.
    A suspended account and one set Off get none. At most `NOTIFICATION_MESSAGES_A_SCAN`, the next run takes the rest; a
    run at the same time skips the accounts this one holds, so no person gets two. One query.
    """
    oldest = (select(Notification.person_id, func.min(Notification.created_at).label("first"))
              .where(*_waiting_for_email(since)).group_by(Notification.person_id).subquery())
    return list(session.scalars(
        select(Account).join(oldest, oldest.c.person_id == Account.person_id)
        .where(Account.notify_every.is_not(None), Account.suspended_at.is_(None),
               oldest.c.first + func.make_interval(0, 0, 0, 0, 0, Account.notify_every) <= now)
        .order_by(Account.id).limit(NOTIFICATION_MESSAGES_A_SCAN).with_for_update(of=Account, skip_locked=True)))


def _unsent() -> tuple:
    """Return the conditions of a line a notifications message tells: unread, shown to its reader, not an invitation.

    An invitation went by its own message; a line read in the tool is dropped; a line of a project
    its reader left is not told.
    """
    return Notification.read_at.is_(None), shown(memberships.member_project_ids(Notification.person_id)), Notification.kind != "invitation"


def _waiting_for_email(since: datetime) -> tuple:
    """Return the conditions of a line that waits for its reader's next notifications message.

    A line `_unsent` tells, made after the later of the reader's last message and `since`, the moment email was turned
    on. `greatest` passes over a null: an account with no message yet starts at `since`.
    """
    last = select(Account.notified_at).where(Account.person_id == Notification.person_id).scalar_subquery()
    return *_unsent(), Notification.created_at > func.greatest(last, since)


def _line_rows(session: Session, *conditions, limit: int | None = None) -> list[Row]:
    """Return the lines that meet the conditions, newest first, each with what the bell and a message word it by.

    One query: each line comes with its project, who did it, the invitation or owner grant it asks an answer for, the
    person it is about, the ticket it is about, and whose work the ticket's opener's is. `_out` reads a row.
    """
    done_by_person, subject, ticket, opener = aliased(Person), aliased(Person), aliased(Ticket), aliased(Person)
    query = (
        select(Notification, Project.slug, Project.name, done_by_person, Invitation, OwnerGrant, subject.name, ticket,
               func.coalesce(opener.owner_id, opener.id))
        .outerjoin(Project, Project.id == Notification.project_id)
        .join(done_by_person, done_by_person.id == Notification.done_by)
        .outerjoin(subject, Notification.kind.in_(ABOUT_A_PERSON) & (subject.id == Notification.subject_id))
        .outerjoin(Invitation, (Notification.kind == "invitation") & (Invitation.id == Notification.subject_id))
        .outerjoin(OwnerGrant, (Notification.kind == "owner_grant") & (OwnerGrant.id == Notification.subject_id))
        .outerjoin(ticket, Notification.kind.in_(TICKET_SUBJECT_KINDS) & (ticket.id == Notification.subject_id))
        .outerjoin(opener, opener.id == ticket.created_by)
        .options(joinedload(done_by_person.owner))
        .where(*conditions)
        .order_by(Notification.id.desc()))
    return list(session.execute(query if limit is None else query.limit(limit)).all())


def _out(row: Row, lang: str, now: datetime) -> NotificationOut:
    """Return one row of `_line_rows` as the bell answers it, in a language. No query."""
    line, slug, name, by, invitation, grant, about, about_ticket, opener_worker = row
    waits = _asks(line, about_ticket, opener_worker)
    return NotificationOut(id=line.id, kind=line.kind, project_slug=slug, project_name=name,
                           done_by_name=display_name(by, lang), done_by_kind=by.kind, subject_id=line.subject_id,
                           subject_name=about, needs_answer=_waits(invitation, now) or _waits(grant, now),
                           **_read_detail(line), ticket_title=about_ticket and about_ticket.title,
                           urgent=about_ticket is not None and about_ticket.priority == "urgent",
                           waits_for_reply=waits, important=waits or line.kind in ACT_LINE_KINDS,
                           created_at=line.created_at, read_at=line.read_at)


def _read_detail(line: Notification) -> dict:
    """Return what a line's `detail` holds, by its kind: its roles, its transfer mark, the facts of a line that has them.

    The column holds three things in one text, as `notify`'s callers write it; the answer names each, so no reader
    parses it. No query.
    """
    detail = line.detail or ""
    return {"roles": detail.split(",") if line.kind in ROLE_LINE_KINDS and detail else [],
            "transfer": line.kind == "owner_grant" and detail == TRANSFER_DETAIL,
            "facts": NotificationFacts(**json.loads(detail)) if line.kind in FACT_LINE_KINDS and detail else None}


def _asks(line: Notification, ticket: Ticket | None, opener_worker: int | None) -> bool:
    """Return whether an "asked you in" line's question still waits for its reader.

    It waits while the ticket needs info and the question in force asks the reader, as its holder or one it mentions
    (`ticket_lines._asked_you`, `ball.ticket_ball`). An older question's line stays quiet while a later question asks others. `opener_worker` is whose work the
    opener's is (`work.worker_id`), the holder when no owner assigned the question. No query.
    """
    if line.kind != "asked_you" or ticket is None or ticket.status != "needs_info":
        return False
    holder = ticket.answer_assignee_id or opener_worker
    return line.person_id == holder or line.person_id in ticket.asked_ids


def _waits(asked: Invitation | OwnerGrant | None, now: datetime) -> bool:
    """Return whether the invitation or the owner grant still waits for an answer."""
    if asked is None or asked.expires_at <= now:
        return False
    answers = (getattr(asked, column, None) for column in ("used_at", "accepted_at", "declined_at", "cancelled_at"))
    return all(answer is None for answer in answers)
