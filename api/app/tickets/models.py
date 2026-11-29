"""The database tables, as in the schema.html spec.

Three layers sit on the lookup tables: structure (what we check), execution (what we found) and the ticket loop (how we
resolve it). No delete on any path: deactivation goes through is_active, a result's correction is a new row, and the
timeline is append-only. Exceptions: an environment is deleted by its owners, and a round
that used one makes the delete refuse. An attachment that no result and no event links 7 days after
its upload is deleted with its file (`services/attachments.remove`).
A sent message is deleted, and a failed one after 7 days (`identity/messages.py`).
Waiting drafts are deleted when their agent's owner leaves the project.

Every project-data table carries project_id (the ProjectScoped mixin), and every foreign key between two of them is
composite, (project_id, <column>), so the database itself refuses a link across projects. The conditions that keep a
query inside its project are added in scope.py, not written in the services.
"""
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.catalog import OPEN_STATUSES
from app.infrastructure.db import Base, UtcDateTime, utcnow
from app.infrastructure.scope import ProjectScoped


class CheckPattern(ProjectScoped, Base):
    """A check's stability pattern in one window the reports' filters make, kept as it changes.

    Written by `tickets/stability_patterns.py` alone, by the rules of the same file, when a round
    closes and when a ticket closes "fixed" or leaves that close. A window is the last 5 closed rounds of each
    environment the filters admit: `environment_id` and `release_id` each none for "every one". A check with no pattern
    in a window has no row; whether the check is live is the read's (`tree.is_live`), not a column.
    """
    __tablename__ = "check_patterns"
    __table_args__ = (
        UniqueConstraint("check_id", "environment_id", "release_id", name="uq_check_patterns",
                         postgresql_nulls_not_distinct=True),
        Index("ix_check_patterns_window", "environment_id", "release_id", "rank"),
        ForeignKeyConstraint(["project_id", "check_id"], ["checks.project_id", "checks.id"]),
        ForeignKeyConstraint(["project_id", "environment_id"], ["environments.project_id", "environments.id"]),
        ForeignKeyConstraint(["project_id", "release_id"], ["releases.project_id", "releases.id"]),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    check_id: Mapped[int] = mapped_column(Integer)
    environment_id: Mapped[int | None] = mapped_column(Integer)
    release_id: Mapped[int | None] = mapped_column(Integer)
    # The pattern's place in `stability_patterns.PATTERNS`, gravest first: the order a read pages by.
    rank: Mapped[int] = mapped_column(Integer)


# ── tickets: how we resolve them ──


class Ticket(ProjectScoped, Base):
    """A ticket: a bug, an enhancement or a feature, with a code by its kind's prefix and a path until it closes.

    The kind is fixed after creation, and the parent (of any kind) is set at creation only, so no cycle can form.
    node_id is the section: from the check, or set by hand.
    """
    __tablename__ = "tickets"
    __table_args__ = (
        UniqueConstraint("project_id", "id"),
        UniqueConstraint("project_id", "code"),
        ForeignKeyConstraint(["project_id", "node_id"], ["nodes.project_id", "nodes.id"]),
        ForeignKeyConstraint(["project_id", "check_id"], ["checks.project_id", "checks.id"]),
        ForeignKeyConstraint(["project_id", "opened_by_result_id"], ["results.project_id", "results.id"]),
        ForeignKeyConstraint(["project_id", "found_round_id"], ["rounds.project_id", "rounds.id"]),
        # The found round is the round of the result that opened the ticket, by the database: never one beside it.
        ForeignKeyConstraint(["project_id", "opened_by_result_id", "found_round_id"],
                             ["results.project_id", "results.id", "results.round_id"],
                             name="fk_tickets_found_round_is_the_results"),
        # A key with a NULL column is not checked (MATCH SIMPLE): both are set or both are empty.
        CheckConstraint("(opened_by_result_id IS NULL) = (found_round_id IS NULL)", name="ck_tickets_found_round_whole"),
        ForeignKeyConstraint(["project_id", "parent_ticket_id"], ["tickets.project_id", "tickets.id"]),
        ForeignKeyConstraint(["project_id", "duplicate_of_id"], ["tickets.project_id", "tickets.id"]),
        ForeignKeyConstraint(["project_id", "product_language_id"],
                             ["product_languages.project_id", "product_languages.id"]),
        ForeignKeyConstraint(["project_id", "return_release_id"], ["releases.project_id", "releases.id"]),
        ForeignKeyConstraint(["project_id", "found_in_release_id"], ["releases.project_id", "releases.id"]),
        CheckConstraint("return_release_id IS NULL OR return_date IS NULL", name="ck_tickets_one_return_point"),
        CheckConstraint("(paused_at IS NULL) = (paused_by IS NULL) AND (paused_at IS NULL) = (pause_reason IS NULL) "
                        "AND (paused_at IS NULL) = (pause_reached IS NULL)", name="ck_tickets_pause_whole"),
        CheckConstraint("paused_at IS NULL OR status = 'in_progress'", name="ck_tickets_pause_in_progress"),
        Index("ix_tickets_status", "status"),
        Index("ix_tickets_check", "check_id"),
        Index("ix_tickets_parent", "parent_ticket_id"),
        Index("ix_tickets_kind_status", "kind", "status"),
        Index("ix_tickets_node", "node_id"),
        Index("ix_tickets_kind_closed", "kind", "closed_at"),
        # the fixes the checks' stability reads: the recent ones alone, however many the project closed
        Index("ix_tickets_fixed_closed", "project_id", "closed_at", postgresql_where=text("close_reason = 'fixed'")),
        # the tickets found in a round, and the tickets opened in a period
        Index("ix_tickets_found_round", "project_id", "found_round_id"),
        Index("ix_tickets_created", "project_id", "created_at"),
        # the open tickets by age, the flow's "oldest open": by the period's index it walked every closed one first
        Index("ix_tickets_open_created", "project_id", "created_at",
              postgresql_where=text(f"status IN ({', '.join(repr(code) for code in OPEN_STATUSES)})")),
        # the bugs by age, with what "Found after release" matches them by, so its count reads the index alone
        Index("ix_tickets_bugs_created", "project_id", "created_at",
              postgresql_include=["found_in_release_id", "opened_by_result_id"], postgresql_where=text("kind = 'bug'")),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(200))
    # How a bug is made to show again: required on a bug, none on another kind. Written when the ticket opens,
    # from the check when it comes from one, and kept as written.
    steps_to_reproduce: Mapped[str | None] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(ForeignKey("ticket_kinds.code"))
    priority: Mapped[str | None] = mapped_column(ForeignKey("priorities.code"))
    node_id: Mapped[int | None] = mapped_column(Integer)
    check_id: Mapped[int | None] = mapped_column(Integer)
    opened_by_result_id: Mapped[int | None] = mapped_column(Integer, index=True)
    # The round the ticket was found in: written once, when a result opens the ticket, equal to that result's round by
    # the database, never changed; none for a ticket opened by hand. Read through `found.found_round`.
    found_round_id: Mapped[int | None] = mapped_column(Integer)
    # The scenario step that opened the ticket. With `joined_steps`, the steps it holds. Empty means a field check, or a
    # ticket older than the column.
    step_no: Mapped[int | None] = mapped_column(Integer)
    # The scenario steps that joined it after `step_no`, in step order: steps of the same save and the same cause.
    # A retest judges the ticket by all its steps at once, and while open it covers each of them.
    joined_steps: Mapped[list[int]] = mapped_column(ARRAY(Integer), server_default=text("'{}'"), default=list)
    # The product language the ticket was found in, from the result that opened it; None for one opened by hand or with
    # none.
    product_language_id: Mapped[int | None] = mapped_column(Integer)
    parent_ticket_id: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(ForeignKey("ticket_statuses.code"))
    # The developer whose queue holds the ticket; none while it waits in its pool. It stays through "needs
    # info" and "awaiting retest", so "not fixed" returns to them; closing or deferring empties it.
    assignee_id: Mapped[int | None] = mapped_column(ForeignKey("people.id"), index=True)
    # Whom an owner assigned the ticket's question or retest to; none for its pool's owner. Emptied when the
    # status changes.
    answer_assignee_id: Mapped[int | None] = mapped_column(ForeignKey("people.id"))
    # The members a question mentioned: they hold it beside its holder, the first of whom replies. Set by
    # "request info", emptied when the ticket leaves "needs info".
    asked_ids: Mapped[list[int]] = mapped_column(ARRAY(Integer), server_default=text("'{}'"), default=list)
    # When a deferred ticket comes back: a release of the project, or a date; at most one, read only while
    # the status is "deferred".
    return_release_id: Mapped[int | None] = mapped_column(Integer)
    return_date: Mapped[date | None] = mapped_column(Date)
    # The release a bug opened by hand says it was found in; empty on any other, and on one a result opened.
    found_in_release_id: Mapped[int | None] = mapped_column(Integer)
    # The holder's pause of a ticket in progress: all four or none, cleared by any change of the status or the
    # holder. And when the agent of the ticket's holder last read it through `read_ticket`.
    paused_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    paused_by: Mapped[int | None] = mapped_column(ForeignKey("people.id"))
    pause_reason: Mapped[str | None] = mapped_column(Text)
    pause_reached: Mapped[str | None] = mapped_column(Text)
    agent_read_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    severity: Mapped[str | None] = mapped_column(ForeignKey("severities.code"))
    # The commit that holds the fix, as the last "ready for retest" gave it; each one stays in its event.
    commit_ref: Mapped[str | None] = mapped_column(String(200))
    # Who last marked the ticket ready, the agent itself when an agent did; each one stays in its event.
    ready_by_id: Mapped[int | None] = mapped_column(ForeignKey("people.id"))
    # The free close note (optional). The reason itself is in close_reason; what closed before the reasons existed keeps
    # its text here with an empty reason.
    resolution: Mapped[str | None] = mapped_column(String(200))
    close_reason: Mapped[str | None] = mapped_column(ForeignKey("close_reasons.code"))
    duplicate_of_id: Mapped[int | None] = mapped_column(Integer, index=True)
    closed_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow)
    created_by: Mapped[int] = mapped_column(ForeignKey("people.id"))
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow)


class TimelineEvent(ProjectScoped, Base):
    """An event in the ticket's timeline.

    Append-only: database triggers refuse any update, delete or truncate.
    """
    __tablename__ = "timeline_events"
    __table_args__ = (
        UniqueConstraint("project_id", "id"),
        ForeignKeyConstraint(["project_id", "ticket_id"], ["tickets.project_id", "tickets.id"]),
        ForeignKeyConstraint(["project_id", "round_id"], ["rounds.project_id", "rounds.id"]),
        Index("ix_timeline_events_ticket", "ticket_id", "id"),
        Index("ix_timeline_events_created", "created_at"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_id: Mapped[int] = mapped_column(Integer)
    done_by: Mapped[int] = mapped_column(ForeignKey("people.id"))
    event_type: Mapped[str] = mapped_column(String(30))
    from_status: Mapped[str | None] = mapped_column(ForeignKey("ticket_statuses.code"))
    to_status: Mapped[str | None] = mapped_column(ForeignKey("ticket_statuses.code"))
    body: Mapped[str | None] = mapped_column(Text)
    round_id: Mapped[int | None] = mapped_column(Integer)
    # The build a retest verdict was given on: its proof that the fix was checked in a build that holds it.
    # None for every other event.
    build: Mapped[str | None] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow)


class TicketFollower(ProjectScoped, Base):
    """A person who follows a ticket: they commented on it, and hear of its comments and acts until it is closed.

    The opener and the holder are told without a row. A row is written by a human's comment or reply (and by a
    mention) and removed by "Unfollow"; a later comment writes it again.
    """
    __tablename__ = "ticket_followers"
    __table_args__ = (ForeignKeyConstraint(["project_id", "ticket_id"], ["tickets.project_id", "tickets.id"]),)
    ticket_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    person_id: Mapped[int] = mapped_column(ForeignKey("people.id"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)


class EventAttachment(ProjectScoped, Base):
    """Links an attachment to a ticket's timeline event."""
    __tablename__ = "event_attachments"
    __table_args__ = (
        UniqueConstraint("event_id", "attachment_id", name="uq_event_attachments"),
        ForeignKeyConstraint(["project_id", "event_id"], ["timeline_events.project_id", "timeline_events.id"]),
        ForeignKeyConstraint(["project_id", "attachment_id"], ["attachments.project_id", "attachments.id"]),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(Integer)
    attachment_id: Mapped[int] = mapped_column(Integer, index=True)
