"""The check page: one check with its versions, its results across rounds, its tickets and its product languages."""
from sqlalchemy import not_, or_, select
from sqlalchemy.orm import Session

from app.infrastructure.i18n import DEFAULT_LANG
from app.rounds.models import Result, Round, StepResult
from app.tickets.models import Ticket
from app.checks.models import Check, CheckVersion, Node, Step
from app.projects.models import ProductLanguage
from app.identity.models import Person
from app.views.shapes import (
    BlockLifted, CheckDetail, CheckHistory, CheckLanguageResult, CheckVersionOut, HeldElsewhere, RoundHistoryRow,
    ResultOut, StepOut, StepResultOut,
)
from app.releases.shapes import Stamp
from app.infrastructure.shapes import AttachmentOut
from app.projects.shapes import Ref
from app.rounds import holders, parts
from app.rounds.result_attachments import attachments_for_results
from app.rounds.results import SavedResult, in_a_live_place, in_scope_of, languages_in_round, next_target
from app.rounds.counted import earlier_result_in, latest_result_in, results_in_rounds
from app.checks.tree import crumbs_for_paths, is_live
from app.checks.checks import get_check
from app.identity.people import display_name, names_by_id
from app.checks.check_languages import chosen_languages, languages_in_a_new_round
from app.rounds.progress import finished_checks, in_running_round
from app.rounds.rounds import rounds_on_page
from app.tickets.tickets import new_ticket_at, open_tickets_for_check, ticket_brief, ticket_briefs_for_checks


def _neighbours(codes: list[str], code: str) -> tuple[str | None, str | None]:
    """Return the check codes before and after `code` among its branch's `codes`, in their order."""
    i = codes.index(code)
    return (codes[i - 1] if i > 0 else None, codes[i + 1] if i + 1 < len(codes) else None)


def _held_elsewhere(session: Session, check: Check, rnd: Round | None, person: Person,
                    names: dict[int, str]) -> list[HeldElsewhere]:
    """Return the checks of the check's branch that wait for a result in an available colleague's queue, by holder.

    Only while the round runs. A check with a result that counts, one nobody holds, the person's own and an away
    person's are left out (`parts.free_holder` says which are free). Two queries.
    """
    if rnd is None or rnd.status != "running":
        return []
    h = holders.held([rnd.id], [check.node_id])
    rows = session.execute(
        select(Check.id, Check.code, h.c.holder_id).join(h, h.c.check_id == Check.id)
        .where(Check.node_id == check.node_id, is_live(), in_running_round(rnd.id, rnd.scope),
               not_(parts.free_holder(person, h.c.holder_id)))  # held by another person who is available
        .order_by(Check.sort_order, Check.id)).all()
    finished = finished_checks(session, [rnd.id])
    held: dict[int, list[str]] = {}
    for check_id, held_code, holder in rows:
        if (rnd.id, check_id) not in finished:
            held.setdefault(holder, []).append(held_code)
    return [HeldElsewhere(name=names[holder], codes=codes) for holder, codes in held.items()]


def check_detail(session: Session, check: Check, node: Node, rnd: Round | None, person: Person, roles: frozenset[str],
                 lang: str = DEFAULT_LANG) -> CheckDetail:
    """Return the full check page of the check and its place, which the caller found.

    It holds the current text, its versions, its result, its history across rounds, its tickets, and its product
    languages with the latest result of each in the round in view.
    """
    names = names_by_id(session, lang)
    versions = list(session.scalars(select(CheckVersion).where(CheckVersion.check_id == check.id)
                                    .order_by(CheckVersion.version)))
    steps_by_version: dict[int, list[StepOut]] = {}
    for s in session.scalars(select(Step).where(Step.check_version_id.in_([v.id for v in versions]))
                             .order_by(Step.step_no)):
        steps_by_version.setdefault(s.check_version_id, []).append(
            StepOut(step_no=s.step_no, action=s.action, expected=s.expected))
    version_out = [CheckVersionOut(version=v.version, element=v.element, check_type=v.check_type,
                              steps=steps_by_version.get(v.id, []),
                              created=Stamp(at=v.created_at, by=names[v.created_by]),
                              change_reason=v.change_reason, change_note=v.change_note) for v in versions]

    rounds, history_total = rounds_on_page(session, [])
    # the round in view keeps its result, though it may be older than the history's page
    read_in = [r.id for r in rounds] + ([rnd.id] if rnd else [])
    results = list(session.scalars(select(Result).where(Result.check_id == check.id, results_in_rounds(check.id, read_in))))
    earlier = list(session.scalars(
        select(Result).where(Result.check_id == check.id, earlier_result_in(rnd.id if rnd else None))
        .order_by(Result.tested_at.desc(), Result.id.desc())))
    choice, named = chosen_languages(session, check)
    taken = languages_in_round(session, check, rnd) if rnd else languages_in_a_new_round(session, check, named)
    languages = [p for p in taken if p is not None]
    # where a note opens a new ticket, by the save's own rule: one query, the check's open tickets
    opening = new_ticket_at(open_tickets_for_check(session, check.id), [p.id if p else None for p in taken],
                          len(version_out[check.current_version - 1].steps))
    # Each language's latest save, counted or not: a lifted block shows as itself.
    latest = ({r.product_language_id: r for r in session.scalars(
        select(Result).where(Result.check_id == check.id, latest_result_in(rnd.id)))} if languages and rnd else {})
    shown = results_out(session, results + earlier + list(latest.values()), names)
    result_by_round = {r.round_id: shown[r.id] for r in results}

    siblings = list(session.scalars(select(Check.code).where(
        Check.node_id == check.node_id, or_(Check.is_active.is_(True), Check.id == check.id))
        .order_by(Check.sort_order, Check.id)))
    prev_code, next_code = _neighbours(siblings, check.code)
    # A lifted block counts for nothing, so it is read from the earlier saves of the round: no query of its own.
    lifted = next((r for r in earlier if r.is_latest and r.block_lifted_at), None)
    block_lifted = BlockLifted(at=lifted.block_lifted_at, ticket=shown[lifted.id].blocked_by) if lifted else None
    related = None
    if check.related_ticket_id:
        ticket = session.get(Ticket, check.related_ticket_id)
        related = ticket_brief(ticket, None)
    return CheckDetail(
        id=check.id, code=check.code, check_kind=check.check_kind, is_active=check.is_active, node_id=node.id,
        crumbs=crumbs_for_paths(session, [node.path])[node.path],
        current=version_out[check.current_version - 1], versions=version_out,
        created=Stamp(at=check.created_at, by=names[check.created_by]),
        position=siblings.index(check.code) + 1, siblings_total=len(siblings), prev_code=prev_code,
        next_code=next_code, next_target=next_target(session, check, rnd, person), current_result=result_by_round.get(rnd.id) if rnd else None,
        history=[RoundHistoryRow(round_id=r.id, round_number=r.number, round_status=r.status,
                                 result=result_by_round.get(r.id)) for r in rounds],
        history_total=history_total,
        tickets=ticket_briefs_for_checks(session, [check.id]).get(check.id, []), related_ticket=related,
        languages=choice, product_language_ids=named,
        in_scope=in_scope_of(session, check, rnd) if rnd else None,
        place_is_live=in_a_live_place(session, check),
        not_in_round_languages=bool(rnd and rnd.status == "running" and not taken),
        earlier_results=[shown[r.id] for r in earlier], block_lifted=block_lifted,
        product_languages=[CheckLanguageResult(
            product_language=Ref(id=p.id, name=p.name),
            result=shown[latest[p.id].id] if p.id in latest else None) for p in languages],
        new_ticket_at=opening,
        holder_id=parts.holders(session, rnd, [check.id]).get(check.id) if rnd and rnd.status == "running" else None,
        allowed_actions=parts.check_actions(session, rnd, check, person, roles),
        held_elsewhere=_held_elsewhere(session, check, rnd, person, names),
    )


def results_out(session: Session, results: list[Result], names: dict[int, str]) -> dict[int, ResultOut]:
    """Build the shapes of several results with their attachments and steps, as {result_id: ResultOut}.

    `names` are the people's (`names_by_id`). Two queries however many, a third when a result names the ticket that
    blocks it, and a fourth when one is for a product language.
    """
    if not results:
        return {}
    ids = [r.id for r in results]
    numbers = dict(session.execute(select(Round.id, Round.number).where(
        Round.id.in_({r.round_id for r in results}))).all())
    images = attachments_for_results(session, ids)
    blockers = {r.blocked_by_ticket_id for r in results if r.blocked_by_ticket_id}
    blocker_codes = dict(session.execute(select(Ticket.id, Ticket.code).where(Ticket.id.in_(blockers))).all()) if blockers else {}
    spoken = {r.product_language_id for r in results if r.product_language_id}
    languages = ({p.id: Ref(id=p.id, name=p.name) for p in session.scalars(
        select(ProductLanguage).where(ProductLanguage.id.in_(spoken)))} if spoken else {})
    step_rows: dict[int, list[StepResult]] = {}
    for s in session.scalars(select(StepResult).where(StepResult.result_id.in_(ids)).order_by(StepResult.step_no)):
        step_rows.setdefault(s.result_id, []).append(s)
    return {r.id: _result_out(r, numbers[r.round_id], names[r.tester_id], images.get(r.id, []),
                              blocker_codes.get(r.blocked_by_ticket_id), step_rows.get(r.id, []),
                              languages.get(r.product_language_id)) for r in results}


def saved_result_out(session: Session, saved: SavedResult, tester: Person, lang: str) -> ResultOut:
    """Build the shape of the result a save wrote from what the save holds.

    The round, the tester, the language and the steps are the save's; only its attachments are read, when it has
    some, and the code of the ticket that blocks it, when one does.
    """
    r = saved.result
    images = attachments_for_results(session, [r.id]).get(r.id, []) if saved.attachment_ids else []
    blocker = (session.scalar(select(Ticket.code).where(Ticket.id == r.blocked_by_ticket_id))
               if r.blocked_by_ticket_id else None)
    language = saved.product_language
    return _result_out(r, saved.rnd.number, display_name(tester, lang), images, blocker, saved.step_results,
                       Ref(id=language.id, name=language.name) if language else None)


def _result_out(r: Result, round_number: int, tester_name: str, images: list[AttachmentOut], blocked_by: str | None,
                steps: list[StepResult], language: Ref | None) -> ResultOut:
    """Return a result's shape from its row and what it names: the one form of a result in every answer."""
    return ResultOut(round_id=r.round_id, round_number=round_number, check_version=r.check_version,
                     result=r.result, severity=r.severity, note=r.note, blocked_by=blocked_by,
                     tested=Stamp(at=r.tested_at, by=tester_name), attachments=images,
                     steps=[StepResultOut(step_no=s.step_no, result=s.result, note=s.note) for s in steps],
                     product_language=language)


def check_history(session: Session, code: str, offset: int, lang: str = DEFAULT_LANG) -> CheckHistory:
    """Return the next rounds of a check's history from `offset`, newest first, each with its result there.

    The check page's "Show more": a page of the project's rounds (`rounds.rounds_on_page`), and
    the check's results in them alone.
    """
    check = get_check(session, code)
    rounds, total = rounds_on_page(session, [], max(offset, 0))
    results = list(session.scalars(select(Result).where(Result.check_id == check.id,
                                                        results_in_rounds(check.id, [r.id for r in rounds]))))
    out = results_out(session, results, names_by_id(session, lang))
    by_round = {r.round_id: out[r.id] for r in results}
    return CheckHistory(rows=[RoundHistoryRow(round_id=r.id, round_number=r.number, round_status=r.status,
                                              result=by_round.get(r.id)) for r in rounds], total=total, offset=offset)
