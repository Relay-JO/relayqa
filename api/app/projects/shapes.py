"""Projects' shapes: a project, its members, environments and languages, agents, invitations and owner grants.

Pydantic alone with no fastapi. A shape lives with the lowest module that takes it, so the modules above import the
ones it shares (`Ref`, `BallOut`, `RoleList`).
"""
from datetime import datetime
from typing import Literal

from pydantic import Field

from app.identity.shapes import Email, PersonName
from app.infrastructure import config
from app.infrastructure.shapes import Model, RoleCode

class AgentName(Model):
    """The one thing a human says about their agent: its name, when they create it and when they rename it."""
    name: str = PersonName


class AgentDrafts(Model):
    """The agent's draft setting as its owner turns it."""
    on: bool


class AgentOut(Model):
    """An agent as its owner sees it: its name, the state of its agent token, and the projects it is a member of.

    `display_name` is the name every timeline shows it by, with its owner's. `token_issued_at` is when the active token
    was issued, null when the agent holds none; `token_revoked_at` is the last revocation, and `last_used_at` the last
    use of any of its tokens, written at most once a minute. `token_ending` is the active token's last 4 characters,
    null with none or for a token issued before its ending was kept.
    """
    id: int
    name: str
    display_name: str
    token_issued_at: datetime | None
    token_ending: str | None
    token_revoked_at: datetime | None
    last_used_at: datetime | None
    projects: list[str]
    drafts_on: bool


class AgentTokenIssued(Model):
    """An agent token just issued: the one answer that carries the token itself, which is stored hashed."""
    agent: AgentOut
    token: str


class ProjectUpdate(Model):
    """A request to set the link of the project's code repo; null or empty clears it."""
    repo_url: str | None = Field(default=None, max_length=300)


class Ref(Model):
    """A link to a thing by its id, with the name it shows."""
    id: int
    name: str


class BallOut(Model):
    """Whose turn it is: these people, and the project's owners when `owners` is true, the first of whom acts.

    Both empty for a ticket no one works on (closed, deferred).
    """
    people: list[int]
    owners: bool


# The roles a request names: the engine judges each one (a role outside the catalog, the owner role), so the codes are
# its alone; the cap only bounds the list.
RoleList = Field(max_length=10)


class InviteIn(Model):
    """A request to invite the person whose account has this email, with these roles."""
    email: str = Email
    roles: list[str] = RoleList


class InviteByLinkIn(Model):
    """A request to make an invitation link, for a person with no account, with these roles."""
    roles: list[str] = RoleList


class InvitationOut(Model):
    """An invitation as the project's owners see it.

    `invited_name` and `invited_email` are null for a link; `state` is "waiting", or "expired" for one whose seven days
    passed. `email`: sent by email to `invited_email`, with or without an account.
    """
    id: int
    kind: Literal["account", "link", "email"]
    roles: list[RoleCode]
    invited_name: str | None
    invited_email: str | None
    created_by_name: str
    created_at: datetime
    expires_at: datetime
    state: Literal["waiting", "expired"]


class InvitationLinkOut(Model):
    """A link just made: the invitation, and its token, shown in this answer alone (only its hash is kept)."""
    invitation: InvitationOut
    token: str


class InvitationPage(Model):
    """What a link shows before it is used: the project and the roles it brings a person in with, and who asks."""
    project_name: str
    project_slug: str
    roles: list[RoleCode]
    invited_by_name: str
    expires_at: datetime


class MyInvitation(Model):
    """An invitation into the account of the person signed in, with the project it brings them to."""
    id: int
    project_slug: str
    project_name: str
    roles: list[RoleCode]
    invited_by_name: str
    created_at: datetime
    expires_at: datetime


class Joined(Model):
    """The project a person just joined, so the UI opens it."""
    project_slug: str


class OwnerGrantOut(Model):
    """An owner grant that waits for the member's answer, as the project's members see it."""
    id: int
    person_id: int
    person_name: str
    granted_by_id: int
    granted_by_name: str
    drop_mine: bool
    created_at: datetime
    expires_at: datetime


Text120 = Field(min_length=1, max_length=120)
# A project's slug as a body carries it.
SlugText = Field(min_length=config.SLUG_MIN, max_length=config.SLUG_MAX)


class ProjectCreate(Model):
    """A request to create a project."""
    slug: str = SlugText
    name: str = Text120
    description: str | None = Field(default=None, max_length=2000)
    repo_url: str | None = Field(default=None, max_length=300)


class EnvironmentIn(Model):
    """A request to add an environment or to rename one."""
    name: str = Field(max_length=60)


class EnvironmentMove(Model):
    """A request to put an environment before another; null puts it at the end."""
    before_id: int | None


class ProductLanguageIn(Model):
    """A request to add a product language or to rename one."""
    name: str = Field(max_length=40)


class ProductLanguageMove(Model):
    """A request to put a product language before another; null puts it at the end."""
    before_id: int | None


class RolesIn(Model):
    """The roles a member is to hold: the whole set, not a change to it."""
    roles: list[str] = RoleList


class StateIn(Model):
    """A person's state in a project: away, or available."""
    away: bool


class LastProjectIn(Model):
    """The project a person opened, kept as the one their next sign-in lands on."""
    slug: str = SlugText


class OwnerGrantIn(Model):
    """A request to offer the owner role to a member; `drop_mine` makes it a transfer."""
    drop_mine: bool = False


class AddAgentIn(Model):
    """A request to add one of the human's own agents to the project, with these roles."""
    agent_id: int = Field(ge=1, le=10**9)
    roles: list[str] = RoleList
