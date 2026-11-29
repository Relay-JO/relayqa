"""The tables of the tree, its checks, their history and the agents' drafts."""
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.db import Base, UtcDateTime, utcnow
from app.infrastructure.scope import ProjectScoped


class Node(ProjectScoped, Base):
    """A node in the tree: a section when it has no parent, a branch when it has one.

    A path such as /4/17/ fetches the whole branch in one query.
    """
    __tablename__ = "nodes"
    __table_args__ = (
        UniqueConstraint("project_id", "id"),
        UniqueConstraint("project_id", "code_prefix"),
        ForeignKeyConstraint(["project_id", "parent_id"], ["nodes.project_id", "nodes.id"]),
        Index("ix_nodes_parent_sort", "parent_id", "sort_order"),
        Index("ix_nodes_path", "path"),
        # The prefix belongs to the top section alone: a branch inherits its root's prefix and owns none.
        CheckConstraint(
            "(parent_id IS NULL AND code_prefix IS NOT NULL) OR (parent_id IS NOT NULL AND code_prefix IS NULL)",
            name="ck_nodes_prefix_on_root_only",
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    parent_id: Mapped[int | None] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)
    code_prefix: Mapped[str | None] = mapped_column(String(6))
    icon: Mapped[str | None] = mapped_column(String(40))
    path: Mapped[str] = mapped_column(String(200), default="")
    sort_order: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow)
    created_by: Mapped[int] = mapped_column(ForeignKey("people.id"))
    updated_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("people.id"))


class Prerequisite(ProjectScoped, Base):
    """A node's prerequisite, or the project's own when it has no node: what is prepared before checking."""
    __tablename__ = "prerequisites"
    __table_args__ = (
        UniqueConstraint("project_id", "id"),
        ForeignKeyConstraint(["project_id", "node_id"], ["nodes.project_id", "nodes.id"]),
        Index("ix_prerequisites_node", "node_id", "sort_order"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    node_id: Mapped[int | None] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(Text)
    location: Mapped[str | None] = mapped_column(Text)
    reason: Mapped[str | None] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow)
    created_by: Mapped[int] = mapped_column(ForeignKey("people.id"))


class Check(ProjectScoped, Base):
    """A check: its fixed code and its place in the tree.

    Its text is in its versions (check_versions), and the current one's id is here.
    Its product languages: none in particular, all of the round's, or the ones it names.
    """
    __tablename__ = "checks"
    __table_args__ = (
        UniqueConstraint("project_id", "id"),
        UniqueConstraint("project_id", "code"),
        ForeignKeyConstraint(["project_id", "node_id"], ["nodes.project_id", "nodes.id"]),
        ForeignKeyConstraint(["project_id", "related_ticket_id"], ["tickets.project_id", "tickets.id"], use_alter=True),
        Index("ix_checks_node_sort", "node_id", "sort_order"),
        CheckConstraint("check_kind IN ('field', 'scenario')", name="ck_checks_kind"),
        CheckConstraint("languages IN ('none', 'all', 'some')", name="ck_checks_languages"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    node_id: Mapped[int] = mapped_column(Integer)
    code: Mapped[str] = mapped_column(String(20))
    check_kind: Mapped[str] = mapped_column(String(10))
    current_version: Mapped[int] = mapped_column(Integer, default=1)
    related_ticket_id: Mapped[int | None] = mapped_column(Integer, index=True)
    sort_order: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Which product languages it is checked in: "none", one result whatever the language (the default); "all", every
    # language of the round; "some", the ones `check_languages` names that the round has.
    languages: Mapped[str] = mapped_column(String(10), default="none")
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow)
    created_by: Mapped[int] = mapped_column(ForeignKey("people.id"))


class CheckLanguage(ProjectScoped, Base):
    """A product language a check names when it is checked in some languages, not all."""
    __tablename__ = "check_languages"
    __table_args__ = (
        UniqueConstraint("check_id", "product_language_id", name="uq_check_languages"),
        ForeignKeyConstraint(["project_id", "check_id"], ["checks.project_id", "checks.id"]),
        ForeignKeyConstraint(["project_id", "product_language_id"],
                             ["product_languages.project_id", "product_languages.id"]),
        Index("ix_check_languages_language", "product_language_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    check_id: Mapped[int] = mapped_column(Integer)
    product_language_id: Mapped[int] = mapped_column(Integer)


class DraftBatch(ProjectScoped, Base):
    """The drafts one agent's write made at one place: one line of its owner's Drafts."""
    __tablename__ = "draft_batches"
    __table_args__ = (
        UniqueConstraint("project_id", "id"),
        ForeignKeyConstraint(["project_id", "node_id"], ["nodes.project_id", "nodes.id"]),
        Index("ix_draft_batches_agent", "project_id", "agent_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    agent_id: Mapped[int] = mapped_column(ForeignKey("people.id"))
    node_id: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow)


class DraftCheck(ProjectScoped, Base):
    """A check written with the agent's draft setting on: no code and no round, awaiting its owner."""
    __tablename__ = "draft_checks"
    __table_args__ = (
        ForeignKeyConstraint(["project_id", "batch_id"], ["draft_batches.project_id", "draft_batches.id"],
                             ondelete="CASCADE"),
        ForeignKeyConstraint(["project_id", "related_ticket_id"], ["tickets.project_id", "tickets.id"]),
        CheckConstraint("check_kind IN ('field', 'scenario')", name="ck_draft_checks_kind"),
        CheckConstraint("languages IN ('none', 'all', 'some')", name="ck_draft_checks_languages"),
        Index("ix_draft_checks_batch", "project_id", "batch_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    batch_id: Mapped[int] = mapped_column(Integer)
    sort_order: Mapped[int] = mapped_column(Integer)
    check_kind: Mapped[str] = mapped_column(String(10))
    check_type: Mapped[str] = mapped_column(ForeignKey("check_types.code"))
    element: Mapped[str] = mapped_column(String(160))
    steps: Mapped[list[dict]] = mapped_column(JSON)
    related_ticket_id: Mapped[int | None] = mapped_column(Integer)
    languages: Mapped[str] = mapped_column(String(10))
    product_language_ids: Mapped[list[int]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow)


class CheckVersion(ProjectScoped, Base):
    """A version of the check's text.

    Every edit is a new version and the old one stays; a result keeps the id of the version checked. A version after the
    first carries the reason for the change, and a note; versions written before the reason existed carry none.
    """
    __tablename__ = "check_versions"
    __table_args__ = (
        UniqueConstraint("project_id", "id"),
        UniqueConstraint("check_id", "version", name="uq_check_versions_check_version"),
        ForeignKeyConstraint(["project_id", "check_id"], ["checks.project_id", "checks.id"]),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    check_id: Mapped[int] = mapped_column(Integer)
    version: Mapped[int] = mapped_column(Integer)
    element: Mapped[str] = mapped_column(String(160))
    check_type: Mapped[str] = mapped_column(ForeignKey("check_types.code"))
    change_reason: Mapped[str | None] = mapped_column(ForeignKey("change_reasons.code"))
    change_note: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow)
    created_by: Mapped[int] = mapped_column(ForeignKey("people.id"))


class CheckEvent(ProjectScoped, Base):
    """A line of the check log: the check's activity and languages as they stood after a change, who, when.

    Append-only: a database trigger refuses any update, delete and truncate. A change to the text is a CheckVersion,
    never a line here. Every line names the person who did it.
    """
    __tablename__ = "check_events"
    __table_args__ = (
        UniqueConstraint("project_id", "id"),
        ForeignKeyConstraint(["project_id", "check_id"], ["checks.project_id", "checks.id"]),
        Index("ix_check_events_check_at", "check_id", "at", "id"),
        CheckConstraint("languages IN ('none', 'all', 'some')", name="ck_check_events_languages"),
        CheckConstraint("done_by IS NOT NULL", name="ck_check_events_done_by"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    check_id: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(20))
    is_active: Mapped[bool] = mapped_column(Boolean)
    languages: Mapped[str] = mapped_column(String(10))
    done_by: Mapped[int | None] = mapped_column(ForeignKey("people.id"))
    at: Mapped[datetime] = mapped_column(UtcDateTime)


class CheckEventLanguage(ProjectScoped, Base):
    """A product language a line of the check log names, when the check was checked in some languages."""
    __tablename__ = "check_event_languages"
    __table_args__ = (
        UniqueConstraint("check_event_id", "product_language_id", name="uq_check_event_languages"),
        ForeignKeyConstraint(["project_id", "check_event_id"], ["check_events.project_id", "check_events.id"]),
        ForeignKeyConstraint(["project_id", "product_language_id"],
                             ["product_languages.project_id", "product_languages.id"]),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    check_event_id: Mapped[int] = mapped_column(Integer)
    product_language_id: Mapped[int] = mapped_column(Integer)


class Step(ProjectScoped, Base):
    """A step of a check version: what to do and what should happen.

    A field check has one step, a scenario several.
    """
    __tablename__ = "steps"
    __table_args__ = (
        UniqueConstraint("check_version_id", "step_no", name="uq_steps_version_step"),
        ForeignKeyConstraint(["project_id", "check_version_id"], ["check_versions.project_id", "check_versions.id"]),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    check_version_id: Mapped[int] = mapped_column(Integer)
    step_no: Mapped[int] = mapped_column(Integer)
    action: Mapped[str] = mapped_column(Text)
    expected: Mapped[str] = mapped_column(Text)
