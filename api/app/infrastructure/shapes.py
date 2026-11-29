"""Infrastructure's shapes: the root of every shape, an attachment, and the bell's line and facts.

Pydantic alone with no fastapi. A shape lives with the lowest module that takes it, so the closed lists these shapes
carry live here too, built from their catalog tables.
"""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.infrastructure import catalog


class Model(BaseModel):
    """The root of every shape: it refuses unknown fields in requests instead of ignoring them silently."""
    model_config = ConfigDict(extra="forbid", from_attributes=True, json_schema_serialization_defaults_required=True)


def codes_of(table: list[tuple]) -> tuple[str, ...]:
    """Return the codes of a catalog table: the first field of each row, in the table's order."""
    return tuple(row[0] for row in table)


# A repeat key: 8 to 64 letters, digits, hyphens or underscores.
REPEAT_KEY_PATTERN = r"^[A-Za-z0-9_-]{8,64}$"

# What a person is: a human, or an agent with an owner.
PersonKind = Literal["human", "agent"]

# The closed lists these shapes carry, each built from its catalog table.
RoleCode = Literal[catalog.ROLE_CODES]
NotificationKindCode = Literal[catalog.NOTIFICATION_KINDS]
NotificationWhat = Literal[catalog.ASSIGNED_WHATS]
NotificationWhy = Literal[catalog.CAME_BACK_WHYS]


class AttachmentOut(Model):
    """A pasted attachment."""
    id: int
    url: str
    original_name: str | None
    mime_type: str
    size_bytes: int


class NotificationFacts(Model):
    """What a pools line of the bell tells, each fact typed; a fact its kind does not carry is None.

    Written as JSON in the line's `detail` by `bell.detail`, read back by the bell's page (`views/bell.py`), and
    worded by the UI in the person's language.
    """
    checks: int | None = None
    place: str | None = None
    round: int | None = None
    # the round's and the place's ids, so a line opens the section's page in its round; absent on a line written
    # before the id was added, and `node_id` on a line about the whole round
    round_id: int | None = None
    node_id: int | None = None
    batch_id: int | None = None
    code: str | None = None
    what: NotificationWhat | None = None
    why: NotificationWhy | None = None
    reason: str | None = None
    tickets: int | None = None
    # the agent's last act, ISO 8601: an `agent_stalled` line's silence, so a new act tells again
    since: str | None = None
    # a ticket's line (ticket_lines): the comment's first 140 characters, and how many images it carries
    excerpt: str | None = None
    attachments: int | None = None


class NotificationOut(Model):
    """One line of the bell: what a person did, in which project, and whether it still asks an answer.

    `subject_id` is the invitation or the owner grant the line asks an answer for; `needs_answer` is false once it was
    answered, cancelled or expired. `done_by_name` is the person who did it. For the admin's acts on an account,
    `subject_name` is the person whose account it is. `roles` are the roles a line about roles carries
    (`catalog.ROLE_LINE_KINDS`), empty for the others; `transfer` is true for an owner grant that is a transfer;
    `facts` are a pools line's (`catalog.POOL_LINE_KINDS`), a ticket's line's (`catalog.TICKET_LINE_KINDS`) or an agent's stall's (`agent_stalled`), None for the others.
    """
    id: int
    kind: NotificationKindCode
    project_slug: str | None
    project_name: str | None
    done_by_name: str
    subject_id: int | None
    subject_name: str | None = None
    done_by_kind: PersonKind
    needs_answer: bool
    roles: list[RoleCode]
    transfer: bool
    facts: NotificationFacts | None
    # A ticket's line (catalog.TICKET_SUBJECT_KINDS): its title; whether it is urgent; and for "asked_you", whether the
    # question still waits for the person's reply. None, False, False for the other lines.
    ticket_title: str | None = None
    urgent: bool = False
    waits_for_reply: bool = False
    # Whether the line waits for the reader's act: a question that waits for their reply, a mention, an assignment, a
    # ticket back; the bell's Important and a message's "Waits for you" read it.
    important: bool = False
    created_at: datetime
    read_at: datetime | None


class NotificationsRead(Model):
    """The notifications to mark read; none named marks every unread one."""
    ids: list[int] | None = Field(default=None, max_length=500)
