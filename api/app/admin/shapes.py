"""The request and response shapes of the admin panel."""
from datetime import datetime
from typing import Literal

from pydantic import Field, model_validator

from app.identity.shapes import MailSecurity, SignUpLinkOut
from app.infrastructure.shapes import Model, RoleCode


class AdminAccountOut(Model):
    """An account as the admin's accounts page lists it. It carries nothing of any project but a count.

    `reset_asked_at` is when the person asked for a reset link that still waits. `membership_count` says whether a
    suspended account still has memberships to remove.
    """
    person_id: int
    name: str
    email: str
    is_admin: bool
    suspended_at: datetime | None
    agent_count: int
    membership_count: int
    last_sign_in_at: datetime | None
    reset_asked_at: datetime | None


class AccountMembership(Model):
    """One project an account belongs to, as the suspension dialogs show it: names and roles, no content."""
    project_slug: str
    project_name: str
    roles: list[RoleCode]
    other_owners: list[str]


class AccountMemberships(Model):
    """The projects an account belongs to with its roles in each, and the agents that stop with it."""
    memberships: list[AccountMembership]
    agents: list[str]


class SuspendIn(Model):
    """How the admin suspends an account: alone, or with its removal from all projects."""
    remove_from_projects: bool = False


class AdminAccounts(Model):
    """The admin's accounts page in one read: every account, and the sign-up links not used."""
    accounts: list[AdminAccountOut]
    sign_up_links: list[SignUpLinkOut]


class SignUpLinkMade(Model):
    """A sign-up link just made: the link, and its token, shown in this answer alone (only its hash is kept)."""
    link: SignUpLinkOut
    token: str


class ResetLinkOut(Model):
    """A reset link just given: its token, which no later answer carries, and when it stops working."""
    token: str
    expires_at: datetime


class OverviewOwner(Model):
    """An owner of a project, as the projects overview names them."""
    name: str
    suspended: bool


class ProjectOverview(Model):
    """A project as the admin sees it: its name, owners, member count and size, never its content (ADR 0006).

    `named_owner` is the person the admin named, while their owner grant waits for an answer.
    """
    slug: str
    name: str
    owners: list[OverviewOwner]
    member_count: int
    row_count: int
    attachment_bytes: int
    has_active_owner: bool
    named_owner: str | None


class OwnerCandidate(Model):
    """A member the admin may name as the owner of a project with none: a human whose account is active."""
    person_id: int
    name: str
    email: str
    roles: list[RoleCode]


class NameOwnerIn(Model):
    """Whom the admin names as owner: a member by their id, or a person from outside the project by their email."""
    person_id: int | None = Field(default=None, ge=1, le=10**9)
    email: str | None = Field(default=None, min_length=1, max_length=254)

    @model_validator(mode="after")
    def _one_of_the_two(self) -> "NameOwnerIn":
        """Check that the request names the person one way.

        Raises:
            ValueError: for a request with both the id and the email, or with neither.
        """
        if (self.person_id is None) == (self.email is None):
            raise ValueError("name the person by person_id or by email, and by one of them")
        return self


class OpenSignUpIn(Model):
    """The admin's choice of open sign-up."""
    open_sign_up: bool


class EmailOnIn(Model):
    """The admin's "Email on" switch."""
    on: bool


class MailTest(Model):
    """The last test message: when, to which address, and the reason it failed (None: it arrived)."""
    at: datetime
    to: str
    failure: str | None


class EmailSettings(Model):
    """The Email part of "Tool settings" (design-system.md § 9.5): its state, the server as read (never the password), what happened.

    `failed` counts the messages that failed their tries in the 7 days kept; `tries` is how many a message has;
    `removed` the messages the last turn-off removed.
    """
    state: Literal["not_set", "on", "off"]
    tool_address: str | None
    host: str | None
    port: int
    security: MailSecurity
    user_name: str
    has_password: bool
    sender: str | None
    admin_email: str
    last_test: MailTest | None
    failed: int
    tries: int
    failed_reason: str | None
    failed_at: datetime | None
    turned_off_at: datetime | None
    removed: int


class ToolSettings(Model):
    """The tool's own settings, which the admin changes: open sign-up and email."""
    open_sign_up: bool
    email: EmailSettings
