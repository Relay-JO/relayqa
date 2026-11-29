"""The request and response shapes of the reports and their files."""
from datetime import date, datetime
from enum import IntEnum
from typing import Literal

from app.infrastructure.shapes import Model, PersonKind, RoleCode
from app.projects.shapes import Ref
from app.releases.shapes import Stamp
from app.rounds.shapes import RoundBrief, RoundOut
from app.tickets.shapes import SeverityCode, StabilityPattern, TicketBrief, TicketKindCode, TicketStatusCode
from app.views.shapes import ChangeReasonCode, CompareRow, ResultCode


class ReportRounds(IntEnum):
    """How many of the newest closed rounds a report shows; 8 by default.

    An enum, not `Literal[8, 16, 24]`: a query's value is text, and a literal of numbers refuses "8".
    """
    EIGHT = 8
    SIXTEEN = 16
    TWENTY_FOUR = 24


class ReportDays(IntEnum):
    """How many of the last days a report reads; 90 by default. An enum, as `ReportRounds` is."""
    THIRTY = 30
    NINETY = 90
    HALF_YEAR = 180
    YEAR = 365


class ReportRow(Model):
    """A check in a round report: its latest result there, who recorded it, and its tickets."""
    code: str
    element: str
    result: ResultCode
    severity: SeverityCode | None
    note: str | None
    blocked_by: str | None
    block_lifted: bool
    product_language: str | None  # the language the row is for; None with none
    tested: Stamp
    tickets: list[TicketBrief]


class TesterCount(Model):
    """A person who recorded results in a round, with how many of the round's latest results are theirs.

    `agent` marks an agent, and `owner` names its owner, whose row the report lists right above it.
    """
    name: str
    results: int
    agent: bool = False
    owner: str | None = None


class PartialRow(Model):
    """A partial check in a round report: its current text and how far its steps got (the languages left are apart)."""
    code: str
    element: str
    steps_total: int
    steps_recorded: int


class RoundReport(Model):
    """What a round found."""
    round: RoundOut
    previous: RoundBrief | None  # the round before it on the same environment, the base of fixed and regressions
    failed: list[ReportRow]  # "fail" and "note", in check order
    blocked: list[ReportRow]
    opened_tickets: list[TicketBrief]  # opened by any result of the round, earlier ones included
    fixed: list[CompareRow]
    regressions: list[CompareRow]
    partial: list[PartialRow]  # in check order
    languages_left: dict[str, list[str]]  # for a partial check, the product languages it still waits for
    testers: list[TesterCount]  # each person who recorded a result, with how many latest results are theirs


class ReportChoices(Model):
    """What a report's filters offer."""
    releases: list[Ref]
    environments: list[Ref]


class QualityRound(Model):
    """One closed round in the project and its quality."""
    id: int
    number: int
    release: str | None
    environment: str | None
    build: str | None
    passed: int
    failed: int
    noted: int
    blocked: int
    not_checked: int
    pass_rate: int | None
    opened_tickets: int
    regressions: int
    days: int


class QualityRegression(Model):
    """A check that regressed in the last round."""
    code: str
    element: str
    section: str | None
    round_number: int
    environment: str | None


class FoundAfterRelease(Model):
    """A bug that reached people (glossary § Found after release). `days_after` counts from the release's release."""
    code: str
    kind: TicketKindCode
    title: str
    section: str | None
    release: str
    days_after: int
    approximate: bool


class QualityReport(Model):
    """The project and its quality: the rounds oldest first, the last one's regressions, and what reached people.

    The two lists hold their first 50; the last round's `regressions` is its list's total, and `found_after_release_total`
    and `found_after_release_approximate` count the whole of the other.
    """
    choices: ReportChoices
    rounds: list[QualityRound]
    regressions: list[QualityRegression]
    found_after_release: list[FoundAfterRelease]
    found_after_release_total: int
    found_after_release_approximate: int


class FlowWeek(Model):
    """One week of the tickets' flow, by the date it starts."""
    start: date
    opened: int
    closed: int
    came_back_percent: int | None


class FlowStatus(Model):
    """One open status: how many tickets are in it now, and its share of a ticket's time."""
    status: TicketStatusCode
    open_now: int
    share_percent: int


class FlowSeverity(Model):
    """How long a ticket of this severity stayed open, in days."""
    severity: SeverityCode
    median_days: float
    p90_days: float


class FlowOldest(Model):
    """An open ticket, by its age."""
    code: str
    kind: TicketKindCode
    title: str
    status: TicketStatusCode
    severity: SeverityCode | None
    age_days: int


class FlowReport(Model):
    """The tickets' flow."""
    choices: ReportChoices
    closed_count: int
    came_back: int
    judged: int
    came_back_percent: int | None  # of the verdicts given in the period; none with none
    weeks: list[FlowWeek]
    statuses: list[FlowStatus]
    severities: list[FlowSeverity]
    oldest: list[FlowOldest]


class StabilityStrip(Model):
    """One environment's last 5 results of a check, oldest first; None for a round with no result."""
    environment: str | None
    cells: list[ResultCode | None]


class StabilityCheck(Model):
    """A check whose results do not settle, under its gravest pattern."""
    code: str
    element: str
    pattern: StabilityPattern
    strips: list[StabilityStrip]


class UpkeepCheck(Model):
    """A check whose text changed: how many versions it has, and the reason given most often."""
    code: str
    element: str
    versions: int
    reason: ChangeReasonCode | None


class UntakenCheck(Model):
    """An active check with no result in the last 120 days."""
    code: str
    element: str
    last_tested_at: datetime | None


class StabilityReport(Model):
    """The checks' stability."""
    choices: ReportChoices
    enough: bool
    closed_rounds: int
    # How many live checks show each pattern; `total` is the checks under the pattern asked, or all of them, and
    # `checks` the page of those asked by `offset` and `limit`.
    counts: dict[StabilityPattern, int]
    total: int
    checks: list[StabilityCheck]
    upkeep: list[UpkeepCheck]
    untaken: list[UntakenCheck]
    untaken_total: int


class HotSection(Model):
    """One section's measures in hot spots. `branch` is the branch with the most failures, None for none."""
    id: int
    title: str
    checks: int
    tickets: int
    failures: int
    swings: int
    outside: int
    heat: int
    branch: str | None


class HotSpotsReport(Model):
    """Hot spots: every active section, the hottest first."""
    choices: ReportChoices
    sections: list[HotSection]


class TeamCard(Model):
    """One member's numbers in the period. The percents are None with nothing judged."""
    id: int
    name: str
    kind: PersonKind
    owner: str | None
    roles: list[RoleCode]
    results: int
    opened: int
    retests: int
    fixes: int
    back_percent: int | None
    first_time_right_percent: int | None
    unclear_checks: int


class TeamReport(Model):
    """The team: each member, every agent after its owner."""
    cards: list[TeamCard]


class FixesMonth(Model):
    """One month of a person's fixes, and of their agents'."""
    month: date
    mine: int
    agents: int


class MyPerformance(Model):
    """A member's own numbers, their agents', and their fixes each month."""
    cards: list[TeamCard]
    months: list[FixesMonth]


# A report by its address's name: the six reports a file is made of.
ReportName = Literal["quality", "flow", "stability", "hot-spots", "team", "my-performance"]


class ReportFile(Model):
    """A report as an Excel file: its name to save it under, and its bytes."""
    name: str
    content: bytes
