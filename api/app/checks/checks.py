"""The check engine.

Creation with an automatic code, editing as a new version that never erases the old one, and search.
"""
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import NamedTuple

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.infrastructure.db import utcnow
from app.infrastructure.errors import DomainError
from app.infrastructure.signals import publish
from app.infrastructure.models import ChangeReason, CheckType
from app.checks.models import CheckVersion, Node, Check, Step
from app.projects.models import ProductLanguage
from app.identity.models import Person
from app.checks.shapes import (
    CheckCreate,
    CheckOut,
    CheckUpdate,
    JoinedRound,
    SearchHit,
    StepIn,
)
from app.checks import check_log
from app.infrastructure import counters
from app.checks.tree import crumbs_for_paths, path_ids
from app.infrastructure.errors import require_code
from app.checks.check_languages import (
    add_new_check_languages, languages_of_check, require_languages, set_check_languages,
)
from app.projects.write_lock import hold_and_read, hold_write_lock

SEARCH_LIMIT = 5  # the bar's search panel shows 5 checks
# The reason of a rewrite that answers a tester's "unclear": a code of catalog.CHANGE_REASONS.
UNCLEAR = "unclear"


@dataclass(frozen=True)
class ChecksChanged:
    """Name the checks a write changed."""

    check_ids: list[int]


def get_check(session: Session, code: str) -> Check:
    """Return the check with this code.

    Raises:
        DomainError: CHECK_NOT_FOUND when no check has that code.
    """
    check = session.scalar(select(Check).where(Check.code == code.strip().upper()))
    if check is None:
        raise DomainError("CHECK_NOT_FOUND", code=code)
    return check


def get_checks(session: Session, codes: list[str]) -> list[Check]:
    """Return the checks with these codes, in the order given, each once whatever the case of its code, in one query.

    A code is trimmed and upper-cased as `get_check` does it, so `usr-001` and `USR-001` are one check.

    Raises:
        DomainError: CHECK_NOT_FOUND for the first code no check has, named as it is stored (trimmed, upper case).
    """
    wanted = list(dict.fromkeys(code.strip().upper() for code in codes))
    found = {check.code: check for check in session.scalars(select(Check).where(Check.code.in_(wanted)))}
    missing = next((code for code in wanted if code not in found), None)
    if missing is not None:
        raise DomainError("CHECK_NOT_FOUND", code=missing)
    return [found[code] for code in wanted]


def held_check(session: Session, code: str) -> Check:
    """Return the check with this code once the project's write lock is held, read again after the wait.

    The first step of a check's edit, and of a result's save after its round's: a check held in the session's identity
    map since before the wait would keep the text, the languages and the state another write committed.
    """
    return hold_and_read(session, lambda: get_check(session, code))


def _check_steps(kind: str, steps: list[StepIn]) -> None:
    """Check the step count against the check's kind: a field check is one step.

    Raises:
        DomainError: CHECK_FIELD_ONE_STEP for a field check with other than one step; CHECK_STEPS_REQUIRED for a
            scenario with no steps.
    """
    if not steps:
        raise DomainError("CHECK_STEPS_REQUIRED")
    if kind == "field" and len(steps) > 1:
        raise DomainError("CHECK_FIELD_ONE_STEP")


def related_ticket_codes(data: Iterable[CheckCreate | CheckUpdate]) -> set[str]:
    """Return the codes of the related tickets a write names, each as tickets keys it: trimmed and upper-case."""
    return {d.related_ticket_code.strip().upper() for d in data if d.related_ticket_code}


def _related_ticket_id(code: str | None, ticket_ids: Mapping[str, int]) -> int | None:
    """Return the id of the related ticket from its code, or None for no code.

    `ticket_ids` are the ids tickets found for the write's codes (`related_ticket_codes`).

    Raises:
        DomainError: TICKET_NOT_FOUND for a code with no id.
    """
    if not code:
        return None
    found = ticket_ids.get(code.strip().upper())
    if found is None:
        raise DomainError("TICKET_NOT_FOUND", code=code)
    return found


class _NewVersion(NamedTuple):
    """One version to write: the check, its text, its writer and the reason for the change with its note."""
    check: Check
    version: int
    element: str
    check_type: str
    steps: list[StepIn]
    writer_id: int
    change: tuple[str | None, str | None] = (None, None)


def _write_versions(session: Session, new: list[_NewVersion], at) -> list[CheckVersion]:
    """Write these versions and their steps in two inserts however many there are; the one writer of both tables."""
    rows = [CheckVersion(check_id=v.check.id, version=v.version, element=v.element.strip(), check_type=v.check_type,
                         change_reason=v.change[0], change_note=v.change[1], created_by=v.writer_id, created_at=at)
            for v in new]
    session.add_all(rows)
    session.flush()
    session.add_all(Step(check_version_id=row.id, step_no=step_no, action=step.action.strip(), expected=step.expected.strip())
                    for row, v in zip(rows, new, strict=True) for step_no, step in enumerate(v.steps, start=1))
    session.flush()
    return rows


def _write_version(session: Session, check: Check, version: int, element: str, check_type: str,
                   steps: list[StepIn], done_by: Person, at, change: tuple[str | None, str | None] = (None, None)
                   ) -> CheckVersion:
    """Write a new version of the check's text with its steps, and the reason for the change with its note."""
    return _write_versions(session, [_NewVersion(check, version, element, check_type, steps, done_by.id, change)], at)[0]


@dataclass
class NewCheckReferences:
    """References read together for creation validation, so a draft batch costs no read per row."""
    nodes: dict[int, Node]
    types: set[str]
    tickets: Mapping[str, int]  # the id of each related ticket by its code, as tickets found them
    languages: dict[int, ProductLanguage]


def new_references(session: Session, data: list[CheckCreate],
                   ticket_ids: Mapping[str, int] | None = None) -> NewCheckReferences:
    """Read a write's referenced places, types and languages in at most three queries; its tickets come as ids.

    `ticket_ids` are the ids tickets found for the write's related ticket codes (`related_ticket_code`s).
    """
    ids = {i for d in data if d.languages == "some" for i in d.product_language_ids}
    return NewCheckReferences(
        nodes={n.id: n for n in session.scalars(select(Node).where(Node.id.in_({d.node_id for d in data})))},
        types=set(session.scalars(select(CheckType.code).where(CheckType.code.in_({d.check_type for d in data})))),
        tickets=ticket_ids or {},
        languages={p.id: p for p in session.scalars(select(ProductLanguage).where(ProductLanguage.id.in_(ids)))} if ids else {})


def validate_new(session: Session, data: CheckCreate, references: NewCheckReferences | None = None) -> Node:
    """Validate a new check or draft before writing; a batch supplies references read together.

    Raises:
        DomainError: NODE_NOT_FOUND, CHECK_TYPE_UNKNOWN, TICKET_NOT_FOUND.
    """
    refs = references or new_references(session, [data])
    node = refs.nodes.get(data.node_id)
    if node is None:
        raise DomainError("NODE_NOT_FOUND", node_id=data.node_id)
    if data.check_type not in refs.types:
        raise DomainError("CHECK_TYPE_UNKNOWN", check_type=data.check_type)
    _check_steps(data.check_kind, data.steps)
    if data.related_ticket_code and data.related_ticket_code.strip().upper() not in refs.tickets:
        raise DomainError("TICKET_NOT_FOUND", code=data.related_ticket_code)
    require_languages(session, data.languages, data.product_language_ids, refs.languages)
    return node


def validate_batch(session: Session, data: list[CheckCreate], lang: str,
                   ticket_ids: Mapping[str, int] | None = None) -> tuple[dict[int, Node], NewCheckReferences]:
    """Under the project's lock, validate each check in order, the first refusal naming its place in the batch.

    Raises:
        DomainError: CHECK_BATCH_REFUSED with the number, element and localized reason.
    """
    hold_write_lock(session)
    refs = new_references(session, data, ticket_ids)
    nodes = {}
    for number, check in enumerate(data, start=1):
        try:
            nodes[check.node_id] = validate_new(session, check, refs)
        except DomainError as refused:
            raise DomainError("CHECK_BATCH_REFUSED", number=number, element=check.element,
                              reason=refused.message(lang)) from refused
    return nodes, refs


class NewCheck(NamedTuple):
    """A check to create, the person who is its writer, and its related ticket by id when the text names no code."""
    writer_id: int
    data: CheckCreate
    related_ticket_id: int | None = None


def _section_prefixes(session: Session, nodes: list[Node]) -> dict[int, str]:
    """Return {node id: its section's code prefix} in one query."""
    roots = {node.id: path_ids(node.path)[0] for node in nodes}
    prefixes = dict(session.execute(select(Node.id, Node.code_prefix).where(Node.id.in_(set(roots.values())))).all())
    return {node_id: prefixes[root_id] for node_id, root_id in roots.items()}


def _numbered_codes(nodes: list[Node], prefixes: dict[int, str], taken: dict[str, int], wanted: Counter) -> list[str]:
    """Return each new check's code, the numbers of a section running on in the checks' order."""
    number = {scope: last - wanted[scope] for scope, last in taken.items()}
    codes = []
    for node in nodes:
        scope = counters.check_scope(prefixes[node.id])
        number[scope] += 1
        codes.append(counters.code(prefixes[node.id], number[scope]))
    return codes


def create_many(session: Session, new: list[NewCheck], at: datetime, *, references: NewCheckReferences | None = None,
                ticket_ids: Mapping[str, int] | None = None) -> list[Check]:
    """Create these checks in their order, each with a code from its section and its first version.

    The one way a check is created, in a fixed number of statements however many there are.
    """
    # The project's write lock before the check counter's row, the order every write holds them in.
    hold_write_lock(session)
    refs = references or new_references(session, [n.data for n in new], ticket_ids)
    nodes = [validate_new(session, n.data, refs) for n in new]
    prefixes = _section_prefixes(session, nodes)
    wanted = Counter(counters.check_scope(prefixes[node.id]) for node in nodes)
    codes = _numbered_codes(nodes, prefixes, counters.take_many(session, wanted), wanted)
    last = dict(session.execute(select(Check.node_id, func.max(Check.sort_order))
                                .where(Check.node_id.in_({node.id for node in nodes})).group_by(Check.node_id)).all())
    checks = []
    for n, node, code in zip(new, nodes, codes, strict=True):
        last[node.id] = last.get(node.id, 0) + 1
        ticket_id = refs.tickets[n.data.related_ticket_code.strip().upper()] if n.data.related_ticket_code else n.related_ticket_id
        checks.append(Check(node_id=node.id, code=code, check_kind=n.data.check_kind, current_version=1,
                            languages=n.data.languages, related_ticket_id=ticket_id,
                            sort_order=last[node.id], created_by=n.writer_id, created_at=at))
    session.add_all(checks)
    session.flush()
    _write_versions(session, [_NewVersion(c, 1, n.data.element, n.data.check_type, n.data.steps, n.writer_id)
                              for c, n in zip(checks, new, strict=True)], at)
    add_new_check_languages(session, [(c, list(dict.fromkeys(n.data.product_language_ids)))
                                      for c, n in zip(checks, new, strict=True) if n.data.languages == "some"])
    check_log.record_many(session, [(c, n.writer_id) for c, n in zip(checks, new, strict=True)], "created", at)
    publish(session, ChecksChanged([c.id for c in checks]))
    return checks


def create_check(session: Session, done_by: Person, data: CheckCreate, at=None,
                 ticket_ids: Mapping[str, int] | None = None) -> Check:
    """Create a check, with an automatic code from the section's prefix, as its first version."""
    return create_many(session, [NewCheck(done_by.id, data)], at or utcnow(), ticket_ids=ticket_ids)[0]


def create_batch(session: Session, done_by: Person, data: list[CheckCreate], lang: str,
                 ticket_ids: Mapping[str, int]) -> tuple[list[Check], datetime]:
    """Validate the whole batch, then create it and return the checks and their shared write time."""
    _, references = validate_batch(session, data, lang, ticket_ids)
    at = utcnow()
    made = create_many(session, [NewCheck(done_by.id, check) for check in data], at, references=references)
    return made, at


def check_out(check: Check, joined: list[JoinedRound] | None = None) -> CheckOut:
    """Return the check after the change: what it is now, and the running rounds the act's checks joined."""
    return CheckOut(code=check.code, node_id=check.node_id, check_kind=check.check_kind, is_active=check.is_active,
                    current_version=check.current_version, joined=joined or [])


def batch_out(made: list[Check], joined: list[JoinedRound]) -> list[CheckOut]:
    """Return a batch's checks in its order; the toast is one for the act, so its count rides on the first alone."""
    return [check_out(check, joined if number == 0 else None) for number, check in enumerate(made)]


def current_version(session: Session, check: Check) -> tuple[CheckVersion, list[Step]]:
    """Return the check's current version and its steps."""
    version = session.scalar(select(CheckVersion).where(CheckVersion.check_id == check.id,
                                                       CheckVersion.version == check.current_version))
    steps = list(session.scalars(select(Step).where(Step.check_version_id == version.id)
                                 .order_by(Step.step_no)))
    return version, steps


def update_check(session: Session, done_by: Person, check: Check, data: CheckUpdate,
                 ticket_ids: Mapping[str, int] | None = None) -> Check:
    """Edit the check; `ticket_ids` are the ids tickets found for the related ticket code it names.

    The caller read the check under the project's write lock (`held_check`); it is edited here (`_edit`).
    """
    return _edit(session, done_by, check, data, ticket_ids)


def _edit(session: Session, done_by: Person, check: Check, data: CheckUpdate, ticket_ids: Mapping[str, int] | None) -> Check:
    """Edit the check, which the caller read under the project's write lock.

    A text change (element, check type or steps) is saved as a new version with the reason for the change; the old one
    and its results stay. A request that changes no text ignores the reason. A change of product languages is not a
    change of the text: no new version, no reason.

    Raises:
        DomainError: CHECK_TYPE_UNKNOWN when the check type is not a lookup code.
    """
    version, steps = current_version(session, check)
    kind = data.check_kind or check.check_kind
    element = data.element.strip() if data.element is not None else version.element
    check_type = data.check_type or version.check_type
    require_code(session, CheckType, check_type, "CHECK_TYPE_UNKNOWN", "check_type")
    new_steps = data.steps if data.steps is not None else [StepIn(action=s.action, expected=s.expected) for s in steps]
    _check_steps(kind, new_steps)
    old_text = (version.element, version.check_type, [(s.action, s.expected) for s in steps])
    new_text = (element, check_type, [(s.action.strip(), s.expected.strip()) for s in new_steps])
    changed = new_text != old_text
    change = _change_reason(session, data) if changed else (None, None)
    check.check_kind = kind
    if "related_ticket_code" in data.model_fields_set:
        check.related_ticket_id = _related_ticket_id(data.related_ticket_code, ticket_ids or {})
    if changed:
        check.current_version += 1
        _write_version(session, check, check.current_version, element, check_type, new_steps, done_by, utcnow(), change)
    if data.model_fields_set & {"languages", "product_language_ids"}:
        _update_languages(session, check, data, done_by)
    session.flush()
    publish(session, ChecksChanged([check.id]))
    return check


def rewrite_unclear_check(session: Session, done_by: Person, check: Check, data: CheckUpdate,
                          ticket_ids: Mapping[str, int] | None = None) -> Check:
    """Rewrite a check a tester found unclear: a new version whose reason is "unclear", its note the answer.

    The caller read the check under the project's write lock (`held_check`).

    A rewrite that changes no text is refused, where `update_check` lets it pass: it would write no version and drop
    the answer, and the tester's question would stay open. The REST edit keeps its rule.

    Raises:
        DomainError: CHECK_TEXT_UNCHANGED, and every error of `update_check`.
    """
    before = check.current_version
    _edit(session, done_by, check, data.model_copy(update={"change_reason": UNCLEAR}), ticket_ids)
    if check.current_version == before:
        raise DomainError("CHECK_TEXT_UNCHANGED")
    return check


def _update_languages(session: Session, check: Check, data: CheckUpdate, done_by: Person) -> None:
    """Change the check's product languages by what the request names; what it leaves out stays as it is.

    A request that names languages and does not say which choice means some, so the list is never dropped silently.
    A change writes a line of the check log; a request that changes nothing writes none.
    """
    current = languages_of_check(session, [check.id]).get(check.id, [])
    before = (check.languages, set(current))
    named = data.product_language_ids
    languages = data.languages if data.languages is not None else ("some" if named is not None else check.languages)
    if named is None:
        named = list(current)
    set_check_languages(session, check, languages, named)
    if (check.languages, set(named) if check.languages == "some" else set()) != before:
        check_log.record(session, check, "languages", done_by, utcnow())


def _change_reason(session: Session, data: CheckUpdate) -> tuple[str, str | None]:
    """Return the reason for the change of a check's text and its note, trimmed (an empty note is none).

    Raises:
        DomainError: CHANGE_REASON_REQUIRED, CHANGE_REASON_UNKNOWN, CHANGE_REASON_NOTE_REQUIRED for "other" with no note.
    """
    if not data.change_reason:
        raise DomainError("CHANGE_REASON_REQUIRED")
    require_code(session, ChangeReason, data.change_reason, "CHANGE_REASON_UNKNOWN", "change_reason")
    note = (data.change_note or "").strip() or None
    if data.change_reason == "other" and note is None:
        raise DomainError("CHANGE_REASON_NOTE_REQUIRED")
    return data.change_reason, note


def set_check_active(session: Session, done_by: Person, check: Check, active: bool) -> Check:
    """Deactivate the check, or reactivate it; the caller read it under the project's write lock (`held_check`).

    A deactivated check leaves future rounds and keeps its results. A change writes a line of the check log with the
    person and the time; setting the state it already has writes none.
    """
    changed = check.is_active != active
    check.is_active = active
    session.flush()
    if changed:
        check_log.record(session, check, "activated" if active else "deactivated", done_by, utcnow())
    publish(session, ChecksChanged([check.id]))
    return check


def search_checks(session: Session, q: str) -> list[SearchHit]:
    """Search by check code or current text (element, steps, expected).

    Return up to SEARCH_LIMIT hits, matching codes first.
    """
    q = q.strip()
    if not q:
        return []
    like = f"%{q}%"
    first_step = select(Step.action).where(Step.check_version_id == CheckVersion.id, Step.step_no == 1) \
        .scalar_subquery()
    matching_steps = select(Step.id).where(Step.check_version_id == CheckVersion.id,
                                               or_(Step.action.ilike(like), Step.expected.ilike(like)))
    stmt = (
        select(Check.code, CheckVersion.element, first_step, Node.path)
        .join(CheckVersion, and_(CheckVersion.check_id == Check.id, CheckVersion.version == Check.current_version))
        .join(Node, Node.id == Check.node_id)
        .where(Check.is_active.is_(True),
               or_(Check.code.ilike(like), CheckVersion.element.ilike(like), matching_steps.exists()))
        .order_by(Check.code.ilike(f"{q.upper()}%").desc(), Check.code)
        .limit(SEARCH_LIMIT)
    )
    rows = session.execute(stmt).all()
    crumbs = crumbs_for_paths(session, [r[3] for r in rows])
    return [SearchHit(code=code, element=element, first_action=action or "", crumbs=crumbs[path])
            for code, element, action, path in rows]
