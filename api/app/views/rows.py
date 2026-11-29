"""The table rows shared across pages: check rows and ticket rows.

Each function runs a fixed number of queries however many rows there are (no call per row): names, paths and tickets are
fetched in one batch for all rows together.
"""
from collections.abc import Callable

from sqlalchemy import ColumnElement, and_, case, exists, func, literal, select, true
from sqlalchemy.orm import Session, aliased

from app.infrastructure.errors import DomainError
from app.rounds.models import CheckState, Result, Round
from app.tickets.models import Ticket
from app.checks.models import CheckVersion, Node, Check, Step
from app.identity.models import Person
from app.views.shapes import CheckRow, PlaceChecks
from app.rounds import holders, parts
from app.rounds.counted import languages_recorded, languages_taken, lifted_block_in
from app.rounds.progress import in_scope, stored_progress
from app.tickets.tickets import ticket_briefs_for_checks
from app.projects.availability import away_ids
from app.projects.memberships import roles_of
from app.projects.work import worker_id


_STATE = aliased(CheckState)


def _check_rows_stmt(node_ids: list[int], rnd: Round | None, holder_of: bool = True):
    """Return the statement of `check_rows`, in tree order, its `partial` column and its holder column.

    One statement: a check with its current text, its first step, its result in the round and whether it is in scope.
    """
    blocker, lifted = aliased(Ticket), aliased(Result)
    round_id, status = (rnd.id, rnd.status) if rnd else (None, None)
    # A lifted block counts for nothing, so it is not the `Result` below; it only marks that a block lifted, in any of
    # the check's product languages.
    block_lifted = exists().where(lifted.check_id == Check.id, lifted_block_in(round_id, lifted))
    h = holders.held([round_id], node_ids) if holder_of and rnd is not None and rnd.status == "running" else None
    holder = h.c.holder_id if h is not None else literal(None)
    base = select(Check, CheckVersion.element, CheckVersion.check_type, Step.action, Result, blocker.code,
                  block_lifted, languages_taken(round_id, Check.id, status), languages_recorded(round_id, Check.id, status),
                  holder).select_from(Check)
    if h is not None:
        base = base.outerjoin(h, h.c.check_id == Check.id)
    stmt = (
        base
        .join(CheckVersion, and_(CheckVersion.check_id == Check.id, CheckVersion.version == Check.current_version))
        .join(Step, and_(Step.check_version_id == CheckVersion.id, Step.step_no == 1))
        .outerjoin(_STATE, and_(_STATE.round_id == round_id, _STATE.check_id == Check.id))
        .outerjoin(Result, Result.id == _STATE.result_id)
        .outerjoin(blocker, blocker.id == Result.blocked_by_ticket_id)
        .where(Check.node_id.in_(node_ids))
        .order_by(Check.sort_order, Check.id)
    )
    # The step count, how many are recorded, and "partial", with two aggregated joins in the same statement: no call per
    # check.
    stmt, steps_total, steps_recorded, partial = stored_progress(stmt)
    stmt = stmt.add_columns(steps_total, steps_recorded, partial, case((in_scope(rnd), True), else_=False))
    return stmt, partial, holder


# The result chips' rules, once; `ResultChips.tsx` draws them in this order. Each takes the round
# and the statement's `partial` column, and is a condition on `_check_rows_stmt`'s check and result.
CHIP_RULES: dict[str, Callable[[Round | None, ColumnElement], ColumnElement[bool]]] = {
    "all": lambda rnd, partial: true(),
    "pass": lambda rnd, partial: Result.result == "pass",
    "fail": lambda rnd, partial: Result.result == "fail",
    "note": lambda rnd, partial: Result.result == "note",
    "unclear": lambda rnd, partial: and_(Result.result == "unclear", Result.check_version >= Check.current_version),
    "blocked": lambda rnd, partial: Result.result == "blocked",
    "untested": lambda rnd, partial: and_(Result.id.is_(None), Check.is_active.is_(True), in_scope(rnd)),
    "retest": lambda rnd, partial: exists().where(Ticket.check_id == Check.id, Ticket.status == "awaiting_retest"),
    "changed": lambda rnd, partial: Result.check_version < Check.current_version,
    "partial": lambda rnd, partial: partial,
}


def chip_counts(session: Session, node_ids: list[int], rnd: Round | None) -> dict[str, int]:
    """Return each result chip's count over these places' checks: one aggregated statement, no row.

    It joins what the rules read alone: the check, its state in the round and the result the state names. `partial` is
    the state's, as `stored_progress` reads it for that result.
    """
    round_id = rnd.id if rnd else None
    partial = and_(Result.id.is_not(None), func.coalesce(_STATE.partial, False))
    counts = (select(*(func.count().filter(rule(rnd, partial)) for rule in CHIP_RULES.values())).select_from(Check)
              .outerjoin(_STATE, and_(_STATE.round_id == round_id, _STATE.check_id == Check.id))
              .outerjoin(Result, Result.id == _STATE.result_id)
              .where(Check.node_id.in_(node_ids)))
    return dict(zip(CHIP_RULES, session.execute(counts).one()))


def _kept(node_ids: list[int], rnd: Round | None, chip: str, held: str | None, person_id: int | None,
          holder_of: bool = True):
    """Return `_check_rows_stmt` kept to the checks a chip keeps and, with `held`, the person's or the pool's.

    `holder_of` False leaves out who holds each check when `held` does not ask for it: a count reads no holder.
    """
    stmt, partial, holder = _check_rows_stmt(node_ids, rnd, holder_of=holder_of or held is not None)
    stmt = stmt.where(CHIP_RULES[chip](rnd, partial))
    if held == "mine":
        stmt = stmt.where(holder == person_id)
    elif held == "pool":
        stmt = stmt.where(holder.is_(None), in_scope(rnd))
    return stmt


def check_rows(session: Session, node_ids: list[int], rnd: Round | None, chip: str = "all", held: str | None = None,
               person_id: int | None = None, offset: int = 0, limit: int | None = None,
               acts: Callable[[int | None], list[str]] | None = None) -> list[CheckRow]:
    """Return the checks of these nodes with their current text, their result in the round and whether they are in its scope.

    Three fixed queries. `rnd` is None when there is no round: every check is then in scope. A check with a product
    language left has its worst result so far and is partial, and its languages say "1 of 2". `chip` keeps the
    checks a result chip keeps (`CHIP_RULES`); `held` keeps the person's ("mine") or the pool's ("pool"), every check
    with None; `offset` and `limit` are a window of them, in tree order. `acts` gives the actions
    a check offers the person who asks, from its holder; none leaves each row with no action.
    """
    stmt = _kept(node_ids, rnd, chip, held, person_id).offset(offset).limit(limit)
    rows = session.execute(stmt).all()
    tickets = ticket_briefs_for_checks(session, [r[0].id for r in rows])
    out = []
    for (check, element, check_type, first_action, result, blocked_by, block_lifted, n_taken, n_languages, holder_id,
         n_total, n_recorded, is_partial, is_in_scope) in rows:
        check_tickets = tickets.get(check.id, [])
        out.append(CheckRow(
            id=check.id, code=check.code, node_id=check.node_id, check_kind=check.check_kind, element=element,
            check_type=check_type, first_action=first_action, is_active=check.is_active,
            result=result.result if result else None, severity=result.severity if result else None,
            note=result.note if result else None, blocked_by=blocked_by, block_lifted=block_lifted, tested_at=result.tested_at if result else None,
            tickets=check_tickets, awaiting_retest=any(i.status == "awaiting_retest" for i in check_tickets),
            text_changed=bool(result and result.check_version < check.current_version),
            created_at=check.created_at,
            steps_total=n_total, steps_recorded=n_recorded, partial=bool(is_partial), in_scope=bool(is_in_scope),
            languages_taken=n_taken, languages_recorded=n_languages, holder_id=holder_id,
            allowed_actions=acts(holder_id) if acts else [],
        ))
    return out


def place_checks(session: Session, rnd: Round | None, person: Person, node: Node, place_id: int, chip: str, scope: str,
                 offset: int, limit: int, at: str | None = None, centred: bool = False) -> PlaceChecks:
    """Return a window of one place's own checks on the page of `node`: the chip and the scope keep them, in tree order.

    The place is `node` or one under it. Under Mine the checks the person holds (an agent: its owner's,
    `work.worker_id`), under Pool those no one holds and the round counts; every check under All. With `at`, a code
    there, the window is the page of `limit` that holds it (`centred`: the window around it); a code not there leaves
    `offset`. A fixed number of statements: the place, the count, the index, the rows and their tickets.

    Raises:
        DomainError: NODE_NOT_FOUND.
    """
    place = session.scalar(select(Node).where(Node.id == place_id, Node.path.like(f"{node.path}%")))
    if place is None:
        raise DomainError("NODE_NOT_FOUND", node_id=place_id)
    held = None if scope == "all" else scope
    kept = _kept([place.id], rnd, chip, held, worker_id(person), holder_of=False).order_by(None)
    total = session.scalar(kept.with_only_columns(func.count()))
    if at is not None:
        ranked = kept.with_only_columns(Check.code, func.row_number().over(order_by=(Check.sort_order, Check.id))
                                        .label("n")).subquery()
        index = session.scalar(select(ranked.c.n).where(ranked.c.code == at))
        if index is not None:
            offset = max(0, index - 1 - limit // 2) if centred else (index - 1) // limit * limit
    acts = None
    if rnd is not None and rnd.status == "running":
        roles, away = roles_of(session, rnd.project_id, person.id), away_ids(session)

        def acts(holder: int | None) -> list[str]:
            """Return the actions a check held by this holder offers the person."""
            return parts.held_check_actions(session, rnd, holder, person, roles, away)
    rows = check_rows(session, [place.id], rnd, chip, held, worker_id(person), offset, limit, acts)
    return PlaceChecks(node_id=place.id, total=total, offset=offset, rows=rows)
