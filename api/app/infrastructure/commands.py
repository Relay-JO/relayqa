"""Infrastructure's commands: the two daily retention jobs, of the repeat keys and of the security log.

Nothing here writes an event: an event is recorded by the command it belongs to, through `security_log.record`. The
log's reads are the read side's (`views.commands`, `admin.commands`). Time is passed in (`now`) so a test moves it; an
entry leaves it out.
"""
from datetime import datetime

from app.infrastructure import permissions, repeat_keys, security_log
from app.infrastructure.db import utcnow
from app.infrastructure.sessions import outside_projects


def delete_expired_repeat_keys(*, now: datetime | None = None) -> int:
    """Delete the repeat keys older than 24 hours and return how many went.

    The server runs it at start and daily.
    """
    permissions.require(None, permissions.NO_ROLES, "delete_expired_repeat_keys")
    with outside_projects() as session:
        return repeat_keys.delete_expired(session, now or utcnow())


def delete_expired_events(*, now: datetime | None = None) -> int:
    """Delete the events older than the log's retention, 90 days, and return how many went.

    The server runs it at start and once a day.
    """
    permissions.require(None, permissions.NO_ROLES, "delete_expired_events")
    with outside_projects() as session:
        return security_log.delete_expired(session, now or utcnow())
