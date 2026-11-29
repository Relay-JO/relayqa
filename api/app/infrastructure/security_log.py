"""The security log's engine: the one write path into it, whether a person's event carried a note, and its retention.

`record` is the only function that inserts a row (`test_nothing_writes_the_security_log_but_record` proves it), so a
later ticket logs an event by calling it, never by building a row. Time is passed in (`now`), never read here, so a test
moves it without waiting.
"""
from datetime import datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.infrastructure.catalog import SECURITY_EVENT_TYPES, SECURITY_LOG_DAYS, SIGN_IN_FAILURE_TYPES
from app.infrastructure.db import utcnow
from app.infrastructure.models import SecurityEvent

EVENT_TYPES = {code: (name_ar, name_en) for code, name_ar, name_en in SECURITY_EVENT_TYPES}
# The longest `detail` the column keeps; a longer text (an email typed at a sign-in) is cut, never refused.
DETAIL_MAX = 300
IP_MAX = 45
PAGE_SIZE = 100


# What joins an event's detail to its note in the stored text: `record` writes it, `noted_since` finds it.
_NOTE_MARK = " · "


def record(session: Session, event_type: str, *, done_by: int | None = None, subject_id: int | None = None,
           project_id: int | None = None, ip: str | None = None, detail: str | None = None, note: str | None = None,
           at: datetime | None = None) -> None:
    """Append one event to the security log, in the caller's transaction: it stands or falls with the act it records.

    Args:
        event_type: a code of `catalog.SECURITY_EVENT_TYPES`.
        done_by: the person who did it; None when no person did (a sign-in with an unknown email).
        subject_id: the person it was done to, when that is another one.
        project_id: the project it concerns; None for a tool-wide event.
        detail: a short text, such as the email tried or the roles before and after.
        note: why the event is kept as it is, such as "suspended"; `noted_since` asks whether a person has one.

    Raises:
        ValueError: when the type is not in the catalog, a bug of the caller and never a user's error.
    """
    if event_type not in EVENT_TYPES:
        raise ValueError(f"unknown security event type: {event_type!r}")
    if note:
        detail = f"{detail or ''}{_NOTE_MARK}{note}"
    session.add(SecurityEvent(at=at or utcnow(), event_type=event_type, done_by=done_by, subject_id=subject_id,
                              project_id=project_id, ip=ip[:IP_MAX] if ip else None,
                              detail=detail[:DETAIL_MAX] if detail else None))


def noted_since(session: Session, event_type: str, done_by: int, since: datetime) -> bool:
    """Return whether this person has an event of this type since then that `record` wrote with a note."""
    return session.scalar(select(SecurityEvent.id).where(
        SecurityEvent.event_type == event_type, SecurityEvent.done_by == done_by, SecurityEvent.at > since,
        SecurityEvent.detail.contains(_NOTE_MARK)).limit(1)) is not None


def failed_sign_ins_since(session: Session, ip: str, since: datetime) -> int:
    """Return how many failed sign-ins the address has after `since`, counted by `ix_security_events_failed_sign_in_ip`.

    A failed sign-in is a row of `SIGN_IN_FAILURE_TYPES`: the log is the one record of them, so the count survives a
    restart and holds across server processes.
    """
    return session.scalar(select(func.count()).select_from(SecurityEvent).where(
        SecurityEvent.ip == ip, SecurityEvent.at > since, SecurityEvent.event_type.in_(SIGN_IN_FAILURE_TYPES)))


def delete_expired(session: Session, now: datetime) -> int:
    """Delete the rows older than the log's retention and return how many went.

    A row exactly as old as the retention stays: the database's trigger lets only a row older than that go.
    """
    cutoff = now - timedelta(days=SECURITY_LOG_DAYS)
    return session.execute(delete(SecurityEvent).where(SecurityEvent.at < cutoff)).rowcount
