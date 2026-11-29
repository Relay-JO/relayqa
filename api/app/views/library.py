"""The checks' library (docs/design-system.md § 9.1): the tree and a place's checks, in one read."""
from datetime import timedelta

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.infrastructure.db import utcnow
from app.infrastructure.i18n import DEFAULT_LANG
from app.rounds.models import Result, Round
from app.checks.models import Check, CheckVersion, Node, Prerequisite, Step
from app.identity.models import Person
from app.views.shapes import Library, LibraryCheck, LibraryNode, PlacePanel
from app.checks.shapes import Crumb
from app.infrastructure import counters
from app.checks import drafts, tree
from app.checks.checks import get_check
from app.rounds.counted import unclear_waiting
from app.checks.tree import path_ids
from app.views import check_page
from app.views import node_page

# A check counts as edited for this long after its current text was written.
EDITED_FOR = timedelta(days=7)


def _coverage(session: Session) -> dict[int, dict[str, int]]:
    """Return {node id: {check type: count}} for every node's direct active checks, from one grouped query."""
    coverage: dict[int, dict[str, int]] = {}
    for node_id, check_type, count in session.execute(
            select(Check.node_id, CheckVersion.check_type, func.count())
            .join(CheckVersion, and_(CheckVersion.check_id == Check.id, CheckVersion.version == Check.current_version))
            .where(Check.is_active.is_(True)).group_by(Check.node_id, CheckVersion.check_type)):
        coverage.setdefault(node_id, {})[check_type] = count
    return coverage


def _marks(session: Session, rows: list) -> dict[int, list[str]]:
    """Return {check id: its marks} for the rows given, from two queries over all of them.

    A question waits when the check's current text has an "unclear" result that counts in a running round; a check is
    edited when its text is past version 1 and was written in the last 7 days; never checked when no round holds a
    result of it; disabled when it is off.
    """
    ids = [r.id for r in rows]
    asked = set(session.scalars(
        select(Result.check_id).join(Check, Check.id == Result.check_id).join(Round, Round.id == Result.round_id)
        .where(Result.check_id.in_(ids), unclear_waiting())))
    tested = set(session.scalars(select(Result.check_id).where(Result.check_id.in_(ids))))
    since = utcnow() - EDITED_FOR
    marks: dict[int, list[str]] = {}
    for r in rows:
        marks[r.id] = [mark for mark, on in (
            ("question", r.id in asked), ("edited", r.current_version > 1 and r.written_at >= since),
            ("never", r.id not in tested), ("disabled", not r.is_active)) if on]
    return marks


def _place_checks(session: Session, place: int | None) -> list[LibraryCheck]:
    """Return the place's direct checks, active and disabled, in order, each with its current text and marks.

    The root has none. Three queries: the checks with their steps' count, then the marks' two.
    """
    if place is None:
        return []
    steps = select(func.count()).where(Step.check_version_id == CheckVersion.id).scalar_subquery()
    rows = session.execute(
        select(Check.id, Check.code, Check.check_kind, Check.is_active, Check.current_version,
               CheckVersion.element, CheckVersion.check_type, CheckVersion.created_at.label("written_at"),
               steps.label("steps"))
        .join(CheckVersion, and_(CheckVersion.check_id == Check.id, CheckVersion.version == Check.current_version))
        .where(Check.node_id == place).order_by(Check.sort_order, Check.id)).all()
    if not rows:
        return []
    marks = _marks(session, rows)
    return [LibraryCheck(code=r.code, element=r.element, check_type=r.check_type, check_kind=r.check_kind,
                         steps=r.steps, is_active=r.is_active, version=r.current_version, written_at=r.written_at,
                         marks=marks[r.id]) for r in rows]


def _panel(session: Session, node: Node | None, nodes: list[Node], coverage: dict[int, dict[str, int]]) -> PlacePanel:
    """Return the panel of the place (None: the project), from the nodes and the coverage already read.

    `checks` is the active checks under the place and `branches` its active children (the sections, for the project); the
    prerequisites are `prerequisites_for`'s, with no round, so none reads ticked.
    """
    by_id = {n.id: n for n in nodes}
    under = [n.id for n in nodes if node is None or n.path.startswith(node.path)]
    crumbs = [Crumb(id=i, title=by_id[i].title) for i in path_ids(node.path)] if node else []
    return PlacePanel(
        node=tree.node_out(session, node) if node else None, description=node.description if node else None,
        crumbs=crumbs,
        checks=sum(sum(coverage.get(i, {}).values()) for i in under),
        branches=sum(1 for n in nodes if n.is_active and n.parent_id == (node.id if node else None)),
        groups=node_page.prerequisites_for(session, node, None, crumbs, with_reaches=True))


def library(session: Session, place: int | None, check_code: str | None, rnd: Round | None, person: Person,
            roles: frozenset[str], lang: str = DEFAULT_LANG, panel: bool = False) -> Library:
    """Return the library with a place chosen (None: the root) and a check of it (None: its first, or none).

    A fixed number of queries however many nodes and checks: the nodes; their checks' counts by type (the coverage);
    their prerequisites' counts; the place's checks with their current text and steps' count; their marks (the open
    questions, the last results); the section's counter, peeked for the next code; with a check, `check_page.check_detail`'s;
    and, with the panel, the place's prerequisites (5).
    """
    node = tree.get_node(session, place) if place is not None else None
    nodes = tree.depth_first(list(session.scalars(select(Node))))
    coverage = _coverage(session)
    own = dict(session.execute(select(Prerequisite.node_id, func.count())
                               .where(Prerequisite.is_active.is_(True)).group_by(Prerequisite.node_id)).all())
    lines = [LibraryNode(id=n.id, parent_id=n.parent_id, title=n.title, description=n.description,
                         depth=len(path_ids(n.path)) - 1,
                         code_prefix=n.code_prefix, is_active=n.is_active,
                         checks=sum(coverage.get(n.id, {}).values()), prerequisites=own.get(n.id, 0))
             for n in nodes]
    listed = _place_checks(session, place)
    chosen = check_code or (listed[0].code if listed else None)
    check = get_check(session, chosen) if chosen else None
    # the nodes are loaded above and held by `nodes`: the session hands the check's place back with no query
    detail = (check_page.check_detail(session, check, session.get(Node, check.node_id), rnd, person, roles, lang)
              if check else None)
    return Library(nodes=lines, place=place, checks=listed, coverage=coverage, check=detail,
                   next_code=_next_code(session, nodes, place),
                   panel=_panel(session, node, nodes, coverage) if panel else None,
                   root_prerequisites=own.get(None, 0),
                   drafts=drafts.of_agent_at(session, person.id, place) if person.kind == "agent" and place is not None else [])


def _next_code(session: Session, nodes: list[Node], place: int | None) -> str | None:
    """Return the code a new check of the place takes, peeked and not taken; none at the root.

    The section's prefix comes from the nodes already read, so the counter's peek is the only query.
    """
    if place is None:
        return None
    by_id = {n.id: n for n in nodes}
    prefix = by_id[path_ids(by_id[place].path)[0]].code_prefix
    return counters.code(prefix, counters.peek(session, counters.check_scope(prefix)))
