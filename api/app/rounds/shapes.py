"""The request and response shapes of rounds and their results."""
from datetime import datetime
from typing import Literal

from pydantic import Field

from app.checks.shapes import Crumb
from app.infrastructure.permissions import ROUND_ACTIONS
from app.infrastructure.shapes import Model
from app.projects.shapes import BallOut, Ref


# A round's own action by its row in the permissions table: what a round says the person who asks may take.
RoundActionName = Literal[ROUND_ACTIONS]


class Counts(Model):
    """The result counters of a group of checks in a round."""
    total: int = 0
    tested: int = 0
    passed: int = 0
    failed: int = 0
    noted: int = 0
    na: int = 0
    unclear: int = 0
    blocked: int = 0
    partial: int = 0
    open_tickets: int = 0
    last_tested_at: datetime | None = None


class SectionHolder(Model):
    """Who holds how many checks of a section or branch, or of the round.

    A person (`person_id`, `name`), or the pool (both null).
    """
    person_id: int | None
    name: str | None
    count: int


class RoundOut(Model):
    """A round with its counters.

    `title` is what the round is called wherever it is listed: its name, or what it checks (`rounds.round_title`).
    `product_languages` are the round's languages, in the languages' order. `started_by` is the starter's
    display name. `allowed_actions` are the round's actions the person who asks may take now (`rounds.round_actions`); a
    read that draws no round button (the release page, the round report) sends none. `held` is who holds how many checks
    of a running round, the pool last; empty for a closed round and for a read that draws no holders.
    """
    id: int
    number: int
    name: str | None
    title: str
    status: str
    build: str | None
    release: Ref | None
    environment: Ref | None
    product_languages: list[Ref] = []
    scope: Literal["tree", "nodes", "list"]
    # The sections and branches, or the checks, the scope picked: what "the same round on a new build" starts with.
    scope_node_ids: list[int] = []
    scope_check_codes: list[str] = []
    note: str | None
    started_by: str
    started_at: datetime
    closed_at: datetime | None
    counts: Counts
    partial_codes: list[str] = []
    allowed_actions: list[RoundActionName] = []
    held: list[SectionHolder] = []


class RoundBrief(Model):
    """A round as a link shows it: its number, its title, its build and its environment."""
    id: int
    number: int
    title: str
    build: str | None
    environment: str | None


class RoundMenuRow(Model):
    """A round as the bar's rounds' menu lists it: its number, environment, build, release and how far it came.

    New-ui 01.
    """
    id: int
    number: int
    title: str
    environment: str | None
    build: str | None
    release: Ref | None
    status: Literal["running", "closed"]
    counts: Counts
    # Who started it: the sections' page lists the running rounds from the menu.
    started_by: str


class RoundMenu(Model):
    """The bar's rounds' menu: every running round, and the last closed round of the release in view.

    With no release in view, the last closed of the rounds with none; with no round in view, of the whole project.
    """
    running: list[RoundMenuRow]
    last_closed: RoundMenuRow | None


class RoundScopeIn(Model):
    """What a round checks: the whole tree, sections and branches, or a hand-picked list of checks."""
    kind: Literal["tree", "nodes", "list"] = "tree"
    node_ids: list[int] = Field(default_factory=list, max_length=200)
    check_codes: list[str] = Field(default_factory=list, max_length=2000)


class RoundCreate(Model):
    """A request to start rounds: one for each environment given, or one with none."""
    name: str | None = Field(default=None, max_length=80)
    build: str | None = Field(default=None, max_length=40)
    note: str | None = Field(default=None, max_length=2000)
    release_id: int | None = None
    environment_ids: list[int] = Field(default_factory=list, max_length=20)
    scope: RoundScopeIn = Field(default_factory=RoundScopeIn)


class PartIn(Model):
    """A place of a running round: a section or branch (`node_id`), one check (`check_code`), or neither for the whole round.

    Or several checks picked one by one (`check_codes`), each moved alone.
    """
    node_id: int | None = None
    check_code: str | None = None
    check_codes: list[str] = Field(default_factory=list, max_length=200)


class PartAssign(PartIn):
    """A place of a running round, and the tester it is assigned to."""
    person_id: int


class PartGiveBack(PartIn):
    """A place of one's queue given back to the round's pool, and why."""
    reason: str = Field(max_length=2000)


class CheckAt(Model):
    """A check a dialog lists: its code, and the branch it sits in (its section's title for a check on the section)."""
    code: str
    branch: str


class SectionRow(Model):
    """A section (depth 0) or branch (depth 1) of a running round: its checks, what is left, and who holds them.

    `left` is how many wait for a result. `pool` is how many of them wait in the pool and `mine` in the asking person's
    queue; the take and give back forms read the checks themselves (`GET …/sections/{node_id}/checks`).
    """
    node: Crumb
    depth: int
    checks: int
    left: int
    holders: list[SectionHolder]
    pool: int
    mine: int


class RoundSections(Model):
    """The page "Round's sections": the round, its starter, who holds how much of it, and its sections and branches."""
    round: RoundBrief
    started_by_id: int
    started_by: str
    holders: list[SectionHolder]
    rows: list[SectionRow]
    allowed_actions: list[RoundActionName]


class RoundUpdate(Model):
    """A request to correct a running round: its release (none for no release), its name and its build, each as the form holds it.

    All three are sent: a field left out is no "keep it", so none is wiped by a request that forgot it.
    """
    release_id: int | None
    name: str | None = Field(max_length=80)
    build: str | None = Field(max_length=40)


class RoundReleaseIn(Model):
    """A request to correct a running round's release, or to take it out of any."""
    release_id: int | None


class RoundLanguageIn(Model):
    """A request to add a product language to a running round."""
    product_language_id: int


class RoundLanguagePreview(Model):
    """A running round's counts now and with a product language added: the question before adding it."""
    before: Counts
    after: Counts


class RoundsPage(Model):
    """A page of rounds, newest first: the rounds, how many the list holds in all, and where the page began.

    The releases page's "Show more" and a released release opened read it, and so does the agent's `rounds`, which
    carries the running rounds beside the page of closed ones.
    """
    rounds: list[RoundOut]
    total: int
    offset: int


class NextTarget(Model):
    """Where "save and next" goes: an unchecked check in the current round.

    It is in the same branch (same_node), or in another branch under the same parent, and then the button says by name
    that it moves to another branch. No target means "save and exit".
    """
    code: str
    node_id: int
    node_title: str
    same_node: bool


class StepResultIn(Model):
    """A step's result in a scenario, in a request.

    A step that failed or got a note, and that no open ticket covers, opens a ticket of its own: it names that
    ticket's severity, and a step with a note its kind, unless it joins an earlier step's ticket (`with_step`), whose
    kind and severity it takes. "fail" always opens a bug.
    """
    step_no: int = Field(ge=1, le=50)
    result: str = Field(max_length=20)
    note: str | None = Field(default=None, max_length=4000)
    ticket_kind: Literal["bug", "enhancement"] | None = None
    severity: str | None = Field(default=None, max_length=20)
    # The earlier bad step of this save whose ticket this step joins, one cause for both; none opens its own.
    with_step: int | None = Field(default=None, ge=1, le=50)


class RecordedResult(Model):
    """A check's result with no images: what an agent records through MCP; `ResultIn` adds the images."""
    result: str = Field(max_length=20)
    severity: str | None = Field(default=None, max_length=20)
    # The kind of ticket a "note" opens (required when it opens a new ticket): a bug or an enhancement, never a feature, which
    # comes from no check. "fail" always opens a bug. On a scenario with a bad step, each step names its own
    # (StepResultIn).
    ticket_kind: Literal["bug", "enhancement"] | None = None
    note: str | None = Field(default=None, max_length=4000)
    steps: list[StepResultIn] = Field(default_factory=list, max_length=50)
    # With "blocked": the code of the open ticket that stops the check.
    blocked_by: str | None = Field(default=None, max_length=20)
    # The product language this result is for: required when the check takes languages in the round, never given when it takes none.
    product_language_id: int | None = None


class ResultIn(RecordedResult):
    """A request to save a check's result in the current round."""
    attachment_ids: list[int] = Field(default_factory=list, max_length=20)


class UnclearCheck(Model):
    """A check a person called "unclear" on its current text: the /qa-triage queue for rewriting.

    rewritten_before means the current text is already a rewrite, by another person than the one who asks, so this
    is the second time and that person is asked instead of rewriting. `round_number` is the running round of the newest
    question; `ball` is whose turn it is: the owners, that round's starter and the writer of the current text.
    """
    code: str
    element: str
    question: str
    version: int
    round_number: int
    ball: BallOut
    rewritten_before: bool
    crumbs: list[Crumb]


class PrerequisiteTick(Model):
    """A request to tick or untick a prerequisite in the current round."""
    ticked: bool
