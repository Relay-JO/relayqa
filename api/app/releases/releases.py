"""The releases: what a set of rounds checks the product for."""
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.infrastructure.db import utcnow
from app.infrastructure.errors import DomainError
from app.identity.models import Person
from app.projects.shapes import Ref
from app.releases.models import ReadinessVerdict, Release
from app.releases.shapes import ReleaseIn, Stamp, VerdictIn, VerdictOut


def list_releases(session: Session) -> list[Release]:
    """Return the project's releases: the open ones first, then the released; each group newest first."""
    released_last = Release.status == "released"  # false sorts before true
    return list(session.scalars(select(Release).order_by(released_last, Release.created_at.desc(), Release.id.desc())))


def release_names(session: Session) -> list[Ref]:
    """Return every release by its id and name, newest first. One query."""
    return [Ref(id=i, name=name) for i, name in session.execute(select(Release.id, Release.name).order_by(Release.id.desc()))]


def get_release(session: Session, release_id: int) -> Release:
    """Return the release with this id.

    Raises:
        DomainError: RELEASE_NOT_FOUND when the project has no release with that id.
    """
    release = session.get(Release, release_id)
    if release is None:
        raise DomainError("RELEASE_NOT_FOUND", release_id=release_id)
    return release


def require_open(release: Release) -> Release:
    """Return the release once it is known to be open: a released one changes no more.

    Raises:
        DomainError: RELEASE_RELEASED when the release is released.
    """
    if release.status == "released":
        raise DomainError("RELEASE_RELEASED", name=release.name)
    return release


def _checked_name(session: Session, name: str, exclude_id: int | None) -> str:
    """Return the name trimmed, once it is known to be there and free in the project, whatever its letter case.

    The database compares `lower(name)` (the unique index), so the check compares the same.

    Raises:
        DomainError: RELEASE_NAME_REQUIRED, RELEASE_NAME_TAKEN by another release than `exclude_id`.
    """
    trimmed = name.strip()
    if not trimmed:
        raise DomainError("RELEASE_NAME_REQUIRED")
    taken = select(Release.id).where(func.lower(Release.name) == func.lower(trimmed))
    if exclude_id is not None:
        taken = taken.where(Release.id != exclude_id)
    if session.scalar(taken.limit(1)) is not None:
        raise DomainError("RELEASE_NAME_TAKEN", name=trimmed)
    return trimmed


def create_release(session: Session, done_by: Person, data: ReleaseIn) -> Release:
    """Create an open release."""
    release = Release(name=_checked_name(session, data.name, None), target_date=data.target_date, created_by=done_by.id)
    session.add(release)
    session.flush()
    return release


def update_release(session: Session, release_id: int, data: ReleaseIn) -> Release:
    """Give an open release another name and another target date (none clears it)."""
    release = require_open(get_release(session, release_id))
    release.name = _checked_name(session, data.name, release.id)
    release.target_date = data.target_date
    session.flush()
    return release


def _latest_verdicts(session: Session, release_ids: list[int]) -> dict[int, ReadinessVerdict]:
    """Return the latest verdict of each of these releases (the last one given): one query."""
    latest = (select(func.max(ReadinessVerdict.id)).where(ReadinessVerdict.release_id.in_(release_ids))
              .group_by(ReadinessVerdict.release_id))
    return {v.release_id: v for v in session.scalars(select(ReadinessVerdict).where(ReadinessVerdict.id.in_(latest)))}


def verdicts_of(session: Session, release_ids: list[int], last_start: dict[int, datetime]
                ) -> dict[int, tuple[ReadinessVerdict | None, ReadinessVerdict | None]]:
    """Return, for each release, its verdict that counts and its verdict that a later round dropped: one query.

    A release's latest verdict counts only when it was given after the last round of the release started; the pair is
    `(verdict, None)` then, `(None, verdict)` when a round started after it, and `(None, None)` with none. `last_start`
    is when each release's last round started, by release id, which rounds says (`rounds.last_starts`); a release with
    no round is not in it.
    """
    pairs: dict[int, tuple[ReadinessVerdict | None, ReadinessVerdict | None]] = {r: (None, None) for r in release_ids}
    for release_id, verdict in _latest_verdicts(session, release_ids).items():
        started = last_start.get(release_id)
        pairs[release_id] = (verdict, None) if started is None or verdict.given_at > started else (None, verdict)
    return pairs


def give_verdict(session: Session, done_by: Person, release_id: int, data: VerdictIn) -> ReadinessVerdict:
    """Give an open release a verdict: a new row, so the earlier verdicts stay.

    Raises:
        DomainError: VERDICT_REASON_REQUIRED for "not ready" with no reason.
    """
    release = require_open(get_release(session, release_id))
    reason = (data.reason or "").strip() or None
    if data.verdict == "not_ready" and reason is None:
        raise DomainError("VERDICT_REASON_REQUIRED")
    verdict = ReadinessVerdict(release_id=release.id, verdict=data.verdict, reason=reason, given_by=done_by.id)
    session.add(verdict)
    session.flush()
    return verdict


def mark_released(session: Session, done_by: Person, release_id: int, running_round: int | None,
                  last_start: datetime | None) -> Release:
    """Mark an open release released: all its rounds are closed and its verdict that counts is "ready".

    Args:
        running_round: the number of the release's lowest running round, or None; rounds says it.
        last_start: when the release's last round started, or None with none; rounds says it.

    Raises:
        DomainError: RELEASE_ROUND_RUNNING, RELEASE_NOT_READY.
    """
    release = require_open(get_release(session, release_id))
    if running_round is not None:
        raise DomainError("RELEASE_ROUND_RUNNING", number=running_round)
    counting, _ = verdicts_of(session, [release.id], {} if last_start is None else {release.id: last_start})[release.id]
    if counting is None or counting.verdict != "ready":
        raise DomainError("RELEASE_NOT_READY")
    release.status, release.released_at, release.released_by = "released", utcnow(), done_by.id
    session.flush()
    return release


def verdict_out(verdict: ReadinessVerdict | None, names: dict[int, str]) -> VerdictOut | None:
    """Return a verdict as the wire shows it, or None for none; `names` holds the people's display names by id."""
    if verdict is None:
        return None
    return VerdictOut(verdict=verdict.verdict, reason=verdict.reason,
                      given=Stamp(at=verdict.given_at, by=names[verdict.given_by]))
