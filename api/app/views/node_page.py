"""The tree and a place's page: each node with its counts in the round, its prerequisites and their marks."""
from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased

from app.infrastructure.catalog import OPEN_STATUSES, PLACE_OPEN_WINDOW
from app.infrastructure.i18n import DEFAULT_LANG
from app.rounds.models import Round, RoundPrerequisite, RoundProgress
from app.tickets.models import Ticket
from app.checks.models import Check, Node, Prerequisite
from app.identity.models import Person
from app.tickets.shapes import ClosedCount, KindCount, TicketRow
from app.views.shapes import NodeDetail, PlaceRow, PrerequisiteGroup, PrerequisiteMark, TreeNode
from app.rounds.shapes import Counts
from app.checks.shapes import Crumb
from app.releases.shapes import Stamp
from app.infrastructure import counters
from app.checks.tree import depth_first, path_ids, prerequisite_out, root_prefix
from app.rounds.progress import balance_sums, counts_from, round_counts_place
from app.views.rows import chip_counts, place_checks
from app.rounds.stats import subtree_counts
from app.rounds.results import next_untested
from app.projects.work import is_mine


def tree(session: Session, rnd: Round | None) -> list[TreeNode]:
    """Return every node in tree order, with each one's subtree counters in the round (None when there is none).

    The order is depth-first: the section, then its branches.
    """
    nodes = list(session.scalars(select(Node).order_by(Node.sort_order, Node.id)))
    return _tree_nodes(nodes, subtree_counts(nodes, progress_by_node(session, rnd)), None)


def _tree_nodes(nodes: list[Node], counts, start_parent: int | None) -> list[TreeNode]:
    """Sort the nodes depth-first and build a TreeNode for each."""
    children: dict[int | None, list[Node]] = {}
    for n in nodes:
        children.setdefault(n.parent_id, []).append(n)
    out: list[TreeNode] = []

    def walk(parent_id: int | None, depth: int) -> None:
        for n in children.get(parent_id, []):
            out.append(TreeNode(
                id=n.id, parent_id=n.parent_id, title=n.title, icon=n.icon,
                code_prefix=n.code_prefix, is_active=n.is_active, depth=depth,
                child_count=len(children.get(n.id, [])), counts=counts[n.id]))
            walk(n.id, depth + 1)

    walk(start_parent, 0)
    return out


def node_detail(session: Session, node: Node, rnd: Round | None, person: Person, tickets: list[TicketRow],
                ticket_counts: dict[str, KindCount], closed_counts: list[ClosedCount], names: dict[int, str],
                crumbs: list[Crumb], lang: str = DEFAULT_LANG, at: str | None = None, scope: str = "all") -> NodeDetail:
    """Return the full node page in the round given, around the node's tickets, their counters and the closed ones' counts, which the tickets engine gives.

    The tickets come from the caller so that the tree does not import the tickets engine. No check but the open place's
    first window: the place `at` sits in when it is under the node (the check the person came
    back from), else the place of the next check to test, else the first place with a check; the window is the
    person's `scope`, as the page draws it, and under Mine or Pool the first place is one that holds one. A fixed query count:
    nodes, counters (2), the balances by place and holder, the checks by place, the chips, the next check, the open
    place's window (5), prerequisites (3), their marks (3), people.
    """
    subtree = list(session.scalars(
        select(Node).where(Node.path.like(f"{node.path}%")).order_by(Node.sort_order, Node.id)))
    ids = [n.id for n in subtree]
    direct = progress_by_node(session, rnd)
    counts = subtree_counts(subtree, direct)
    marks = prerequisite_marks(session, rnd)
    # the round's balances (a running round's at the live places), by place and holder: sums of total and waiting (as round_sections)
    balances = session.execute(
        select(RoundProgress.node_id, RoundProgress.holder_id, func.sum(RoundProgress.total),
               func.sum(RoundProgress.waiting))
        .join(Node, Node.id == RoundProgress.node_id)
        .where(RoundProgress.round_id == rnd.id, RoundProgress.node_id.in_(ids), round_counts_place(rnd.status, Node))
        .group_by(RoundProgress.node_id, RoundProgress.holder_id)).all() if rnd is not None else []
    in_scope, mine, pool = defaultdict(int), defaultdict(int), defaultdict(int)
    held_left = 0
    for node_id, holder_id, total, waiting in balances:
        in_scope[node_id] += total
        if holder_id is None:
            pool[node_id] += total
        elif is_mine(holder_id, person):
            mine[node_id] += total
        else:
            held_left += waiting
    checks = dict(session.execute(
        select(Check.node_id, func.count()).where(Check.node_id.in_(ids)).group_by(Check.node_id)).all())

    def row(n: Node) -> PlaceRow:
        return PlaceRow(id=n.id, title=n.title, depth=len(path_ids(n.path)) - 1, is_active=n.is_active,
                        counts=direct.get(n.id, Counts()), prerequisites=marks.get(n.id), checks=checks.get(n.id, 0),
                        in_scope=in_scope[n.id], mine=mine[n.id], pool=pool[n.id])

    ordered = depth_first(subtree)
    children = [row(n) for n in ordered if n.id != node.id]
    next_code = next_untested(session, subtree, rnd, person)
    opened = None
    kept = {"all": checks, "mine": mine, "pool": pool}[scope]
    places = [n.id for n in ordered if kept.get(n.id)]
    if places:
        code = at or next_code
        where = session.scalar(select(Check.node_id).where(Check.code == code, Check.node_id.in_(ids))) if code else None
        # a place the scope keeps none of is not drawn: the code's place opens only when the scope keeps one there
        where = where if where in places else None
        opened = place_checks(session, rnd, person, node, where or places[0], "all", scope, 0, PLACE_OPEN_WINDOW,
                              at=code if where else None, centred=True)

    prefix = root_prefix(session, node)
    return NodeDetail(
        id=node.id, parent_id=node.parent_id, title=node.title,
        description=node.description, icon=node.icon, code_prefix=prefix,
        is_active=node.is_active, crumbs=crumbs,
        created=Stamp(at=node.created_at, by=names[node.created_by]),
        updated=Stamp(at=node.updated_at, by=names[node.updated_by]) if node.updated_at else None,
        counts=counts[node.id], children=children, own=row(node), open=opened,
        chips=chip_counts(session, ids, rnd), checks_total=sum(checks.values()),
        in_round=sum(in_scope.values()), mine=sum(mine.values()), pool=sum(pool.values()), held_left=held_left,
        prerequisites=prerequisites_for(session, node, rnd, crumbs),
        tickets=tickets, ticket_counts=ticket_counts, closed_counts=closed_counts,
        next_untested_code=next_code,
        # Peeked, not taken: opening a page must not use up a number.
        next_check_code=counters.code(prefix, counters.peek(session, counters.check_scope(prefix))),
    )


def prerequisites_for(session: Session, node: Node | None, rnd: Round | None, crumbs: list[Crumb],
                      with_reaches: bool = False) -> list[PrerequisiteGroup]:
    """Return the prerequisites a node needs: its own and each ancestor's, then the project's, the node's own first.

    A place inherits the prerequisites of every place above it, and every place the project's (CONTEXT.md §
    Prerequisite). The node `None` is the project itself, whose only group is its own. Each carries its tick in the
    round given; a prerequisite is ticked once per round, where it was written. `crumbs` are the node's path, as the
    caller read it (`tree.crumbs_for_paths`), which names the places. Two queries however deep the node: the
    prerequisites of its path's nodes and the project's, and their ticks in the round. With
    `with_reaches` (the library's panel, the one reader of it) each group also says how many active checks it reaches:
    two more queries, one self-join of the places on the nodes under them and their checks, and one count for the
    project; otherwise `reaches` is 0. The disabled ones stay, so the band dims them; a group with no prerequisite is
    not returned.
    """
    ids = path_ids(node.path) if node else []
    found = list(session.scalars(
        select(Prerequisite).where(Prerequisite.node_id.in_(ids) | Prerequisite.node_id.is_(None))
        .order_by(Prerequisite.sort_order, Prerequisite.id)))
    if not found:
        return []
    ticked: set[int] = set()
    if rnd:
        ticked = set(session.scalars(select(RoundPrerequisite.prerequisite_id).where(
            RoundPrerequisite.round_id == rnd.id, RoundPrerequisite.is_ticked.is_(True),
            RoundPrerequisite.prerequisite_id.in_([p.id for p in found]))))
    written_on = {p.node_id for p in found}
    titles = {crumb.id: crumb.title for crumb in crumbs if crumb.id in written_on}
    reaches = (_reaches(session, [i for i in ids if i in titles], None in written_on) if with_reaches
               else defaultdict(int))
    groups = [PrerequisiteGroup(place=Crumb(id=i, title=titles[i]), own=i == node.id, reaches=reaches[i],
                                prerequisites=[prerequisite_out(p, p.id in ticked) for p in found if p.node_id == i])
              for i in reversed(ids) if i in titles]
    if None in written_on:
        groups.append(PrerequisiteGroup(place=None, own=node is None, reaches=reaches[None],
                                        prerequisites=[prerequisite_out(p, p.id in ticked)
                                                       for p in found if p.node_id is None]))
    return groups


def _reaches(session: Session, place_ids: list[int], with_project: bool) -> dict[int | None, int]:
    """Return {place id: the active checks under it}, and {None: every active check} when the project is asked.

    A place reaches its own checks and those of every node under it: the nodes whose path begins with its path (digits
    and slashes alone, so nothing in it needs escaping).
    """
    reaches: dict[int | None, int] = {i: 0 for i in place_ids}
    if place_ids:
        place, below = aliased(Node), aliased(Node)
        reaches.update(session.execute(
            select(place.id, func.count(Check.id)).select_from(place)
            .join(below, below.path.like(place.path + "%"))
            .join(Check, (Check.node_id == below.id) & Check.is_active.is_(True))
            .where(place.id.in_(place_ids)).group_by(place.id)).all())
    if with_project:
        reaches[None] = session.scalar(select(func.count()).where(Check.is_active.is_(True))) or 0
    return reaches


def prerequisite_marks(session: Session, rnd: Round | None) -> dict[int, PrerequisiteMark]:
    """Return {node id: its mark} for every node that needs a prerequisite, its own or inherited.

    A mark says how many of the active prerequisites the node needs are ticked in the round given (none with no round).
    The same set `prerequisites_for` returns, counted: the node's own, every ancestor's and the project's. Three queries
    however many nodes: the nodes' paths, the active prerequisites by node, and their ticks in the round.
    """
    paths = dict(session.execute(select(Node.id, Node.path)).all())
    active: dict[int | None, list[int]] = {}
    for node_id, prerequisite_id in session.execute(
            select(Prerequisite.node_id, Prerequisite.id).where(Prerequisite.is_active.is_(True))):
        active.setdefault(node_id, []).append(prerequisite_id)
    ticked = (set(session.scalars(select(RoundPrerequisite.prerequisite_id).where(
        RoundPrerequisite.round_id == rnd.id, RoundPrerequisite.is_ticked.is_(True)))) if rnd else set())
    marks: dict[int, PrerequisiteMark] = {}
    for node_id, path in paths.items():
        needed = [p for i in [*path_ids(path), None] for p in active.get(i, [])]
        if needed:
            marks[node_id] = PrerequisiteMark(ticked=sum(p in ticked for p in needed), total=len(needed))
    return marks


def progress_by_node(session: Session, rnd: Round | None) -> dict[int, Counts]:
    """Return the counters of each node's direct checks in a round, as {node_id: Counts}.

    Two queries however big the tree: the round's balances by place, and the open bugs on each node (the bug icon in the tree; changes and
    features are requests, not faults, so they are not counted). `rnd` is None when there is no round.

    A deactivated node still shows its own checks here; `subtree_counts` keeps it out of its ancestors, and the
    round-level counters leave it out altogether.
    """
    if rnd is None:
        out = {node_id: Counts(total=n) for node_id, n in session.execute(
            select(Check.node_id, func.count(Check.id)).where(Check.is_active.is_(True)).group_by(Check.node_id))}
    else:
        out = {row[0]: counts_from(row[1], row[2:]) for row in session.execute(
            select(RoundProgress.node_id, *balance_sums()).where(RoundProgress.round_id == rnd.id)
            .group_by(RoundProgress.node_id))}
    ticket_stmt = (
        select(Ticket.node_id, func.count(Ticket.id))
        .where(Ticket.status.in_(OPEN_STATUSES), Ticket.kind == "bug", Ticket.node_id.is_not(None))
        .group_by(Ticket.node_id)
    )
    for node_id, open_tickets in session.execute(ticket_stmt):
        out.setdefault(node_id, Counts()).open_tickets = open_tickets
    return out
