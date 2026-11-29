"""The tickets' timeline as the other modules read it: each ticket's last events, an agent's newest act, and the images an event carries."""
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.infrastructure import catalog
from app.tickets.models import EventAttachment, TimelineEvent
from app.tickets.transitions import READY_EVENT
from app.infrastructure.shapes import AttachmentOut
from app.infrastructure.attachments import attachments_by, require_attachments


def tickets_last_acts(session: Session, pairs: set[tuple[int, int]]) -> dict[tuple[int, int], datetime]:
    """Return {(ticket id, agent id): the agent's newest act on the ticket}, read from the timeline. One query."""
    if not pairs:
        return {}
    rows = session.execute(
        select(TimelineEvent.ticket_id, TimelineEvent.done_by, func.max(TimelineEvent.created_at))
        .where(TimelineEvent.ticket_id.in_({t for t, _ in pairs}), TimelineEvent.done_by.in_({a for _, a in pairs}))
        .group_by(TimelineEvent.ticket_id, TimelineEvent.done_by)).all()
    return {(ticket_id, done_by): at for ticket_id, done_by, at in rows}


# The events that hand a ticket to its holder or ask a question of them, or bring it back reopened: the newest is when
# it came to the person (a reopened ticket came back at its reopening, not at its older hand-over).
COMING_EVENTS = ("assigned", "taken", "start_fix", "given_back", "request_info", *catalog.REOPEN_EVENTS)


def events_of(session: Session, ids: list[int]) -> tuple[dict[int, dict], dict[int, dict]]:
    """Return the tickets' last events by type and their moments, as ({id: {type: (`done_by`, body, event id)}}, {id: {type: at}}).

    The newest of each type wins; "ready for retest" joins the types, since it is when a retest came to its tester. The
    reopenings are among the coming events: `stalls.agent_stalls` reads them too. One query, none for no ticket.
    """
    events = session.execute(
        select(TimelineEvent.ticket_id, TimelineEvent.event_type, TimelineEvent.done_by, TimelineEvent.body,
               TimelineEvent.id, TimelineEvent.created_at)
        .where(TimelineEvent.ticket_id.in_(ids), TimelineEvent.event_type.in_((*COMING_EVENTS, READY_EVENT)))
        .order_by(TimelineEvent.ticket_id, TimelineEvent.id)).all() if ids else []
    last: dict[int, dict] = {}
    stamps: dict[int, dict] = {}
    for ticket_id, event_type, done_by, body, event_id, at in events:
        last.setdefault(ticket_id, {})[event_type] = (done_by, body, event_id)
        stamps.setdefault(ticket_id, {})[event_type] = at
    return last, stamps


def link_to_event(session: Session, event_id: int, ids: list[int]) -> None:
    """Link attachments to a ticket's timeline event."""
    require_attachments(session, ids)
    for attachment_id in dict.fromkeys(ids):
        session.add(EventAttachment(event_id=event_id, attachment_id=attachment_id))


def attachments_for_events(session: Session, event_ids: list[int]) -> dict[int, list[AttachmentOut]]:
    """Return the attachments of several events in one query, as {event_id: [AttachmentOut]}."""
    return attachments_by(session, EventAttachment.event_id, event_ids)
