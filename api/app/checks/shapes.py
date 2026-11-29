"""The requests and answers of the tree, its checks and the waiting drafts."""
from datetime import datetime
from typing import Literal

from pydantic import Field

from app.infrastructure import catalog
from app.infrastructure.shapes import Model


CheckKindCode = Literal[catalog.CHECK_KINDS]
CheckLanguagesCode = Literal["none", "all", "some"]


class Crumb(Model):
    """One link in a node's path from the section to the branch."""
    id: int
    title: str


class TaskDrafts(Model):
    """A waiting batch of the person's agent, at its place."""
    batch_id: int
    place: str
    node_id: int
    drafts: int
    agent_name: str
    written_at: datetime


class DraftNextBatch(TaskDrafts):
    """The person's next waiting batch, with the project its link needs."""
    slug: str
    project_name: str


class NodeCreate(Model):
    """A request to create a top section (no parent, with a prefix) or a branch under a parent (it inherits the prefix)."""
    parent_id: int | None = None
    title: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=4000)
    code_prefix: str | None = Field(default=None, max_length=6)
    icon: str | None = Field(default=None, max_length=40)
    position: Literal["first", "last"] | int = "last"


class NodeUpdate(Model):
    """A request to edit a node. The prefix cannot change, since the check codes are built on it."""
    title: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=4000)
    icon: str | None = Field(default=None, max_length=40)
    position: Literal["first", "last"] | int | None = None


class JoinedRound(Model):
    """A running round the act's checks joined, whoever holds them: its number and how many."""
    round: int
    checks: int


class JoinedByAct(Model):
    """What the answer of a write that can bring checks into a running round carries; a page read alone answers none."""
    joined: list[JoinedRound] = []  # every running round the act's checks joined, whoever holds them; empty when none did


class NodeOut(JoinedByAct):
    """A node after a command changed it: what it is now, and nothing about the page. Commands answer with it.

    The prefix is its section's, as on the node page: the one its checks' codes take.
    """
    id: int
    parent_id: int | None
    title: str
    is_active: bool
    code_prefix: str


class PrerequisiteIn(Model):
    """A prerequisite in a request."""
    title: str = Field(min_length=1, max_length=1000)
    location: str | None = Field(default=None, max_length=500)
    reason: str | None = Field(default=None, max_length=1000)


class PrerequisiteOut(Model):
    """A prerequisite and whether it is ticked in the current round."""
    id: int
    title: str
    location: str | None
    reason: str | None
    is_active: bool
    ticked: bool


class StepIn(Model):
    """A step in a request: what to do and what should happen."""
    action: str = Field(min_length=1, max_length=4000)
    expected: str = Field(min_length=1, max_length=4000)


class CheckCreate(Model):
    """A request to create a check. Its code is assigned automatically from the section's prefix."""
    node_id: int
    check_kind: Literal["field", "scenario"] = "field"
    check_type: str = Field(min_length=1, max_length=20)
    element: str = Field(min_length=1, max_length=160)
    steps: list[StepIn] = Field(min_length=1, max_length=50)
    related_ticket_code: str | None = Field(default=None, max_length=20)
    # Checked once with no specific language (the default), in every language of the round, or in the ones named.
    languages: CheckLanguagesCode = "none"
    product_language_ids: list[int] = Field(default_factory=list, max_length=50)


class CheckUpdate(Model):
    """A request to edit a check. Any change to its text is saved as a new version."""
    check_kind: Literal["field", "scenario"] | None = None
    check_type: str | None = Field(default=None, max_length=20)
    element: str | None = Field(default=None, min_length=1, max_length=160)
    steps: list[StepIn] | None = Field(default=None, min_length=1, max_length=50)
    related_ticket_code: str | None = Field(default=None, max_length=20)
    # Why the text changed: required when it does, ignored when the text stays as it is.
    change_reason: str | None = Field(default=None, max_length=20)
    change_note: str | None = Field(default=None, max_length=500)
    # A change of languages is not a change of the text: no new version, no reason.
    languages: CheckLanguagesCode | None = None
    product_language_ids: list[int] | None = Field(default=None, max_length=50)


class CheckOut(JoinedByAct):
    """A changed check, or a waiting draft with no code, version 0 and `draft_id`."""
    code: str | None
    draft_id: int | None = None
    node_id: int
    check_kind: CheckKindCode
    is_active: bool
    current_version: int


class SearchHit(Model):
    """A check in the search results."""
    code: str
    element: str
    first_action: str
    crumbs: list[Crumb]


class DraftLine(Model):
    """One of the agent's own waiting drafts, read at its place in the tree."""
    id: int
    batch_id: int
    element: str
    check_type: str
    check_kind: CheckKindCode
    created_at: datetime


class DraftIds(Model):
    """The waiting drafts one act answers, whole or not at all."""
    ids: list[int] = Field(min_length=1, max_length=100)


class CheckBatch(Model):
    """Many checks written in one request, whole or not at all."""
    checks: list[CheckCreate] = Field(min_length=1, max_length=100)


class DraftsAccepted(Model):
    """The checks an acceptance made, and every running round they joined."""
    checks: list[CheckOut]
    joined: list[JoinedRound]
