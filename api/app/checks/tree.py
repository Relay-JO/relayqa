"""The tree engine.

Creating, editing and deactivating sections and branches, the prerequisites, and what makes a place live. A section and a
branch are rows in one table, told apart only by the parent: the section owns the code prefix, the branch inherits it.
"""
import re

from sqlalchemy import Select, and_, exists, func, select
from sqlalchemy.orm import Session, aliased

from app.infrastructure.db import utcnow
from app.infrastructure.errors import DomainError
from app.checks.models import Node, Prerequisite, Check
from app.identity.models import Person
from app.checks.shapes import (
    Crumb,
    NodeCreate,
    NodeOut,
    NodeUpdate,
    PrerequisiteIn,
    PrerequisiteOut,
)
from app.projects.write_lock import hold_and_read

# made once: a fresh alias adapts its columns again on each use, Python each read pays
_HOME, _ANCESTOR, _ABOVE = aliased(Node), aliased(Node), aliased(Node)

PREFIX_PATTERN = re.compile(r"^[A-Z]{2,6}$")

# The tree's deepest level: a section is 0, a branch 1, a sub-branch 2 (CONTEXT.md § Tree). One number:
# three levels now, four if real use asks, with no redesign.
MAX_DEPTH = 2


def path_under(parent: Node | None, node_id: int) -> str:
    """Return the path of a node: its parent's path (the root's is "/") and its own id, each followed by a slash.

    The one place a node's path is written: a created node and an imported one take it from here.
    """
    return f"{parent.path if parent else '/'}{node_id}/"


def _siblings(session: Session, parent_id: int | None) -> list[Node]:
    """Return the node's active and inactive siblings in their order."""
    cond = Node.parent_id.is_(None) if parent_id is None else Node.parent_id == parent_id
    return list(session.scalars(select(Node).where(cond).order_by(Node.sort_order, Node.id)))


def _place(session: Session, node: Node, position) -> None:
    """Put the node among its siblings and renumber them 1..n.

    Raises:
        DomainError: NODE_AFTER_NOT_SIBLING when "after" names a node that is not a sibling.
    """
    others = [n for n in _siblings(session, node.parent_id) if n.id != node.id]
    if position == "first":
        index = 0
    elif position == "last":
        index = len(others)
    else:
        ids = [n.id for n in others]
        if position not in ids:
            raise DomainError("NODE_AFTER_NOT_SIBLING")
        index = ids.index(position) + 1
    others.insert(index, node)
    for order, sibling in enumerate(others, start=1):
        sibling.sort_order = order


def _check_title_free(session: Session, parent_id: int | None, title: str, exclude_id: int | None) -> None:
    """Refuse a title repeated among siblings, ignoring letter case and edge spaces.

    Raises:
        DomainError: NODE_TITLE_TAKEN when a sibling has the title.
    """
    wanted = title.strip().casefold()
    for sibling in _siblings(session, parent_id):
        if sibling.id != exclude_id and sibling.title.strip().casefold() == wanted:
            raise DomainError("NODE_TITLE_TAKEN", title=title.strip())


def get_node(session: Session, node_id: int) -> Node:
    """Return the node with this id.

    Raises:
        DomainError: NODE_NOT_FOUND when no node has that id.
    """
    node = session.get(Node, node_id)
    if node is None:
        raise DomainError("NODE_NOT_FOUND", node_id=node_id)
    return node


def get_nodes(session: Session, node_ids: list[int]) -> list[Node]:
    """Return the nodes with these ids, in the order given, each once, in one query.

    Raises:
        DomainError: NODE_NOT_FOUND for the first id no node has.
    """
    wanted = list(dict.fromkeys(node_ids))
    found = {node.id: node for node in session.scalars(select(Node).where(Node.id.in_(wanted)))}
    missing = next((node_id for node_id in wanted if node_id not in found), None)
    if missing is not None:
        raise DomainError("NODE_NOT_FOUND", node_id=missing)
    return [found[node_id] for node_id in wanted]


def held_node(session: Session, node_id: int) -> Node:
    """Read the node again under the project's write lock, before comparing which checks its activation makes live."""
    return hold_and_read(session, lambda: get_node(session, node_id))


def create_node(session: Session, done_by: Person, data: NodeCreate, at=None) -> Node:
    """Create a top section or a branch.

    Args:
        at: the creation time to record instead of the current time, for imports.

    Raises:
        DomainError: NODE_PARENT_NOT_FOUND, NODE_PREFIX_REQUIRED, NODE_PREFIX_INVALID, NODE_PREFIX_TAKEN and
            NODE_PREFIX_ON_CHILD for a request the rules refuse; NODE_TOO_DEEP under a sub-branch.
    """
    title = data.title.strip()
    if data.parent_id is None:
        prefix = (data.code_prefix or "").strip().upper()
        if not prefix:
            raise DomainError("NODE_PREFIX_REQUIRED")
        if not PREFIX_PATTERN.match(prefix):
            raise DomainError("NODE_PREFIX_INVALID")
        if session.scalar(select(Node.id).where(Node.code_prefix == prefix)):
            raise DomainError("NODE_PREFIX_TAKEN", prefix=prefix)
        parent = None
    else:
        if data.code_prefix:
            raise DomainError("NODE_PREFIX_ON_CHILD")
        parent = session.get(Node, data.parent_id)
        if parent is None:
            raise DomainError("NODE_PARENT_NOT_FOUND", parent_id=data.parent_id)
        if len(path_ids(parent.path)) > MAX_DEPTH:
            raise DomainError("NODE_TOO_DEEP")
        prefix = None
    _check_title_free(session, data.parent_id, title, None)
    node = Node(
        parent_id=data.parent_id,
        title=title, description=(data.description or "").strip() or None, code_prefix=prefix, icon=data.icon,
        sort_order=0, created_by=done_by.id, created_at=at or utcnow(),
    )
    session.add(node)
    session.flush()
    node.path = path_under(parent, node.id)
    _place(session, node, data.position)
    session.flush()
    return node


def update_node(session: Session, done_by: Person, node_id: int, data: NodeUpdate) -> Node:
    """Edit the node's name, description, icon or position."""
    node = get_node(session, node_id)
    fields = data.model_fields_set
    if "title" in fields and data.title is not None:
        _check_title_free(session, node.parent_id, data.title, node.id)
        node.title = data.title.strip()
    if "description" in fields:
        node.description = (data.description or "").strip() or None
    if "icon" in fields:
        node.icon = data.icon
    if data.position is not None:
        _place(session, node, data.position)
    node.updated_at, node.updated_by = utcnow(), done_by.id
    session.flush()
    return node


def set_node_active(session: Session, done_by: Person, node: Node, active: bool) -> Node:
    """Deactivate the node, or reactivate it; the caller read it under the project's write lock (`held_node`). No delete."""
    node.is_active = active
    node.updated_at, node.updated_by = utcnow(), done_by.id
    session.flush()
    return node


def places_under(node: Node) -> Select:
    """Return a select of the ids of this node and of every node below it."""
    return select(Node.id).where(Node.path.like(node.path + "%"))


def node_out(session: Session, node: Node) -> NodeOut:
    """Return the node as a node command answers it: what it is after the change."""
    return NodeOut(id=node.id, parent_id=node.parent_id, title=node.title,
                   is_active=node.is_active, code_prefix=root_prefix(session, node))


def depth_first(nodes: list[Node]) -> list[Node]:
    """Sort a branch's nodes depth-first (the node, then its children)."""
    key = {n.id: (n.sort_order, n.id) for n in nodes}
    return sorted(nodes, key=lambda n: [key.get(i, (0, i)) for i in path_ids(n.path)])


# ── prerequisites ──


def prerequisite_out(prerequisite: Prerequisite, ticked: bool) -> PrerequisiteOut:
    """Return the prerequisite as the node page and the prerequisite commands show it."""
    return PrerequisiteOut(id=prerequisite.id, title=prerequisite.title, location=prerequisite.location,
                           reason=prerequisite.reason, is_active=prerequisite.is_active, ticked=ticked)


def add_prerequisite(session: Session, done_by: Person, node_id: int | None, data: PrerequisiteIn,
                     at=None) -> Prerequisite:
    """Add a prerequisite at the end of the node's list, or of the project's own when the node is None."""
    cond = Prerequisite.node_id.is_(None)
    if node_id is not None:
        get_node(session, node_id)
        cond = Prerequisite.node_id == node_id
    last = session.scalar(select(func.max(Prerequisite.sort_order)).where(cond)) or 0
    prerequisite = Prerequisite(node_id=node_id, title=data.title.strip(), location=data.location, reason=data.reason,
                                sort_order=last + 1, created_by=done_by.id, created_at=at or utcnow())
    session.add(prerequisite)
    session.flush()
    return prerequisite


def get_prerequisite(session: Session, prerequisite_id: int) -> Prerequisite:
    """Return the prerequisite with this id.

    Raises:
        DomainError: PREREQUISITE_NOT_FOUND when no prerequisite has that id.
    """
    prerequisite = session.get(Prerequisite, prerequisite_id)
    if prerequisite is None:
        raise DomainError("PREREQUISITE_NOT_FOUND", prerequisite_id=prerequisite_id)
    return prerequisite


def update_prerequisite(session: Session, prerequisite_id: int, data: PrerequisiteIn) -> Prerequisite:
    """Edit a prerequisite's text."""
    prerequisite = get_prerequisite(session, prerequisite_id)
    prerequisite.title, prerequisite.location, prerequisite.reason = data.title.strip(), data.location, data.reason
    session.flush()
    return prerequisite


def set_prerequisite_active(session: Session, prerequisite_id: int, active: bool) -> Prerequisite:
    """Deactivate or activate a prerequisite."""
    prerequisite = get_prerequisite(session, prerequisite_id)
    prerequisite.is_active = active
    session.flush()
    return prerequisite


def is_live():
    """Return the condition for a check a running round counts: active, on an active node, under active ancestors.

    A subquery on the node's path, not a join, so the statement keeps its shape. The places out of use are read once,
    as a set, never once a check: where a step before it was taken for one row, PostgreSQL asked each check's place
    again (20,000 buffers for the 5,000 checks of the stability report's candidates).
    """
    home, ancestor = _HOME, _ANCESTOR
    out_of_use = select(home.id).where(ancestor.is_active.is_(False), home.path.like(ancestor.path + "%"))
    return and_(Check.is_active.is_(True), Check.node_id.not_in(out_of_use))


def place_is_live(place):
    """Return the condition "this node and every node above it are active", on a Node or an alias of it.

    A running round counts the checks of the live places alone (`is_live` says it of a check); its balances are read
    through this, for a running round (`progress.round_counts_place` says it for any round). `live_place_ids` is the same
    rule on nodes already loaded.
    """
    above = _ABOVE
    return ~exists().where(above.is_active.is_(False), place.path.like(above.path + "%"))


def live_place_ids(nodes: list[Node]) -> set[int]:
    """Return the ids of the live places among nodes already loaded: `place_is_live`'s rule, on rows in hand.

    The form for a page that holds the whole tree and asks no query; `place_is_live` is the form for a statement. A node
    whose ancestor is not among `nodes` counts that ancestor active.
    """
    active = {node.id: node.is_active for node in nodes}
    return {node.id for node in nodes if all(active.get(i, True) for i in path_ids(node.path))}


def path_ids(path: str) -> list[int]:
    """Return the node ids in a path such as /4/17/."""
    return [int(x) for x in path.strip("/").split("/") if x]


def crumbs_for_paths(session: Session, paths: list[str]) -> dict[str, list[Crumb]]:
    """Return each node's path from its section down to it, for several nodes in one query, as {path: [Crumb]}."""
    ids = {i for p in paths for i in path_ids(p)}
    if not ids:
        return {p: [] for p in paths}
    titles = dict(session.execute(select(Node.id, Node.title).where(Node.id.in_(ids))).all())
    return {p: [Crumb(id=i, title=titles[i]) for i in path_ids(p)] for p in paths}


def root_prefix(session: Session, node: Node) -> str:
    """Return the code prefix of the section the node belongs to."""
    root_id = path_ids(node.path)[0]
    return node.code_prefix if node.id == root_id else session.get(Node, root_id).code_prefix
