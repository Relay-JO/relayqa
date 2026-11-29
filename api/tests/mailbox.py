"""The tests' sender: it keeps every message it is handed, so no test reaches a mail server."""
from email.message import EmailMessage

from app.identity.mail import MailError, ServerValues


class Mailbox:
    """Keep each message handed to it; fail every send while `failure` holds a reason."""

    def __init__(self):
        """Start empty and working."""
        self.sent: list[EmailMessage] = []
        self.failure: str | None = None
        # A message to this address raises what is not a mail failure, as a header the email library refuses does.
        self.broken_for: str | None = None

    def send(self, server: ServerValues, message: EmailMessage) -> None:
        """Keep the message, or raise MailError with the reason set, or a ValueError for the address set broken."""
        if self.failure:
            raise MailError(self.failure)
        if self.broken_for and message["To"] == self.broken_for:
            raise ValueError("header")
        self.sent.append(message)

    def to(self, address: str) -> list[EmailMessage]:
        """Return the messages sent to this address, oldest first."""
        return [m for m in self.sent if m["To"] == address]
