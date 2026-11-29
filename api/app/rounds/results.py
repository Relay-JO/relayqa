"""Recording a result: the rules of a request and the write of the row, and the check's answers about its rounds.

The tables `results` and `step_results` are the rounds' alone; the check's own rules stay in `checks`. A save
is two operations of this module and one answer of tickets between them (`workflows.record_result`): `check_save` checks
it, tickets says what it opens and which ticket a "blocked" waits for (`SaveAnswer`, a value this module takes and
tickets builds), and `write_result` writes it.
"""
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import Integer, Row, and_, column, exists, func, select, true, values
from sqlalchemy.orm import Session, aliased

from app.infrastructure.catalog import NOTE_SEVERITIES, RESULT_RANK, SEVERITIES, SEVERITY_RESULTS
from app.infrastructure.db import utcnow
from app.infrastructure.errors import DomainError
from app.rounds.models import CheckState, Result, ResultAttachment, Round, RoundProgress, StepResult
from app.checks.models import (
    Check,
    CheckVersion,
    Node,
    Step,
)
from app.projects.models import ProductLanguage
from app.identity.models import Person
from app.infrastructure.models import ResultValue, Severity
from app.rounds.shapes import NextTarget, ResultIn, StepResultIn, UnclearCheck
from app.rounds import holders, parts, state
from app.checks.checks import current_version, held_check
from app.rounds.counted import latest_in, takes_in_round, unclear_waiting, walked_checks
from app.checks.tree import crumbs_for_paths, depth_first, place_is_live
from app.infrastructure.errors import require_code
from app.projects.team import ball_out
from app.projects.product_languages import get_product_language
from app.rounds.progress import counted_in_round, in_scope
from app.rounds.result_attachments import link_to_result
from app.rounds.rounds import hold_running
from app.projects.availability import back_at_work
from app.projects.team import Ball, NO_TEAM, Team
from app.projects.team import teams as teams_of_projects


def _require_severity_fits(result: str, severity: str | None) -> None:
    """Refuse a severity the result does not take.

    Raises:
        DomainError: RESULT_SEVERITY_NOT_ASKED, RESULT_NOTE_SEVERITY_NOT_ALLOWED.
    """
    if not severity:
        return
    if result not in SEVERITY_RESULTS:
        raise DomainError("RESULT_SEVERITY_NOT_ASKED")
    if result == "note" and severity not in NOTE_SEVERITIES:
        raise DomainError("RESULT_NOTE_SEVERITY_NOT_ALLOWED")


def _require_valid_request(session: Session, data: ResultIn, step_count: int, scenario: bool) -> None:
    """Refuse a result request that breaks a rule of its own, before anything is written.

    The overall result and the severity must be known values, a "fail" needs a severity and is always a bug, an
    "unclear" needs the owner's question, and a step must exist in the check's current text and carry a known result
    that is never "blocked". A scenario's "fail" names its severities on its steps; a step's severity is a known value,
    and a failed step is a bug.

    Raises:
        DomainError: RESULT_VALUE_UNKNOWN, SEVERITY_UNKNOWN, RESULT_SEVERITY_REQUIRED, RESULT_UNCLEAR_NOTE_REQUIRED,
            RESULT_FAIL_IS_BUG.
    """
    require_code(session, ResultValue, data.result, "RESULT_VALUE_UNKNOWN", "result")
    if data.severity:
        require_code(session, Severity, data.severity, "SEVERITY_UNKNOWN", "severity")
    _require_severity_fits(data.result, data.severity)
    if data.result == "fail" and not data.severity and not scenario:
        raise DomainError("RESULT_SEVERITY_REQUIRED")
    if data.result == "unclear" and not (data.note or "").strip():
        raise DomainError("RESULT_UNCLEAR_NOTE_REQUIRED")
    if data.result == "fail" and data.ticket_kind not in (None, "bug"):
        raise DomainError("RESULT_FAIL_IS_BUG")
    for step in data.steps:
        _require_valid_step(session, step, step_count)


def _require_valid_step(session: Session, step: StepResultIn, step_count: int) -> None:
    """Refuse a step of a request that breaks a rule of its own (`_require_valid_request`).

    A joined step names no severity and no kind: it takes its host's.

    Raises:
        DomainError: RESULT_STEP_OUT_OF_RANGE, RESULT_VALUE_UNKNOWN, RESULT_BLOCKED_WHOLE_CHECK, SEVERITY_UNKNOWN,
            RESULT_FAIL_IS_BUG, RESULT_STEP_JOINED_TAKES_ITS_TICKETS.
    """
    if step.step_no > step_count:
        raise DomainError("RESULT_STEP_OUT_OF_RANGE", step_no=step.step_no)
    require_code(session, ResultValue, step.result, "RESULT_VALUE_UNKNOWN", "result")
    if step.result == "blocked":
        raise DomainError("RESULT_BLOCKED_WHOLE_CHECK")
    if step.severity:
        require_code(session, Severity, step.severity, "SEVERITY_UNKNOWN", "severity")
    _require_severity_fits(step.result, step.severity)
    if step.result == "fail" and step.ticket_kind not in (None, "bug"):
        raise DomainError("RESULT_FAIL_IS_BUG")
    if step.with_step is not None and (step.severity or step.ticket_kind):
        raise DomainError("RESULT_STEP_JOINED_TAKES_ITS_TICKETS", step_no=step.step_no, with_step=step.with_step)


def _require_join(opening: list[int], joins: dict[int, int], step_results: dict[int, str]) -> None:
    """Refuse a join to anything but an earlier step of the same result that opens its own ticket in this save.

    `opening` are the steps that open a ticket (`steps_that_open`), `joins` each joined step's host. A joined step as a
    host is refused, not followed to its own host: the UI never offers it.

    Raises:
        DomainError: RESULT_STEP_JOIN_INVALID.
    """
    for n, host in joins.items():
        if (n not in opening or host >= n or host not in opening or host in joins
                or step_results[host] != step_results[n]):
            raise DomainError("RESULT_STEP_JOIN_INVALID", step_no=n, with_step=host)


@dataclass(frozen=True)
class Opening:
    """One ticket a saved result opens: its step (None for the whole check), its kind and its severity.

    `joined` are the later steps of this save that joined it.
    """
    step_no: int | None
    kind: str
    severity: str
    joined: tuple[int, ...] = ()


@dataclass(frozen=True)
class SaveAnswer:
    """What tickets says about a save before it is written, for `write_result`.

    `opening_steps` are the steps whose bad result opens a ticket of its own, for a save judged step by step;
    `opens_whole` says the whole check opens one, for a save judged whole. `open_severities` are the severities of the
    check's open tickets, and `blocking_ticket_id` is the ticket a "blocked" result waits for.
    """
    opening_steps: list[int]
    opens_whole: bool
    open_severities: list[str]
    blocking_ticket_id: int | None


@dataclass(frozen=True)
class CheckedSave:
    """A save that rounds let through: what tickets needs to answer it and what `write_result` needs to write it.

    `by_step` are the final results of each step when the save is judged step by step (a scenario with a bad step),
    and None when it is judged whole. `blocked_by` is the code of the ticket a "blocked" result names, or None.
    `earlier` is the check's latest row in the round and the language, which the save replaces, and `earlier_steps`
    its steps when it was saved on the check's current text, which the new row carries forward; None when nothing
    carries. Read once, for the scenario rule and the carry forward. `held` is who holds the check and the part its balance is kept by (`state.holders`), worked out
    once for the holder's refusal and the state's post.
    """
    rnd: Round
    check: Check
    product_language: ProductLanguage | None
    element: str
    steps: list[Step]
    step_results: dict[int, str]
    by_step: dict[int, str] | None
    blocked_by: str | None
    earlier: Result | None
    earlier_steps: list[StepResult] | None
    held: dict[state.Pair, tuple[int | None, int | None]]

    @property
    def language(self) -> int | None:
        """Return the id of the product language the result is for, or None."""
        return self.product_language.id if self.product_language else None


@dataclass(frozen=True)
class SavedResult:
    """The result row a save wrote, with what tickets needs to open the tickets it opens and what its answer shows.

    `step_results` are the row's steps in their order and `attachment_ids` its attachments, as the save wrote them.
    """
    result: Result
    rnd: Round
    check: Check
    product_language: ProductLanguage | None
    element: str
    openings: list[Opening]
    step_notes: dict[int, str]
    steps: list[Step]
    step_results: list[StepResult]
    attachment_ids: list[int]
    at: datetime


def _openings(data: ResultIn, checked: CheckedSave, answer: SaveAnswer) -> list[Opening]:
    """Return the tickets this save opens, each with its kind and its severity, in step order.

    A scenario with a bad step opens one for each step that failed or got a note and that no open ticket covers, with
    the kind and the severity its step names, unless the step joins an earlier one's ticket; a field check, or a
    scenario's "note" with no bad step, opens one for the whole check, with the result's. Only "fail" and "note" open
    anything.

    Raises:
        DomainError: RESULT_STEP_SEVERITY_REQUIRED, RESULT_STEP_TICKET_KIND_REQUIRED, RESULT_SEVERITY_REQUIRED,
            RESULT_TICKET_KIND_REQUIRED.
    """
    if data.result not in ("fail", "note"):
        return []
    if checked.by_step is not None:
        step_results = checked.step_results
        asked = {step.step_no: step for step in data.steps}
        opening = answer.opening_steps
        joins = {n: step.with_step for n, step in asked.items() if step.with_step is not None}
        _require_join(opening, joins, step_results)
        out = []
        for n in (n for n in opening if n not in joins):
            step = asked.get(n)
            kind = "bug" if step_results[n] == "fail" else (step.ticket_kind if step else None)
            if kind is None:
                raise DomainError("RESULT_STEP_TICKET_KIND_REQUIRED", step_no=n)
            if not (step and step.severity):
                raise DomainError("RESULT_STEP_SEVERITY_REQUIRED", step_no=n)
            out.append(Opening(step_no=n, kind=kind, severity=step.severity,
                               joined=tuple(m for m in opening if joins.get(m) == n)))
        return out
    if not answer.opens_whole:
        return []
    kind = "bug" if data.result == "fail" else data.ticket_kind
    if kind is None:
        raise DomainError("RESULT_TICKET_KIND_REQUIRED")
    if not data.severity:
        raise DomainError("RESULT_SEVERITY_REQUIRED")
    return [Opening(step_no=None, kind=kind, severity=data.severity)]


def _most_severe(severities: list[str]) -> str | None:
    """Return the most severe of the severities given, by the catalog's order, or None for none."""
    order = [code for code, *_ in SEVERITIES]
    return min(severities, key=order.index) if severities else None


def _result_severity(data: ResultIn, openings: list[Opening], answer: SaveAnswer) -> str | None:
    """Return the severity the result keeps for its history and the round report.

    The one the request gives; else, for a "fail" or a "note", the most severe of the tickets it opens, of its steps, or,
    when every bad step is covered, of the check's open tickets. A "fail" with none of these is refused.

    Raises:
        DomainError: RESULT_SEVERITY_REQUIRED.
    """
    if data.severity or data.result not in SEVERITY_RESULTS:
        return data.severity
    severity = _most_severe([o.severity for o in openings] + [s.severity for s in data.steps if s.severity])
    if severity is None and data.result == "fail":
        severity = _most_severe(answer.open_severities)
        if severity is None:
            raise DomainError("RESULT_SEVERITY_REQUIRED")
    return severity


def _blocked_by_code(data: ResultIn) -> str | None:
    """Return the code of the ticket a "blocked" result names, or None when its reason is its note.

    Whether the ticket is open is tickets' to say (`SaveAnswer`).

    Raises:
        DomainError: RESULT_BLOCKED_REASON_REQUIRED for "blocked" with neither a note nor a ticket;
            RESULT_BLOCKED_BY_ONLY_WHEN_BLOCKED for a ticket with another result.
    """
    code = (data.blocked_by or "").strip()
    if data.result != "blocked":
        if code:
            raise DomainError("RESULT_BLOCKED_BY_ONLY_WHEN_BLOCKED")
        return None
    if not code and not (data.note or "").strip():
        raise DomainError("RESULT_BLOCKED_REASON_REQUIRED")
    return code or None


def in_scope_of(session: Session, check: Check, rnd: Round) -> bool:
    """Return whether the check is in the round's scope: one `exists` query."""
    return bool(session.scalar(select(exists().where(Check.id == check.id, in_scope(rnd)))))


def in_a_live_place(session: Session, check: Check) -> bool:
    """Return whether the check's section and every branch above it are active: one `exists` query."""
    return bool(session.scalar(select(exists().where(Node.id == check.node_id, place_is_live(Node)))))


def _result_language(session: Session, check: Check, rnd: Round, languages: list[ProductLanguage | None],
                     product_language_id: int | None) -> ProductLanguage | None:
    """Return the product language a result is for, once it is known the check takes it in the round; None for none.

    `languages` are the check's in the round (`languages_in_round`). One query, only to name a language refused.

    Raises:
        DomainError: RESULT_PRODUCT_LANGUAGE_REQUIRED for none given when the check takes languages;
            RESULT_PRODUCT_LANGUAGE_NOT_OF_CHECK for one the check does not take in the round.
    """
    if product_language_id is None:
        if languages == [None]:
            return None
        raise DomainError("RESULT_PRODUCT_LANGUAGE_REQUIRED")
    for p in languages:
        if p is not None and p.id == product_language_id:
            return p
    language = get_product_language(session, product_language_id)
    raise DomainError("RESULT_PRODUCT_LANGUAGE_NOT_OF_CHECK", code=check.code, name=language.name, number=rnd.number)


def _earlier(session: Session, check: Check, rnd: Round,
             language: int | None) -> tuple[Result | None, list[StepResult] | None]:
    """Return the check's latest row in the round and the language, and the steps a new row carries forward from it.

    A save on the text the earlier row was made on carries its steps and attachments forward, so the latest row is
    whole; on a new text the old steps were the old text's, and the new row starts afresh: None. One query, and one
    more for the steps of a row on the check's current text.
    """
    earlier = session.scalar(select(Result).where(latest_in(rnd.id, language), Result.check_id == check.id))
    if earlier is None or earlier.check_version != check.current_version:
        return earlier, None
    return earlier, list(session.scalars(select(StepResult).where(StepResult.result_id == earlier.id)))


def _carry_forward(session: Session, checked: CheckedSave, result: Result) -> tuple[dict[int, StepResult], list[int]]:
    """Copy what the earlier row carries forward onto the new row (`_earlier`).

    Returns:
        The new row's steps by step number, and the ids of the earlier row's attachments it links too.
    """
    earlier = checked.earlier
    if checked.earlier_steps is None:
        return {}, []
    copies = {}
    for s in checked.earlier_steps:
        copies[s.step_no] = StepResult(result_id=result.id, step_no=s.step_no, result=s.result, note=s.note)
        session.add(copies[s.step_no])
    return copies, list(session.scalars(select(ResultAttachment.attachment_id)
                                        .where(ResultAttachment.result_id == earlier.id).order_by(ResultAttachment.id)))


def check_save(session: Session, done_by: Person, code: str, data: ResultIn, rnd: Round | None) -> CheckedSave:
    """Check a save and hand over what tickets needs to answer it; nothing is written.

    The refusals come in a person's order: the round, the check, its place, its languages, its scope, the holder, the
    language, the request, the scenario.

    Raises:
        DomainError: CHECK_INACTIVE, CHECK_PLACE_INACTIVE; ROUND_CHECK_NOT_IN_ITS_LANGUAGES for a check that takes
            none of the round's languages; ROUND_CHECK_OUT_OF_SCOPE.
    """
    # Every check below reads the round, the check and its holder as a close, an edit or a take committed them;
    # a ticket close lifts blocked Results under this lock, so no Result row is held while waiting for it.
    rnd = hold_running(session, rnd)
    check = held_check(session, code)
    if not check.is_active:
        raise DomainError("CHECK_INACTIVE", code=check.code)
    if not in_a_live_place(session, check):
        raise DomainError("CHECK_PLACE_INACTIVE", code=check.code)
    languages = languages_in_round(session, check, rnd)
    if not languages:
        raise DomainError("ROUND_CHECK_NOT_IN_ITS_LANGUAGES", code=check.code, number=rnd.number)
    if not in_scope_of(session, check, rnd):
        raise DomainError("ROUND_CHECK_OUT_OF_SCOPE", code=check.code, number=rnd.number)
    # A result is recorded on a check in the person's own queue alone.
    held = state.holders(session, {(rnd.id, check.id)})
    holder, _kept = held.get((rnd.id, check.id), (None, None))
    parts.require_taken(session, holder, done_by, check.code)
    language = _result_language(session, check, rnd, languages, data.product_language_id)
    version, steps = current_version(session, check)
    _require_valid_request(session, data, len(steps), check.check_kind == "scenario")
    blocked_by = _blocked_by_code(data)
    earlier, earlier_steps = _earlier(session, check, rnd, language.id if language else None)
    worst_step, step_results = _check_scenario(check, data, len(steps), earlier_steps or [])
    by_step = step_results if check.check_kind == "scenario" and worst_step is not None else None
    return CheckedSave(rnd=rnd, check=check, product_language=language, element=version.element, steps=steps,
                       step_results=step_results, by_step=by_step, blocked_by=blocked_by, earlier=earlier,
                       earlier_steps=earlier_steps, held=held)


def write_result(session: Session, done_by: Person, checked: CheckedSave, data: ResultIn, answer: SaveAnswer) -> SavedResult:
    """Save the check's result in the round as a new row; the row before it stays as history.

    `checked` is `check_save`'s and `answer` is tickets' for it. The row, its steps and its attachments are written and
    the round's state is posted; the tickets it opens are tickets' to open (`SavedResult.openings`).
    """
    rnd, check, language, steps = checked.rnd, checked.check, checked.language, checked.steps
    # After the scenario rule: a "note" on a failed step is refused because it is better than the step, not because it
    # names no kind.
    openings = _openings(data, checked, answer)
    # "unclear" is a question about the check's text and "blocked" says it could not be checked, not a fault: no severity.
    severity = None if data.result in ("unclear", "blocked") else _result_severity(data, openings, answer)

    now = utcnow()
    back_at_work(session, done_by, now)
    earlier = checked.earlier
    if earlier is not None:
        # Before the new row: the unique index allows one latest row per check per round per product language.
        earlier.is_latest = False
        session.flush()
    result = Result(round_id=rnd.id, check_id=check.id, check_version=check.current_version, result=data.result,
                    severity=severity,
                    note=(data.note or "").strip() or None, tested_at=now, tester_id=done_by.id, is_latest=True,
                    blocked_by_ticket_id=answer.blocking_ticket_id, product_language_id=language)
    session.add(result)
    session.flush()
    existing, carried = _carry_forward(session, checked, result)
    attachment_ids = list(dict.fromkeys(carried + data.attachment_ids))
    link_to_result(session, result.id, attachment_ids)
    for step in data.steps:
        row = existing.get(step.step_no) or StepResult(result_id=result.id, step_no=step.step_no)
        row.result, row.note = step.result, (step.note or "").strip() or None
        existing[step.step_no] = row
        session.add(row)
    session.flush()
    state.post_result(session, [(rnd.id, check.id)], checked.held, result)
    return SavedResult(result=result, rnd=rnd, check=check, product_language=checked.product_language,
                       element=checked.element, openings=openings,
                       step_notes={n: s.note for n, s in existing.items() if s.note}, steps=steps,
                       step_results=[existing[n] for n in sorted(existing)], attachment_ids=attachment_ids, at=now)


def _check_scenario(check: Check, data: ResultIn, step_count: int,
                    earlier_steps: list[StepResult]) -> tuple[int | None, dict[int, str]]:
    """Apply the scenario rule to a result.

    The overall result is never better than the worst step ("not applicable" does not count), "pass" needs every step
    recorded, "fail" needs at least one failed step, and an overall result worse than every step needs a note saying
    what did not happen in the end. The steps are the final picture: what was saved earlier in this round on the
    check's current text in the same product language (`earlier_steps`), with the request's steps on top. It does not
    apply to a field check.

    Returns:
        The number of the worst bad step (the first on a tie) or None, and the final step results.

    Raises:
        DomainError: RESULT_BETTER_THAN_STEP, RESULT_FAIL_NEEDS_FAILED_STEP, RESULT_STEPS_INCOMPLETE and
            RESULT_WORSE_NOTE_REQUIRED.
    """
    results = {s.step_no: s.result for s in earlier_steps} | {s.step_no: s.result for s in data.steps}
    ranked = {n: RESULT_RANK[r] for n, r in results.items() if r in RESULT_RANK}
    if check.check_kind != "scenario" or data.result not in RESULT_RANK:
        return None, results
    if data.result == "fail" and "fail" not in results.values():
        raise DomainError("RESULT_FAIL_NEEDS_FAILED_STEP")
    worst = max(ranked.values(), default=None)
    worst_step = min((n for n, rank in ranked.items() if rank == worst), default=None)
    if worst is not None and RESULT_RANK[data.result] < worst:
        raise DomainError("RESULT_BETTER_THAN_STEP", step_no=worst_step, step_result=results[worst_step])
    if data.result == "pass" and len(results) < step_count:
        missing = [n for n in range(1, step_count + 1) if n not in results]
        raise DomainError("RESULT_STEPS_INCOMPLETE", missing=missing)
    if worst is not None and RESULT_RANK[data.result] > worst and not (data.note or "").strip():
        raise DomainError("RESULT_WORSE_NOTE_REQUIRED")
    return (worst_step if worst is not None and worst > 0 else None), results


def unclear_rows(session: Session, by_project: dict[int, Team],
                 project_ids: list[int] | None = None) -> list[tuple[Row, Ball]]:
    """Return the "unclear" checks of every running round, one row per check in check order, each with whose turn it is.

    The session's project, or these projects in the session that sees every project. Each row carries its project, its
    round's id and number, its starter, its writer, the question and the section path (`unclear_queue` reads the rest).
    The starter and the writer are an agent's owner when an agent started the round or wrote the text. `by_project` holds
    the projects' teams (`team.teams`). One query however many.
    """
    writer, starter = aliased(Person), aliased(Person)
    stmt = (select(Check.project_id, Check.code, Check.sort_order, Check.id, CheckVersion.element, Result.note,
                   Result.tested_at, Check.current_version, CheckVersion.created_by, Result.tester_id, Node.path,
                   Round.id.label("round_id"), Round.number,
                   func.coalesce(starter.owner_id, starter.id).label("started_by"),
                   func.coalesce(writer.owner_id, writer.id).label("writer_id")).select_from(Check)
            .join(Result, Result.check_id == Check.id)
            .join(Round, Round.id == Result.round_id)
            .join(starter, starter.id == Round.started_by)
            .join(CheckVersion, and_(CheckVersion.check_id == Check.id, CheckVersion.version == Check.current_version))
            .join(writer, writer.id == CheckVersion.created_by)
            .join(Node, Node.id == Check.node_id)
            .where(unclear_waiting()))
    if project_ids is not None:
        stmt = stmt.where(Check.project_id.in_(project_ids))
    rows = session.execute(stmt.distinct(Check.id).order_by(Check.id, Result.tested_at.desc(), Result.id.desc())).all()
    found = [(r, parts.unclear_ball(r.started_by, r.writer_id, by_project.get(r.project_id, NO_TEAM))) for r in rows]
    return sorted(found, key=lambda pair: (pair[0].sort_order, pair[0].id))


def unclear_queue(session: Session, waiting_for: Person | None = None) -> list[UnclearCheck]:
    """Return the "unclear" queue of every running round, one row per check, in check order.

    It holds every check whose latest result in a running round is "unclear" on its current text (not rewritten yet),
    with the question of its newest such result and that result's round, the section path, whose turn it is
    (`parts.unclear_ball`), and whether this is the second time: the current text is already a rewrite, and its writer
    is another person than the one who asked. With `waiting_for`, only the checks whose turn is that person's.
    Four queries however many.
    """
    by_project = teams_of_projects(session)
    rows = [(r, ball) for r, ball in unclear_rows(session, by_project)
            if waiting_for is None or ball.waits_for(waiting_for.id, by_project.get(r.project_id, NO_TEAM))]
    crumbs = crumbs_for_paths(session, [r.path for r, _ in rows])
    return [UnclearCheck(code=r.code, element=r.element, question=r.note or "", version=r.current_version,
                         round_number=r.number, ball=ball_out(ball),
                         rewritten_before=r.current_version > 1 and r.created_by != r.tester_id, crumbs=crumbs[r.path])
            for r, ball in rows]


def next_target(session: Session, check: Check, rnd: Round | None, person: Person | None = None) -> NextTarget | None:
    """Return where "save and next" goes in the current round, or None.

    The first unchecked check in the same branch after this one (then before it, if skipped); else the first unchecked
    check under the same parent in tree order (sibling branches and below them; a top section is its own parent); else
    nowhere. Only a check the person may record counts: theirs, no one's, or an away person's (`parts.free_holder`).
    Four queries at most.
    """
    if rnd is None:
        return None
    tested = walked_checks(rnd.id)
    node = session.get(Node, check.node_id)
    stmt = select(Check.code, Check.sort_order, Check.id)
    if person is not None and rnd.status == "running":
        h = holders.held([rnd.id], [node.id])
        stmt = (stmt.outerjoin(h, h.c.check_id == Check.id)
                .where(parts.free_holder(person, h.c.holder_id)))
    waiting = session.execute(stmt.where(
        Check.node_id == node.id, Check.is_active.is_(True), Check.id != check.id, in_scope(rnd),
        Check.id.not_in(tested)).order_by(Check.sort_order, Check.id)).all()
    if waiting:
        after = [code for code, order, cid in waiting if (order, cid) > (check.sort_order, check.id)]
        return NextTarget(code=(after or [waiting[0][0]])[0], node_id=node.id, node_title=node.title, same_node=True)
    root = session.get(Node, node.parent_id) if node.parent_id else node
    others = [n for n in session.scalars(select(Node).where(Node.path.like(f"{root.path}%"))) if n.id != node.id]
    code = next_untested(session, others, rnd, person)
    if code is None:
        return None
    target_node = session.execute(select(Node.id, Node.title).join(Check, Check.node_id == Node.id)
                                  .where(Check.code == code)).one()
    return NextTarget(code=code, node_id=target_node.id, node_title=target_node.title, same_node=False)


def next_untested(session: Session, subtree: list[Node], rnd: Round | None, person: Person | None = None) -> str | None:
    """Return the code of the first active check of the round's scope, in tree order, or None.

    Not checked in the round, and free for the person (`parts.free_holder`). Two statements however big the round: the
    places with a check left for the person, then their states a place at a time, in tree order, until the first.
    """
    places = [n.id for n in depth_first(subtree) if n.is_active]
    running = rnd is not None and person is not None and rnd.status == "running"
    if rnd is not None:
        # A balance whose `waiting` is above 0 holds a check not finished; a check not walked is not finished.
        left = set(session.scalars(select(RoundProgress.node_id).where(
            RoundProgress.round_id == rnd.id, RoundProgress.waiting > 0,
            parts.free_holder(person, RoundProgress.holder_id) if running else true())))
        places = [p for p in places if p in left]
    if not places:
        return None
    ranked = values(column("rank", Integer), column("node_id", Integer), name="places").data(list(enumerate(places)))
    # The order sits inside the subquery: PostgreSQL then reads the places in it and stops at the first that holds a
    # check. Written after the join, it reads every place first (480ms against 3ms on perf_p12).
    place = select(ranked.c.rank, ranked.c.node_id).order_by(ranked.c.rank).subquery()
    if rnd is None:
        first = select(Check.code).where(Check.node_id == place.c.node_id, Check.is_active.is_(True))
    else:
        # a running round keeps no row for a check with no result: its checks are the rule's
        first = select(Check.code).select_from(Check).outerjoin(CheckState, and_(
            CheckState.round_id == rnd.id, CheckState.check_id == Check.id))
        if running:
            h = holders.held([rnd.id], places)
            first = first.join(h, h.c.check_id == Check.id)
        first = first.where(Check.node_id == place.c.node_id, Check.is_active.is_(True), counted_in_round(rnd),
                            func.coalesce(CheckState.walked, False).is_(False),
                            parts.free_holder(person, h.c.holder_id) if running else true())
    first = first.order_by(Check.sort_order, Check.id).limit(1).lateral()
    return session.scalar(select(first.c.code).select_from(place).join(first, true()).order_by(place.c.rank).limit(1))


def languages_in_round(session: Session, check: Check, rnd: Round) -> list[ProductLanguage | None]:
    """Return the product languages the check takes in the round, in the languages' order.

    [None] for one result with no language, [] for a check that takes none of the round's languages. Two queries at
    most. With no round, `check_languages.languages_in_a_new_round` says the ones it would take in one started now.
    """
    if session.scalar(select(takes_in_round(rnd.id, check.id, None, rnd.status))):
        return [None]
    return list(session.scalars(select(ProductLanguage)
                                .where(takes_in_round(rnd.id, check.id, ProductLanguage.id, rnd.status))
                                .order_by(ProductLanguage.sort_order, ProductLanguage.id)))
