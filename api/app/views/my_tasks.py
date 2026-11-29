"""A person's "My tasks": everything whose ball is theirs, across their projects, each row in a lane.

A read across projects, in the session that sees every project (`app.views.commands`, `signed_in(…, across=True)`): every
query here names the person's projects. Whose turn a thing is is `pools`'; this module gathers what it answers, groups
the checks by round and section, and says why and how each row is the person's, so "My tasks" and the "My projects" count
 group by one rule (`_check_reason`), the count from the rounds' balances. The lane a row stands in is the act it asks of the person (`_lane`).
"""
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

from sqlalchemy import Integer, and_, bindparam, distinct, func, or_, select, tuple_
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Session, aliased

from app.infrastructure import catalog, permissions
from app.infrastructure.i18n import DEFAULT_LANG, LIST_SEPARATORS, count_text, text
from app.infrastructure.catalog import ROLE_CODES
from app.rounds.models import CheckState, Result, Round, RoundPart, RoundProgress
from app.tickets.models import Ticket, TimelineEvent
from app.checks.models import Check, Node
from app.projects.models import Membership, MembershipRole, Project
from app.identity.models import Person
from app.views.shapes import (
    AgentTasks, MyTasks, TaskBlocked, TaskSection, TaskHow, TaskLane, TaskPartial, TaskProject, TaskRetest, TaskTicket,
    TaskUnclear,
)
from app.rounds import holders, parts
from app.tickets.ball import FIX_STATUSES, AtWork, agents_at_work, answer_holder, barred_from_judging, tickets_waiting_for
from app.checks import drafts
from app.rounds.results import unclear_rows
from app.rounds.counted import block_waiting_for, blocked_by_a_note_in
from app.tickets.found import found_rounds
from app.checks.tree import crumbs_for_paths, is_live, path_ids
from app.identity.people import own_name
from app.rounds.progress import in_running_round, round_counts_place, tiles_of
from app.rounds.rounds import RoundDetails, round_brief, round_details, running_rounds
from app.tickets.timeline import COMING_EVENTS, events_of
from app.tickets.transitions import READY_EVENT
from app.projects.team import Ball, NO_TEAM, Team
from app.projects.team import teams as teams_of_projects

# The rank of each priority and severity, for the order of an agent's work.
_RANK = {"priorities": {code: rank for code, *_, rank in catalog.PRIORITIES},
         "severities": {code: rank for code, *_, rank in catalog.SEVERITIES}}


@dataclass
class _Found:
    """What the reads found in one project, before it is shaped."""
    checks: list = field(default_factory=list)
    tickets: list = field(default_factory=list)
    retests: list = field(default_factory=list)


def _projects(session: Session, person: Person) -> list[tuple[Project, datetime | None, list[str]]]:
    """Return the person's active projects in slug order, each with since when they are away there and their roles in it.

    One query. The roles are in the catalog's order (`ROLE_CODES`).
    """
    rows = session.execute(
        select(Project, Membership.away_since, func.array_agg(distinct(MembershipRole.role)))
        .join(Membership, Membership.project_id == Project.id)
        .join(MembershipRole, MembershipRole.membership_id == Membership.id)
        .where(Membership.person_id == person.id, Membership.removed_at.is_(None), Project.is_active.is_(True))
        .group_by(Project.id, Membership.away_since).order_by(Project.slug)).all()
    return [(p, away_since, [role for role in ROLE_CODES if role in roles]) for p, away_since, roles in rows]


def _names(session: Session, ids: set[int], lang: str) -> dict[int, str]:
    """Return {person id: own name} for the people a row names, a retired agent with its mark. One query, none for none."""
    return {p.id: own_name(p, lang) for p in session.scalars(select(Person).where(Person.id.in_(ids)))} if ids else {}


def _own_ticket_acts(session: Session, person: Person, ids: list[int]) -> dict[int, datetime]:
    """Return {ticket id: the person's newest timeline event on it}, the opening aside. One query, none for none.

    Opening a ticket is not working on it: an owner opens the tickets they then assign.
    """
    return dict(session.execute(
        select(TimelineEvent.ticket_id, func.max(TimelineEvent.created_at))
        .where(TimelineEvent.ticket_id.in_(ids), TimelineEvent.done_by == person.id,
               TimelineEvent.event_type != "opened")
        .group_by(TimelineEvent.ticket_id)).all()) if ids else {}


def _starters(session: Session, round_ids: list[int]) -> dict[int, int]:
    """Return {round id: whose round it is}: its starter, or the starter's owner for an agent. One query."""
    return dict(session.execute(
        select(Round.id, func.coalesce(Person.owner_id, Person.id)).join(Person, Person.id == Round.started_by)
        .where(Round.id.in_(round_ids))).all())


def _lane(row: Literal["section", "unclear", "blocked", "ticket", "retest"], why: str, status: str | None = None,
          waits_answer: bool = False) -> TaskLane:
    """Return the lane of My tasks a row stands in: the act it asks of the person.

    The one place the rule is written, for every row the service builds, and no row has a lane by default.

    Args:
        status: a ticket's status; none for the other rows.
        waits_answer: a ticket whose question or giving back waits for the person.
    """
    if row == "unclear":
        return "answer"
    if row == "blocked":
        return "assign"
    if row == "section":
        return "check" if why == "queue" else "assign"
    if row == "retest":
        return "verdict" if why == "queue" else "assign"
    if waits_answer or status not in FIX_STATUSES:
        return "answer"
    return "fix" if why == "queue" else "assign"


def _check_reason(ball: Ball, holder_id: int | None, act: str | None, done_by: int | None,
                  pool: tuple[int, int], person: Person) -> tuple[str, tuple | None]:
    """Return why a check is the person's, and how it came as (code, person id, round number) or None.

    `pool` is the round's starter and its number, which name a row that waits in the round's pool.
    """
    starter_id, number = pool
    if holder_id == person.id and person.id in ball.people:
        if act == "assign" and done_by != person.id:
            return "queue", ("assigned", done_by, None)
        return "queue", ("taken", None, None)
    if person.id in ball.people:  # the round's starter: its pool, or an away holder's checks
        return "assign", ("away", holder_id, None) if holder_id is not None else ("pool", None, number)
    if holder_id is not None:  # the owners': the holder is away (an away owner's own checks name no one)
        return "owners", ("away", holder_id, None) if holder_id != person.id else None
    return "owners", ("pool", None, number) if starter_id == person.id else None


@dataclass
class _Place:
    """One balance of a row of checks: a place of the row, with its holder and the first part of its class, and what waits there.

    `last_act` is the person's newest result there as (at, sort order, check id): a balance's holder's
    (`RoundProgress.last_act_at`), so a place the person does not hold carries none.
    """
    node_id: int
    holder_id: int | None
    part_id: int | None
    waiting: int
    partial: int
    last_act: tuple[datetime, int, int] | None


def _balances(*columns):
    """Return the read of a running round's balances with what names the row each stands in (`_key_of`).

    One row a place, holder and the first part of its class, never one a check.
    """
    return (select(RoundProgress.project_id, RoundProgress.round_id, Node.path, RoundProgress.holder_id, RoundPart.act,
                   RoundPart.done_by, Person.name, Person.kind, Person.retired_at, *columns)
            .join(Node, Node.id == RoundProgress.node_id)
            .outerjoin(RoundPart, RoundPart.id == RoundProgress.part_id).outerjoin(Person, Person.id == RoundPart.done_by))


def _key_of(row, person: Person, teams, rounds: dict[int, Round], starters: dict[int, int]) -> tuple | None:
    """Return the row of checks a balance stands in, as (project, round, section, why, how, taken by); None if not the person's.

    The one place a balance is grouped: "My tasks" and its count (`_check_groups`) read it.
    """
    team = teams.get(row.project_id, NO_TEAM)
    starter = starters[row.round_id]
    ball = parts.check_ball(row.holder_id, starter, team)
    if not ball.waits_for(person.id, team):
        return None
    why, how = _check_reason(ball, row.holder_id, row.act, row.done_by, (starter, rounds[row.round_id].number), person)
    taken_by = row.name if how and how[0] == "taken" and row.kind == "agent" and row.retired_at is None else None
    return row.project_id, row.round_id, path_ids(row.path)[0], why, how, taken_by


def _groups(session: Session, person: Person, rounds: dict[int, Round], teams) -> dict[tuple, dict]:
    """Return the rows of checks that wait for the person in these running rounds, by `_key_of`, from the balances.

    Each with its total, what is left, since when it came, the agent that took it and when it last acted (its take or
    its newest result there, `RoundProgress.done_by_last_act_at`), and its places in tree order with the person's last
    acts. A row with nothing left is not one. Two queries: the starters, the balances.
    """
    starters = _starters(session, list(rounds))
    groups: dict[tuple, dict] = {}
    last = aliased(Check)
    for row in session.execute(
            _balances(RoundProgress.node_id, RoundProgress.part_id, RoundProgress.acted_at, RoundProgress.since,
                      RoundProgress.total, RoundProgress.waiting, RoundProgress.partial, RoundProgress.last_act_at,
                      last.sort_order.label("last_act_sort_order"), RoundProgress.last_act_check_id,
                      RoundProgress.done_by_last_act_at)
            .join(Round, Round.id == RoundProgress.round_id)
            .outerjoin(last, last.id == RoundProgress.last_act_check_id)
            .where(RoundProgress.round_id.in_(rounds), RoundProgress.total > 0, round_counts_place("running", Node))
            # holder and part last: two rows that start at one place come in one order on every read
            .order_by(Round.project_id, Round.number, Node.path, RoundProgress.holder_id.nulls_first(),
                      RoundProgress.part_id.nulls_first())):
        key = _key_of(row, person, teams, rounds, starters)
        if key is None:
            continue
        group = groups.setdefault(key, {"path": f"/{key[2]}/", "left": 0, "total": 0, "since": None, "acted": None,
                                        "places": []})
        group["total"] += row.total
        group["left"] += row.waiting
        if row.since is not None:
            group["since"] = min(group["since"] or row.since, row.since)
        if key[5]:
            group["acted"] = max(at for at in (group["acted"], row.acted_at, row.done_by_last_act_at) if at is not None)
        mine = row.holder_id == person.id and row.last_act_at is not None
        group["places"].append(_Place(row.node_id, row.holder_id, row.part_id, row.waiting, row.partial,
                                      (row.last_act_at, row.last_act_sort_order, row.last_act_check_id) if mine else None))
    return {key: g for key, g in groups.items() if g["left"]}


def _ranks(places: list[_Place]) -> dict[int, int]:
    """Return {node id: its rank in tree order} for a row's places, which come in tree order."""
    ranks: dict[int, int] = {}
    for place in places:
        ranks.setdefault(place.node_id, len(ranks))
    return ranks


def _first_of(session: Session, rows: list[tuple], condition) -> dict[int, tuple[int, str]]:
    """Return {index: (check id, code)}: the first check in tree order meeting the condition in the places an index names.

    `rows` are (index, round, node, holder, part, rank, sort order, check id), none written as 0: at rank 0 only the
    checks after (sort order, check id) are taken, at a later rank every one. A pool's place (holder 0) takes its checks
    of every part, since its balance keeps none (`holders.held`'s `kept_part`). The places' checks are the running
    round's by the rule, joined to their state where one is stored: `condition` reads a check with no row as
    NULL. One query, none for no row: it reads the named places alone, never a row's every check.
    """
    if not rows:
        return {}
    names = ("idx", "round_id", "node_id", "holder_id", "part_id", "rank", "sort_order", "check_id")
    # one bound array a column, not the rows written into the text: a statement of the same shape is compiled once
    places = (func.unnest(*(bindparam(name, list(values), ARRAY(Integer)) for name, values in zip(names, zip(*rows))))
              .table_valued(*names).render_derived(name="places"))
    rounds = sorted({row[1] for row in rows})
    h = holders.held(rounds, sorted({row[2] for row in rows}))
    # the places' states read first, then matched to who holds each by check: joined in one step, PostgreSQL matched
    # the rule's rows to the places by holder and probed each place's states for each check (630ms against 40ms on
    # perf_p12)
    at = (select(places.c.idx, places.c.rank, places.c.holder_id, places.c.part_id, places.c.sort_order,
                 places.c.check_id.label("after_id"), places.c.round_id, Check.id.label("check_id")).select_from(places)
          .join(Round, Round.id == places.c.round_id)
          .join(Check, and_(Check.node_id == places.c.node_id, Check.is_active.is_(True),
                            in_running_round(Round.id, Round.scope)))
          # the rounds named as values: PostgreSQL then reads their few rows, not every round's (28ms of 205,000)
          .outerjoin(CheckState, and_(CheckState.round_id == places.c.round_id, CheckState.check_id == Check.id,
                                      CheckState.round_id.in_(rounds)))
          .where(condition).cte("at_places").prefix_with("MATERIALIZED"))
    return {idx: (check_id, code) for idx, check_id, code in session.execute(
        select(at.c.idx, Check.id, Check.code).select_from(at)
        .join(h, and_(h.c.round_id == at.c.round_id, h.c.check_id == at.c.check_id,
                      func.coalesce(h.c.holder_id, 0) == at.c.holder_id,
                      or_(at.c.holder_id == 0, func.coalesce(h.c.kept_part, 0) == at.c.part_id)))
        .join(Check, Check.id == at.c.check_id)
        .where(or_(at.c.rank > 0, tuple_(Check.sort_order, Check.id) > tuple_(at.c.sort_order, at.c.after_id)))
        .distinct(at.c.idx).order_by(at.c.idx, at.c.rank, Check.sort_order, Check.id))}


def _first_places(groups: list[dict], measure: str) -> list[tuple]:
    """Return `_first_of`'s rows for each row's first place in tree order where the measure (waiting, partial) is above 0."""
    out = []
    for idx, g in enumerate(groups):
        first = next((p.node_id for p in g["places"] if getattr(p, measure)), None)
        out += [(idx, g["round_id"], p.node_id, p.holder_id or 0, p.part_id or 0, 1, 0, 0)
                for p in g["places"] if p.node_id == first and getattr(p, measure)]
    return out


def _last_acts(groups: list[dict]) -> dict[int, tuple]:
    """Return {row index: the person's newest result in it, as (at, rank, sort order, check id)}, from its places' last acts.

    The later check in tree order on a tie. No query: the balances `_groups` read keep them.
    """
    last: dict[int, tuple] = {}
    for idx, g in enumerate(groups):
        acts = [(p.last_act[0], g["ranks"][p.node_id], *p.last_act[1:]) for p in g["places"] if p.last_act]
        if acts:
            last[idx] = max(acts)
    return last


def _continue_places(groups: list[dict], last: dict[int, tuple]) -> list[tuple]:
    """Return `_first_of`'s rows for each row's places from the one the person last recorded in on, in tree order."""
    out = []
    for idx, (_at, rank, sort_order, check_id) in last.items():
        g = groups[idx]
        out += [(idx, g["round_id"], p.node_id, p.holder_id or 0, p.part_id or 0, g["ranks"][p.node_id] - rank,
                 sort_order, check_id)
                for p in g["places"] if p.waiting and g["ranks"][p.node_id] >= rank]
    return out


def _checks(session: Session, person: Person, rounds: list[Round], teams, details: RoundDetails,
            lang: str) -> list[tuple[int, TaskSection]]:
    """Return (project id, row) for each round and section whose checks wait for the person, by round then the tree.

    `rounds` are the running rounds of the person's projects, `details` their names (`round_details`). Read from the
    rounds' balances, never a check at a time: the starters, the balances (with the person's and the agents' last acts),
    the crumbs, the names, the first left, the first partial and its tiles' two, the continues. None reads every check,
    and none reads a result.
    """
    if not rounds:
        return []
    by_id = {r.id: r for r in rounds}
    live = _groups(session, person, by_id, teams)
    for (_, round_id, section_id, *_), g in live.items():
        g.update(round_id=round_id, section_id=section_id, ranks=_ranks(g["places"]))
    groups = list(live.values())
    sections = crumbs_for_paths(session, [g["path"] for g in groups])
    names = _names(session, {how[1] for (_, _, _, _, how, _) in live if how and how[1] is not None}, lang)
    unfinished = func.coalesce(CheckState.finished, False).is_(False)
    nexts = _first_of(session, _first_places(groups, "waiting"), unfinished)
    partials = _first_of(session, _first_places(groups, "partial"), CheckState.partial.is_(True))
    tiles = tiles_of(session, list(by_id), [check_id for check_id, _ in partials.values()])
    last = _last_acts(groups)
    after = _first_of(session, _continue_places(groups, last), unfinished)
    out = []
    for idx, ((project_id, round_id, _, why, how, taken_by), g) in enumerate(live.items()):
        partial = partials.get(idx)
        tile = tiles.get((round_id, partial[0])) if partial else None
        next_code = nexts[idx][1]
        last_at = last[idx][0] if idx in last else None
        out.append((project_id, TaskSection(
            round=round_brief(by_id[round_id], details), section=sections[g["path"]][0], left=g["left"], total=g["total"],
            next_code=next_code, why=why,
            how=TaskHow(code=how[0], person=names.get(how[1]), round_number=how[2]) if how else None,
            lane=_lane("section", why), since=g["since"] or by_id[round_id].started_at,
            started=last_at is not None, partial=TaskPartial(
                code=partial[1], languages_left=list(tile.languages_left), steps_total=tile.steps_total,
                steps_recorded=tile.steps_recorded) if tile else None,
            taken_by=taken_by, taken_by_acted_at=g["acted"] if taken_by else None, last_act_at=last_at,
            continue_code=(after[idx][1] if idx in after else next_code) if last_at else None)))
    return out


def _fix_how(ticket: Ticket, person: Person, last: dict) -> tuple[str, tuple]:
    """Return why a ticket's fix is the person's, and how it came: theirs, or a pool owner's."""
    if ticket.assignee_id is None:
        return "assign", ("opened", None, None)
    if ticket.assignee_id != person.id:  # in an away developer's queue, and the person owns its pool
        return "assign", ("away", ticket.assignee_id, None)
    if ticket.status == "reopened":
        return "queue", ("back", None, None)
    # the newest act that gave it to them: another's assignment, or their own take or start
    gave = [(kind, last[kind]) for kind in ("assigned", "taken", "start_fix") if kind in last]
    kind, (done_by, _body, _event_id) = max(gave, key=lambda act: act[1][2], default=(None, (None, None, None)))
    if kind == "assigned" and done_by != person.id:
        return "queue", ("assigned", done_by, None)
    return "queue", ("taken", None, None)


def _ticket_how(ticket: Ticket, ball: Ball, pool_owner_id: int, person: Person, last: dict,
                team: Team) -> tuple[str, tuple | None]:
    """Return why a ticket is the person's, and how it came.

    `last` holds the ticket's last assign, take, start, give back and request events, by type:
    {type: (`done_by`, body, event id)}.
    """
    if person.id not in ball.people:  # the owners': the work's holder is away or has left, or no one holds a retest
        fix = ticket.status in FIX_STATUSES
        holder = ticket.assignee_id if fix else answer_holder(ticket, pool_owner_id, team)
        if holder is None and ticket.status == "awaiting_retest":
            return "owners", ("no_tester", None, None)
        return "owners", ("away", holder, None) if holder is not None else None
    if ticket.status in FIX_STATUSES:
        return _fix_how(ticket, person, last)
    # a question or a retest: the person answers it, as its assignee or as its pool's owner
    assigned = last.get("assigned")
    if ticket.answer_assignee_id == person.id and assigned:
        return "queue", ("assigned", assigned[0], None) if assigned[0] != person.id else ("taken", None, None)
    return "queue", ("opened", None, None) if pool_owner_id == person.id else None


def _checks_waiting_on(session: Session, ids: list[int]) -> dict[int, int]:
    """Return {ticket id: how many checks wait for it}: the blocks of running rounds that name it. One query."""
    return dict(session.execute(
        select(Ticket.id, func.count(Result.id)).select_from(Ticket).join(Result, block_waiting_for(Ticket.id))
        .where(Ticket.id.in_(ids)).group_by(Ticket.id)).all()) if ids else {}


def _came_at(t: Ticket, stamps: dict[int, dict]) -> datetime:
    """Return when a ticket came to the person: its newest hand-over, question or reopening, a retest's mark, else its opening."""
    mine = stamps.get(t.id, {})
    if t.status == "awaiting_retest":
        return mine.get(READY_EVENT, t.created_at)
    return max((mine[kind] for kind in COMING_EVENTS if kind in mine), default=t.created_at)


@dataclass(frozen=True)
class Timeline:
    """What the tickets' timeline holds for My tasks: their newest events by type, their moments, the agents at work."""
    last: dict[int, dict]
    stamps: dict[int, dict]
    at_work: dict[int, AtWork]


def _timeline(session: Session, tickets: list[Ticket]) -> Timeline:
    """Read the tickets' newest events (`events_of`) and the agents at work on them. Three queries, none for none."""
    last, stamps = events_of(session, [t.id for t in tickets])
    return Timeline(last, stamps, agents_at_work(session, {t.id: (t.status, last.get(t.id, {})) for t in tickets}))


def _tickets_and_retests(session: Session, person: Person, found: list, where: dict[int, Round], teams,
                         details: RoundDetails, timeline: Timeline, lang: str) -> tuple[list, list]:
    """Return (project id, row) for the tickets tab and for the retests tab, oldest first.

    `found` are the tickets whose ball is the person's (`tickets_waiting_for`), `where` the round each retest was found
    in (`found_rounds`), `details` the rounds' names, `timeline` their events and agents at work. Four queries.
    """
    ids = [t.id for t, _, _ in found]
    last, stamps = timeline.last, timeline.stamps
    waiting = _checks_waiting_on(session, ids)
    retests = [t for t, _, _ in found if t.status == "awaiting_retest"]
    environments = details.environment_names
    steps = dict(session.execute(select(Ticket.id, Check.code).join(Check, Check.id == Ticket.check_id)
                                 .where(Ticket.id.in_([t.id for t in retests]))).all()) if retests else {}
    whys = {t.id: _ticket_how(t, ball, owner_id, person, last.get(t.id, {}), teams.get(t.project_id, NO_TEAM))
            for t, ball, owner_id in found}
    named = {how[1] for _, how in whys.values() if how and how[1] is not None}
    named |= {e["given_back"][0] for e in last.values() if "given_back" in e}
    names = _names(session, named, lang)
    at_work = timeline.at_work
    own = _own_ticket_acts(session, person, [t.id for t, _, _ in found if t.status != "awaiting_retest"])

    def how_of(t):
        why, how = whys[t.id]
        return why, (TaskHow(code=how[0], person=names.get(how[1])) if how else None)

    tickets, retest_rows = [], []
    for t, _, _ in found:
        why, how = how_of(t)
        mine = {"since": _came_at(t, stamps), "started": t.status == "in_progress" and t.assignee_id == person.id}
        if t.status == "awaiting_retest":
            rnd = where.get(t.id)
            retest_rows.append((t.project_id, TaskRetest(
                code=t.code, kind=t.kind, title=t.title, check_code=steps.get(t.id), step_no=t.step_no, joined_steps=t.joined_steps,
                environment=environments.get(rnd.environment_id) if rnd else None, commit_ref=t.commit_ref,
                barred_from_judging=barred_from_judging(t, teams.get(t.project_id, NO_TEAM)),
                priority=t.priority, severity=t.severity, why=why, how=how, lane=_lane("retest", why), waits_on=waiting.get(t.id, 0), **mine)))
            continue
        given = last.get(t.id, {}).get("given_back") if t.assignee_id is None else None
        taken = at_work.get(t.id) if how and how.code in ("taken", "back") else None
        question = last.get(t.id, {}).get("request_info") if t.status == "needs_info" else None
        tickets.append((t.project_id, TaskTicket(
            code=t.code, kind=t.kind, title=t.title, status=t.status, priority=t.priority, severity=t.severity,
            question=question[1] if question else None, given_back=given[1] if given else None,
            given_back_by=names.get(given[0]) if given else None, why=why, how=how,
            taken_by=taken.agent.name if taken else None, taken_by_acted_at=taken.acted_at if taken else None,
            paused_at=t.paused_at, pause_reason=t.pause_reason, last_act_at=own.get(t.id),
            lane=_lane("ticket", why, t.status, waits_answer=question is not None or given is not None),
            waits_on=waiting.get(t.id, 0) + (question is not None), **mine)))
    return tickets, retest_rows


def _unclear_found(session: Session, person: Person, project_ids: list[int], teams) -> list[tuple]:
    """Return the "unclear" checks returned to the person, each with whose turn it is (`unclear_rows`). One query."""
    return [(row, ball) for row, ball in unclear_rows(session, teams, project_ids)
            if ball.waits_for(person.id, teams.get(row.project_id, NO_TEAM))]


def _unclear(person: Person, found: list[tuple], rounds: dict[int, Round],
             details: RoundDetails) -> list[tuple[int, TaskUnclear]]:
    """Return (project id, row) for each "unclear" check returned to the person, with its question.

    `found` is `_unclear_found`'s; `rounds` the running rounds by id, which hold every unclear check; no query.
    """
    out = []
    for row, ball in found:
        if person.id not in ball.people:
            why, how = "owners", None
        elif row.writer_id == person.id:
            why, how = "queue", TaskHow(code="wrote")
        else:
            why, how = "queue", TaskHow(code="starter", round_number=row.number)
        out.append((row.project_id, TaskUnclear(round=round_brief(rounds[row.round_id], details), code=row.code,
                                                title=row.element, question=row.note or "", why=why, how=how,
                                                lane=_lane("unclear", why), since=row.tested_at, waits_on=1)))
    return out


def _blocked_groups(session: Session, person: Person, project_ids: list[int], teams) -> dict[tuple, dict]:
    """Return {(round id, section id, why): its group} for the rounds and sections blocked by a note, for the person.

    When the round's turn is theirs (`parts.blocked_ball`): its starter, or the owners while the starter is not here.
    Two queries, one for no block.
    """
    running = select(Round.id).where(Round.status == "running", Round.project_id.in_(project_ids))
    rows = session.execute(
        select(Round, Check.code, Node.path, Result.note, Result.tested_at).select_from(Result)
        .join(Round, Round.id == Result.round_id).join(Check, Check.id == Result.check_id)
        .join(Node, Node.id == Check.node_id)
        .where(blocked_by_a_note_in(running), is_live())
        .order_by(Round.project_id, Round.number, Node.path, Check.sort_order, Check.id)).all()
    starters = _starters(session, list({rnd.id for rnd, *_ in rows}))
    groups: dict[tuple, dict] = {}
    for rnd, code, path, note, tested_at in rows:
        team = teams.get(rnd.project_id, NO_TEAM)
        ball = parts.blocked_ball(starters[rnd.id], team)
        if not ball.waits_for(person.id, team):
            continue
        section_id = path_ids(path)[0]
        why = "assign" if person.id in ball.people else "owners"
        group = groups.setdefault((rnd.id, section_id, why), {"round": rnd, "path": f"/{section_id}/", "count": 0,
                                                            "first": code, "note": note or "", "since": tested_at})
        group["count"] += 1
        group["since"] = min(group["since"], tested_at)
    return groups


def _blocked(session: Session, groups: dict[tuple, dict], details: RoundDetails) -> list[tuple[int, TaskBlocked]]:
    """Return (project id, row) for each of `_blocked_groups`' groups, by the rounds' names. One query, none for none."""
    if not groups:
        return []
    sections = crumbs_for_paths(session, [g["path"] for g in groups.values()])
    return [(g["round"].project_id, TaskBlocked(round=round_brief(g["round"], details), section=sections[g["path"]][0],
                                                count=g["count"], first_code=g["first"], note=g["note"], why=why,
                                                how=TaskHow(code="blocked"), lane=_lane("blocked", why),
                                                since=g["since"]))
            for (_, _, why), g in groups.items()]


def _found(session: Session, person: Person, project_ids: list[int], also: list[Ticket],
           lang: str) -> tuple[dict[int, _Found], Timeline]:
    """Return {project id: its rows} for everything whose ball is the person's in these projects, and the timeline.

    The timeline is read once for the tickets found and the tickets `also` names (`my_tasks_with_timeline`).
    """
    out = {project_id: _Found() for project_id in project_ids}
    if not project_ids:
        return out, _timeline(session, also)
    teams = teams_of_projects(session, project_ids)
    running = running_rounds(session, project_ids)
    waiting = tickets_waiting_for(session, person, teams, project_ids)
    timeline = _timeline(session, list({t.id: t for t in [*(t for t, _, _ in waiting), *also]}.values()))
    where = found_rounds(session, [t for t, _, _ in waiting if t.status == "awaiting_retest"])
    # one read of the rounds' names for every row: the running rounds, and the rounds the retests were found in
    details = round_details(session, list({r.id: r for r in [*running, *where.values()]}.values()), lang)
    blocked = _blocked_groups(session, person, project_ids, teams)
    tickets, retests = _tickets_and_retests(session, person, waiting, where, teams, details, timeline, lang)
    checks = (_checks(session, person, running, teams, details, lang)
              + _unclear(person, _unclear_found(session, person, project_ids, teams), {r.id: r for r in running}, details)
              + _blocked(session, blocked, details))
    for project_id, row in checks:
        out[project_id].checks.append(row)
    for project_id, row in tickets:
        out[project_id].tickets.append(row)
    for project_id, row in retests:
        out[project_id].retests.append(row)
    return out, timeline


def my_tasks(session: Session, person: Person, lang: str = DEFAULT_LANG) -> MyTasks:
    """Return everything whose ball is the person's, across their projects. A fixed number of queries."""
    return my_tasks_with_timeline(session, person, [], lang)[0]


def my_tasks_with_timeline(session: Session, person: Person, also: list[Ticket], lang: str) -> tuple[MyTasks, Timeline]:
    """Return My tasks, and the timeline of its tickets and of `also`, read once.

    Home hands it the person's fix queue (`stalls.fixes_held`), whose agents' stalls read the same timeline.
    """
    projects = _projects(session, person)
    found, timeline = _found(session, person, [p.id for p, *_ in projects], also, lang)
    waiting = drafts.waiting(session, person, [p.id for p, *_ in projects], lang)
    return MyTasks(projects=[TaskProject(slug=p.slug, name=p.name, away=away_since is not None, away_since=away_since,
                                        roles=roles, checks=found[p.id].checks, tickets=found[p.id].tickets,
                                        retests=found[p.id].retests, drafts=waiting[p.id])
                            for p, away_since, roles in projects]), timeline


def counts(session: Session, person: Person, project_ids: list[int], running: list[Round]) -> Counter:
    """Return {project id: how many rows of the person's "My tasks" wait there}, without drawing them.

    The same rows "My tasks" lists: its sections of checks read from the rounds' balances by section and holder,
    its tickets, retests, unclear checks and blocked rows as the page finds them. `running` are the projects' running
    rounds (`rounds.running_rounds`).
    """
    out: Counter = Counter()
    if not project_ids:
        return out
    for project_id, batches in drafts.waiting(session, person, project_ids).items():
        out[project_id] += sum(batch.drafts for batch in batches)
    teams = teams_of_projects(session, project_ids)
    for project_id, *_ in _check_groups(session, person, running, teams):
        out[project_id] += 1
    for ticket, _ball, _owner in tickets_waiting_for(session, person, teams, project_ids):
        out[ticket.project_id] += 1
    for row, _ball in _unclear_found(session, person, project_ids, teams):
        out[row.project_id] += 1
    for group in _blocked_groups(session, person, project_ids, teams).values():
        out[group["round"].project_id] += 1
    return out


def _check_groups(session: Session, person: Person, running: list[Round], teams) -> set[tuple]:
    """Return the keys of the rows of checks that wait for the person, as `_checks` groups them, from the balances.

    (project, round, section, why, how, taken by): a row lists its checks only when one of them waits. `running` are
    the person's projects' running rounds. One query for their starters, one for the balances.
    """
    rounds = {r.id: r for r in running}
    if not rounds:
        return set()
    starters = _starters(session, list(rounds))
    keys = {_key_of(row, person, teams, rounds, starters) for row in session.execute(
        _balances().where(RoundProgress.round_id.in_(rounds), RoundProgress.waiting > 0, round_counts_place("running", Node)))}
    return keys - {None}


# The act each lane asks, as the permissions table names it: an agent sees a row when its roles admit that act.
_LANE_ACT = {"check": "record_result", "verdict": "retest_verdict", "fix": "start_fix", "answer": "comment",
             "assign": "assign"}


def agent_tasks(session: Session, agent: Person, lang: str = DEFAULT_LANG) -> AgentTasks:
    """Return what waits for an agent: its owner's tasks in the agent's projects, the rows its roles admit, in order.

    A fixed number of queries: the agent's projects and roles, then its owner's "My tasks". An agent in no project is
    told so, not that nothing waits.
    """
    roles_by_slug = {project.slug: frozenset(roles) for project, _away, roles in _projects(session, agent)}
    owner = session.get(Person, agent.owner_id)
    mine = my_tasks(session, owner, lang)
    projects = []
    for project in mine.projects:
        if project.slug not in roles_by_slug:
            continue
        roles = roles_by_slug[project.slug]
        may = {lane for lane, act in _LANE_ACT.items() if permissions.refusal(agent, roles, act) is None}
        projects.append(project.model_copy(update={
            "roles": [role for role in ROLE_CODES if role in roles],
            "checks": [row for row in project.checks if row.lane in may],
            "tickets": sorted((row for row in project.tickets if row.lane in may), key=_work_order),
            "retests": sorted((row for row in project.retests if row.lane in may), key=_work_order)}))
    summary = _summary(projects, lang) if roles_by_slug else text("AGENT_TASKS_NO_PROJECT", lang)
    return AgentTasks(summary=summary, projects=projects)


def _work_order(row: TaskTicket | TaskRetest) -> tuple:
    """Return a ticket's place in the work: its priority, its severity, then the oldest first."""
    return (_RANK["priorities"].get(row.priority, len(_RANK["priorities"]) + 1),
            _RANK["severities"].get(row.severity, len(_RANK["severities"]) + 1), row.since)


def _summary(projects: list[TaskProject], lang: str) -> str:
    """Return the agent's one line: each project with something waiting, or that nothing waits.

    Each count is worded as the UI words it.
    """
    lines = [text("AGENT_TASKS_LINE", lang, project=p.name,
                  checks=count_text("checks", lang, sum(map(_checks_in, p.checks))),
                  tickets=count_text("tickets", lang, len(p.tickets)),
                  retests=count_text("retests", lang, len(p.retests)))
             for p in projects if p.checks or p.tickets or p.retests]
    return LIST_SEPARATORS[lang].join(lines) if lines else text("AGENT_TASKS_NONE", lang)


def _checks_in(row: TaskSection | TaskUnclear) -> int:
    """Return how many checks a row of an agent's checks holds: a section's left, or one unclear check.

    A blocked row is the round starter's, in the assign lane, which no agent holds.
    """
    return row.left if isinstance(row, TaskSection) else 1
