"""Infrastructure's tables: the lookups, the repeat keys, the project counters, the attachments, the bell and the security log.

Each belongs to no module above: a lookup names a code every module reads, and the others are the mechanisms the
modules share. A foreign key names its table by its string, so no model here imports a model of a higher module.
"""
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    PrimaryKeyConstraint,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.catalog import SIGN_IN_FAILURE_TYPES
from app.infrastructure.db import Base, UtcDateTime, utcnow
from app.infrastructure.scope import ProjectScoped


class CheckType(Base):
    """The check types (display · limits · …)."""
    __tablename__ = "check_types"
    code: Mapped[str] = mapped_column(String(20), primary_key=True)
    label_ar: Mapped[str] = mapped_column(String(40))
    label_en: Mapped[str] = mapped_column(String(40))
    sort_order: Mapped[int] = mapped_column(Integer)


class ResultValue(Base):
    """A check's results (pass · fail · note · not applicable) and the colour of each."""
    __tablename__ = "result_values"
    code: Mapped[str] = mapped_column(String(20), primary_key=True)
    label_ar: Mapped[str] = mapped_column(String(40))
    label_en: Mapped[str] = mapped_column(String(40))
    tone: Mapped[str] = mapped_column(String(10))
    sort_order: Mapped[int] = mapped_column(Integer)


class Severity(Base):
    """The severity levels and the colour of each."""
    __tablename__ = "severities"
    code: Mapped[str] = mapped_column(String(20), primary_key=True)
    label_ar: Mapped[str] = mapped_column(String(40))
    label_en: Mapped[str] = mapped_column(String(40))
    tone: Mapped[str] = mapped_column(String(10))
    sort_order: Mapped[int] = mapped_column(Integer)


class TicketKind(Base):
    """The ticket kinds (bug · enhancement · feature). Each kind's code prefix lives here."""
    __tablename__ = "ticket_kinds"
    code: Mapped[str] = mapped_column(String(20), primary_key=True)
    label_ar: Mapped[str] = mapped_column(String(40))
    label_en: Mapped[str] = mapped_column(String(40))
    prefix: Mapped[str] = mapped_column(String(6), unique=True)
    tone: Mapped[str] = mapped_column(String(10))
    sort_order: Mapped[int] = mapped_column(Integer)


class Priority(Base):
    """The ticket priorities (urgent · soon · later). The order is the work order."""
    __tablename__ = "priorities"
    code: Mapped[str] = mapped_column(String(20), primary_key=True)
    label_ar: Mapped[str] = mapped_column(String(40))
    label_en: Mapped[str] = mapped_column(String(40))
    tone: Mapped[str] = mapped_column(String(10))
    sort_order: Mapped[int] = mapped_column(Integer)


class CloseReason(Base):
    """The close reasons.

    The kinds each reason accepts (kinds: comma-separated codes) come from here alone, so the engine checks them and the
    UI shows what fits the kind with no logic of its own.
    """
    __tablename__ = "close_reasons"
    code: Mapped[str] = mapped_column(String(20), primary_key=True)
    label_ar: Mapped[str] = mapped_column(String(40))
    label_en: Mapped[str] = mapped_column(String(40))
    tone: Mapped[str] = mapped_column(String(10))
    kinds: Mapped[str] = mapped_column(String(60))
    sort_order: Mapped[int] = mapped_column(Integer)


class ChangeReason(Base):
    """The reasons for the change of a check's text (unclear to the tester · wrong steps · the screen changed…)."""
    __tablename__ = "change_reasons"
    code: Mapped[str] = mapped_column(String(20), primary_key=True)
    label_ar: Mapped[str] = mapped_column(String(40))
    label_en: Mapped[str] = mapped_column(String(40))
    sort_order: Mapped[int] = mapped_column(Integer)


class TicketStatus(Base):
    """The ticket statuses, and whether each is open."""
    __tablename__ = "ticket_statuses"
    code: Mapped[str] = mapped_column(String(20), primary_key=True)
    label_ar: Mapped[str] = mapped_column(String(40))
    label_en: Mapped[str] = mapped_column(String(40))
    tone: Mapped[str] = mapped_column(String(10))
    is_open: Mapped[bool] = mapped_column(Boolean)
    sort_order: Mapped[int] = mapped_column(Integer)


class SecurityEvent(Base):
    """One thing that happened to an account, a token or a membership: when, who, and from which address.

    Append-only: a database trigger refuses any update and any truncate, and a delete of a row less than 90 days old.
    `project_id` is null for a tool-wide event, so the table is no project table: the reads that show a project's events
    filter on it themselves. `done_by` is the person who did it (null for a failed sign-in with an unknown email),
    `subject_id` the person it was done to, when that is another one.
    """
    __tablename__ = "security_events"
    __table_args__ = (
        Index("ix_security_events_at", "at"),
        Index("ix_security_events_done_by", "done_by", "id"),
        # the limit of failed sign-ins by address reads one address's minute (`security_log.failed_sign_ins_since`),
        # however large the log is
        Index("ix_security_events_failed_sign_in_ip", "ip", "at",
              postgresql_where=text(f"event_type IN ({', '.join(repr(code) for code in SIGN_IN_FAILURE_TYPES)})")),
        Index("ix_security_events_project_id", "project_id", "id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(UtcDateTime)
    event_type: Mapped[str] = mapped_column(String(40))
    done_by: Mapped[int | None] = mapped_column(ForeignKey("people.id"))
    subject_id: Mapped[int | None] = mapped_column(ForeignKey("people.id"))
    project_id: Mapped[int | None] = mapped_column(ForeignKey("projects.id"))
    ip: Mapped[str | None] = mapped_column(String(45))
    detail: Mapped[str | None] = mapped_column(String(300))


class Notification(Base):
    """A line that tells a person what another person did that concerns them.

    Written only by `infrastructure/bell.py` `notify`. `project_id` is null for a tool-wide one, so the table is no
    project table: the reads filter on `person_id` themselves. `subject_id` is the id of the invitation or the owner
    grant the line asks an answer for, of the person a line about an account names, or of the ticket a ticket's line is
    about; null for a line with none.
    """
    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_person_id", "person_id", "id"),
        # the bell's two reads, each by its own bound, however many lines the person had. The unread count reads it alone
        # (`project_id`, `kind`): by the table, PostgreSQL took a reader's lines for unread as most lines are, and read
        # all 5,500 of the owner's to count 500 on the large project when its sample said so (2,484 buffers against 7)
        Index("ix_notifications_unread", "person_id", "id", postgresql_include=["project_id", "kind"],
              postgresql_where=text("read_at IS NULL")),
        Index("ix_notifications_recent", "person_id", "created_at"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(ForeignKey("people.id"))
    kind: Mapped[str] = mapped_column(String(40))
    project_id: Mapped[int | None] = mapped_column(ForeignKey("projects.id"))
    done_by: Mapped[int] = mapped_column(ForeignKey("people.id"))
    subject_id: Mapped[int | None] = mapped_column(Integer)
    detail: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
    read_at: Mapped[datetime | None] = mapped_column(UtcDateTime)


class RepeatKey(Base):
    """A write's repeat key and the first answer it got: the same key sent again gets that answer.

    Written and read only by `infrastructure/repeat_keys.py`. It belongs to the person who sent it, so the table is no project
    table, and every read names `person_id`. `answer` is null only inside the write's own transaction: the row and the
    answer commit together, or neither does. The daily retention deletes the rows older than 24 hours.
    """
    __tablename__ = "repeat_keys"
    __table_args__ = (PrimaryKeyConstraint("person_id", "key"), Index("ix_repeat_keys_created_at", "created_at"))
    person_id: Mapped[int] = mapped_column(ForeignKey("people.id"))
    key: Mapped[str] = mapped_column(String(64))
    command: Mapped[str] = mapped_column(String(40))
    fingerprint: Mapped[str] = mapped_column(String(64))
    answer: Mapped[dict | list | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)


class ProjectCounter(ProjectScoped, Base):
    """The last number handed out in one project for one scope — "ticket:BUG", "check:USR", "round".

    Numbers are taken through app/infrastructure/counters.py alone, so two writers at the same moment never get the same one.
    """
    __tablename__ = "project_counters"
    __table_args__ = (
        PrimaryKeyConstraint("project_id", "scope"),
        CheckConstraint("last_value >= 1", name="ck_project_counters_positive"),
    )
    scope: Mapped[str] = mapped_column(String(40))
    last_value: Mapped[int] = mapped_column(Integer)


class Attachment(ProjectScoped, Base):
    """A pasted image: the file sits on disk, and the database keeps its name and type."""
    __tablename__ = "attachments"
    __table_args__ = (
        UniqueConstraint("project_id", "id"),
        UniqueConstraint("project_id", "stored_name"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    stored_name: Mapped[str] = mapped_column(String(80))
    original_name: Mapped[str | None] = mapped_column(String(200))
    mime_type: Mapped[str] = mapped_column(String(40))
    size_bytes: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow)
    created_by: Mapped[int] = mapped_column(ForeignKey("people.id"))
