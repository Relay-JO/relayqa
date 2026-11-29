"""Identity's tables: who a person is, how they sign in, the agents' tokens, the tool's settings and the mail outbox.

A person is a human or an agent; an account is how a human signs in. The tables belong to no project, so no project's
export holds them. A foreign key to another module's table names it by its string, so no model here imports one.
"""
import secrets
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.catalog import STALE_DAYS
from app.infrastructure.db import Base, UtcDateTime, utcnow


class Person(Base):
    """Anyone who talks to the tool under their own identity: a human, or an agent.

    The admin is a mark on a human, never on an agent, and the database refuses the other. A person holds no role of
    their own: a role belongs to a membership. An agent has an owner, the human who created it, for good (`owner_id`);
    a human has none, and the database refuses an agent without one and a human with one. A retired agent keeps its row
    and its name; it is shown with its mark (`people.own_name`).
    """
    __tablename__ = "people"
    __table_args__ = (
        CheckConstraint("kind IN ('human', 'agent')", name="ck_people_kind"),
        CheckConstraint("NOT is_admin OR kind = 'human'", name="ck_people_admin_is_human"),
        CheckConstraint("(kind = 'agent') = (owner_id IS NOT NULL)", name="ck_people_agent_has_owner"),
        CheckConstraint("retired_at IS NULL OR kind = 'agent'", name="ck_people_retired_is_agent"),
        CheckConstraint("NOT drafts_on OR kind = 'agent'", name="ck_people_drafts_on_is_agent"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(30), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    kind: Mapped[str] = mapped_column(String(10), default="human")
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("people.id"), index=True)
    # Read from the session's own people when they are loaded (`people.people_by_id`), so naming an agent costs no query.
    owner: Mapped["Person | None"] = relationship(remote_side=[id], back_populates="agents")
    # An owner's agents: the people whose work is this person's. Loaded once per person, for the round's starter.
    agents: Mapped[list["Person"]] = relationship(back_populates="owner")
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # When its owner retired the agent: its token revoked, its memberships ended, its acts still named. Null for
    # an active agent and for every human.
    retired_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    # Its place among the agents of the same name its owner retired the same day: 0, then 1 for "A".
    retired_seq: Mapped[int] = mapped_column(SmallInteger, default=0, server_default="0")
    # With the draft setting on, new checks wait for the agent's owner.
    drafts_on: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow)


class Account(Base):
    """How a human signs in: an email and a password. One per person, and never deleted.

    The email is stored lower-case, so `A@x.com` and `a@x.com` are one account; the database refuses another spelling.
    `last_project_id` is the project the person opened last, where a sign-in lands.
    `time_zone` is the zone every date and time the person reads is shown in.
    """
    __tablename__ = "accounts"
    __table_args__ = (
        CheckConstraint("email = lower(email)", name="ck_accounts_email_lower"),
        CheckConstraint("lang IN ('en', 'ar')", name="ck_accounts_lang"),
        CheckConstraint("stall_days BETWEEN 1 AND 30", name="ck_accounts_stall_days"),
        CheckConstraint("notify_every IS NULL OR notify_every IN (15, 30, 60, 360, 720)",
                        name="ck_accounts_notify_every"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(ForeignKey("people.id"), unique=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    lang: Mapped[str] = mapped_column(String(2), default="en")
    last_project_id: Mapped[int | None] = mapped_column(ForeignKey("projects.id"))
    # After how many days without an act a ticket in the person's own hands shows in their "Stuck", 1 to 30.
    stall_days: Mapped[int] = mapped_column(SmallInteger, default=STALE_DAYS)
    # The zone every time the person reads is shown in, an IANA name; their browser tells it while
    # `time_zone_picked` is false, and a zone they picked by hand stays.
    time_zone: Mapped[str] = mapped_column(String(64), default="UTC", server_default="UTC")
    time_zone_picked: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow)
    suspended_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    # When the person last signed in, written by `start_session`, so no read scans the sessions for it.
    last_sign_in_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    # The last use the account keeps of its sessions once the daily delete removes them (the migration fills it from the
    # sessions that existed); the members' "last active" reads it beside the sessions that remain.
    last_active_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    # How often the person's unread notifications are emailed, in minutes; None is off. 15 by default.
    notify_every: Mapped[int | None] = mapped_column(SmallInteger, default=15, server_default="15")
    # When their last notifications message was made: the next holds the lines after it.
    notified_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    # The turn-off link's token: it only turns the person's notifications email off and on, so it is kept as is.
    email_off_token: Mapped[str] = mapped_column(String(43), unique=True, default=lambda: secrets.token_urlsafe(32))


class AccountSession(Base):
    """A session opened by a sign-in. The cookie carries a random value no one can guess; `id` is its SHA-256.

    Only the hash is stored, so a copy of the database (a backup) opens no session. It lasts 30 days from its last use,
    and ends at once on sign-out (`ended_at`).
    """
    __tablename__ = "sessions"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
    last_used_at: Mapped[datetime] = mapped_column(UtcDateTime)
    expires_at: Mapped[datetime] = mapped_column(UtcDateTime)
    ended_at: Mapped[datetime | None] = mapped_column(UtcDateTime)


class SignInLock(Base):
    """The failed sign-ins of the admin's account, and until when it is locked. No other account has a row."""
    __tablename__ = "sign_in_locks"
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), primary_key=True)
    failed_count: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(UtcDateTime)


class SetupCode(Base):
    """The hash of the first run's setup code. One row while no account exists, none after.

    The code itself is only in the server's console and in its data folder.
    """
    __tablename__ = "setup_codes"
    id: Mapped[int] = mapped_column(primary_key=True)
    code_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, default=utcnow)


class AgentToken(Base):
    """An agent token: the secret an agent talks to the tool with. Only its SHA-256 and its ending are stored.

    An agent holds one at a time: a partial unique index allows one row per agent whose `revoked_at` is null. A revoked
    token keeps its row, so the security log can name the agent a revoked token belonged to. `last_used_at` is written
    at most once a minute.
    """
    __tablename__ = "agent_tokens"
    __table_args__ = (
        Index("uq_agent_tokens_one_active", "agent_id", unique=True, postgresql_where=text("revoked_at IS NULL")),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    agent_id: Mapped[int] = mapped_column(ForeignKey("people.id"))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    # Only its SHA-256 is stored, and its last 4 characters, which My agents shows.
    ending: Mapped[str | None] = mapped_column(String(4))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
    revoked_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    last_used_at: Mapped[datetime | None] = mapped_column(UtcDateTime)


class ResetRequest(Base):
    """A person's request for a reset link, made from the "Forgot password" page; it waits for the admin.

    One waits per account: it lapses 24 hours after it was made (`expires_at`), and giving the link closes it
    (`closed_at`); with email on it is closed as it is made, its link sent at once. A request names no email of its
    own: one is made only for an email that has an account.
    """
    __tablename__ = "reset_requests"
    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
    expires_at: Mapped[datetime] = mapped_column(UtcDateTime)
    closed_at: Mapped[datetime | None] = mapped_column(UtcDateTime)


class ResetLink(Base):
    """A one-time link that sets a new password for an account. Only the SHA-256 of its token is stored.

    The admin gives it (`created_by`), or the server does, by its own command or by email, which names no person.
    It works for 24 hours (`expires_at`) and once (`used_at`); a newer link for the same account ends the older ones.
    """
    __tablename__ = "reset_links"
    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("people.id"))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
    expires_at: Mapped[datetime] = mapped_column(UtcDateTime)
    used_at: Mapped[datetime | None] = mapped_column(UtcDateTime)


class EmailConfirmation(Base):
    """A person's new email waiting for its link to be followed: only then does the account's email change.

    Only the SHA-256 of its token is stored. It works for 24 hours (`expires_at`) and once (`confirmed_at`); a newer
    change of the same account, or the person, cancels it (`cancelled_at`).
    """
    __tablename__ = "email_confirmations"
    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    new_email: Mapped[str] = mapped_column(String(254))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
    expires_at: Mapped[datetime] = mapped_column(UtcDateTime)
    confirmed_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    cancelled_at: Mapped[datetime | None] = mapped_column(UtcDateTime)


class Setting(Base):
    """One setting of the tool itself: a key and its value.

    `open_sign_up`, which the admin changes.
    """
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    value: Mapped[str] = mapped_column(String(200))


class SignUpLink(Base):
    """The admin's one-time link that lets one person with no account create one, with no project.

    Only the SHA-256 of its token is stored. It works for 7 days (`expires_at`) and once (`used_at`, by `used_by`), and
    the admin cancels it before use (`cancelled_at`). It belongs to no project: the person it brings in has none.
    """
    __tablename__ = "sign_up_links"
    id: Mapped[int] = mapped_column(primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("people.id"))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
    expires_at: Mapped[datetime] = mapped_column(UtcDateTime)
    used_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    used_by: Mapped[int | None] = mapped_column(ForeignKey("people.id"))
    cancelled_at: Mapped[datetime | None] = mapped_column(UtcDateTime)


class MailServer(Base):
    """The tool's one mail server, its address and its email switch, which the admin sets on "Tool settings".

    One row, id 1, made by the first save. `password` is kept as typed, since the server signs in with it; no
    answer carries it. `test_*` is the last test message, `turned_off_at` and `removed_count` the last turn-off.
    The table belongs to no project, so no project's export holds it.
    """
    __tablename__ = "mail_servers"
    __table_args__ = (CheckConstraint("id = 1", name="ck_mail_servers_one_row"),
                      CheckConstraint("security IN ('starttls', 'ssl', 'none')", name="ck_mail_servers_security"),
                      CheckConstraint("port BETWEEN 1 AND 65535", name="ck_mail_servers_port"))
    id: Mapped[int] = mapped_column(primary_key=True)
    tool_address: Mapped[str] = mapped_column(String(200))
    host: Mapped[str] = mapped_column(String(200))
    port: Mapped[int] = mapped_column(Integer)
    security: Mapped[str] = mapped_column(String(10))
    user_name: Mapped[str] = mapped_column(String(200), default="")
    password: Mapped[str] = mapped_column(String(200), default="")
    sender: Mapped[str] = mapped_column(String(254))
    is_on: Mapped[bool] = mapped_column(Boolean, default=False)
    saved_at: Mapped[datetime] = mapped_column(UtcDateTime)
    test_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    test_to: Mapped[str | None] = mapped_column(String(254))
    # Null for a test that arrived at the mail server; the reason of one that failed.
    test_failure: Mapped[str | None] = mapped_column(String(300))
    turned_off_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    removed_count: Mapped[int] = mapped_column(Integer, default=0)
    # When email was last turned on from off: a notifications message holds no line made before it.
    turned_on_at: Mapped[datetime | None] = mapped_column(UtcDateTime)


class Message(Base):
    """An email the tool sends, waiting in the queue (CONTEXT.md **Message**). Written only by `identity/messages.py` `queue`.

    Written in the transaction of the act that makes it. A sent message is deleted; one that failed its tries keeps
    `failed_at` and its last reason, its `html` and `plain` emptied, for 7 days. `person_id` is the reader with an
    account, null for an address with none (an invitation). `unsubscribe` is the turn-off link a notifications message
    names in its List-Unsubscribe header.
    """
    __tablename__ = "messages"
    __table_args__ = (Index("ix_messages_due", "next_try_at", postgresql_where=text("failed_at IS NULL")),)
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(30))
    # A notifications message's span: it holds its reader's lines made after this and up to its `created_at`, read again
    # and drawn at each try, so its words are empty until then. None for every other kind.
    lines_from: Mapped[datetime | None] = mapped_column(UtcDateTime)
    person_id: Mapped[int | None] = mapped_column(ForeignKey("people.id"))
    to_address: Mapped[str] = mapped_column(String(254))
    subject: Mapped[str] = mapped_column(String(300))
    html: Mapped[str] = mapped_column(Text)
    plain: Mapped[str] = mapped_column(Text)
    unsubscribe: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
    next_try_at: Mapped[datetime] = mapped_column(UtcDateTime)
    attempts: Mapped[int] = mapped_column(SmallInteger, default=0)
    last_error: Mapped[str | None] = mapped_column(String(300))
    failed_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
