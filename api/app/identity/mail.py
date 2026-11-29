"""The email engine: the tool's mail server, its switch, and the sender that delivers a message.

The row is the admin's (`MailServer`, id 1). `deliver` is the one way a message leaves the tool; tests swap the
sender for one that keeps what it is handed (`use_sender`), so no test reaches a mail server.
"""
import re
import smtplib
import ssl
from dataclasses import dataclass
from datetime import datetime
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid
from typing import Protocol

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.infrastructure.catalog import TOOL_NAME
from app.infrastructure.errors import DomainError
from app.identity.models import MailServer, Message
from app.identity.shapes import MailServerIn
from app.infrastructure.credentials import clean_email

# A mail server that does not answer in this many seconds fails the try.
MAIL_TIMEOUT_SECONDS = 10

# The id of the one row.
ROW_ID = 1
# A tool's address: its scheme and a host, a short one on a team's own network included, then any path. A bracket is an
# IPv6 host alone: anything else with one is refused here, since `urlsplit` raises on it when a message is drawn.
_TOOL_ADDRESS = re.compile(r"https?://(?:\[[0-9a-fA-F:.]+\](?::\d+)?|[^\s/\[\]]+)(?:/\S*)?")


@dataclass(frozen=True)
class ServerValues:
    """The mail server as a send needs it, read in a transaction and used after it closed."""
    host: str
    port: int
    security: str
    user_name: str
    password: str
    sender: str
    tool_address: str


class MailError(Exception):
    """A message the mail server did not take; its text is the reason "Tool settings" shows."""


class Sender(Protocol):
    """What delivers a message: the SMTP sender, or the tests' mailbox."""

    def send(self, server: ServerValues, message: EmailMessage) -> None:
        """Deliver the message, or raise MailError with the reason."""


class SmtpSender:
    """Deliver through the mail server, by its encryption, within MAIL_TIMEOUT_SECONDS."""

    def send(self, server: ServerValues, message: EmailMessage) -> None:
        """Deliver the message, or raise MailError with the server's reason."""
        context = ssl.create_default_context()
        try:
            if server.security == "ssl":
                connection = smtplib.SMTP_SSL(server.host, server.port, timeout=MAIL_TIMEOUT_SECONDS, context=context)
            else:
                connection = smtplib.SMTP(server.host, server.port, timeout=MAIL_TIMEOUT_SECONDS)
            with connection:
                if server.security == "starttls":
                    connection.starttls(context=context)
                if server.user_name:
                    connection.login(server.user_name, server.password)
                connection.send_message(message)
        # UnicodeError: smtplib writes a login in ASCII, so an Arabic password fails before the server answers.
        except (OSError, smtplib.SMTPException, UnicodeError) as failure:
            raise MailError(f"{type(failure).__name__}: {failure} ({server.host}:{server.port})"[:300]) from failure


_sender: Sender = SmtpSender()


def use_sender(sender: Sender) -> Sender:
    """Deliver every message through this sender from now on, and return the one before (the tests' mailbox)."""
    global _sender
    before, _sender = _sender, sender
    return before


def current_sender() -> Sender:
    """Return the sender a message goes through now."""
    return _sender


def deliver(server: ServerValues, message: EmailMessage) -> None:
    """Hand one message to the sender.

    Raises:
        MailError: the mail server did not take it.
    """
    _sender.send(server, message)


def envelope(server: ServerValues, to_address: str, subject: str, html: str, plain: str,
             unsubscribe: str | None = None) -> EmailMessage:
    """Return the email of a message: from the tool's name at the sender's address, its text copy and its HTML."""
    message = EmailMessage()
    message["From"] = formataddr((TOOL_NAME, server.sender))
    message["To"] = to_address
    message["Subject"] = subject
    # Neither is added by the library, and a mail provider may refuse or mark as spam a message without them.
    message["Date"] = formatdate()
    message["Message-ID"] = make_msgid(domain=server.sender.rsplit("@", 1)[-1])
    message["Auto-Submitted"] = "auto-generated"
    if unsubscribe:
        message["List-Unsubscribe"] = f"<{unsubscribe}>"
        message["List-Unsubscribe-Post"] = "List-Unsubscribe=One-Click"
    message.set_content(plain)
    message.add_alternative(html, subtype="html")
    return message


def server(session: Session) -> MailServer | None:
    """Return the mail server's row, or None before the admin's first save: a command reads it once and hands it down."""
    return session.get(MailServer, ROW_ID)


def tool_address(found: MailServer | None) -> str | None:
    """Return the tool's address the mail server was saved with, or None before the admin's first save."""
    return found.tool_address if found else None


@dataclass(frozen=True)
class ServerFacts:
    """What the admin's page shows of the mail server: its settings, its switch and its last test; never its password."""
    is_on: bool
    tool_address: str
    host: str
    port: int
    security: str
    user_name: str
    has_password: bool
    sender: str
    test_at: datetime | None
    test_to: str | None
    test_failure: str | None
    turned_off_at: datetime | None
    removed_count: int


def facts(found: MailServer | None) -> ServerFacts | None:
    """Return the mail server as the admin's page shows it, or None before the admin's first save."""
    if found is None:
        return None
    return ServerFacts(found.is_on, found.tool_address, found.host, found.port, found.security, found.user_name,
                       bool(found.password), found.sender, found.test_at, found.test_to, found.test_failure,
                       found.turned_off_at, found.removed_count)


def is_on(found: MailServer | None) -> bool:
    """Return whether the tool sends email now: a saved server with the switch on."""
    return found is not None and found.is_on


def on_since(found: MailServer) -> datetime:
    """Return the moment email was turned on, or when the server was saved for one never turned on; the server is on.

    A notifications message never tells a line older than it.
    """
    return found.turned_on_at or found.saved_at


def server_values(found: MailServer | None) -> ServerValues | None:
    """Return the mail server as a send after the transaction needs it, or None before the admin's first save."""
    if found is None:
        return None
    return ServerValues(found.host, found.port, found.security, found.user_name, found.password, found.sender,
                        found.tool_address)


def _sends_through(found: MailServer | ServerValues) -> tuple:
    """Return what a message's delivery depends on: a change makes the last test and the failures another server's."""
    return found.host, found.port, found.security, found.user_name, found.password, found.sender


def still_sends_through(found: MailServer, tried: ServerValues) -> bool:
    """Return whether the row still sends as these values did: a result of other values speaks of the old server."""
    return _sends_through(found) == _sends_through(tried)


def save(session: Session, data: MailServerIn, now: datetime) -> MailServer:
    """Save the mail server and the tool's address; a password left out keeps the one saved.

    A change in how messages are sent drops the last test and the failed messages, which spoke of the old server.
    A server with no user name keeps no password: only a login reads it.

    Raises:
        DomainError: TOOL_ADDRESS_INVALID, MAIL_HOST_REQUIRED.
    """
    address = data.tool_address.strip().rstrip("/")
    if not _TOOL_ADDRESS.fullmatch(address):
        raise DomainError("TOOL_ADDRESS_INVALID")
    host = data.host.strip()
    if not host:
        raise DomainError("MAIL_HOST_REQUIRED")
    sender = clean_email(data.sender)
    found = server(session) or MailServer(id=ROW_ID, is_on=False, removed_count=0, password="")
    before = _sends_through(found)
    found.tool_address, found.host, found.port, found.security = address, host, data.port, data.security
    found.user_name, found.sender, found.saved_at = data.user_name.strip(), sender, now
    if not found.user_name:
        found.password = ""
    elif data.password is not None:
        found.password = data.password
    if _sends_through(found) != before:
        found.test_at = found.test_to = found.test_failure = None
        session.execute(delete(Message).where(Message.failed_at.is_not(None)))
    session.add(found)
    return found


def turn(session: Session, found: MailServer | None, on: bool, now: datetime) -> MailServer:
    """Turn email on or off on the mail server's row. Off removes the messages that wait and counts them; on sends nothing old.

    Raises:
        DomainError: MAIL_SERVER_NOT_SET.
    """
    if found is None:
        raise DomainError("MAIL_SERVER_NOT_SET")
    if found.is_on and not on:
        removed = session.execute(delete(Message).where(Message.failed_at.is_(None))).rowcount
        found.turned_off_at, found.removed_count = now, removed
    if on and not found.is_on:
        found.turned_on_at = now
    found.is_on = on
    return found


def record_test(found: MailServer, tested: ServerValues, to_address: str, failure: str | None, now: datetime) -> None:
    """Keep the last test message's result on the mail server's row, for the page: None when it arrived at the server.

    A server saved while the test was on its way keeps no line of it: the result speaks of the old server.
    """
    if still_sends_through(found, tested):
        found.test_at, found.test_to, found.test_failure = now, to_address, failure
