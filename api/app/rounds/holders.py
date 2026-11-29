"""Who holds a check of a running round: the rule over the parts.

Said once and worked out for the checks a read draws or a write touches.
"""
from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import aliased

from app.rounds.models import Round, RoundPart
from app.checks.models import Check, Node
from app.projects.models import Membership

# made once: a fresh alias adapts its columns again on each use, 12ms of Python a statement
_PLACE, _ABOVE, _PART, _MINE = aliased(Node), aliased(Node), aliased(RoundPart), aliased(RoundPart)
_DECIDING, _ENDED, _MEMBER = aliased(RoundPart), aliased(RoundPart), aliased(Membership)


def held(round_ids, node_ids=None, check_ids=None):
    """Return a subquery of who holds each check of these running rounds, by the rule.

    One row a check of a round's project at the places given (or every place) and of the checks given (or every check):
    `round_id`, `check_id`, `node_id`; `part_id`, the part that decides it: the newer of the newest part on the round or
    on a place at or above the check's, and the newest part on the check itself, a give-back row never one;
    `holder_id`, that part's holder while a member of the project, none when the part was given back or names no one;
    `kept_part`, the part its balance is kept by: the first part of the deciding part's class (`RoundPart.kept_part_id`,
    else its own id) for a held check, none in the pool, or the pool would keep a balance a
    part and a member who held a whole round took 67s to remove; `came_at`, since when it is where it is: when its
    part was given back, else the part's time. A part is ended when its class's first part is. A check of no round's scope has a row too: a reader joins it to the
    checks it draws. The places' newest parts and the checks' are read once each (MATERIALIZED): inlined, the rule
    took 3.7s for a round of 50,000 checks, and worked out a check at a time 180s and more.
    Each of `round_ids`, `node_ids` and `check_ids` is a list or a select.
    """
    rounds = select(Round.id, Round.project_id).where(Round.id.in_(round_ids), Round.status == "running").cte("held_rounds")
    placed = _placed(rounds, node_ids)
    mine = _MINE
    own = (select(mine.round_id, mine.check_id, func.max(mine.id).label("part_id"))
           .where(mine.round_id.in_(select(rounds.c.id)), mine.check_id.is_not(None)))
    if check_ids is not None:
        own = own.where(mine.check_id.in_(check_ids))
    own = own.group_by(mine.round_id, mine.check_id).cte("held_own").prefix_with("MATERIALIZED")
    deciding, ended, member = _DECIDING, _ENDED, _MEMBER
    decided = func.greatest(placed.c.part_id, own.c.part_id)
    kept = func.coalesce(deciding.kept_part_id, deciding.id)  # the class's first part
    stmt = (select(placed.c.round_id, Check.id.label("check_id"), Check.node_id, decided.label("part_id"),
                   member.person_id.label("holder_id"),
                   case((member.person_id.is_not(None), kept)).label("kept_part"),
                   func.coalesce(ended.at, deciding.at).label("came_at"))
            .select_from(Check).join(placed, placed.c.node_id == Check.node_id)
            .outerjoin(own, and_(own.c.round_id == placed.c.round_id, own.c.check_id == Check.id)))
    stmt = _with_holder(stmt, decided)
    if check_ids is not None:
        stmt = stmt.where(Check.id.in_(check_ids))
    # planned apart (OFFSET 0), as the places' parts are: joined into a reader's statement, PostgreSQL joined the
    # project's every check to the parts before it kept a branch's (a check's page 665ms against 223ms on perf_p12). A
    # subquery, not a materialized CTE: PostgreSQL still sees `check_id` is a check's id, so a join by it is planned
    # well
    return stmt.offset(0).subquery("held")


def _placed(rounds, node_ids):
    """Return the CTE of each round and place with the newest part over the place, on the round or a place at or above."""
    place, above, part = _PLACE, _ABOVE, _PART
    newest = (select(part.id).outerjoin(above, above.id == part.node_id)
              .where(part.round_id == rounds.c.id, part.check_id.is_(None), part.ends_part_id.is_(None),
                     or_(part.node_id.is_(None), place.path.like(above.path + "%")))
              .order_by(part.id.desc()).limit(1).correlate(rounds, place).scalar_subquery())
    placed = (select(rounds.c.id.label("round_id"), place.id.label("node_id"), newest.label("part_id"))
              .select_from(rounds).join(place, place.project_id == rounds.c.project_id))
    if node_ids is not None:
        placed = placed.where(place.id.in_(node_ids))
    return placed.cte("held_places").prefix_with("MATERIALIZED")


def _with_holder(stmt, part_id):
    """Join the deciding part, its ending and its holder's membership: who holds is a member with a part not given back."""
    deciding, ended, member = _DECIDING, _ENDED, _MEMBER
    return (stmt.outerjoin(deciding, deciding.id == part_id)
            .outerjoin(ended, ended.ends_part_id == func.coalesce(deciding.kept_part_id, deciding.id))
            .outerjoin(member, and_(member.person_id == deciding.holder_id, member.project_id == deciding.project_id,
                                    member.removed_at.is_(None), ended.id.is_(None))))


def place_holder(session, round_ids, node) -> dict[int, int | None]:
    """Return {running round: who holds this place there}, for a check that has no part of its own yet. One query."""
    rounds = select(Round.id, Round.project_id).where(Round.id.in_(round_ids), Round.status == "running").cte("held_rounds")
    placed = _placed(rounds, [node.id])
    stmt = select(placed.c.round_id, _MEMBER.person_id).select_from(placed)
    return {round_id: holder_id for round_id, holder_id in session.execute(_with_holder(stmt, placed.c.part_id))}
