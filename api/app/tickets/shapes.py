"""The request and response shapes of tickets, their board and their stability patterns."""
from datetime import date, datetime
from typing import Literal

from pydantic import Field, create_model

from app.checks.shapes import Crumb
from app.infrastructure import catalog
from app.infrastructure.shapes import AttachmentOut, Model, PersonKind, codes_of
from app.projects.shapes import BallOut, Ref
from app.releases.shapes import Stamp
from app.rounds.shapes import RoundBrief
from app.tickets.transitions import TICKET_ACTIONS, TICKET_EVENT_TYPES, TRANSITIONS, TicketField, Transition

# The closed lists tickets' answers carry, each built from its catalog table.
TicketKindCode = Literal[codes_of(catalog.TICKET_KINDS)]
# The kind that asks for the tickets of every kind in one read, beside the kinds a ticket has.
ALL_KINDS = "all"
TicketKindFilter = Literal[(*codes_of(catalog.TICKET_KINDS), ALL_KINDS)]
TicketStatusCode = Literal[codes_of(catalog.TICKET_STATUSES)]
PriorityCode = Literal[codes_of(catalog.PRIORITIES)]
SeverityCode = Literal[codes_of(catalog.SEVERITIES)]
CloseReasonCode = Literal[codes_of(catalog.CLOSE_REASONS)]
TicketActionName = Literal[TICKET_ACTIONS]
TicketEventCode = Literal[TICKET_EVENT_TYPES]


def _wire_field(spec: TicketField) -> tuple:
    """Return one ticket field as the wire takes it: one of its choices, or a text or a list within its limits."""
    if spec.choices:
        return Literal[spec.choices], ...
    if spec.person:
        return int | None, None
    if spec.release:
        return int | None, None
    if spec.day:
        return date | None, None
    if spec.many:
        return list[int], Field(default_factory=list, max_length=spec.max_length)
    if spec.required:
        return str, Field(min_length=spec.min_length, max_length=spec.max_length)
    return str | None, Field(default=None, max_length=spec.max_length)


def _fields_carried(rows: list[Transition]) -> dict[str, TicketField]:
    """Return every field the rows carry, by name, in the order they first appear.

    Raises:
        ValueError: when two rows declare one field's name differently, so the shape would have to choose.
    """
    fields: dict[str, TicketField] = {}
    for row in rows:
        for spec in (s for s in row.carries if s.wire):
            if fields.setdefault(spec.name, spec) != spec:
                raise ValueError(f"two rows of the lifecycle table declare the field {spec.name} differently")
    return fields


def ticket_action_shape(table: dict[str, Transition]) -> type[Model]:
    """Return the wire shape of a ticket action, built from a lifecycle table: its name and every field a wire row carries.

    The shape is never written by hand, so a row that carries a new field puts it on the wire.
    """
    wire = {name: row for name, row in table.items() if row.wire}
    fields = {name: _wire_field(spec) for name, spec in _fields_carried(list(wire.values())).items()}
    return create_model("TicketAction", __base__=Model, __module__=__name__,
                        __doc__="An action on a ticket: it moves the status or adds to the timeline.",
                        action=(Literal[tuple(wire)], ...), **fields)


# Where a new ticket goes: the tickets command resolves these, and the lifecycle never reads them.
_PLACEMENT = {
    "node_id": (int | None, None),
    "check_code": (str | None, Field(default=None, max_length=20)),
    "parent_code": (str | None, Field(default=None, max_length=20)),
}


class FixerDoesNotJudge(Model):
    """A request to turn the fixer-does-not-judge setting on or off for the project."""
    on: bool


class FixerDoesNotJudgeOut(Model):
    """What turning the fixer-does-not-judge setting on or off did: how many waiting retests moved to the owners."""
    retests_moved: int


class TicketBrief(Model):
    """A short ticket, shown on a check, in the origin chain, and in what came from it."""
    code: str
    kind: TicketKindCode
    title: str
    status: TicketStatusCode
    priority: PriorityCode | None
    severity: SeverityCode | None
    close_reason: CloseReasonCode | None
    parent_code: str | None
    step_no: int | None = None
    joined_steps: list[int] = []


class TicketOfCheck(TicketBrief):
    """Another ticket of the same check, found in a round of the same environment and release, with that round."""
    round_number: int


StabilityPattern = Literal["fix_did_not_hold", "broke_after_stable", "chronic_failure", "swing",
                           "differs_by_environment", "conflict_in_round", "unclear_again"]


class HeldBy(Model):
    """Who holds a ticket, as the tickets table's "Held by" shows it.

    A person, with whether they are the person who asks and whether they are away; or, while no one holds it, its pool's
    owner (`pool_of`).
    """
    name: str | None = None
    you: bool = False
    away: bool = False
    pool_of: str | None = None


class TicketRow(Model):
    """A ticket in the tickets table. parent_kind marks a parent of another kind ("came from FEA-001").

    `held_by` is who holds it now.
    """
    id: int
    code: str
    kind: TicketKindCode
    title: str
    parent_code: str | None
    parent_kind: TicketKindCode | None
    depth: int
    check_code: str | None
    crumbs: list[Crumb]
    priority: PriorityCode | None
    severity: SeverityCode | None
    status: TicketStatusCode
    held_by: HeldBy | None = None
    close_reason: CloseReasonCode | None
    resolution: str | None
    reopen_count: int
    stale_days: int | None
    created_at: datetime
    created_by: str


class KindCount(Model):
    """A kind tab's counter: its open tickets, and the urgent ones among them."""
    open: int = 0
    urgent: int = 0


class ClosedCount(Model):
    """How many closed tickets of one kind, priority and severity a section's or branch's page holds.

    The page's read sends no closed ticket; these let a kind's tab count its "Closed" and "All" chips under any filter.
    """
    kind: TicketKindCode
    priority: PriorityCode | None
    severity: SeverityCode | None
    n: int


class PlaceClosedTickets(Model):
    """A page of a section's or branch's closed tickets of one kind, newest closed first.

    `next_before_id` asks for the page after it.
    """
    rows: list[TicketRow]
    next_before_id: int | None


class NewTicketAt(Model):
    """Where a "note" opens a new ticket in one product language of a check: the server's rule as a table (`opens_new_ticket`).

    `without_step` is a note with no bad step (a field check, or a scenario whose steps are all "pass" or "not
    applicable"); `steps` are the step numbers whose bad result opens one. The check page asks for the ticket's kind by
    it, so the page holds no copy of the rule.
    """
    product_language_id: int | None  # None for a check with one result and no language
    without_step: bool
    steps: list[int]


# A request to open a ticket: the fields the lifecycle's "open" row carries, and where the ticket goes.
TicketCreate = create_model(
    "TicketCreate", __base__=Model, __module__=__name__,
    __doc__="A request to open a ticket by hand, from the owner or the developer.\n\n"
            "The kind is required and never changes after, and the section is required unless the ticket comes from a check "
            "(then its\nsection is the check's section). Every kind carries a severity, and the priority is born from it.",
    **{spec.name: _wire_field(spec) for spec in TRANSITIONS["open"].carries if spec.wire}, **_PLACEMENT)


TicketAction = ticket_action_shape(TRANSITIONS)


class TimelineEventOut(Model):
    """An event in the timeline.

    `build` is the build a retest verdict was given on; none for every other event.
    """
    id: int
    event_type: TicketEventCode
    done_by_name: str
    done_by_key: str
    done_by_kind: PersonKind
    from_status: TicketStatusCode | None
    to_status: TicketStatusCode | None
    body: str | None
    round_number: int | None
    build: str | None = None
    created_at: datetime
    attachments: list[AttachmentOut]


class LaneTicket(Model):
    """A ticket as a chip of the strip: its code, its title, and whether it is in the person's My tasks."""
    code: str
    title: str
    mine: bool = False


class Lane(Model):
    """A lane of the board, as the open ticket's strip draws it: a status and its tickets in the board's order."""
    status: TicketStatusCode
    tickets: list[LaneTicket]


class ReleaseChoice(Model):
    """A release a deferral may name as its return point: an open one of the ticket's project."""
    id: int
    name: str


class PauseOut(Model):
    """A ticket's pause: when, by whom (an agent's own name, `by_kind` "agent"), why, and where it reached."""
    at: datetime
    by: str
    by_kind: PersonKind
    reason: str
    reached: str


class TicketDetail(Model):
    """The ticket page in one call.

    It carries the origin chain (ancestors from the top ancestor down to the direct parent), what came from the ticket of
    every kind, and the actions the person asking may take now, computed by the server and not the UI.
    """
    id: int
    code: str
    kind: TicketKindCode
    title: str
    steps_to_reproduce: str | None
    status: TicketStatusCode
    priority: PriorityCode | None
    severity: SeverityCode | None
    commit_ref: str | None
    retest_build: str | None = None  # the build the retest verdict's form is filled in with, while the ticket awaits its retest; none with no round
    close_reason: CloseReasonCode | None
    resolution: str | None
    duplicate_of: TicketBrief | None
    duplicates: list[TicketBrief]
    ball: BallOut
    # the developer whose queue holds it; none while it waits in its pool
    assignee_id: int | None = None
    # whom an owner assigned its question or retest to; none for its pool's owner
    answer_assignee_id: int | None = None
    # who may not be assigned this retest; none with the setting off or no retest
    barred_from_judging: int | None = None
    # the close reasons this person may not pick on this ticket; empty for all but who the setting bars
    close_reasons_refused: list[CloseReasonCode] = []
    # who holds the ticket's work now, as the tickets table's "Held by" names them; none for a closed or deferred ticket
    held_by: HeldBy | None = None
    # the agent's own name when an agent took the fix its holder holds; the card's "Held by" says it works on it
    taken_by: str | None = None
    # when that agent last acted on the ticket: its newest timeline event; null exactly when `taken_by` is
    taken_by_acted_at: datetime | None = None
    # The holder's pause of the ticket in progress; null when it is not paused.
    pause: PauseOut | None = None
    # The agent's own name when its work locks the person asking out of the ticket: they are its owner; else null.
    agent_at_work: str | None = None
    # A deferred ticket's return point: the release's name, or the date; both null with none or another status.
    return_release: str | None = None
    return_date: date | None = None
    # The project's open releases, newest first, that the defer form offers; empty when "defer" is not allowed.
    return_releases: list[ReleaseChoice] = []
    # the scenario step the ticket was found on (`Ticket.step_no`)
    step_no: int | None = None
    # the steps that joined it, one cause for all (`Ticket.joined_steps`)
    joined_steps: list[int] = []
    check_code: str | None
    node_id: int | None
    crumbs: list[Crumb]
    ancestors: list[TicketBrief]
    children: list[TicketBrief]
    # the other tickets of its check found in rounds of the same environment and release ("no release" counts as one),
    # oldest first; none for a ticket opened by hand
    check_tickets: list[TicketOfCheck]
    created: Stamp
    opened_round: RoundBrief | None
    # the release a bug opened by hand named as where it was found; None when it named none
    found_in_release: str | None
    events: list[TimelineEventOut]
    allowed_actions: list[TicketActionName]
    product_language: Ref | None
    # the board's lanes for the strip; the UI walks them (design-system.md § 9.3); none in an agent's read
    lanes: list[Lane] = []
    # whether the person asking follows the ticket; None when its lines reach them anyway: its opener, its holder,
    # or an agent. The page's bell shows for true and false alone.
    following: bool | None = None


class TicketOut(Model):
    """A ticket after a command changed it: what it is now, and nothing about the page. Commands answer with it."""
    code: str
    kind: TicketKindCode
    status: TicketStatusCode
    ball: BallOut
    # the developer whose queue holds it; none while it waits in its pool
    assignee_id: int | None = None
    priority: PriorityCode | None
    severity: SeverityCode | None
    close_reason: CloseReasonCode | None


class ScopeCounts(Model):
    """The open tickets of every kind in each of the tickets page's scopes: all, the person's own, and the pool."""
    all: int
    mine: int
    pool: int


class CodeCount(Model):
    """A code with a number: the oldest ticket with no activity (in days) or the most reopened ticket (in times)."""
    code: str
    n: int


class KindMonitor(Model):
    """A kind's row in the tickets monitor, with every number aggregated in SQL.

    closed maps close reason to count in the last 30 days ("unclassified" for what closed before the reasons existed),
    and fix_days is the mean days open until "fixed" in the same window.
    """
    open: int = 0
    urgent: int = 0
    stale: int = 0
    stale_oldest: CodeCount | None = None
    reopened: int = 0
    reopened_top: CodeCount | None = None
    fix_days: float | None = None
    closed: dict[str, int] = Field(default_factory=dict)


class TicketList(Model):
    """One kind's tab: its rows, each status's counter in it, and the three tab counters, in one response.

    It carries the three scopes' counters too.
    """
    rows: list[TicketRow]
    kind_counts: dict[str, KindCount]
    scope_counts: ScopeCounts
    status_counts: dict[str, int]
    open_count: int
    total: int


class TicketPool(Model):
    """The tickets no one holds and those in an away person's queue, of the three kinds, in one answer.

    The agent's triage queue: the tickets page's scope "Pool" for each kind, so no kind is forgotten.
    """
    bug: TicketList
    enhancement: TicketList
    feature: TicketList


class BoardCard(Model):
    """A ticket as a card of the board: what the card shows, and the scope it falls in."""
    code: str
    kind: TicketKindCode
    title: str
    status: TicketStatusCode
    priority: PriorityCode | None
    severity: SeverityCode | None
    close_reason: CloseReasonCode | None
    crumbs: list[Crumb]  # its section › branch
    check_code: str | None  # none: written by hand ("manual")
    parent_code: str | None
    reopen_count: int
    held_by: HeldBy | None
    created_by: str
    created_at: datetime
    closed_at: datetime | None  # when it closed, for the closed tickets' list
    paused_at: datetime | None = None  # when its holder paused it; the card draws a badge
    mine: bool  # the person's: open, in their My tasks; closed or deferred, worked on
    pool: bool  # in the triage queue; never a closed or deferred ticket


class Board(Model):
    """The tickets' board in one read.

    The open tickets, the closed of the last 30 days and the deferred, each kind's open and urgent counts, the scopes'
    counts, and the monitor.
    """
    cards: list[BoardCard]
    kind_counts: dict[str, KindCount]
    scope_counts: ScopeCounts
    monitor: dict[str, KindMonitor]


class ClosedTickets(Model):
    """A page of the closed tickets, newest first; `next_before_id` asks for the page after it."""
    cards: list[BoardCard]
    next_before_id: int | None


class TicketChange(Model):
    """A saved result's effect on the tickets: opened, closed or reopened."""
    code: str
    change: Literal["opened", "closed", "reopened"]
