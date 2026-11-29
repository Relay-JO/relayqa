"""The workflow that reads the bell: the person's lines are marked read, then the bell is answered as it is then.

The bell's writer is infrastructure's (`notifications`), whose rule takes the ids of the projects the person is a
member of as values; projects says them, and the read side answers the page. It runs outside any project, in the
session that sees every project, since a person's notifications span them. Time is passed in (`now`) so a test moves it;
an entry leaves it out.
"""
from datetime import datetime

from app.identity.proven import ProvenPerson, signed_in
from app.infrastructure.db import utcnow
from app.views.shapes import Notifications
from app.infrastructure.shapes import NotificationsRead
from app.views import bell
from app.projects import memberships
from app.infrastructure import bell as engine


def read_notifications(proven: ProvenPerson, data: NotificationsRead, *,
                       now: datetime | None = None) -> Notifications:
    """Mark the person's own notifications read, the ones named or every unread one, and answer the bell as it is then."""
    now = now or utcnow()
    with signed_in(proven, "read_notifications", across=True) as (session, person):
        engine.mark_read(session, person.id, data.ids, now, memberships.member_project_ids(person.id))
        return bell.page(session, person.id, proven.lang, now)
