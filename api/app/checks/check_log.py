"""The check log's engine: the one write path into it.

`record` is the only function that inserts a line (`test_nothing_writes_the_check_log_but_record` proves it). A line
is the check's state after the change, whole, so the state at a moment is the newest line at or before it.
"""
from collections import defaultdict
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, aliased

from app.checks.models import Check, CheckEvent, CheckEventLanguage, CheckLanguage
from app.identity.models import Person


# The check log's kinds: the state a line records is the check's after the change. `check_log.record` refuses
# another kind.
CHECK_EVENT_TYPES = ("created", "accepted", "deactivated", "activated", "languages")

_AT = aliased(CheckEvent)


def record(session: Session, check: Check, kind: str, done_by: Person, at: datetime) -> None:
    """Append one line to the check log: the check's activity and languages as they stand now, in the caller's transaction.

    Raises:
        ValueError: when the kind is not in the catalog, a bug of the caller and never a user's error.
    """
    record_many(session, [(check, done_by.id)], kind, at)


def record_many(session: Session, lines: list[tuple[Check, int]], kind: str, at: datetime) -> None:
    """Append a line for each (check, `done_by` id), called after the changes are flushed.

    Three statements at most however many lines: the lines, the named languages, the language rows.

    Raises:
        ValueError: when the kind is not in the catalog, a bug of the caller and never a user's error.
    """
    if kind not in CHECK_EVENT_TYPES:
        raise ValueError(f"unknown check log kind: {kind!r}")
    events = [CheckEvent(check_id=check.id, kind=kind, is_active=check.is_active, languages=check.languages,
                         done_by=done_by, at=at) for check, done_by in lines]
    session.add_all(events)
    session.flush()
    naming = [check.id for check, _ in lines if check.languages == "some"]
    named: dict[int, list[int]] = defaultdict(list)
    if naming:
        for check_id, language_id in session.execute(
                select(CheckLanguage.check_id, CheckLanguage.product_language_id)
                .where(CheckLanguage.check_id.in_(naming)).order_by(CheckLanguage.product_language_id)):
            named[check_id].append(language_id)
    session.add_all(CheckEventLanguage(check_event_id=event.id, product_language_id=each)
                    for event in events for each in named[event.check_id])
    session.flush()


def line_at(check_id, moment):
    """Return the SQL id of the check's log line at a moment: its newest at or before it; none for a check made after it.

    Read by `ix_check_events_check_at`.
    """
    at = _AT
    return (select(at.id).where(at.check_id == check_id, at.at <= moment)
            .order_by(at.at.desc(), at.id.desc()).limit(1).correlate_except(at).scalar_subquery())
