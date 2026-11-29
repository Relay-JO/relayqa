"""The sign-up links engine: the admin's one-time link that lets one person with no account create one.

The link carries no project and no role: the person it brings in creates a project of their own, or waits for an
invitation. It is used once, expires after 7 days, and may be cancelled before use. Its token is 32 random bytes and
the table keeps its SHA-256 alone, so the token is known when the link is made and never again. Time is passed in
(`now`), never read here, so a test moves it without waiting.
"""
import secrets
from datetime import datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.infrastructure.catalog import INVITATION_DAYS
from app.infrastructure.errors import DomainError
from app.identity.models import Person, SignUpLink
from app.identity.shapes import SignUpLinkOut, SignUpLinkPage
from app.identity.people import display_name
from app.infrastructure.credentials import token_hash

# A sign-up link lives as long as an invitation link.
SIGN_UP_LINK_DAYS = INVITATION_DAYS

SIGN_UP_LINK_LIFETIME = timedelta(days=SIGN_UP_LINK_DAYS)


def make(session: Session, created_by: int, now: datetime) -> tuple[SignUpLink, str]:
    """Make a sign-up link, and return it with its token."""
    token = secrets.token_urlsafe(32)
    link = SignUpLink(token_hash=token_hash(token), created_by=created_by, created_at=now,
                      expires_at=now + SIGN_UP_LINK_LIFETIME)
    session.add(link)
    session.flush()
    return link, token


def _live(link: SignUpLink, now: datetime) -> bool:
    """Return whether the link still works: not used, cancelled or expired."""
    return link.used_at is None and link.cancelled_at is None and link.expires_at > now


def as_out(link: SignUpLink, maker: Person, lang: str, now: datetime) -> SignUpLinkOut:
    """Return a sign-up link as the admin sees it, with the person who made it."""
    return SignUpLinkOut(id=link.id, created_by_name=display_name(maker, lang), created_at=link.created_at,
                         expires_at=link.expires_at, state="waiting" if _live(link, now) else "expired")


def waiting(session: Session, lang: str, now: datetime) -> list[SignUpLinkOut]:
    """Return the sign-up links not used and not cancelled, newest first.

    One whose 7 days passed is listed as expired until the admin cancels it. One query however many links.
    """
    rows = session.execute(
        select(SignUpLink, Person).join(Person, Person.id == SignUpLink.created_by)
        .where(SignUpLink.used_at.is_(None), SignUpLink.cancelled_at.is_(None))
        .order_by(SignUpLink.id.desc())).all()
    return [as_out(link, maker, lang, now) for link, maker in rows]


def cancel(session: Session, link_id: int, now: datetime) -> SignUpLink:
    """Cancel a sign-up link before it is used.

    Raises:
        DomainError: SIGN_UP_LINK_NOT_FOUND, SIGN_UP_LINK_INVALID for one already used or cancelled; one that expired may
            still be cancelled.
    """
    link = session.scalar(select(SignUpLink).where(SignUpLink.id == link_id).with_for_update())
    if link is None:
        raise DomainError("SIGN_UP_LINK_NOT_FOUND", sign_up_link_id=link_id)
    # one whose days passed is still on the admin's list, so it can be cancelled off it
    if link.used_at or link.cancelled_at:
        raise DomainError("SIGN_UP_LINK_INVALID")
    link.cancelled_at = now
    return link


def end_others(session: Session, admin_id: int, now: datetime) -> None:
    """Cancel every sign-up link that still waits and that this admin did not make.

    Called when the admin mark moves to another account: a link is the act of the admin who made it, so it ends with
    their mark. One statement however many links.
    """
    session.execute(update(SignUpLink)
                    .where(SignUpLink.created_by != admin_id, SignUpLink.used_at.is_(None),
                           SignUpLink.cancelled_at.is_(None))
                    .values(cancelled_at=now))


def by_token(session: Session, token: str, now: datetime, *, hold: bool = False) -> SignUpLink:
    """Return the sign-up link a token belongs to, which must still work.

    One answer for an unknown token, a used one, a cancelled one and an expired one, so a token tells nothing it should
    not. `hold` locks the row, so two persons using the link at the same moment follow each other.

    Raises:
        DomainError: SIGN_UP_LINK_INVALID.
    """
    query = select(SignUpLink).where(SignUpLink.token_hash == token_hash(token))
    link = session.scalar(query.with_for_update().execution_options(populate_existing=True) if hold else query)
    if link is None or not _live(link, now):
        raise DomainError("SIGN_UP_LINK_INVALID")
    return link


def page_of(session: Session, link: SignUpLink, lang: str) -> SignUpLinkPage:
    """Return what a sign-up link shows before it is used: who made it, and when it stops working."""
    return SignUpLinkPage(created_by_name=display_name(session.get(Person, link.created_by), lang),
                          expires_at=link.expires_at)


def use(link: SignUpLink, person_id: int, now: datetime) -> None:
    """Mark the link used, by the person whose account it just created."""
    link.used_at, link.used_by = now, person_id
