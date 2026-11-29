"""Projects' tables: the project, its members, the invitations and owner grants, the environments and the languages.

`projects` belongs to no project; the other six carry `project_id`. A foreign key to another module's table names it by
its string, so no model here imports one.
"""
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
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

from app.infrastructure import config
from app.infrastructure.db import Base, UtcDateTime, utcnow
from app.infrastructure.scope import ProjectScoped


class Project(Base):
    """A product under test: one row per project, in place of one database file per project.

    Who owns it is in its memberships, not here. `repo_url` is the link of its code repo.
    """
    __tablename__ = "projects"
    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(config.SLUG_MAX), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)
    repo_url: Mapped[str | None] = mapped_column(String(300))
    # While true, whoever last marked a ticket ready neither holds nor judges its retest.
    fixer_does_not_judge: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow)


class Membership(ProjectScoped, Base):
    """A person belonging to a project. One row per person per project; its roles are in membership_roles.

    A membership that ended keeps its row, with `removed_at`, so the project remembers who worked in it.
    Its person is Available or Away in the project (`away_since`).
    """
    __tablename__ = "memberships"
    __table_args__ = (
        UniqueConstraint("project_id", "id"),
        UniqueConstraint("project_id", "person_id"),
        Index("ix_memberships_person_id", "person_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(ForeignKey("people.id"))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow)
    removed_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    # Away since this moment; null while the person is available. Away, their queue opens; what no one took
    # returns to them when they are available again.
    away_since: Mapped[datetime | None] = mapped_column(UtcDateTime)
    # Who set them away: themself, or an owner for a person who left with no warning.
    away_set_by: Mapped[int | None] = mapped_column(ForeignKey("people.id"))
    # When the person last opened this project: the "where" menu lists the 4 last opened.
    last_opened_at: Mapped[datetime | None] = mapped_column(UtcDateTime)


class MembershipRole(ProjectScoped, Base):
    """One role of a membership: one row per role, so a query can ask who the testers of a project are."""
    __tablename__ = "membership_roles"
    __table_args__ = (
        UniqueConstraint("membership_id", "role", name="uq_membership_roles_membership_role"),
        ForeignKeyConstraint(["project_id", "membership_id"], ["memberships.project_id", "memberships.id"]),
        CheckConstraint("role IN ('owner', 'tester', 'developer')", name="ck_membership_roles_role"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    membership_id: Mapped[int] = mapped_column(Integer)
    role: Mapped[str] = mapped_column(String(20))


class Environment(ProjectScoped, Base):
    """Where a project's rounds check: whatever its product runs on, such as "Chrome" or "Windows 11".

    A project's owners keep the list. One a round used is disabled, never deleted (`ENVIRONMENT_IN_USE`).
    The name is unique in the project, whatever its letter case.
    """
    __tablename__ = "environments"
    __table_args__ = (
        UniqueConstraint("project_id", "id"),
        Index("uq_environments_project_name", "project_id", text("lower(name)"), unique=True),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow)
    created_by: Mapped[int] = mapped_column(ForeignKey("people.id"))


class ProductLanguage(ProjectScoped, Base):
    """A language the project's product works in, such as "Arabic" or "English".

    A check is checked in each of its languages inside one round; no round starts per language. One a result or a
    check names is disabled, never deleted. The name is unique in the project, whatever its letter case, and is
    shown as typed in both UI languages.
    """
    __tablename__ = "product_languages"
    __table_args__ = (
        UniqueConstraint("project_id", "id"),
        Index("uq_product_languages_project_name", "project_id", text("lower(name)"), unique=True),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(40))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow)
    created_by: Mapped[int] = mapped_column(ForeignKey("people.id"))


class Invitation(ProjectScoped, Base):
    """An owner's request that brings a person into a project with these roles, never the owner role.

    One of two kinds, told apart by the database: an invitation into an account names the person (`invited_id`) and has
    no token; an invitation by link has a token (only its SHA-256, `token_hash`) and names no one. `roles` are role
    codes joined by commas, in the catalog's order. It is used once, expires (`expires_at`) and is cancelled by an
    owner before use; `declined_at` is the invited person's own answer. With email on, `sent_to` is the address the
    invitation went to by its message, for both kinds.
    """
    __tablename__ = "invitations"
    __table_args__ = (
        CheckConstraint("(token_hash IS NULL) <> (invited_id IS NULL)", name="ck_invitations_account_or_link"),
        Index("ix_invitations_invited_id", "invited_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    token_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    invited_id: Mapped[int | None] = mapped_column(ForeignKey("people.id"))
    sent_to: Mapped[str | None] = mapped_column(String(254))
    roles: Mapped[str] = mapped_column(String(60))
    created_by: Mapped[int] = mapped_column(ForeignKey("people.id"))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
    expires_at: Mapped[datetime] = mapped_column(UtcDateTime)
    used_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    used_by: Mapped[int | None] = mapped_column(ForeignKey("people.id"))
    declined_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    cancelled_at: Mapped[datetime | None] = mapped_column(UtcDateTime)


class OwnerGrant(ProjectScoped, Base):
    """An owner's offer of the owner role to a member, who becomes an owner on accepting it.

    `drop_mine` makes it a transfer: the granter's owner role drops at the acceptance. `by_admin` marks the admin's
    naming of an owner for a project with none, which may reach a person from outside the project. It waits 3 days
    (`expires_at`); an answered, cancelled or lapsed grant is no longer offered. One waits per person and project: the
    command that makes one checks it while it holds the project's owners.
    """
    __tablename__ = "owner_grants"
    __table_args__ = (Index("ix_owner_grants_person_id", "person_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(ForeignKey("people.id"))
    granted_by: Mapped[int] = mapped_column(ForeignKey("people.id"))
    drop_mine: Mapped[bool] = mapped_column(Boolean, default=False)
    by_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
    expires_at: Mapped[datetime] = mapped_column(UtcDateTime)
    accepted_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    declined_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    cancelled_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
