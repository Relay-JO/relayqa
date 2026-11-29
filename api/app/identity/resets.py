"""The resets engine: a person's request for a reset link, and the one-time link that sets a new password.

A request is made from the "Forgot password" page, open to anyone, so it is bounded: one waits per account, and it
lapses after 24 hours. The link is given by the admin, by hand, or by the server's own command; with email on, the
server makes it at once and sends it. Its token is 32 random bytes and the table keeps its SHA-256 alone, so
the token is known when the link is made, and after it only to the message that waits to send it. Time is passed in (`now`), never read here, so a test moves
it without waiting.
"""
import secrets
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.infrastructure.catalog import RESET_HOURS
from app.infrastructure.errors import DomainError
from app.identity.models import Account, ResetLink, ResetRequest
from app.identity import accounts, mail
from app.infrastructure import security_log
from app.infrastructure.credentials import token_hash

# A person asks for this many reset links an hour by email; past it the page answers the same and sends nothing.
RESET_REQUESTS_AN_HOUR = 3

RESET_LIFETIME = timedelta(hours=RESET_HOURS)
# The window RESET_REQUESTS_AN_HOUR counts in.
RESET_LIMIT_WINDOW = timedelta(hours=1)


def ask(session: Session, email: str, now: datetime) -> Account | None:
    """Make the request of the account with this email, and return the account; None when nothing was made.

    Nothing is made for an email no account has, and nothing while a request of the account still waits. The account's
    row is held, so two requests at the same moment follow each other and one waits.
    """
    account = accounts.account_of_email(session, email)
    if account is None or waiting_since(session, [account.id], now):
        return None
    session.add(ResetRequest(account_id=account.id, created_at=now, expires_at=now + RESET_LIFETIME))
    return account


def send_link(session: Session, account: Account, now: datetime) -> str | None:
    """Make the request of an account and answer it at once with a new link, for email to send.

    The link ends the account's earlier ones. Past RESET_REQUESTS_AN_HOUR requests in the last hour nothing is made,
    and None is answered. The account's row is held, so two requests at once count one after the other.
    """
    session.get(Account, account.id, with_for_update=True)
    made = session.scalar(select(func.count()).where(ResetRequest.account_id == account.id,
                                                     ResetRequest.created_at > now - RESET_LIMIT_WINDOW))
    if made >= RESET_REQUESTS_AN_HOUR:
        return None
    session.add(ResetRequest(account_id=account.id, created_at=now, expires_at=now + RESET_LIFETIME, closed_at=now))
    return give_link(session, account, None, now)[0]


def waiting_since(session: Session, account_ids: list[int], now: datetime) -> dict[int, datetime]:
    """Return when each of these accounts asked for the reset link it still waits for, by account id.

    One query however many accounts. A request that lapsed, or that a link answered, waits no more.
    """
    return dict(session.execute(
        select(ResetRequest.account_id, func.max(ResetRequest.created_at))
        .where(ResetRequest.account_id.in_(account_ids), ResetRequest.closed_at.is_(None),
               ResetRequest.expires_at > now).group_by(ResetRequest.account_id)).all())


def give_link(session: Session, account: Account, given_by: int | None, now: datetime) -> tuple[str, datetime]:
    """Make a reset link for the account, and return its token with when it stops working.

    Giving the link closes the account's request, and ends the links given before it that nobody used: one link works
    for an account at a time.

    Args:
        given_by: the id of the admin who gives it; None for the server: its own command, or a link sent by email.
    """
    session.execute(update(ResetRequest)
                    .where(ResetRequest.account_id == account.id, ResetRequest.closed_at.is_(None))
                    .values(closed_at=now))
    session.execute(update(ResetLink)
                    .where(ResetLink.account_id == account.id, ResetLink.used_at.is_(None), ResetLink.expires_at > now)
                    .values(expires_at=now))
    token = secrets.token_urlsafe(32)
    link = ResetLink(account_id=account.id, token_hash=token_hash(token), created_by=given_by, created_at=now,
                     expires_at=now + RESET_LIFETIME)
    session.add(link)
    return token, link.expires_at


def by_token(session: Session, token: str, now: datetime, *, hold: bool = False) -> ResetLink:
    """Return the reset link a token belongs to, which must still work.

    One answer for an unknown token, a used one and an expired one, so a token tells nothing it should not. `hold` locks
    the row, so two uses at the same moment follow each other.

    Raises:
        DomainError: RESET_LINK_INVALID.
    """
    query = select(ResetLink).where(ResetLink.token_hash == token_hash(token))
    link = session.scalar(query.with_for_update().execution_options(populate_existing=True) if hold else query)
    if link is None or link.used_at is not None or link.expires_at <= now:
        raise DomainError("RESET_LINK_INVALID", hours=RESET_HOURS)
    return link


def use(session: Session, token: str, password: str, now: datetime) -> Account:
    """Set the new password of the account a link's token belongs to, once, and return the account.

    Every session of the account ends. The account's row is held before the link's, the order `give_link`'s caller
    takes them in, so a use and a new link at the same moment follow each other instead of waiting on each other; the
    link is read again once held, so two uses at the same moment follow each other too. A suspended account sets no
    password: the link stays as it is, for after a reactivation.

    Raises:
        DomainError: ACCOUNT_SUSPENDED.
    """
    account = session.get(Account, by_token(session, token, now).account_id, with_for_update=True)
    link = by_token(session, token, now, hold=True)
    if account.suspended_at is not None:
        raise DomainError("ACCOUNT_SUSPENDED")
    accounts.set_password(session, account, password, None, now)
    link.used_at = now
    return account


@contextmanager
def saying_how_a_link_comes(session: Session) -> Iterator[None]:
    """Run a read of a reset link, and make its refusal say whether a new link comes by email (`by_email`)."""
    by_email = mail.is_on(mail.server(session))
    try:
        yield
    except DomainError as refused:
        refused.params["by_email"] = by_email
        raise


def use_link(session: Session, token: str, password: str, ip: str | None, now: datetime) -> Account:
    """Set a new password from a reset link, once, record it, and return the account.

    The link is used once. The admin never sees the password. The refusal says whether a new link comes by email.
    """
    with saying_how_a_link_comes(session):
        account = use(session, token, password, now)
    security_log.record(session, "password_changed", done_by=account.person_id, ip=ip, detail="reset link", at=now)
    return account
