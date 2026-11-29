"""The messages' queue: the one write path into it, and what the job and "Tool settings" read from it.

`queue` is the only function that inserts a row (`test_nothing_writes_messages_but_queue` proves it). Time is passed in.
"""
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from sqlalchemy import delete, func, insert, select
from sqlalchemy.orm import Session

from app.infrastructure.addresses import UNSUBSCRIBE_ROUTE, address_of
from app.infrastructure.catalog import MESSAGE_TRIES
from app.identity.models import Account, MailServer, Message
from app.infrastructure.shapes import NotificationOut
from app.identity import mail
from app.infrastructure.message_body import Drawn, notifications_message

# What a message is (CONTEXT.md **Message**): the account's messages, the admin's test, a person's notifications.
MESSAGE_KINDS = ("test", "reset_link", "invitation", "invitation_to_account", "email_confirmation", "email_changed",
                 "notifications")
# The second and the third try wait this many minutes after a failure.
MESSAGE_RETRY_MINUTES = (1, 5)
# How long a claimed message is held before another run may try it again: a run that died sends it again after this.
# Longer than a run's longest, MESSAGES_A_SCAN × MAIL_TIMEOUT_SECONDS (about 8 minutes).
MESSAGE_LEASE_MINUTES = 10
# How many messages one run sends at most, and how often the job runs (every minute).
MESSAGES_A_SCAN = 50
# A message that failed its tries is kept this many days for "Tool settings", then deleted.
FAILED_MESSAGE_DAYS = 7


@dataclass(frozen=True)
class Draft:
    """A message an act or a job queues: its kind, its address, its subject, its two copies, its reader's account."""
    kind: str
    to_address: str
    subject: str
    drawn: Drawn
    person_id: int | None = None
    unsubscribe: str | None = None
    # a notifications message's span: its words are drawn at each try
    lines_from: datetime | None = None


@dataclass(frozen=True)
class MessageLines:
    """What a notifications message tells at a try: its reader, their lines newest first, and how many lines it holds.

    `total` counts every line of the span still to tell; `lines` are its newest `LINES_READ`, worded in the reader's
    language. The bell reads them (`bell.message_lines`); the outbox draws the message from them.
    """
    account: Account
    reader: str
    lines: list[NotificationOut]
    total: int


@dataclass(frozen=True)
class Claimed:
    """A message the job holds for one run: what it sends, read before the transaction closed.

    A notifications message comes with its words empty, and the job draws them before it sends.
    """
    id: int
    kind: str
    to_address: str
    subject: str
    html: str
    plain: str
    unsubscribe: str | None


def queue(session: Session, server: MailServer | None, drafts: list[Draft], now: datetime) -> int:
    """Add messages to the queue in the caller's transaction; return how many were added.

    Nothing is added while email is off (`server` is the mail server's row the caller read); a draft to a suspended
    account is left out. Two queries at most, however many drafts: the suspended readers, one insert.

    Raises:
        ValueError: when a kind is not in the catalog, a bug of the caller.
    """
    unknown = {draft.kind for draft in drafts} - set(MESSAGE_KINDS)
    if unknown:
        raise ValueError(f"unknown message kinds: {sorted(unknown)!r}")
    if not drafts or not mail.is_on(server):
        return 0
    readers = {draft.person_id for draft in drafts if draft.person_id is not None}
    suspended = set(session.scalars(select(Account.person_id).where(
        Account.person_id.in_(readers), Account.suspended_at.is_not(None)))) if readers else set()
    kept = [draft for draft in drafts if draft.person_id not in suspended]
    if kept:
        session.execute(insert(Message), [
            {"kind": d.kind, "person_id": d.person_id, "to_address": d.to_address, "subject": d.subject[:300],
             "html": d.drawn.html, "plain": d.drawn.plain, "unsubscribe": d.unsubscribe, "lines_from": d.lines_from,
             "created_at": now,
             "next_try_at": now, "attempts": 0} for d in kept])
    return len(kept)


def claim(session: Session, now: datetime) -> list[Claimed]:
    """Hold up to MESSAGES_A_SCAN due messages for this run: another run skips them, and finds them again after the lease."""
    rows = session.scalars(select(Message).where(Message.failed_at.is_(None), Message.next_try_at <= now)
                           .order_by(Message.id).limit(MESSAGES_A_SCAN).with_for_update(skip_locked=True)).all()
    for found in rows:
        found.next_try_at = now + timedelta(minutes=MESSAGE_LEASE_MINUTES)
    return [Claimed(m.id, m.kind, m.to_address, m.subject, m.html, m.plain, m.unsubscribe) for m in rows]


def queue_notifications(session: Session, server: MailServer, due: list[Account], since: datetime, now: datetime) -> int:
    """Queue one notifications message to each of these accounts, and return how many were queued.

    A message holds its span: the lines after the account's last message, never before `since`, the moment email was
    turned on. Its words are drawn when it is sent. The read side says which accounts are due.
    """
    return queue(session, server, [Draft("notifications", account.email, "", Drawn("", ""), person_id=account.person_id,
                                 lines_from=max(account.notified_at or since, since)) for account in due], now)


def to_draw(claimed: list[Claimed]) -> list[int]:
    """Return the ids of the claimed notifications messages: the ones whose words are drawn at each try."""
    return [m.id for m in claimed if m.kind == "notifications"]


def draw(session: Session, claimed: list[Claimed], told: dict[int, MessageLines], tool_address: str,
         now: datetime) -> list[Claimed]:
    """Return the claimed messages ready to send: each notifications message drawn from what it tells now.

    `told` is what each of `to_draw` tells, by message id, which the read side says. A notifications message with
    nothing left to tell (every line read, the reader gone from the project, their notifications off or the account
    suspended) is removed, and not returned. The rest go to the reader's address of now, in their language and zone of
    now.
    """
    drop(session, [message_id for message_id in to_draw(claimed) if message_id not in told])
    ready = []
    for message in claimed:
        if message.kind != "notifications":
            ready.append(message)
        elif message.id in told:
            what = told[message.id]
            token = what.account.email_off_token
            subject, drawn = notifications_message(what.account.lang, what.reader, what.lines, what.total,
                                                   what.account.time_zone, now, tool_address,
                                                   address_of(tool_address, "emailOff", token=token))
            ready.append(replace(message, to_address=what.account.email, subject=subject, html=drawn.html,
                                 plain=drawn.plain, unsubscribe=tool_address + UNSUBSCRIBE_ROUTE.format(link=token)))
    return ready


def send_each(server: mail.ServerValues, claimed: list[Claimed]) -> tuple[list[int], dict[int, str]]:
    """Send each message outside any transaction, and return the ids the mail server took and the reasons of the rest.

    A message whose send raises anything, a mail server's refusal or a header the email library refuses, is that
    message's failed try: the run's sent messages are deleted only at its end, so one broken message must not stop it.
    """
    done, failures = [], {}
    for message in claimed:
        try:
            mail.deliver(server, mail.envelope(server, message.to_address, message.subject, message.html,
                                               message.plain, message.unsubscribe))
            done.append(message.id)
        except mail.MailError as reason:
            failures[message.id] = str(reason)
        except Exception as broken:  # one message that cannot be written must not stop the run
            failures[message.id] = f"{type(broken).__name__}: {broken}"
    return done, failures


def record_tries(session: Session, server: mail.ServerValues, done: list[int], failures: dict[int, str],
               now: datetime) -> None:
    """Delete the messages the run sent, and count the failed tries of the rest.

    A server saved during the run counts none of its failures: they speak of the old server, and the lease
    brings the message back.
    """
    sent(session, done)
    if mail.still_sends_through(mail.server(session), server):
        failed(session, failures, now)


def sent(session: Session, ids: list[int]) -> None:
    """Delete the messages the mail server took: the queue is no archive."""
    if ids:
        session.execute(delete(Message).where(Message.id.in_(ids)))


def drop(session: Session, ids: list[int]) -> None:
    """Delete the notifications messages left with no line to tell."""
    if ids:
        session.execute(delete(Message).where(Message.id.in_(ids)))


def failed(session: Session, reasons: dict[int, str], now: datetime) -> None:
    """Count one failed try of each message, by its id: the next waits MESSAGE_RETRY_MINUTES; the last marks it failed.

    A message that failed its last try has its body emptied. A message turned off during the run is gone, and
    is left out.
    """
    if not reasons:
        return
    for found in session.scalars(select(Message).where(Message.id.in_(reasons))):
        found.attempts += 1
        found.last_error = reasons[found.id][:300]
        if found.attempts >= MESSAGE_TRIES:
            found.failed_at, found.html, found.plain = now, "", ""
        else:
            found.next_try_at = now + timedelta(minutes=MESSAGE_RETRY_MINUTES[found.attempts - 1])


def failures(session: Session, now: datetime) -> tuple[int, str | None, datetime | None]:
    """Return how many messages failed in the days kept, and the newest one's reason and time. Two queries."""
    kept = Message.failed_at > now - timedelta(days=FAILED_MESSAGE_DAYS)
    count = session.scalar(select(func.count()).where(kept))
    newest = session.execute(select(Message.last_error, Message.failed_at).where(kept)
                             .order_by(Message.failed_at.desc()).limit(1)).first()
    return count, newest[0] if newest else None, newest[1] if newest else None


def waiting_count(session: Session) -> int:
    """Return how many messages wait to be sent."""
    return session.scalar(select(func.count()).where(Message.failed_at.is_(None)))


def delete_old_failures(session: Session, now: datetime) -> int:
    """Delete the failed messages older than the days kept; return how many."""
    return session.execute(delete(Message).where(
        Message.failed_at <= now - timedelta(days=FAILED_MESSAGE_DAYS))).rowcount
