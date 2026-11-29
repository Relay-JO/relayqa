"""The email confirmations' engine: a changed email waits for its link, and only then becomes the account's.

It holds the rule that an email belongs to one account, since a new account, a change and a confirmation each ask it.

The token is 32 random bytes and the table keeps its SHA-256 alone. Time is passed in (`now`).
"""
import secrets
from datetime import datetime, timedelta

from psycopg.errors import UniqueViolation
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.infrastructure.catalog import RESET_HOURS
from app.infrastructure.errors import DomainError
from app.identity.models import Account, EmailConfirmation
from app.infrastructure.credentials import token_hash

# A confirmation link works as long as a reset link does.
LIFETIME = timedelta(hours=RESET_HOURS)


def require_free_email(session: Session, email: str, *, except_account: int | None = None) -> None:
    """Check that no other account has the email: a new account, a changed email and its confirmation ask it.

    Raises:
        DomainError: EMAIL_TAKEN.
    """
    owner = session.scalar(select(Account.id).where(Account.email == email))
    if owner is not None and owner != except_account:
        raise DomainError("EMAIL_TAKEN")


def ask(session: Session, account: Account, new_email: str, now: datetime) -> str:
    """Make the confirmation, cancel the one before, and return its token; the caller holds the account's row."""
    cancel(session, account.id, now)
    token = secrets.token_urlsafe(32)
    session.add(EmailConfirmation(account_id=account.id, new_email=new_email, token_hash=token_hash(token),
                                  created_at=now, expires_at=now + LIFETIME))
    return token


def waiting(session: Session, account_id: int, now: datetime) -> EmailConfirmation | None:
    """Return the account's confirmation that still waits, or None."""
    return session.scalar(select(EmailConfirmation).where(
        EmailConfirmation.account_id == account_id, EmailConfirmation.confirmed_at.is_(None),
        EmailConfirmation.cancelled_at.is_(None), EmailConfirmation.expires_at > now))


def cancel(session: Session, account_id: int, now: datetime) -> bool:
    """Cancel the waiting confirmation; return whether one waited. The caller holds the account's row."""
    return session.execute(update(EmailConfirmation).where(
        EmailConfirmation.account_id == account_id, EmailConfirmation.confirmed_at.is_(None),
        EmailConfirmation.cancelled_at.is_(None), EmailConfirmation.expires_at > now)
        .values(cancelled_at=now)).rowcount > 0


def confirm(session: Session, token: str, now: datetime) -> tuple[Account, str]:
    """Make the confirmed email the account's, once; return the account and its email before.

    Hold the account before the confirmation, as a change or cancellation does, then refresh the confirmation.
    Two uses follow each other; a new change cannot deadlock with confirmation. A competing account that takes the
    address after the availability check gets the same EMAIL_TAKEN refusal as one that already held it.

    Raises:
        DomainError: EMAIL_CONFIRMATION_INVALID, EMAIL_TAKEN.
    """
    found = session.scalar(select(EmailConfirmation).where(EmailConfirmation.token_hash == token_hash(token)))
    if found is None:
        raise DomainError("EMAIL_CONFIRMATION_INVALID", hours=RESET_HOURS)
    account = session.get(Account, found.account_id, with_for_update=True)
    session.refresh(found, with_for_update=True)
    if found.confirmed_at or found.cancelled_at or found.expires_at <= now:
        raise DomainError("EMAIL_CONFIRMATION_INVALID", hours=RESET_HOURS)
    require_free_email(session, found.new_email, except_account=account.id)
    before, account.email, found.confirmed_at = account.email, found.new_email, now
    try:
        session.flush()
    except IntegrityError as error:
        if isinstance(error.orig, UniqueViolation) and error.orig.diag.constraint_name == "uq_accounts_email":
            raise DomainError("EMAIL_TAKEN") from error
        raise
    return account, before
