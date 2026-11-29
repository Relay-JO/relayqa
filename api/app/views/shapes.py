"""The request and response shapes of the read side's pages and reads: what a person or an agent opens."""
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import Field

from app.checks.shapes import (
    CheckKindCode, CheckLanguagesCode, Crumb, DraftLine, DraftNextBatch, JoinedByAct, NodeOut, PrerequisiteOut,
    SearchHit, StepIn, TaskDrafts,
)
from app.infrastructure import catalog
from app.infrastructure.permissions import CHECK_ACTIONS, MEMBER_ACTIONS, project_commands
from app.infrastructure.shapes import AttachmentOut, Model, NotificationOut, PersonKind, RoleCode, codes_of
from app.projects.memberships import ASSIGNED_WORK
from app.projects.shapes import InvitationOut, MyInvitation, OwnerGrantOut, Ref
from app.releases.shapes import Stamp, VerdictOut
from app.rounds.shapes import Counts, NextTarget, RoundBrief, RoundMenu, RoundOut, RoundsPage
from app.tickets.shapes import (
    CloseReasonCode, ClosedCount, KindCount, NewTicketAt, PriorityCode, SeverityCode, TicketBrief, TicketEventCode,
    TicketChange, TicketKindCode, TicketRow, TicketStatusCode,
)


# The closed lists the server holds, as an answer carries them: each is built from its catalog table, so the wire's
# description names every value and the UI takes its types from there. A request keeps `str` where the engine judges
# the value, so a wrong one is answered with the engine's own refusal code.
ResultCode = Literal[codes_of(catalog.RESULT_VALUES)]
CheckTypeCode = Literal[codes_of(catalog.CHECK_TYPES)]
ChangeReasonCode = Literal[codes_of(catalog.CHANGE_REASONS)]
SecurityEventCode = Literal[codes_of(catalog.SECURITY_EVENT_TYPES)]
ToneCode = Literal[catalog.TONES]

# A project command by its row in the permissions table: what the frame says a person may run. Sorted, so a row that
# moves from one file to another never changes the wire.
ProjectCommandName = Literal[tuple(sorted(project_commands()))]

# A check's action in a running round by its row in the permissions table: what a check says the person who asks may take.
CheckActionName = Literal[CHECK_ACTIONS]

# A member's row's action by its row in the permissions table: what the members page offers the person who asks.
MemberActionName = Literal[MEMBER_ACTIONS]

# The work a person can be assigned, by the keys of `memberships.ASSIGNED_WORK`: a ticket's fix, or a test.
AssignedWork = Literal[tuple(ASSIGNED_WORK)]


class PersonOut(Model):
    """A member of the project, with the roles they hold in it; an agent is named with its owner.

    `away` says the member is away in the project.
    """
    id: int
    key: str
    name: str
    kind: PersonKind
    roles: list[RoleCode]
    away: bool = False
    assignable_to: list[AssignedWork] = []


class LookupOut(Model):
    """A lookup value.

    Its code, its two names (the UI shows its language's name), its colour, and the code prefix for ticket kinds.
    """
    code: str
    label_ar: str
    label_en: str
    tone: ToneCode | None = None
    prefix: str | None = None
    kinds: list[TicketKindCode] | None = None
    rank: int | None = None
    is_open: bool | None = None


class ResultLookupOut(LookupOut):
    """A result value as a lookup, its code typed by the catalog's list, so the UI keys a table by it.

    `takes_severity`: whether the result takes a severity.
    """
    code: ResultCode
    takes_severity: bool


class SeverityLookupOut(LookupOut):
    """A severity as a lookup; `for_note`: whether a note takes it."""
    for_note: bool


class CloseReasonLookupOut(LookupOut):
    """A close reason as a lookup, its code typed by the catalog's list, so the UI keys a table by it."""
    code: CloseReasonCode


class Lookups(Model):
    """Every lookup table in one response.

    The results and the close reasons type their codes, for the UI's tables keyed by them; the other lists keep a
    plain code until a table of the UI is keyed by one.
    """
    check_types: list[LookupOut]
    results: list[ResultLookupOut]
    severities: list[SeverityLookupOut]
    ticket_statuses: list[LookupOut]
    ticket_kinds: list[LookupOut]
    priorities: list[LookupOut]
    close_reasons: list[CloseReasonLookupOut]
    change_reasons: list[LookupOut]


class BlockLifted(Model):
    """When a block lifted, and the code of the ticket whose closing lifted it."""
    at: datetime
    ticket: str


class SecurityEventOut(Model):
    """One line of the security log: what happened, to whom, who did it, and from which address.

    The event's two names are the catalog's, so the UI shows the one of its language, as for a lookup value.
    """
    id: int
    at: datetime
    event_type: SecurityEventCode
    name_ar: str
    name_en: str
    done_by: int | None
    done_by_name: str | None
    subject_id: int | None
    subject_name: str | None
    project_slug: str | None
    ip: str | None
    detail: str | None


class ProjectName(Model):
    """A project named by its slug and its name, no more."""
    slug: str
    name: str


class SecurityLogOut(Model):
    """A page of the security log, newest first, and how many events the log holds under its filters (the pager's total)."""
    events: list[SecurityEventOut]
    total: int
    # The projects the admin's log may be narrowed to; only the admin's first page carries them.
    projects: list[ProjectName] = []


class EnvironmentOut(Model):
    """An environment of the project, as the settings page lists it.

    `round_count` is how many rounds checked in it: a page offers "delete" only when it is 0, and "stop" otherwise.
    """
    id: int
    name: str
    is_active: bool
    round_count: int


class ProductLanguageOut(Model):
    """A product language of the project, as the settings page lists it.

    `in_use` says the page offers "disable", not "delete"; `check_count` is how many active checks are checked in it.
    """
    id: int
    name: str
    is_active: bool
    in_use: bool
    check_count: int


class ProjectSettings(Model):
    """What the settings page reads: the project's environments and product languages."""
    environments: list[EnvironmentOut]
    product_languages: list[ProductLanguageOut]


class ReleaseOut(Model):
    """A release of the project, as the releases page lists it; `round_count` is how many rounds belong to it.

    `verdict` is the verdict that counts: the latest, when no round of the release started after it. `created` is who
    made the release and when, and `released_by` who marked it released (the release's card says both).
    """
    id: int
    name: str
    target_date: date | None
    status: Literal["open", "released"]
    released_at: datetime | None
    released_by: str | None
    created: Stamp
    round_count: int
    verdict: VerdictOut | None


class ProjectOut(Model):
    """A project's row in the list.

    `repo_url` is the link of its code repo, null when it names none: the agent finds the code by it.
    """
    slug: str
    name: str
    description: str | None
    repo_url: str | None
    fixer_does_not_judge: bool  # Whoever last marked a ticket ready neither holds nor judges its retest
    check_count: int
    open_ticket_count: int


class PulseRelease(Model):
    """A project's nearest open release on Home: its name, its target date and the verdict that counts (design-system.md § 9.1)."""
    name: str
    target_date: date | None
    verdict: Literal["ready", "not_ready"] | None


class ProjectPulse(Model):
    """A project's pulse on "My projects".

    The person's round in view there and how far it came, and the project's open and urgent tickets.
    """
    round_number: int | None
    round_title: str | None
    tested: int
    total: int
    open_tickets: int
    urgent_tickets: int
    # The open tickets by severity, for Home's bar (design-system.md § 9.1); they sum to `open_tickets`.
    open_blocker: int = 0
    open_major: int = 0
    open_minor: int = 0
    # The project's nearest open release (design-system.md § 9.1), or none.
    release: PulseRelease | None = None


class MyProject(Model):
    """A project of the person signed in: their roles in it, and how many rows of their "My tasks" wait there."""
    slug: str
    name: str
    description: str | None
    roles: list[RoleCode]
    waiting: int
    # The person's own state in the project.
    away: bool = False
    # When the person last opened it; none for a project the person never opened.
    last_opened_at: datetime | None = None
    # The project's pulse, read by "My projects" alone: the frame's list leaves it out.
    pulse: ProjectPulse | None = None


class MyProjects(Model):
    """The projects of the person signed in, and the slug of the one they opened last, where a sign-in lands."""
    projects: list[MyProject]
    last_project: str | None
    # The invitations into the person's account that wait, which "My projects" lists after their projects.
    invitations: list[MyInvitation] = []


class CompareRow(Model):
    """A check in the comparison of two rounds: how its result moved, or "same" when it did not.

    A check with a result in one round only is "new" (in the later round alone, its `result_a` none) or "gone" (in the
    earlier round alone, its `result_b` none). `ticket` is the ticket the later round's result opened, for a regression.
    """
    code: str
    element: str
    result_a: ResultCode | None
    result_b: ResultCode | None
    change: Literal["fixed", "regression", "changed", "new", "gone", "same"]
    ticket: "TicketBrief | None" = None


class CompareOut(Model):
    """The comparison of two rounds; `same_environment` is false when they checked different environments."""
    round_a: RoundBrief
    round_b: RoundBrief
    environment_a: str | None
    environment_b: str | None
    same_environment: bool
    rows: list[CompareRow]
    rounds: list[RoundBrief]  # the two selects of the comparison's page: the newest 20 and the two compared


TaskWhy = Literal["queue", "assign", "owners"]
TaskHowCode = Literal["assigned", "taken", "pool", "away", "opened", "back", "wrote", "starter", "no_tester", "blocked"]

# The act a row asks of the person, which lane of My tasks it stands in (`my_tasks._lane`).
TaskLane = Literal["answer", "fix", "verdict", "check", "assign"]


class TaskHow(Model):
    """How a row of "My tasks" came to the person, a small line under its badge (docs/design-system.md § 9.1).

    `person` is who assigned it (`assigned`) or its away holder (`away`); `round_number` the round a `pool` or
    `starter` row names. The UI holds the words.
    """
    code: TaskHowCode
    person: str | None = None
    round_number: int | None = None


class TaskPartial(Model):
    """The first partial check of a section's row: what is left of it."""
    code: str
    languages_left: list[str]
    steps_total: int
    steps_recorded: int


class TaskSection(Model):
    """A row of the checks tab: the person's checks of one round in one section, for one reason.

    `left` of `total` wait for a result; `next_code` is the first that waits, in tree order; `continue_code` the first after
    the person's last result.
    """
    row: Literal["section"] = "section"
    round: RoundBrief
    section: Crumb
    left: int
    total: int
    next_code: str
    why: TaskWhy
    how: TaskHow | None
    # The lane of My tasks the row stands in (`my_tasks._lane`); required, never defaulted.
    lane: TaskLane
    # When the thing came to the person: the age the card shows, and the last of the lane's order.
    since: datetime | None = None
    # The person works on it now: a ticket in progress in their hands, or a section of theirs where they have a result
    # in the round.
    started: bool = False
    # How much other work waits on it: the checks blocked by this ticket in running rounds, plus one when someone waits
    # on the person's answer.
    waits_on: int = 0
    partial: TaskPartial | None = None
    # The agent's own name when an agent's act put the thing in the person's queue: the card says the agent works on it.
    taken_by: str | None = None
    # When that agent last acted on it: a ticket's newest timeline event of its, a section's newest take or result of its
    # in the round. Null exactly when `taken_by` is.
    taken_by_acted_at: datetime | None = None
    # When the person last acted on it themself: their newest result in the section in the round; null when they have
    # none. Orders My tasks' In progress.
    last_act_at: datetime | None = None
    # The check "Continue" opens: the first with no counted result after the one the person last recorded in the
    # section, else `next_code`; null when they recorded none here.
    continue_code: str | None = None


class TaskUnclear(Model):
    """A row of the checks tab: an "unclear" check returned to the person, with its question."""
    row: Literal["unclear"] = "unclear"
    round: RoundBrief
    code: str
    title: str
    question: str
    why: TaskWhy
    how: TaskHow | None
    # The lane of My tasks the row stands in (`my_tasks._lane`); required, never defaulted.
    lane: TaskLane
    # When the thing came to the person: the age the card shows, and the last of the lane's order.
    since: datetime | None = None
    # The person works on it now: a ticket in progress in their hands, or a section of theirs where they have a result
    # in the round.
    started: bool = False
    # How much other work waits on it: the checks blocked by this ticket in running rounds, plus one when someone waits
    # on the person's answer.
    waits_on: int = 0


class TaskBlocked(Model):
    """A row of the checks tab: the checks of one round and section blocked by a note, for the round's starter to decide on.

    Record again, assign, or leave them to the close. `first_code` opens the first; `note` is its
    text.
    """
    row: Literal["blocked"] = "blocked"
    round: RoundBrief
    section: Crumb
    count: int
    first_code: str
    note: str
    why: TaskWhy
    how: TaskHow | None
    # The lane of My tasks the row stands in (`my_tasks._lane`); required, never defaulted.
    lane: TaskLane
    # When the thing came to the person: the age the card shows, and the last of the lane's order.
    since: datetime | None = None
    # The person works on it now: a ticket in progress in their hands, or a section of theirs where they have a result
    # in the round.
    started: bool = False
    # How much other work waits on it: the checks blocked by this ticket in running rounds, plus one when someone waits
    # on the person's answer.
    waits_on: int = 0


class TaskTicket(Model):
    """A row of the tickets tab: a ticket whose fix or question is the person's.

    `question` is the question waiting for them (a ticket that needs information); `given_back` and `given_back_by`
    are the reason and the name of the last give back, while the ticket waits in a pool.
    """
    row: Literal["ticket"] = "ticket"
    code: str
    kind: TicketKindCode
    title: str
    status: TicketStatusCode
    priority: PriorityCode | None
    severity: SeverityCode | None = None
    question: str | None = None
    given_back: str | None = None
    given_back_by: str | None = None
    why: TaskWhy
    how: TaskHow | None
    # The lane of My tasks the row stands in (`my_tasks._lane`); required, never defaulted.
    lane: TaskLane
    # When the thing came to the person: the age the card shows, and the last of the lane's order.
    since: datetime | None = None
    # The person works on it now: a ticket in progress in their hands, or a section of theirs where they have a result
    # in the round.
    started: bool = False
    # How much other work waits on it: the checks blocked by this ticket in running rounds, plus one when someone waits
    # on the person's answer.
    waits_on: int = 0
    # The agent's own name when an agent's act put the thing in the person's queue: the card says the agent works on it.
    taken_by: str | None = None
    # When that agent last acted on it: a ticket's newest timeline event of its, a section's newest take or result of its
    # in the round. Null exactly when `taken_by` is.
    taken_by_acted_at: datetime | None = None
    # The holder's pause: when, and why; both null unless the ticket is paused. The card draws the mark and Home's
    # Stuck card says why.
    paused_at: datetime | None = None
    pause_reason: str | None = None
    # When the person last acted on it themself: their newest timeline event on it, its opening aside; null when they
    # have none.
    last_act_at: datetime | None = None


class TaskRetest(Model):
    """A row of the retests tab, the person's retest queue: where to check it and the commit to check.

    `environment` is the environment of the round it was found in, none for a ticket written directly; `check_code`
    and `step_no` the check and steps it was found on. `barred_from_judging` is who may neither hold nor judge the
    retest, whom an assign never names.
    """
    row: Literal["retest"] = "retest"
    code: str
    kind: TicketKindCode
    title: str
    environment: str | None
    check_code: str | None
    step_no: int | None
    joined_steps: list[int] = []
    commit_ref: str | None
    barred_from_judging: int | None = None
    priority: PriorityCode | None = None
    severity: SeverityCode | None = None
    why: TaskWhy
    how: TaskHow | None
    # The lane of My tasks the row stands in (`my_tasks._lane`); required, never defaulted.
    lane: TaskLane
    # When the thing came to the person: the age the card shows, and the last of the lane's order.
    since: datetime | None = None
    # The person works on it now: a ticket in progress in their hands, or a section of theirs where they have a result
    # in the round.
    started: bool = False
    # How much other work waits on it: the checks blocked by this ticket in running rounds, plus one when someone waits
    # on the person's answer.
    waits_on: int = 0
    # The agent's own name when an agent's act put the thing in the person's queue: the card says the agent works on it.
    taken_by: str | None = None


class TaskProject(Model):
    """A project of the person and what waits for them there, in the page's three tabs.

    `away` is their own state in it, and `away_since` when it began, which the away chip's card says.
    """
    slug: str
    name: str
    away: bool
    away_since: datetime | None = None
    # The person's roles in it, which decide the lanes the page always draws.
    roles: list[RoleCode]
    checks: list[Annotated[TaskSection | TaskUnclear | TaskBlocked, Field(discriminator="row")]]
    tickets: list[TaskTicket]
    retests: list[TaskRetest]
    drafts: list[TaskDrafts] = []


class MyTasks(Model):
    """Everything whose ball is the person's, across their projects.

    Each project, in slug order, those with nothing waiting included.
    """
    projects: list[TaskProject]


class AgentTasks(Model):
    """What waits for an agent at the start of its session: one line, then the rows it may act on.

    Its owner's tasks (an agent's work is its owner's), in the projects the agent is a member of, the rows its
    roles there admit, the tickets and retests in the order of the work: the priority, then the severity, then
    the oldest.
    """
    summary: str
    projects: list[TaskProject]


StuckWhy = Literal["own", "agent", "release", "date"]


class StuckRow(Model):
    """A thing of the person's stuck work on Home: which ticket, why it is stuck, and since when.

    `since` is the stall's last act (or when the thing came, with no act), or the moment the return point came.
    """
    slug: str
    code: str
    kind: TicketKindCode
    title: str
    why: StuckWhy
    since: datetime
    # The agent's own name, for "agent"; the release's name, for "release"; the date, for "date".
    agent: str | None = None
    release: str | None = None
    return_date: date | None = None
    # Why the ticket is paused, for a stall whose holder paused it; null for any other row.
    pause_reason: str | None = None


class Home(Model):
    """The page "Home": the person's projects by name, their tasks for the day's line, and their stuck work.

    What's New is the bell's, a frame read. Each project carries what waits for the person there, no pulse; the
    tasks are everything whose ball is theirs, in the lanes of "My tasks".
    """
    projects: list[MyProject]
    tasks: MyTasks
    stuck: list[StuckRow]


class TreeNode(Model):
    """A place of the project, with its whole subtree's counters in the current round."""
    id: int
    parent_id: int | None
    title: str
    icon: str | None
    code_prefix: str | None
    is_active: bool
    depth: int
    child_count: int
    counts: Counts


class PrerequisiteMark(Model):
    """A place's prerequisites as the map marks them: how many are ticked in the round, of how many."""
    ticked: int
    total: int


class PrerequisiteGroup(Model):
    """The prerequisites one place gives a node: the node's own, or an ancestor's, which it inherits.

    `place` names the place they were written on, and is null for the project's own, which reaches every section; `own` is true for the node's own group; `reaches` is how many active checks the place has under it.
    """
    place: Crumb | None
    own: bool
    reaches: int = 0
    prerequisites: list[PrerequisiteOut]


class ReleaseEnvironmentRow(Model):
    """One environment on a release's page: its latest round in the release, or None when none checked it yet."""
    environment: str | None  # None for the rounds of the release that have no environment
    latest: RoundOut | None
    rounds: int  # how many rounds of the release checked this environment
    not_checked: int | None  # its latest round's checks with no result that counts (`progress.not_checked`); None with no round


class CarriedTicket(Model):
    """An open ticket found in a released release's round, as an open release's page shows it."""
    ticket: TicketBrief
    release: str


class ReleasePage(Model):
    """A release's page.

    `verdict` counts; `dropped_verdict` is the latest one when a round started after it dropped it, and
    `dropped_by_round` is the number of the first round that did. `release_blockers` is what stops "released" now: a
    round still running, or a verdict that is not "ready".
    """
    release: ReleaseOut
    verdict: VerdictOut | None
    dropped_verdict: VerdictOut | None
    dropped_by_round: int | None
    release_blockers: list[Literal["round_running", "not_ready"]]
    environments: list[ReleaseEnvironmentRow]
    open_tickets: list[TicketBrief]
    # The open tickets of the released releases, for an open release alone.
    carried_tickets: list[CarriedTicket] = []


class Releases(Model):
    """What the releases page reads: the project's releases, open first, and the rounds the list shows open.

    `rounds`, newest first, with their counts, actions and holders: the running ones, those of the open releases, and
    the round of the card chosen. `no_release` is the first page of "No release"; its "Show more" and a released release
    opened read the next ones (`GET /releases/rounds`), and a released release carries its `round_count` alone. `newest_round_number` is the number of the project's newest round, which the next one follows.
    `release_page` is the chosen release's page, when the card chosen is a release.
    """
    releases: list[ReleaseOut]
    rounds: list[RoundOut] = []
    no_release: RoundsPage
    newest_round_number: int | None = None
    release_page: ReleasePage | None = None


class CheckRow(Model):
    """A check in the branch table: its current text and its result in the current round.

    `block_lifted` marks a check whose block lifted when its ticket closed: it has no result now, and can be checked.
    `holder_id` is who holds the check in the round (none: its pool, or no running round); `allowed_actions` are what the
    person who asks may take on it now (`rounds.parts.held_check_actions`).
    """
    id: int
    code: str
    node_id: int
    check_kind: CheckKindCode
    element: str
    check_type: CheckTypeCode
    first_action: str
    is_active: bool
    result: ResultCode | None
    severity: SeverityCode | None
    note: str | None
    blocked_by: str | None
    block_lifted: bool
    tested_at: datetime | None
    tickets: list[TicketBrief]
    awaiting_retest: bool
    text_changed: bool
    steps_total: int
    steps_recorded: int
    partial: bool
    created_at: datetime
    in_scope: bool
    languages_taken: int
    languages_recorded: int
    holder_id: int | None = None
    allowed_actions: list[CheckActionName] = []


class PlaceRow(Model):
    """A branch or sub-branch below the node of a node page, as the branches' table draws its row.

    `depth` is the place's depth in the tree (a branch 1, a sub-branch 2). `counts` are the place's own checks', not its
    subtree's: a sub-branch has a row of its own. `checks` is every check at the place, active or not. `in_scope` is how
    many the round counts there, the sum of its balances' totals. `mine` and `pool` are those the person holds and those
    the pool holds, from the same balances.
    """
    id: int
    title: str
    depth: int
    is_active: bool
    counts: Counts
    prerequisites: PrerequisiteMark | None
    checks: int = 0
    in_scope: int = 0
    mine: int = 0
    pool: int = 0


class PlaceChecks(Model):
    """A window of one place's checks on a section's or branch's page: the chip and the scope keep them, in tree order.

    `total` is how many the chip and the scope keep there; `offset` the index of the first row here.
    """
    node_id: int
    total: int
    offset: int
    rows: list[CheckRow]


class NodeDetail(JoinedByAct):
    """A section or branch page in one call.

    The node, its path, the places below it, its open and deferred tickets and its prerequisites, and no check but the open place's first
    window: `open` is the place open on arrival, none for a node with no check. `chips` is each
    result chip's count over the node and every place under it; `checks_total` every check there. `in_round`, `mine`
    and `pool` are the round's checks there, the person's and the pool's, from the balances; `held_left` those not
    finished that someone other than the person holds. `own` is the node's own place, as a child's row.
    """
    id: int
    parent_id: int | None
    title: str
    description: str | None
    icon: str | None
    code_prefix: str
    is_active: bool
    crumbs: list[Crumb]
    created: Stamp
    updated: Stamp | None
    counts: Counts
    children: list[PlaceRow]  # every place below the node, depth first
    own: PlaceRow
    open: PlaceChecks | None
    chips: dict[str, int]
    checks_total: int
    in_round: int
    mine: int
    pool: int
    held_left: int
    prerequisites: list[PrerequisiteGroup]  # the node's and those it inherits, its own group first
    tickets: list[TicketRow]
    ticket_counts: dict[str, KindCount]
    closed_counts: list[ClosedCount]  # the closed tickets, counted, not sent
    next_untested_code: str | None
    next_check_code: str


class StepOut(Model):
    """A step of a version."""
    step_no: int
    action: str
    expected: str


class CheckVersionOut(Model):
    """A version of the check's text."""
    version: int
    element: str
    check_type: CheckTypeCode
    steps: list[StepOut]
    created: Stamp
    change_reason: ChangeReasonCode | None = None
    change_note: str | None = None


class StepResultOut(Model):
    """A step's result."""
    step_no: int
    result: ResultCode
    note: str | None


class ResultOut(Model):
    """A check's result in a round."""
    round_id: int
    round_number: int
    check_version: int
    result: ResultCode
    severity: SeverityCode | None
    note: str | None
    blocked_by: str | None
    tested: Stamp
    attachments: list[AttachmentOut]
    steps: list[StepResultOut]
    product_language: Ref | None


class RoundHistoryRow(Model):
    """A row in the check's history across rounds. result is empty if the check was not checked in that round."""
    round_id: int
    round_number: int
    round_status: str
    result: ResultOut | None


class CheckHistory(Model):
    """A page of a check's history across rounds, newest first: its rows, how many rounds in all, where it began."""
    rows: list[RoundHistoryRow]
    total: int
    offset: int


class CheckLanguageResult(Model):
    """One product language of a check, with its latest result in the round in view, counted or not."""
    product_language: Ref
    result: ResultOut | None


class HeldElsewhere(Model):
    """Checks of the same branch with no result that an available colleague holds, for "save and next"'s line."""
    name: str
    codes: list[str]


class CheckDetail(JoinedByAct):
    """The full check page.

    `earlier_results` are the saves of the round in view before the latest, newest first; empty with no round in
    view. `block_lifted` says when the check's block lifted and which ticket's closing lifted it; None unless the latest save in that round is a lifted block.
    `not_in_round_languages` says the round in view runs and the check takes none of its languages: it takes no result
    there. `place_is_live` says the check's section and every branch above it are active: under a disabled one it takes
    no result (08d). `product_languages` are the languages the check takes in the round in view (with none, in a round
    started now), each with its latest result there; empty for a check with one result and no language.
    `new_ticket_at` says, for each language the check takes in the round in view (one row with no language when it takes
    none), where a "note" opens a new ticket.
    `holder_id` is who holds the check in the round in view (none: its pool); `allowed_actions` are what the person may
    do to it there (`pools.check_actions`). `held_elsewhere` are the checks of its branch that wait for a result in an
    available colleague's queue, by holder.
    """
    id: int
    code: str
    check_kind: CheckKindCode
    is_active: bool
    node_id: int
    crumbs: list[Crumb]
    current: CheckVersionOut
    versions: list[CheckVersionOut]
    created: Stamp
    position: int
    siblings_total: int
    prev_code: str | None
    next_code: str | None
    next_target: NextTarget | None
    current_result: ResultOut | None
    # the newest rounds of the project, newest first, `rounds.ROUNDS_SHOWN` of them; "Show more" reads the next
    # (`GET /checks/{code}/history`), and `history_total` is how many rounds the project has
    history: list[RoundHistoryRow]
    history_total: int
    tickets: list[TicketBrief]
    related_ticket: TicketBrief | None
    languages: CheckLanguagesCode
    product_language_ids: list[int]
    in_scope: bool | None
    not_in_round_languages: bool
    place_is_live: bool
    earlier_results: list[ResultOut]
    block_lifted: BlockLifted | None
    product_languages: list[CheckLanguageResult]
    new_ticket_at: list[NewTicketAt]
    holder_id: int | None = None
    allowed_actions: list[CheckActionName] = []
    held_elsewhere: list[HeldElsewhere] = []
    # The round in view's sections and branches, without tiles, for the strip's moves between branches; empty with
    # no round in view.
    strip: list["MapSection"] = []
    # A window of the check's branch in the scope, centred on it; None with no round in view.
    strip_line: "TilePage | None" = None
    # The round in view's counts, for the strip's end.
    round_counts: Counts | None = None
    # The prerequisites the check's place needs, its own and inherited, each with its tick in the round in view.
    prerequisites: list[PrerequisiteGroup] = []


class SearchHits(Model):
    """What the bar's search found: checks by code or text, and tickets by code or title."""
    checks: list[SearchHit]
    tickets: list[TicketBrief]


class ActivityRow(Model):
    """A row in "latest activity"."""
    kind: Literal["result", "event"]
    at: datetime
    done_by_name: str
    done_by_key: str
    done_by_kind: PersonKind
    check_code: str | None
    ticket_code: str | None
    result: ResultCode | None
    event_type: TicketEventCode | None
    body: str | None


class TileTicket(Model):
    """A ticket a check opened, as the hover card lists it."""
    code: str
    kind: TicketKindCode
    status: TicketStatusCode
    title: str
    parent_code: str | None


class MapTile(Model):
    """A check of the round's map: what its tile draws, and its title, the tile's name.

    The hover card reads the rest when it opens (`TileCardFacts`). `in_round` is false for a check out of the round's
    scope or under a disabled place: its tile is dimmed and dotted. `mine` and `pool` say it is the viewer's or no one's.
    `dot` is the tone of its open ticket's mark: "retest" while one awaits a retest, "info" while one needs info, "open"
    for any other open one.
    """
    code: str
    title: str
    result: ResultCode | None
    partial: bool
    in_round: bool
    mine: bool
    pool: bool
    dot: Literal["retest", "info", "open"] | None


class TilePage(Model):
    """A window of a place's tiles in the round in view: the place's own checks in the scope, in tree order.

    `total` is how many the scope holds there; `offset` the index of the first tile here. `before`, when the code asked
    for is a check of the place the scope leaves out: how many of the scope's checks stand before it, so its moves
    lead to the scope's checks around it.
    """
    node_id: int
    total: int
    offset: int
    before: int | None = None
    tiles: list[MapTile]


class TileCardFacts(Model):
    """What a tile's hover card shows beside the tile, read when the card opens.

    The check's type, who holds it in the round in view (`holder` is a name; none in the pool or with no round), who
    tested it and when, the counted result's note, and the tickets it opened, and the check's actions in the round in
    view the person may take now (`pools.check_actions`), which the map's menu offers.
    """
    code: str
    check_type: CheckTypeCode
    holder: str | None
    tested: Stamp | None
    note: str | None
    tickets: list[TileTicket]
    allowed_actions: list[CheckActionName] = []


class MapBranch(Model):
    """A row of the map: a branch (depth 1), a sub-branch (depth 2), or a section's own checks (`own`)."""
    id: int
    title: str
    depth: int
    own: bool
    is_active: bool
    counts: Counts
    in_round: int          # how many of its checks the round holds
    in_scope: int          # how many are in the round's scope, held or under a disabled place (08e)
    # How many of its checks the person holds, and how many wait in the round's pool, from the balances: what a
    # card counts under Mine and Pool.
    mine: int = 0
    pool: int = 0
    total: int             # how many it has
    prerequisites: PrerequisiteMark | None


class MapSection(Model):
    """A section of the map, with its rows."""
    id: int
    title: str
    is_active: bool
    counts: Counts
    branch_count: int
    open_bugs: int
    in_round: int
    in_scope: int
    mine: int = 0
    pool: int = 0
    total: int
    prerequisites: PrerequisiteMark | None
    rows: list[MapBranch]


class AttentionRow(Model):
    """A line of "Needs attention": a check blocked or unclear, or an urgent bug, with why."""
    kind: Literal["blocked", "unclear", "urgent"]
    code: str
    title: str
    result: ResultCode | None
    severity: SeverityCode | None
    priority: PriorityCode | None
    reason: str              # the block's note or ticket, the unclear question, or who holds the bug
    pooled: bool = False     # an urgent bug no one holds: `reason` names its pool's owner


class RoundPage(Model):
    """The round's page in one read.

    It holds the round in view, its counts and pass rate, the open tickets by severity, the map, what needs attention,
    its recent activity, and the viewer's next check. With no round in view `round` is null, the counts empty, and the
    map's tiles carry no result and no holder.
    """
    round: RoundOut | None
    started_by_id: int | None = None  # the round in view's starter: the map offers them no give back, as the sections page does
    counts: Counts
    pass_rate: int | None
    open_by_severity: dict[str, int]
    mine: int                # the round's checks in the viewer's queue
    pool: int                # the round's checks in no one's
    next_code: str | None
    next_node_id: int | None = None
    sections: list[MapSection]
    attention: list[AttentionRow]
    activity: list[ActivityRow]
    open: TilePage | None = None  # the card open on arrival and its first tiles: the page loads with one request


class Bootstrap(Model):
    """The page frame's shell: what stays while the person works in the project.

    The project, their roles and permissions, the people, the lookups, the environments and languages, requested when
    the project opens and again only by the writes that change it.

    `away` is the person's own state in this project; `away_since` is when the person went away here, for the
    side panel's line.
    """
    project: ProjectOut
    my_roles: list[RoleCode]
    # The project commands this person may run here (`permissions.allowed_commands`): a page draws a button only for
    # these, and the server still refuses the others.
    allowed_commands: list[ProjectCommandName]
    people: list[PersonOut]
    # whether the project has at least two human members: the fixer-does-not-judge setting shows only then
    two_people: bool
    lookups: Lookups
    away: bool = False
    away_since: datetime | None = None
    # The project's active environments and product languages, in their order: the start form, a round's language button
    # and a check's languages read them.
    environments: list[Ref]
    product_languages: list[Ref]


class FrameCounts(Model):
    """What the page frame shows that a save changes, read beside its shell and reloaded by the saves.

    What waits in each of the person's projects, the round in view with its counts and actions, the rounds' menu, the
    tree with its counts, and the open tickets.
    """
    # The person's projects with their roles, state and what waits: the bar's "where" menu and counts.
    my_projects: list[MyProject]
    # The round this person works in (`rounds.round_for`), and the bar's rounds' menu.
    round_in_view: RoundOut | None
    round_menu: RoundMenu
    tree: list[TreeNode]
    open_ticket_count: int
    # The open tickets of each kind (all three kinds present, even at zero): the counters of the side menu's tickets
    # branch.
    open_by_kind: dict[str, int]


class MemberHolds(Model):
    """What a member holds now.

    `tickets` are the codes of the open tickets they hold (a fix, a question or a retest that waits for them), and
    `checks` how many checks of the running rounds wait in their queue. The owner's "Set away" dialog lists it.
    """
    tickets: list[str] = []
    checks: int = 0


class MemberOut(Model):
    """A member of the project with their roles; an agent is named with its owner, and carries who that is.

    `email` is a human's account email (an agent has none). `last_active_at` is the last use of a human's session or of
    an agent's token, null for a person who never used one. `suspended` marks a human whose account the admin suspended.
    `away_since` is when the member went away; null while they are available. `allowed_actions` are what the
    person who asks may do about this member now, and `assignable_to` the work this member can be assigned.
    """
    id: int
    name: str
    email: str | None
    kind: PersonKind
    owner_id: int | None
    roles: list[RoleCode]
    last_active_at: datetime | None
    suspended: bool = False
    away_since: datetime | None = None
    holds: MemberHolds = MemberHolds()
    allowed_actions: list[MemberActionName] = []
    assignable_to: list[AssignedWork] = []


class Members(Model):
    """The members of a project, and the owner grants that wait for an answer."""
    members: list[MemberOut]
    owner_grants: list[OwnerGrantOut]
    # The invitations that wait, for an owner alone; empty for anyone else.
    invitations: list[InvitationOut] = []


class Notifications(Model):
    """The newest notifications of the person signed in, across all their projects, and how many are unread."""
    notifications: list[NotificationOut]
    unread: int
    # How many invitations into the person's account wait for an answer; the account's tab counts them.
    invitations_waiting: int = 0


class LibraryNode(Model):
    """A line of the library's tree: a section, a branch or a sub-branch, its checks and prerequisites' counts."""
    id: int
    parent_id: int | None
    title: str
    description: str | None
    depth: int
    code_prefix: str | None  # a section's alone; a branch and a sub-branch have none (`Node.code_prefix`)
    is_active: bool
    checks: int  # its direct checks
    prerequisites: int  # its own active prerequisites


class LibraryCheck(Model):
    """A check of the place chosen, as a line of the checks' column."""
    code: str
    element: str
    check_type: CheckTypeCode
    check_kind: CheckKindCode
    steps: int
    is_active: bool
    version: int  # the current text's, and when it was written (`written_at`): the "edited" mark says both
    written_at: datetime
    marks: list[Literal["question", "edited", "never", "disabled"]]


class PlacePanel(Model):
    """A place of the library with its prerequisites.

    The place is the project (`node` null) or a section, branch or sub-branch; the panel holds its words and counts, its
    own prerequisites and those it inherits.
    """
    node: NodeOut | None
    description: str | None
    crumbs: list[Crumb]
    checks: int
    branches: int
    groups: list[PrerequisiteGroup]


class Library(Model):
    """The library in one read.

    It holds the tree, the place chosen and its checks, the coverage of every place by type, and the chosen check's text.

    `place` is null for the project's root. `coverage` is {node id: {check type: count}} for every node's direct checks.
    `next_code` is the code a new check of the place chosen takes, peeked and not taken; none at the root.
    `panel` is the place's prerequisites panel, read only when it is asked for; `root_prerequisites` is the
    project's own active prerequisites, which the root line marks.
    """
    nodes: list[LibraryNode]
    place: int | None
    checks: list[LibraryCheck]
    coverage: dict[int, dict[str, int]]
    check: CheckDetail | None
    next_code: str | None = None
    panel: PlacePanel | None = None
    root_prerequisites: int = 0
    drafts: list[DraftLine] = []


class DraftOut(Model):
    """A waiting draft's whole text, as the owner edits it; it has no code until it is accepted."""
    id: int
    element: str
    check_type: str
    check_kind: Literal["field", "scenario"]
    steps: list[StepIn]
    languages: CheckLanguagesCode
    product_language_ids: list[int]
    related_ticket_code: str | None = None


class DraftPlaceCheck(Model):
    """An active check at the batch's place, as a line; opening it reads its steps."""
    code: str
    check_type: str
    element: str


class DraftRound(Model):
    """A running round concerning the batch's place, and who holds the place there."""
    number: int
    id: int
    scope: Literal["tree", "nodes", "list"]
    chosen: int
    joins: bool
    holder_name: str | None = None
    held_by_me: bool


class DraftReviewBatch(Model):
    """A waiting batch: its place, its writer and how many drafts it holds."""
    id: int
    place: str
    path: list[str]
    node_id: int
    project_name: str
    agent_name: str
    written_at: datetime
    left: int


class DraftReview(Model):
    """The review page's whole content, in its one read."""
    batch: DraftReviewBatch
    drafts: list[DraftOut]
    checks: list[DraftPlaceCheck]
    next_code: str
    rounds: list[DraftRound]
    next_batch: DraftNextBatch | None = None


class ResultRecorded(Model):
    """What saving a result changed: the result, and its effect on the tickets. The command answers with it."""
    result: ResultOut
    ticket_changes: list[TicketChange]


class ResultSaved(ResultRecorded):
    """The response to saving a result: the result, its effect, and the next check in the branch."""
    next_target: NextTarget | None
