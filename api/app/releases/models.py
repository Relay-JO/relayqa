"""Releases' tables: the release and the readiness verdicts an owner gives it.

Both carry `project_id`. A foreign key to another module's table names it by its string, so no model here imports one.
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
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.db import Base, UtcDateTime, utcnow
from app.infrastructure.scope import ProjectScoped


class Release(ProjectScoped, Base):
    """What a set of rounds checks the product for, such as 2.4.

    An owner creates it; a round belongs to one release or none. It is open until it is marked
    released (`releases.mark_released`), and a released release changes no more. The name is unique in the project, whatever
    its letter case.
    """
    __tablename__ = "releases"
    __table_args__ = (
        UniqueConstraint("project_id", "id"),
        Index("uq_releases_project_name", "project_id", text("lower(name)"), unique=True),
        CheckConstraint("status IN ('open', 'released')", name="ck_releases_status"),
        CheckConstraint("(status = 'released') = (released_at IS NOT NULL)", name="ck_releases_released_at"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(40))
    target_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(10), default="open")
    released_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    released_by: Mapped[int | None] = mapped_column(ForeignKey("people.id"))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow)
    created_by: Mapped[int] = mapped_column(ForeignKey("people.id"))


class ReadinessVerdict(ProjectScoped, Base):
    """An owner's verdict on a release: ready, or not ready with its reason.

    Never changed: a new verdict is a new row. The release's verdict is its latest, and it counts only when it was
    given after the last round of the release started; a later round drops it.
    """
    __tablename__ = "readiness_verdicts"
    __table_args__ = (
        UniqueConstraint("project_id", "id"),
        ForeignKeyConstraint(["project_id", "release_id"], ["releases.project_id", "releases.id"]),
        CheckConstraint("verdict IN ('ready', 'not_ready')", name="ck_readiness_verdicts_verdict"),
        CheckConstraint("verdict = 'ready' OR reason IS NOT NULL", name="ck_readiness_verdicts_reason"),
        Index("ix_readiness_verdicts_release", "release_id", "given_at"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    release_id: Mapped[int] = mapped_column(Integer)
    verdict: Mapped[str] = mapped_column(String(10))
    reason: Mapped[str | None] = mapped_column(Text)
    given_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow)
    given_by: Mapped[int] = mapped_column(ForeignKey("people.id"))
