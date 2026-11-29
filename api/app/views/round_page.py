"""The round's page (docs/design-system.md § 9.2): the round in view as a map, in one read."""
from dataclasses import dataclass

from sqlalchemy import and_, func, literal_column, null, select, tuple_
from sqlalchemy.orm import Session, aliased

from app.infrastructure.catalog import OPEN_STATUSES, OPEN_WINDOW
from app.infrastructure.i18n import DEFAULT_LANG
from app.rounds.models import CheckState, Result, Round, RoundProgress
from app.tickets.models import Ticket
from app.checks.models import Check, CheckVersion, Node
from app.identity.models import Person
from app.views.shapes import (
    AttentionRow, MapBranch, MapSection, MapTile, PrerequisiteMark, RoundPage, TileCardFacts, TilePage, TileTicket,
)
from app.rounds.shapes import Counts
from app.releases.shapes import Stamp
from app.views import dashboard
from app.tickets import ball
from app.rounds import holders, parts
from app.checks.checks import get_check
from app.tickets.found import found_round
from app.checks.tree import depth_first, get_node, live_place_ids, path_ids, place_is_live
from app.identity.people import names_by_id
from app.rounds.progress import counted_in_round, pass_rate, progress_of_round, round_counts_live, tiles_of
from app.views.node_page import prerequisite_marks, progress_by_node
from app.rounds.rounds import round_actions, round_details, round_out
from app.rounds.stats import subtree_counts
from app.rounds.results import next_untested
from app.projects.work import is_mine, worker_id
from app.projects.team import NO_TEAM, team_of

ATTENTION_LIMIT = 8
ACTIVITY_LINES = 3
DEEPEST_ROW = 2  # the map draws a branch at depth 1 and a sub-branch at depth 2; a deeper node is drawn at 2

# a place's checks in tree order: the window's, the index's and the place a check would take
_TREE_ORDER = (Check.sort_order, Check.id)


@dataclass
class _Read:
    """What the page reads once and its builders share: the round, the person and the names."""
    rnd: Round | None
    person: Person
    names: dict[int, str]


@dataclass
class _Place:
    """What a row of the map counts at its place: its checks, those the round holds and scopes, the person's, the pool's."""
    total: int = 0
    in_round: int = 0
    in_scope: int = 0
    mine: int = 0
    pool: int = 0


def round_page(session: Session, rnd: Round | None, person: Person, roles: frozenset[str], lang: str = DEFAULT_LANG,
               open_node: int | None = None, at: str | None = None, scope: str = "all",
               with_window: bool = True) -> RoundPage:
    """Return the round's page in the round given (None: no round in view), with the card open on arrival.

    The card open is `open_node` at the check `at` (the way back), else the place of the person's next check at it, else
    the first row of the first section; each a row the map draws in `scope` (`_drawn`, and under Mine or Pool one with
    the scope's checks). With `with_window` false (a reload after a write: the pane reads its own page) `open` is None
    and its queries are not sent. Its window of OPEN_WINDOW tiles is centred on that check, its tiles read with their
    states in one statement. None of its queries
    reads every check: the nodes; the places' checks counted; the balances by place and holder; the nodes' counts
    (`node_page.progress_by_node`); the prerequisites' marks; the next check (`results.next_untested`) and its place; the
    open card's window (`tile_page`); the prerequisites and their ticks; the attention's three; the activity's two; the
    severities; the people's names.
    """
    names = names_by_id(session, lang)
    sections, read, nodes = _map(session, rnd, person, names)
    counts = progress_of_round(session, rnd)
    next_code = next_untested(session, nodes, rnd, person) if rnd else None
    next_node_id = session.scalar(select(Check.node_id).where(Check.code == next_code)) if next_code else None
    rows = [row.id for section in sections if _drawn(rnd, section) for row in section.rows
            if _drawn(rnd, row) and (scope == "all" or (row.mine if scope == "mine" else row.pool) > 0)]
    if open_node not in rows:
        open_node, at = (next_node_id, next_code) if next_node_id in rows else (rows[0] if rows else None, None)
    return RoundPage(
        round=(round_out(rnd, counts, names, round_details(session, [rnd], lang), None, round_actions(rnd, person, roles))
               if rnd else None),
        started_by_id=rnd.started_by if rnd else None,
        counts=counts, pass_rate=pass_rate(counts), open_by_severity=_open_by_severity(session),
        mine=sum(section.mine for section in sections), pool=sum(section.pool for section in sections),
        next_code=next_code, next_node_id=next_node_id, sections=sections,
        open=(tile_page(session, rnd, person, open_node, scope, 0, OPEN_WINDOW, at, centred=True)
              if with_window and open_node is not None else None),
        attention=_attention(session, read), activity=dashboard.activity(session, lang, rnd.id, ACTIVITY_LINES) if rnd else [])


def _drawn(rnd: Round | None, place: MapSection | MapBranch) -> bool:
    """Return whether the map draws a section or a row (RoundMap's layOut): one the round holds, or one with no check.

    The card open on arrival is one the map draws: a place out of the round's scope is not.
    """
    return rnd is None or place.total == 0 or place.in_scope > 0


def map_places(session: Session, rnd: Round | None, person: Person, lang: str = DEFAULT_LANG) -> list[MapSection]:
    """Return the round's map without tiles: its sections and branches, as the round's page counts them.

    The open check's strip draws its branches from these, so the two never drift.
    """
    return _map(session, rnd, person, names_by_id(session, lang))[0]


def tile_page(session: Session, rnd: Round | None, person: Person, node_id: int, scope: str, offset: int, limit: int,
              at: str | None = None, centred: bool = False) -> TilePage:
    """Return a window of a place's tiles in the round given: its own checks in the scope, in tree order.

    Under Mine the checks the person holds (an agent: its owner's, `work.worker_id`), under Pool those no one holds in
    a running round, both at a live place: the checks the balances' totals sum. Under Round the checks the round holds
    there, whoever holds them: the strip's moves read a branch's first or last check with it, so they never open one
    the line leaves out (the review of 14b). With `at`, a code there, the window is the page of `limit` that holds it
    (`centred`:
    the window around it); a check of the place the scope leaves out, the page that holds the place it would take, and
    `before` says how many of the scope's checks stand before it; any other code leaves `offset`. None of its queries reads past the place: the node, whether
    it is live, the count, the index, the window with each check's state, the open tickets.
    """
    node = get_node(session, node_id)
    live = session.scalar(select(place_is_live(Node)).where(Node.id == node.id))
    running = rnd is not None and rnd.status == "running"
    checks = select(Check.id).where(Check.node_id == node.id, Check.is_active.is_(True))
    counted = null()
    if rnd is not None:
        checks = checks.outerjoin(CheckState, and_(CheckState.check_id == Check.id, CheckState.round_id == rnd.id))
        counted = counted_in_round(rnd)
    checks, holder = _with_holder(checks, rnd, node) if running else (checks, null())  # a closed round's: none
    if scope == "all":
        total = session.scalar(select(func.count()).select_from(checks.subquery()))
    elif scope == "round":
        # a closed round holds what its close fixed, at a place disabled since too, as its tiles say
        if rnd is None or not round_counts_live(rnd, live):
            return TilePage(node_id=node.id, total=0, offset=offset, tiles=[])
        total = session.scalar(select(func.coalesce(func.sum(RoundProgress.total), 0)).where(
            RoundProgress.round_id == rnd.id, RoundProgress.node_id == node.id))
        checks = checks.where(counted)
    elif rnd is None or not round_counts_live(rnd, live) or (scope == "pool" and not running):
        return TilePage(node_id=node.id, total=0, offset=offset, tiles=[])
    else:
        mine = scope == "mine"
        total = session.scalar(select(func.coalesce(func.sum(RoundProgress.total), 0)).where(
            RoundProgress.round_id == rnd.id, RoundProgress.node_id == node.id,
            RoundProgress.holder_id == worker_id(person) if mine else RoundProgress.holder_id.is_(None)))
        checks = checks.where(counted, holder == worker_id(person) if mine else holder.is_(None))
    before = None
    if at is not None:
        found, before = _window_at(session, checks, node.id, at, limit, centred)
        offset = offset if found is None else found
    state = ((CheckState.outcome, CheckState.partial, counted, holder) if rnd is not None
             else (null(), null(), null(), null()))
    window = list(session.execute(
        checks.add_columns(Check.code, CheckVersion.element, *state)
        .join(CheckVersion, and_(CheckVersion.check_id == Check.id, CheckVersion.version == Check.current_version))
        .order_by(*_TREE_ORDER).offset(offset).limit(limit)).all())
    statuses: dict[int, set[str]] = {}
    if window:
        for check_id, status in session.execute(select(Ticket.check_id, Ticket.status).where(
                Ticket.check_id.in_([row[0] for row in window]), Ticket.status.in_(OPEN_STATUSES))):
            statuses.setdefault(check_id, set()).add(status)
    return TilePage(node_id=node.id, total=total, offset=offset, before=before,
                    tiles=[_window_tile(rnd, person, live, row, statuses.get(row[0], set())) for row in window])


def _window_at(session: Session, checks, node_id: int, at: str, limit: int, centred: bool) -> tuple[int | None, int | None]:
    """Return the offset of the window that holds a code, or the place it would take when the scope leaves it out.

    Returns:
        The offset, None for a code not in the place; and how many of the scope's checks stand before a check the scope
        leaves out, else None.
    """
    ranked = checks.add_columns(Check.code, func.row_number().over(order_by=_TREE_ORDER).label("n")).subquery()
    index = session.scalar(select(ranked.c.n).where(ranked.c.code == at))
    before = None
    if index is None:
        before = _standing_before(session, checks, node_id, at)
        index = None if before is None else before + 1
    if index is None:
        return None, None
    return (max(0, index - 1 - limit // 2) if centred else (index - 1) // limit * limit), before


def _standing_before(session: Session, checks, node_id: int, code: str) -> int | None:
    """Return how many of the scope's checks stand before a check of the place the scope leaves out; None for no such check."""
    spot = session.execute(select(*_TREE_ORDER).where(Check.node_id == node_id, Check.code == code)).first()
    if spot is None:
        return None
    return session.scalar(select(func.count()).select_from(
        checks.where(tuple_(*_TREE_ORDER) < tuple_(*spot)).subquery()))


def _with_holder(checks, rnd: Round, node: Node):
    """Return a place's checks joined to who holds each in the running round (`holders.held`), and the holder."""
    h = holders.held([rnd.id], [node.id])
    return checks.outerjoin(h, h.c.check_id == Check.id), h.c.holder_id


def tile_card(session: Session, rnd: Round | None, person: Person, code: str, roles: frozenset[str],
              lang: str = DEFAULT_LANG) -> TileCardFacts:
    """Return what a tile's hover card shows, in the round given.

    Six queries at most: the check, its counted result, its holder, the away holders (for the actions), its tickets,
    the names.
    """
    check = get_check(session, code)
    element_type = session.scalar(select(CheckVersion.check_type).where(
        CheckVersion.check_id == check.id, CheckVersion.version == check.current_version))
    tile = tiles_of(session, [rnd.id], [check.id]).get((rnd.id, check.id)) if rnd is not None else None
    holder = (parts.holders(session, rnd, [check.id]).get(check.id)
              if rnd is not None and rnd.status == "running" else None)
    parent = aliased(Ticket)
    tickets = session.execute(select(Ticket, parent.code).outerjoin(parent, parent.id == Ticket.parent_ticket_id)
                              .where(Ticket.check_id == check.id).order_by(Ticket.id)).all()
    names = names_by_id(session, lang)
    return TileCardFacts(
        code=check.code, check_type=element_type, holder=names[holder] if holder is not None else None,
        tested=Stamp(at=tile.tested_at, by=names[tile.tester_id]) if tile else None, note=tile.note if tile else None,
        tickets=[TileTicket(code=t.code, kind=t.kind, status=t.status, title=t.title, parent_code=parent_code)
                 for t, parent_code in tickets],
        allowed_actions=(parts.held_check_actions(session, rnd, holder, person, roles)
                         if rnd is not None and rnd.status == "running" else []))


def _map(session: Session, rnd: Round | None, person: Person,
         names: dict[int, str]) -> tuple[list[MapSection], _Read, list[Node]]:
    """Return the map's sections, with the read they were built from and the nodes depth-first, which the page reuses.

    No query reads a check: a row's numbers come from the places' checks counted and the round's balances
    (`_places`); then the nodes, the nodes' counts and the prerequisites' marks.
    """
    nodes = depth_first(list(session.scalars(select(Node))))
    read = _Read(rnd, person, names)
    direct = progress_by_node(session, rnd)
    marks = prerequisite_marks(session, rnd)
    places = _places(session, rnd, person, nodes, direct)
    return _sections(nodes, subtree_counts(nodes, direct), direct, marks, places), read, nodes


def _places(session: Session, rnd: Round | None, person: Person, nodes: list[Node],
            direct: dict[int, Counts]) -> dict[int, _Place]:
    """Return each place's numbers with no check read: its active checks counted, and the round's balances.

    Two queries. A running round holds the checks it counts at a live place; the person's and the pool's
    are among those, as the round's page counted them before. A closed round holds what its close fixed, and no one
    holds a check in it. With no round, the checks at a live place, which the nodes' counts hold already (`direct`,
    `progress_by_node`): no query.
    """
    live = live_place_ids(nodes)
    if rnd is None:
        out = {node_id: _Place(total=counts.total) for node_id, counts in direct.items() if counts.total}
        for node_id, place in out.items():
            place.in_scope = place.in_round = place.total if node_id in live else 0
        return out
    out = {node_id: _Place(total=n) for node_id, n in session.execute(
        select(Check.node_id, func.count(Check.id)).where(Check.is_active.is_(True)).group_by(Check.node_id))}
    running = rnd.status == "running"
    for node_id, holder, total in session.execute(
            select(RoundProgress.node_id, RoundProgress.holder_id, func.sum(RoundProgress.total))
            .where(RoundProgress.round_id == rnd.id).group_by(RoundProgress.node_id, RoundProgress.holder_id)):
        place = out.setdefault(node_id, _Place())
        place.in_scope += total
        if not round_counts_live(rnd, node_id in live):
            continue
        place.in_round += total
        if running:
            place.mine += total if is_mine(holder, person) else 0
            place.pool += total if holder is None else 0
    return out


def _open_by_severity(session: Session) -> dict[str, int]:
    """Return how many open tickets each severity holds ("none" for a ticket without one)."""
    # The literal is written inline, not as a parameter: PostgreSQL must see the SELECT and GROUP BY expressions as equal.
    severity = func.coalesce(Ticket.severity, literal_column("'none'"))
    return dict(session.execute(select(severity, func.count()).where(Ticket.status.in_(OPEN_STATUSES))
                                .group_by(severity)).all())


def _dot(statuses: set[str]) -> str | None:
    """Return the tone of the mark a check's open tickets give its tile: retest, then info, then any open one."""
    for status, tone in (("awaiting_retest", "retest"), ("needs_info", "info")):
        if status in statuses:
            return tone
    return "open" if statuses else None


def _window_tile(rnd: Round | None, person: Person, live: bool, row, statuses: set[str]) -> MapTile:
    """Return a tile of a place's window from its stored state: what the map draws, and its title.

    A running round holds a check it counts at a live place; a closed round, what its close fixed; with no
    round, every check at a live place. Only a check the round holds has a holder.
    """
    _, code, element, outcome, partial, counted, holder = row
    running = rnd is not None and rnd.status == "running"
    in_round = bool(counted) and round_counts_live(rnd, live) if rnd is not None else bool(live)
    return MapTile(code=code, title=element, result=outcome, partial=bool(partial), in_round=in_round,
                   mine=in_round and is_mine(holder, person), pool=running and in_round and holder is None,
                   dot=_dot(statuses))


def _row(node: Node, depth: int, own: bool, counts: Counts, marks: dict[int, PrerequisiteMark],
         place: _Place) -> MapBranch:
    """Return a row of the map: a place's own checks."""
    return MapBranch(id=node.id, title=node.title, depth=depth, own=own, is_active=node.is_active, counts=counts,
                     in_round=place.in_round, in_scope=place.in_scope, mine=place.mine, pool=place.pool,
                     total=place.total, prerequisites=marks.get(node.id))


def _sections(nodes: list[Node], rolled: dict[int, Counts], direct: dict[int, Counts],
              marks: dict[int, PrerequisiteMark], places: dict[int, _Place]) -> list[MapSection]:
    """Return the map's sections: each with its own checks first, then its branches, a sub-branch right after its branch.

    `nodes` come depth-first, so a section's rows are the nodes that follow it up to the next section.
    """
    sections: list[MapSection] = []
    for node in nodes:
        depth = len(path_ids(node.path)) - 1
        if depth == 0:
            sections.append(MapSection(id=node.id, title=node.title, is_active=node.is_active, counts=rolled[node.id],
                                 branch_count=0, open_bugs=rolled[node.id].open_tickets, in_round=0, in_scope=0,
                                 total=0,
                                 prerequisites=marks.get(node.id), rows=[]))
            if places.get(node.id, _Place()).total:
                sections[-1].rows.append(_row(node, 1, True, direct.get(node.id, Counts()), marks, places[node.id]))
            continue
        section = sections[-1]
        section.branch_count += depth == 1
        section.rows.append(_row(node, min(depth, DEEPEST_ROW), False, direct.get(node.id, Counts()), marks,
                                 places.get(node.id, _Place())))
    for section in sections:
        section.in_round = sum(row.in_round for row in section.rows)
        section.in_scope = sum(row.in_scope for row in section.rows)
        section.mine = sum(row.mine for row in section.rows)
        section.pool = sum(row.pool for row in section.rows)
        section.total = sum(row.total for row in section.rows)
    return sections


def _attention(session: Session, read: _Read) -> list[AttentionRow]:
    """Return what needs attention in the round, whoever holds it: blocked checks, unclear ones, then urgent bugs.

    Each once, at most ATTENTION_LIMIT, in that order. The person's own items are My tasks's, not these.
    """
    if read.rnd is None:
        return []
    rows = _checks_that_wait(session, read.rnd, "blocked") + _checks_that_wait(session, read.rnd, "unclear")
    return (rows + _urgent_bugs(session, read))[:ATTENTION_LIMIT]


def _checks_that_wait(session: Session, rnd: Round, result: str) -> list[AttentionRow]:
    """Return the round's checks whose counted result is `result` (blocked, not lifted; or unclear), newest first.

    The reason is the result's note (the question of an unclear check), or for a block that names a ticket and has no
    note, that ticket's code and title. Read from the stored state: `outcome` is the counted result's value,
    `result_id` the counted result whose note and block it shows (`ix_check_states_round_outcome`).
    """
    blocking = aliased(Ticket)
    stmt = (select(Check.code, CheckVersion.element, Result.note, blocking.code, blocking.title)
            .select_from(CheckState).join(Result, Result.id == CheckState.result_id)
            .join(Check, Check.id == CheckState.check_id)
            .join(CheckVersion, and_(CheckVersion.check_id == Check.id, CheckVersion.version == Check.current_version))
            .outerjoin(blocking, blocking.id == Result.blocked_by_ticket_id)
            .where(CheckState.round_id == rnd.id, CheckState.outcome == result, Check.is_active.is_(True))
            .order_by(CheckState.tested_at.desc(), Result.id.desc()).limit(ATTENTION_LIMIT))
    return [AttentionRow(kind=result, code=code, title=element, result=result, severity=None, priority=None,
                         reason=note or (f"{ticket_code} · {ticket_title}" if ticket_code else ""))
            for code, element, note, ticket_code, ticket_title in session.execute(stmt)]


def _urgent_bugs(session: Session, read: _Read) -> list[AttentionRow]:
    """Return the open bugs at "urgent" that this round's results found, oldest first, with who holds each.

    `reason` is the holder's name, or the name of the pool's owner while no one holds it (`pooled`).
    """
    bugs = list(session.scalars(
        select(Ticket).where(Ticket.kind == "bug", Ticket.priority == "urgent", Ticket.status.in_(OPEN_STATUSES),
                             found_round() == read.rnd.id).order_by(Ticket.id).limit(ATTENTION_LIMIT)))
    held = ball.holders_of_tickets(session, bugs, team_of(session) if bugs else NO_TEAM)
    return [AttentionRow(kind="urgent", code=bug.code, title=bug.title, result=None, severity=bug.severity,
                         priority=bug.priority, pooled=held[bug.id][0] is None,
                         reason=read.names.get(held[bug.id][0] if held[bug.id][0] is not None else held[bug.id][1], ""))
            for bug in bugs]
