"""The workflows of the two mail jobs: write the notifications messages, and send the waiting ones.

The server runs them. They act for no person and span every project. The outbox is identity's: it queues, draws,
sends, and records what each try came to. What a notifications message tells is the read side's, passed in as values.
Time is passed in (`now`) so a test moves it.
"""
from datetime import datetime

from app.infrastructure.sessions import across_projects, outside_projects
from app.infrastructure import permissions
from app.infrastructure.db import utcnow
from app.identity import accounts, mail, messages
from app.views import bell


def compose_notification_messages(*, now: datetime | None = None) -> int:
    """Queue one notifications message to each person whose interval passed and who has unread lines.

    Identity says whether email is on and since when; the read side says which accounts are due; identity queues their
    messages and marks them emailed. It acts for no person and spans every project, in the session that sees every
    project; it returns how many it queued. Three queries however many people and lines: the due accounts, held; one
    queue of every message; one update.
    """
    permissions.require(None, permissions.NO_ROLES, "compose_notification_messages")
    now = now or utcnow()
    with across_projects() as session:
        server = mail.server(session)
        if not mail.is_on(server):
            return 0
        since = mail.on_since(server)
        due = bell.due_accounts(session, since, now)
        written = messages.queue_notifications(session, server, due, since, now)
        accounts.mark_emailed(session, [account.id for account in due], now)
        return written


def send_messages(*, now: datetime | None = None) -> int:
    """Send the due messages: claim them, send each outside any transaction, then delete or count each; return how many sent.

    A message claimed while email is off waits: turning it off removed every waiting one. The read side says what
    each notifications message tells now; the outbox draws, sends and records, in the session that sees every
    project.
    """
    permissions.require(None, permissions.NO_ROLES, "send_messages")
    now = now or utcnow()
    with across_projects() as session:
        found = mail.server(session)
        if not mail.is_on(found):
            return 0
        server = mail.server_values(found)
        held = messages.claim(session, now)
        told = bell.message_lines(session, messages.to_draw(held), now)
        claimed = messages.draw(session, held, told, server.tool_address, now)
    done, failures = messages.send_each(server, claimed)
    with outside_projects() as session:
        messages.record_tries(session, server, done, failures, now)
    return len(done)
