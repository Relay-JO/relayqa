"""The ticket lifecycle table: from which statuses, to which status, for which kinds, and what the request must carry.

`TRANSITIONS` is the one table of what a ticket can go through, and the names read from it. `tickets/lifecycle.py` takes a
ticket through one of its rows, and `tickets/shapes.py` builds the wire shape of a ticket action from it. The table is
seeded nowhere. The statuses and the kinds its rows name are infrastructure's shared lookups (`catalog.py`).
"""
from dataclasses import dataclass

from app.infrastructure.catalog import OPEN_STATUSES, TICKET_KINDS

# The kinds that accept "deferred": a bug gets fixed, not deferred.
DEFERRABLE_KINDS = ("enhancement", "feature")
# The priority a ticket is born with, from its severity alone: set once when it opens;
# the owner changes it after, and a later change of the severity does not move it. The kind never enters it.
PRIORITY_AT_OPENING = {"blocker": "urgent", "major": "soon", "minor": "later"}

# Two statuses out of work: closed and deferred. The owner reopens from either, and can also close from deferred.
PARKED = ("closed", "deferred")
# A row's target when it returns the ticket to the status it had before it asked for information.
PREVIOUS = "previous"


@dataclass(frozen=True)
class TicketField:
    """One field a request about a ticket can carry: its name on the wire, its limit, and the ticket's column it sets.

    The wire shape of a ticket action is built from the fields its rows carry (`tickets/shapes.py`), so a field is declared
    once, here. A field one row alone carries is declared in that row; a field several rows carry is a constant below.
    A field with `wire` False is set by the row (`requires`), never sent: a ticket's priority at its opening.
    """
    name: str
    max_length: int | None = None  # the most characters of a text, or the most ids of a list
    many: bool = False  # a list of ids (the attachments), not a text
    sets: str | None = None  # the ticket's column its checked value is written to; None when the ticket keeps no copy
    required: bool = False  # the wire refuses a request without it; every other field is optional
    min_length: int | None = None  # the fewest characters of a required text
    choices: tuple[str, ...] | None = None  # the only values the wire accepts; a field with choices is required
    wire: bool = True  # False: the row sets the column itself, and no request carries the field
    person: bool = False  # a person's id, not a text: who a ticket is assigned to
    release: bool = False  # a release's id of the ticket's project, not a text: a deferral's return point
    day: bool = False  # a calendar date, not a text: a deferral's return point


# The fields several rows carry. The attachments are carried by every row a person takes: an image may go with any act.
_BODY = TicketField("body", 8000)
_COMMIT = TicketField("commit_ref", 200, sets="commit_ref")
_ATTACHMENTS = TicketField("attachment_ids", 20, many=True)
# The members a comment or a question mentions: their ids, chosen in the "@" list; "mentions" checks them. A
# question writes its mentioned to the ticket's `asked_ids` (`tickets/lifecycle.py`, _move): one field, one shape.
_MENTIONS = TicketField("mention_ids", 10, many=True)
_CLOSE_REASON = TicketField("close_reason", 20)
_RESOLUTION = TicketField("resolution", 200)
_SEVERITY = TicketField("severity", 20, sets="severity")
_PRIORITY = TicketField("priority", 20, sets="priority")
_BUILD = TicketField("build", 40)  # the build a retest verdict was given on; required by the row
# A deferral's return point: a release still open, or a date; at most one. The row's "a_return_point" checks
# them and learns both, a null for the one not named, so a new deferral replaces the old point.
_RETURN_RELEASE = TicketField("return_release_id", sets="return_release_id", release=True)
_RETURN_DATE = TicketField("return_date", sets="return_date", day=True)
_ASSIGNEE = TicketField("assignee_id", person=True)
_REACHED = TicketField("reached", 2000, sets="pause_reached")  # where the holder reached when they paused
# The statuses a ticket's fix is worked in: assigning, taking and giving back the fix happen there.
_FIX = ("new", "in_progress", "reopened")


@dataclass(frozen=True)
class Transition:
    """One row of the lifecycle: a way a ticket's status or timeline changes.

    `command` names the row of the permissions table that says who may take it. `to_status` None means the status stays
    (the row only adds to the timeline); `kinds` and `from_statuses` None mean all. `requires` names what the request
    must carry (see `tickets/lifecycle.py`, _REQUIREMENTS). A row with `wire` True is an action the UI and the agent can
    ask for by its name, a row without it is taken by the server alone. `carries` is every field the row reads from a
    request; a field it does not carry is ignored. `event_text` names what the row writes as its event's text (see
    `tickets/lifecycle.py`, _EVENT_TEXTS). `supplies` are values the row gives itself, by field name, as if the
    request carried them. `holder` is what the row does to the ticket's holder: "done_by" puts it in the queue of whoever
    takes the row, "none" empties it, "last_ready" gives it to the last developer who marked it ready, "named"
    puts it in the queue of the person the request names: the fix's holder while the ticket is new, in progress or
    reopened, else its question's or its retest's; "leaver_fix" and "leaver_answer" empty the fix's holder, or the question's or the
    retest's, when it is the person who takes the row, and nothing else; None leaves it. `locks` name when the row is
    refused to a person, each by its name in `LOCKS` (answered by `tickets/lifecycle.py`, _LOCKS). `paused` True takes
    the row only on a paused ticket, False only on one that is not. `line` names the bell's line the row owes after its
    event (see `tickets/lifecycle.py`, _LINES), None for none. `work` True makes the row an act of the work:
    an away person who takes it is back. A comment, an information request, the priority and the severity are not.
    """
    event: str
    command: str
    from_statuses: tuple[str, ...] | None
    to_status: str | None
    kinds: tuple[str, ...] | None = None
    requires: tuple[str, ...] = ()
    wire: bool = True
    opens: bool = False
    carries: tuple[TicketField, ...] = ()
    event_text: str = "body"
    supplies: tuple[tuple[str, str], ...] = ()
    holder: str | None = None
    locks: tuple[str, ...] = ()
    paused: bool | None = None
    line: str | None = None
    work: bool = False


# The locks a row may name, in the order a row's refusals are met: "holder" refuses a person when
# another available person holds the ticket; "holder_in_progress" does so only while the ticket is in progress; and
# "agent_at_work" refuses a person while an active agent works on the ticket, its owner included, until they pause it.
# "holder_at_work" refuses the holder of a ticket in progress that is not paused; "started" refuses a start on a
# ticket in progress to all but an agent whose owner holds it and that does not work on it yet.
# "not_the_fixer" refuses a verdict from who last marked the ticket ready, or that person's agent.
LOCKS = ("holder", "holder_in_progress", "agent_at_work", "holder_at_work", "started", "not_the_fixer")

# The whole lifecycle in one place. Every row that targets "closed" gets the closing checks, whatever its name. The wire
# rows are in the order the UI offers them.
TRANSITIONS: dict[str, Transition] = {
    "open": Transition("opened", "create_ticket", None, "new", wire=False, opens=True,
                       requires=("severity", "priority_from_severity", "steps_if_bug", "found_in_release"),
                       carries=(TicketField("kind", choices=tuple(code for code, *_ in TICKET_KINDS)),
                                TicketField("title", 200, required=True, min_length=1),
                                _BODY, TicketField("steps_to_reproduce", 8000, sets="steps_to_reproduce"),
                                TicketField("found_in_release_id", sets="found_in_release_id", release=True),
                                _ATTACHMENTS, _SEVERITY,
                                TicketField("priority", sets="priority", wire=False)),
                       event_text="as_sent"),
    "comment": Transition("comment", "comment", None, None, requires=("text", "mentions"),
                          carries=(_BODY, _MENTIONS, _ATTACHMENTS), line="commented"),
    "reply": Transition("reply", "comment", ("needs_info",), PREVIOUS, requires=("text", "mentions"), wire=False,
                        carries=(_BODY, _MENTIONS, _ATTACHMENTS), line="replied"),
    "request_info": Transition("request_info", "request_info", ("new", "in_progress", "reopened"), "needs_info",
                               requires=("body", "mentions"), carries=(_BODY, _MENTIONS, _ATTACHMENTS),
                               line="asked_you"),
    "assign": Transition("assigned", "assign", OPEN_STATUSES, None, requires=("an_assignee",),
                         carries=(_ASSIGNEE, _BODY, _ATTACHMENTS), event_text="assignee", holder="named",
                         locks=("holder_in_progress", "agent_at_work", "holder_at_work"), line="assigned"),
    "take": Transition("taken", "take", _FIX, None, requires=("not_the_assignee",), carries=(_BODY, _ATTACHMENTS),
                       holder="done_by", locks=("holder",), line="taken_while_away", work=True),
    # A ticket that needs information waits for the answer before it is started. An agent starts a
    # ticket in progress its owner holds to take its work over, the status kept.
    "start_fix": Transition("start_fix", "start_fix", ("new", "reopened", "in_progress"), "in_progress",
                            requires=("an_agents_text",), carries=(_BODY, _ATTACHMENTS), holder="done_by",
                            locks=("holder", "started"), paused=False, line="taken_while_away", work=True),
    "ready_for_retest": Transition("ready_for_retest", "ready_for_retest", ("in_progress",), "awaiting_retest",
                                   requires=("commit", "the_assignee", "started_by_you", "an_agents_text", "read_since",
                                             "marked_by_you"),
                                   carries=(_COMMIT, _BODY, _ATTACHMENTS, TicketField("ready_by_id", sets="ready_by_id", wire=False)),
                                   event_text="commit_and_body", holder="done_by", locks=("holder", "agent_at_work"),
                                   line="ready", work=True),
    # The holder pauses a ticket in progress with a reason and where they reached, and resumes it; the status stays.
    "pause": Transition("paused", "pause", ("in_progress",), None, requires=("body", "reached", "the_assignee"),
                        carries=(_BODY, _REACHED, _ATTACHMENTS), event_text="pause", locks=("holder",), paused=False,
                        line="paused"),
    "resume": Transition("resumed", "resume", ("in_progress",), None, requires=("the_assignee",),
                         carries=(_BODY, _ATTACHMENTS), locks=("holder",), paused=True, line="resumed"),
    "give_back": Transition("given_back", "give_back", _FIX, None, requires=("body", "the_assignee"),
                            carries=(_BODY, _ATTACHMENTS), holder="none", locks=("agent_at_work",), line="given_back",
                            work=True),
    # A member who leaves the project, is removed, or loses the role that held the work gives back what they hold, the
    # status kept: the tool takes these rows in their name, with the reason it writes; no request asks for
    # them. One row per column, so a lost role gives back only what that role held.
    "leave_fix": Transition("given_back", "give_back_on_leaving", OPEN_STATUSES, None, wire=False, carries=(_BODY,),
                            holder="leaver_fix"),
    "leave_answer": Transition("given_back", "give_back_on_leaving", OPEN_STATUSES, None, wire=False, carries=(_BODY,),
                               holder="leaver_answer"),
    "close": Transition("close", "close", OPEN_STATUSES + ("deferred",), "closed", requires=("not_a_fixers_verdict",),
                        carries=(_CLOSE_REASON, TicketField("duplicate_of", 20), _RESOLUTION, _BODY, _ATTACHMENTS),
                        event_text="closing", holder="none",
                        locks=("holder_in_progress", "agent_at_work"), line="closed"),
    "reopen": Transition("reopen", "reopen", PARKED, "reopened", requires=("body",), carries=(_BODY, _ATTACHMENTS),
                         holder="last_ready", line="back_reopened"),
    "defer": Transition("defer", "defer", tuple(s for s in OPEN_STATUSES if s != "awaiting_retest"), "deferred", DEFERRABLE_KINDS, requires=("body", "a_return_point"),
                        carries=(_BODY, _RETURN_RELEASE, _RETURN_DATE, _ATTACHMENTS), holder="none",
                        locks=("holder_in_progress", "agent_at_work")),
    "set_severity": Transition("severity_changed", "set_severity", None, None, requires=("severity",),
                               carries=(_SEVERITY, _ATTACHMENTS), event_text="before_after"),
    "set_priority": Transition("priority_changed", "set_priority", None, None, requires=("priority",),
                               carries=(_PRIORITY, _ATTACHMENTS), event_text="before_after"),
    # The retest verdict, by kind: the tester whose queue holds the retest gives it, with the build they
    # checked on; a negative verdict says why, and the ticket returns to its developer.
    "fixed": Transition("fixed", "retest_verdict", ("awaiting_retest",), "closed", ("bug",), requires=("build",),
                        carries=(_BUILD, _BODY, _ATTACHMENTS), supplies=(("close_reason", "fixed"),), holder="none",
                        locks=("holder", "not_the_fixer"), line="closed", work=True),
    "not_fixed": Transition("not_fixed", "retest_verdict", ("awaiting_retest",), "reopened", ("bug",),
                            requires=("build", "body"), carries=(_BUILD, _BODY, _ATTACHMENTS), locks=("holder", "not_the_fixer"),
                            line="back_not_fixed", work=True),
    "done": Transition("done", "retest_verdict", ("awaiting_retest",), "closed", ("enhancement", "feature"),
                       requires=("build",), carries=(_BUILD, _BODY, _ATTACHMENTS), supplies=(("close_reason", "done"),),
                       holder="none", locks=("holder", "not_the_fixer"), line="closed", work=True),
    "not_done": Transition("not_done", "retest_verdict", ("awaiting_retest",), "reopened", ("enhancement", "feature"),
                           requires=("build", "body"), carries=(_BUILD, _BODY, _ATTACHMENTS), locks=("holder", "not_the_fixer"),
                           line="back_not_done", work=True),
}

# The event a fix writes when the ticket goes back for its retest: the row's own, so no copy of its name is written by hand.
READY_EVENT = TRANSITIONS["ready_for_retest"].event

# The close reasons a retest verdict writes: read from its rows, so a close that carries one is that verdict.
VERDICT_CLOSE_REASONS = tuple(dict(row.supplies)["close_reason"] for row in TRANSITIONS.values()
                              if row.command == "retest_verdict" and row.supplies)
# The retest verdicts by what they say of the fix, read from the table's rows: a verdict that closes held, one that
# reopens came back.
VERDICTS_HELD = tuple(name for name, row in TRANSITIONS.items() if row.command == "retest_verdict" and row.to_status == "closed")
VERDICTS_BACK = tuple(name for name, row in TRANSITIONS.items() if row.command == "retest_verdict" and row.to_status == "reopened")


def verdict_action(kind: str, fixed: bool) -> str:
    """Return the name of the retest verdict's row for a ticket of this kind: the one that closes it when `fixed`, else reopens it."""
    to_status = "closed" if fixed else "reopened"
    return next(name for name, row in TRANSITIONS.items()
                if row.command == "retest_verdict" and row.to_status == to_status and kind in (row.kinds or ()))

# The actions a ticket takes over the wire, in the order the UI offers them: the table's wire rows. The schema's Literal
# and the label keys follow it.
TICKET_ACTIONS = tuple(name for name, row in TRANSITIONS.items() if row.wire)

# The event types of a ticket's timeline: each lifecycle row's own, in the table's order, then the one the tickets engine
# writes by hand when a child is opened under a ticket. `lifecycle.add_event` refuses a type that is not here, so the list
# is the whole vocabulary of the timeline, and the wire publishes it.
TICKET_EVENT_TYPES = (*dict.fromkeys(row.event for row in TRANSITIONS.values()), "child_opened")
# The timeline events that make a closed or deferred ticket the person's on the board's Mine:
# marking the fix ready, a retest verdict, closing and deferring. Opening it counts by
# `Ticket.created_by`; a comment does not count.
WORK_EVENTS = (READY_EVENT, "fixed", "not_fixed", "done", "not_done", "close", "defer")
