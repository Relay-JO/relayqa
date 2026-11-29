"""How what proves or names a person is stored: a secret token by its hash, an email in one form.

A session's cookie, an agent token and every link's token are looked up by `token_hash`, never kept as themselves; an
email is compared and stored as `clean_email` returns it.
"""
import hashlib
import re

from app.infrastructure.errors import DomainError


def token_hash(token: str) -> str:
    """Return what a secret token is stored and looked up by: its SHA-256, in hex.

    A session's cookie, an agent token and an invitation link's token are all kept this way, never as themselves.
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# The shape of an email address the tool stores: something, an at sign, a host with a dot.
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def stored_email(email: str) -> str:
    """Return the email in the form an account stores it: trimmed and lower-case. It never refuses, so a lookup may use it."""
    return email.strip().lower()


def clean_email(email: str) -> str:
    """Return the email as it is stored, once it is a well-formed address.

    Raises:
        DomainError: EMAIL_INVALID.
    """
    cleaned = stored_email(email)
    if not EMAIL_PATTERN.match(cleaned):
        raise DomainError("EMAIL_INVALID")
    return cleaned
