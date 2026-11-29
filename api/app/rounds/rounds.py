"""The round engine.

Start rounds (several at once, one per environment) and close them, a round's scope, build, environment and release,
add a product language to a running round, the prerequisites ticked in each round, and each round's counters.
"""
from collections import Counter
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import Integer, String, and_, cast, delete, exists, func, null, or_, select
from sqlalchemy.orm import Session

from app.infrastructure import permissions
from app.infrastructure.db import utcnow
from app.infrastructure.errors import DomainError
from app.infrastructure.i18n import DEFAULT_LANG, text
from app.rounds.models import (
    CheckState,
    Round,
    RoundLanguage,
    RoundPrerequisite,
    RoundProgress,
    RoundScopeCheck,
    RoundScopeNode,
    RoundView,
)
from app.checks.models import (
    Check,
    Node,
)
from app.releases.models import Release
from app.projects.models import Environment, ProductLanguage
from app.identity.models import Person
from app.rounds.shapes import (
    CheckAt,
    Counts,
    SectionHolder,
    SectionRow,
    RoundBrief,
    RoundCreate,
    RoundSections,
    RoundLanguagePreview,
    RoundMenu,
    RoundMenuRow,
    RoundOut,
    RoundsPage,
    RoundScopeIn,
    RoundUpdate,
)
from app.checks.shapes import Crumb
from app.projects.shapes import Ref
from app.infrastructure import counters
from app.releases import releases
from app.rounds import holders, parts, state
from app.projects import environments
from app.identity.people import names_by_id
from app.projects.write_lock import hold_and_read, hold_write_lock
from app.projects.product_languages import get_product_language
from app.rounds.progress import (
    in_running_round, live_check_total, partial_codes, progress_of_round, progress_of_rounds, round_counts_place,
)
from app.checks.tree import depth_first, get_nodes, get_prerequisite, is_live, path_ids
from app.projects.work import is_mine, worker_id
from app.checks.checks import get_checks

# How many closed rounds a list of rounds carries at first, and each "Show more" adds.
ROUNDS_SHOWN = 10



def get_round(session: Session, round_id: int) -> Round:
    """Return the round with this id.

    Raises:
        DomainError: ROUND_NOT_FOUND when no round has that id.
    """
    rnd = session.get(Round, round_id)
    if rnd is None:
        raise DomainError("ROUND_NOT_FOUND", round_id=round_id)
    return rnd


def last_starts(session: Session, release_ids: list[int]) -> dict[int, datetime]:
    """Return when the last round of each release started, by release id; a release with no round is left out. One query."""
    return dict(session.execute(select(Round.release_id, func.max(Round.started_at))
                                .where(Round.release_id.in_(release_ids)).group_by(Round.release_id)).all())


def lowest_running_number(session: Session, release_id: int) -> int | None:
    """Return the number of the lowest-numbered round of the release that still runs, or None: one query."""
    return session.scalar(select(Round.number).where(Round.release_id == release_id, Round.status == "running")
                          .order_by(Round.number).limit(1))


def dropping_round(session: Session, release_id: int, given_at: datetime) -> int | None:
    """Return the number of the first round of the release that started at or after a verdict was given: one query."""
    return session.scalar(select(Round.number).where(Round.release_id == release_id, Round.started_at >= given_at)
                          .order_by(Round.number).limit(1))


def round_for(session: Session, person: Person) -> Round | None:
    """Return the round a request by this person reads and records in, or None: the round in view.

    It is the round the person entered, whatever its status (a closed round may be viewed, and `require_running` still
    refuses a write in it); with none entered, the running round when exactly one runs; otherwise None. Every command
    that needs a round asks here, once, and hands the round down; no engine looks one up. At most two queries.
    """
    viewed = session.scalar(select(Round).join(RoundView, and_(RoundView.project_id == Round.project_id,
                                                               RoundView.round_id == Round.id))
                            .where(RoundView.person_id == person.id))
    if viewed is not None:
        return viewed
    running = list(session.scalars(select(Round).where(Round.status == "running").limit(2)))
    return running[0] if len(running) == 1 else None


def running_rounds(session: Session, project_ids: list[int]) -> list[Round]:
    """Return the running rounds of these projects, by project, then by number. One query."""
    return list(session.scalars(select(Round).where(Round.status == "running", Round.project_id.in_(project_ids))
                                .order_by(Round.project_id, Round.number)))


def rounds_in_view(session: Session, person: Person, project_ids: list[int], running: list[Round]) -> dict[int, Round]:
    """Return {project id: the round in view there} for the projects that have one: `round_for`'s rule for many projects.

    For a read across projects, in the session that sees every project; `running` are the projects' running rounds
    (`running_rounds`). One query however many projects. A project whose person entered no round, and which has two
    running rounds or none, has no entry.
    """
    in_view = {rnd.project_id: rnd for rnd in session.scalars(
        select(Round).join(RoundView, and_(RoundView.project_id == Round.project_id, RoundView.round_id == Round.id))
        .where(RoundView.person_id == person.id, Round.project_id.in_(project_ids)))}
    by_project: dict[int, list[Round]] = {}
    for rnd in running:
        by_project.setdefault(rnd.project_id, []).append(rnd)
    in_view.update({project_id: rounds[0] for project_id, rounds in by_project.items()
                    if len(rounds) == 1 and project_id not in in_view})
    return in_view


def enter_round(session: Session, person: Person, round_id: int) -> Round:
    """Put a round in the person's view, in place of the one they had, and return it."""
    rnd = get_round(session, round_id)
    view = session.scalar(select(RoundView).where(RoundView.person_id == person.id))
    if view is None:
        session.add(RoundView(person_id=person.id, round_id=rnd.id))
    else:
        view.round_id = rnd.id
    session.flush()
    return rnd


def leave_round(session: Session, person: Person) -> None:
    """Take the person's round out of view; nothing happens when they have none."""
    session.execute(delete(RoundView).where(RoundView.person_id == person.id))


def _checked_release(session: Session, release_id: int | None) -> Release | None:
    """Return the open release a round belongs to, or None for a round with no release."""
    if release_id is None:
        return None
    return releases.require_open(releases.get_release(session, release_id))


def _checked_environments(session: Session, environment_ids: list[int]) -> list[Environment | None]:
    """Return the active environments a request starts rounds in, in the order given, without a repeat.

    A project with an active environment asks every round for one; a project with none starts one round
    without, and the list is then `[None]`.

    Raises:
        DomainError: ROUND_ENVIRONMENT_INACTIVE, ROUND_ENVIRONMENT_REQUIRED.
    """
    if not environment_ids:
        if any(e.is_active for e in environments.list_environments(session)):
            raise DomainError("ROUND_ENVIRONMENT_REQUIRED")
        return [None]
    checked = environments.get_environments(session, environment_ids)
    for environment in checked:
        if not environment.is_active:
            raise DomainError("ROUND_ENVIRONMENT_INACTIVE", name=environment.name)
    return checked


def _scope_node_ids(session: Session, node_ids: list[int]) -> list[int]:
    """Return the sections and branches a scope names, in the order given, without a repeat or a node under another chosen one.

    A node under a chosen node is already in: the chosen node's checks are those of every branch under it.
    """
    nodes = {node.id: node for node in get_nodes(session, node_ids)}
    return [node_id for node_id, node in nodes.items()
            if not any(other in nodes for other in path_ids(node.path) if other != node_id)]


def _scope_rows(session: Session, scope: RoundScopeIn) -> tuple[list[int], list[int]]:
    """Return the node ids and the check ids a scope names; the whole tree names none.

    Raises:
        DomainError: ROUND_SCOPE_EMPTY.
    """
    if scope.kind == "tree":
        return [], []
    if not (scope.node_ids if scope.kind == "nodes" else scope.check_codes):
        raise DomainError("ROUND_SCOPE_EMPTY")
    if scope.kind == "nodes":
        return _scope_node_ids(session, scope.node_ids), []
    return [], [check.id for check in get_checks(session, scope.check_codes)]


_Scope = tuple[str, list[str], dict[int, str]]


def _grouped(session: Session, round_column, value_column, round_ids: list[int]) -> dict[int, list[int]]:
    """Return {round id: the values of the column given} for the rounds given, in one query."""
    grouped: dict[int, list[int]] = {}
    for round_id, value in session.execute(select(round_column, value_column).where(round_column.in_(round_ids))):
        grouped.setdefault(round_id, []).append(value)
    return grouped


def _paths_of(session: Session, node_ids: set[int], check_ids: set[int]) -> tuple[dict[int, str], dict[int, str]]:
    """Return the paths of the nodes given and of the nodes the checks given sit in: ({node id: path}, {check id: path}).

    One query reads both.
    """
    if not (node_ids or check_ids):
        return {}, {}
    rows = session.execute(
        select(Node.id, Node.path, Check.id).outerjoin(Check, and_(Check.node_id == Node.id, Check.id.in_(check_ids)))
        .where(or_(Node.id.in_(node_ids), Check.id.in_(check_ids)))).all()
    return ({node_id: path for node_id, path, _ in rows if node_id in node_ids},
            {check_id: path for _, path, check_id in rows if check_id is not None})


def _shares_a_check(a: _Scope, b: _Scope) -> bool:
    """Return whether two scopes, each (kind, the paths of its chosen nodes, {picked check id: its node's path}), share a check.

    A node holds the checks of every node whose path starts with its own, so a path that starts with another is under it.
    """
    (kind_a, paths_a, picked_a), (kind_b, paths_b, picked_b) = a, b
    if "tree" in (kind_a, kind_b):
        return True
    if kind_a == kind_b == "nodes":
        return any(x.startswith(y) or y.startswith(x) for x in paths_a for y in paths_b)
    if kind_a == kind_b == "list":
        return bool(picked_a.keys() & picked_b.keys())
    chosen, picked = (paths_a, picked_b) if kind_a == "nodes" else (paths_b, picked_a)
    return any(home.startswith(path) for path in chosen for home in picked.values())


def overlapping_rounds(session: Session, environment_ids: list[int | None], build: str | None, scope: str,
                       node_ids: list[int], check_ids: list[int]) -> dict[int | None, Round]:
    """Return {environment id: the running round a new one there would overlap}, for the environments given.

    Two rounds overlap when they check the same build in the same environment (both empty counts as the same) and
    their scopes share a check: either is the whole tree; a chosen section or branch holds the other's, or one under it;
    a section or branch holds a check the other picked; or both picked the same check.

    It reads the running rounds with these environments and that build in one query, their scope rows in two, and the
    paths of the nodes involved in one, and decides in Python: four queries however many environments. The build
    compares trimmed, as stored. With several rounds in an environment, the lowest number is returned.
    """
    build = (build or "").strip() or None
    here = [environment_id for environment_id in environment_ids if environment_id is not None]
    where = Round.environment_id.in_(here)
    if None in environment_ids:
        where = or_(where, Round.environment_id.is_(None))
    running = list(session.scalars(
        select(Round).where(Round.status == "running", where, Round.build.is_not_distinct_from(build))
        .order_by(Round.number)))
    if not running:
        return {}
    ids = [r.id for r in running]
    chosen = _grouped(session, RoundScopeNode.round_id, RoundScopeNode.node_id, ids)
    picked = _grouped(session, RoundScopeCheck.round_id, RoundScopeCheck.check_id, ids)
    node_paths, check_paths = _paths_of(
        session, set(node_ids).union(*chosen.values()), set(check_ids).union(*picked.values()))

    def scope_of(kind: str, nodes: list[int], checks: list[int]) -> _Scope:
        return kind, [node_paths[n] for n in nodes], {c: check_paths[c] for c in checks}

    ours = scope_of(scope, node_ids, check_ids)
    overlapped: dict[int | None, Round] = {}
    for r in running:
        if r.environment_id not in overlapped and _shares_a_check(
                ours, scope_of(r.scope, chosen.get(r.id, []), picked.get(r.id, []))):
            overlapped[r.environment_id] = r
    return overlapped


def _overlap_error(rnd: Round, build: str | None, environment: Environment | None, lang: str) -> DomainError:
    """Return the refusal that names the running round a new one would overlap, and the environment they share.

    Returns:
        The refusal ROUND_OVERLAPS.
    """
    name = environment.name if environment else text("ROUND_NO_ENVIRONMENT", lang)
    return DomainError("ROUND_OVERLAPS", number=rnd.number, build=build or "", environment=name, round_id=rnd.id)


def start_rounds(session: Session, done_by: Person, data: RoundCreate, at=None,
                 lang: str = DEFAULT_LANG) -> list[Round]:
    """Start one round per environment given, with the next numbers, in a release, over a scope: all or none.

    A project with no active environment starts one round without. Each round is checked as a single round is
    (`overlapping_rounds`) against the running rounds: the rounds of one request are in different environments, so none
    overlaps another; a refusal writes nothing of the request, and the numbers go back with it. Each round takes the project's active
    product languages. A round starts in its pool, whoever starts it: no check of it is in anyone's queue.

    Args:
        lang: the language in which a refusal names the environment of a round that has none.
    """
    # The project's write lock before the round counter's row, the order every write holds them in.
    hold_write_lock(session)
    release = _checked_release(session, data.release_id)
    targets = _checked_environments(session, data.environment_ids)
    node_ids, check_ids = _scope_rows(session, data.scope)
    build = (data.build or "").strip() or None
    languages = list(session.scalars(select(ProductLanguage.id).where(ProductLanguage.is_active.is_(True))))
    # The numbers are taken before the overlap check. `counters.take_many` writes the project's `round` counter row, and
    # PostgreSQL holds that row until the transaction ends: two requests that start rounds at the same moment run
    # their overlap checks one after the other, and the second sees the rounds of the first.
    last = counters.take_many(session, {counters.ROUND_SCOPE: len(targets)})[counters.ROUND_SCOPE]
    environment_ids = [environment.id if environment else None for environment in targets]
    overlapped = overlapping_rounds(session, environment_ids, build, data.scope.kind, node_ids, check_ids)
    for environment, environment_id in zip(targets, environment_ids):
        if environment_id in overlapped:
            raise _overlap_error(overlapped[environment_id], build, environment, lang)
    started = [Round(number=last - len(targets) + 1 + i, status="running", started_by=done_by.id,
                     started_at=at or utcnow(), name=(data.name or "").strip() or None, build=build, note=data.note,
                     release_id=release.id if release else None, environment_id=environment_id, scope=data.scope.kind)
               for i, environment_id in enumerate(environment_ids)]
    session.add_all(started)
    session.flush()
    session.add_all([RoundScopeNode(round_id=rnd.id, node_id=node_id) for rnd in started for node_id in node_ids]
                    + [RoundScopeCheck(round_id=rnd.id, check_id=check_id) for rnd in started for check_id in check_ids]
                    + [RoundLanguage(round_id=rnd.id, product_language_id=p) for rnd in started for p in languages])
    session.flush()
    state.open_round(session, [rnd.id for rnd in started])
    return started


def set_round_release(session: Session, round_id: int, release_id: int | None) -> Round:
    """Put a running round in another release, or in none. The round keeps no history of the change."""
    rnd = _held_open(session, round_id)
    if release_id != rnd.release_id:  # a round may stay in a release that was marked released since it started
        release = _checked_release(session, release_id)
        rnd.release_id = release.id if release else None
        session.flush()
    return rnd


def update_round(session: Session, round_id: int, data: RoundUpdate, lang: str = DEFAULT_LANG) -> Round:
    """Correct a running round's release, name and build; its environment and its scope stay as they began.

    A new build is checked as a start is: another running round that checks it in the same environment over a scope that
    shares a check is refused (`overlapping_rounds`); a build left as it is is not asked again.
    """
    rnd = set_round_release(session, round_id, data.release_id)
    build = (data.build or "").strip() or None
    if build != rnd.build:
        node_ids = list(session.scalars(select(RoundScopeNode.node_id).where(RoundScopeNode.round_id == rnd.id)))
        check_ids = list(session.scalars(select(RoundScopeCheck.check_id).where(RoundScopeCheck.round_id == rnd.id)))
        overlapped = overlapping_rounds(session, [rnd.environment_id], build, rnd.scope, node_ids,
                                        check_ids).get(rnd.environment_id)
        if overlapped:
            raise _overlap_error(overlapped, build, session.get(Environment, rnd.environment_id) if rnd.environment_id else None, lang)
        rnd.build = build
    rnd.name = (data.name or "").strip() or None
    session.flush()
    return rnd


def add_round_language(session: Session, round_id: int, product_language_id: int) -> Round:
    """Add a product language to a running round.

    Its checks with all languages, and those that name it, take it from now on: a check already checked with that
    language left becomes partial, and nothing recorded is lost. The project's settings are not touched.

    Raises:
        DomainError: PRODUCT_LANGUAGE_INACTIVE; ROUND_LANGUAGE_PRESENT when the round already has it.
    """
    rnd = _held_open(session, round_id)
    language = get_product_language(session, product_language_id)
    if not language.is_active:
        raise DomainError("PRODUCT_LANGUAGE_INACTIVE", name=language.name)
    if session.scalar(select(exists().where(RoundLanguage.round_id == rnd.id,
                                            RoundLanguage.product_language_id == language.id))):
        raise DomainError("ROUND_LANGUAGE_PRESENT", number=rnd.number, name=language.name)
    session.add(RoundLanguage(round_id=rnd.id, product_language_id=language.id))
    session.flush()
    state.language_added(session, rnd.id, language.id)
    return rnd


def preview_round_language(session: Session, round_id: int, product_language_id: int) -> RoundLanguagePreview:
    """Return a running round's counts now and with a product language added, without adding it.

    The addition runs in a savepoint that is rolled back, so the figures are the ones the addition would give, by the
    same code. Its refusals are the addition's.
    """
    rnd = get_round(session, round_id)
    before = progress_of_round(session, rnd)
    savepoint = session.begin_nested()
    try:
        add_round_language(session, round_id, product_language_id)
        after = progress_of_round(session, rnd)
    finally:
        savepoint.rollback()
    return RoundLanguagePreview(before=before, after=after)


def require_running(rnd: Round | None) -> Round:
    """Return the round when it runs, or refuse: the one rule for every write that needs a running round.

    Raises:
        DomainError: ROUND_NONE_RUNNING when there is no round, or it is closed.
    """
    if rnd is None or rnd.status != "running":
        raise DomainError("ROUND_NONE_RUNNING")
    return rnd


def _lock_round(session: Session, rnd: Round | None) -> Round | None:
    """Wait for the project's write lock, then read the round again: a write's checks see what a close committed.

    The first step of every write in a round, before it reads what it checks: a round held in the
    session's identity map since before the wait would still read as running. Nothing the caller changed is flushed
    before the wait.
    """
    return hold_and_read(session, lambda: rnd)


def hold_running(session: Session, rnd: Round | None) -> Round:
    """Return the round once the project's write lock is held, when it still runs: `require_running` for a write."""
    return require_running(_lock_round(session, rnd))


def _held_open(session: Session, round_id: int) -> Round:
    """Return the round with this id once the project's write lock is held, or refuse one closed by then.

    Raises:
        DomainError: ROUND_CLOSED.
    """
    rnd = _lock_round(session, get_round(session, round_id))
    if rnd.status != "running":
        raise DomainError("ROUND_CLOSED", number=rnd.number)
    return rnd


def round_actions(rnd: Round, person: Person, roles: frozenset[str]) -> list[str]:
    """Return the round's actions this person may take now, in its row's order; a closed round has none.

    Read from the permissions table with the person's relations to the round (an owner, or its starter, closes it).
    """
    if rnd.status != "running":
        return []
    return permissions.allowed_on(person, roles, parts.round_relations(rnd, person), permissions.ROUND_ACTIONS)


def close_round(session: Session, round_id: int, at=None) -> Round:
    """Close the current round, fix its total of checks, and write the languages each check took.

    The model has no column for who closed a round, so the person is the command's concern (the policy), not this
    engine's.
    """
    # The total is read while the round still runs: it is the active checks of its scope now, and stays so for good.
    # It waits for a writer of the round's balances that has not committed (a check changed as the round closes), and
    # a second close waiting behind the first reads it closed.
    rnd = _held_open(session, round_id)
    rnd.checks_total = live_check_total(session, rnd)
    state.close(session, rnd)
    rnd.status, rnd.closed_at = "closed", at or utcnow()
    session.flush()
    return rnd


def tick_prerequisite(session: Session, done_by: Person, rnd: Round | None, prerequisite_id: int, ticked: bool) -> None:
    """Tick or untick a prerequisite in the round given."""
    get_prerequisite(session, prerequisite_id)
    rnd = hold_running(session, rnd)
    row = session.scalar(select(RoundPrerequisite).where(RoundPrerequisite.round_id == rnd.id,
                                                         RoundPrerequisite.prerequisite_id == prerequisite_id))
    if row is None:
        row = RoundPrerequisite(round_id=rnd.id, prerequisite_id=prerequisite_id)
        session.add(row)
    row.is_ticked, row.ticked_at, row.ticked_by = ticked, utcnow(), done_by.id
    session.flush()


@dataclass
class RoundDetails:
    """What a page of rounds needs besides the rounds: their releases' and environments' names, and their scopes' sizes."""
    lang: str
    release_names: dict[int, str]
    environment_names: dict[int, str]
    scope_counts: dict[int, int]
    languages: dict[int, list[Ref]]
    scope_node_ids: dict[int, list[int]]
    scope_check_codes: dict[int, list[str]]


def round_details(session: Session, rounds: list[Round], lang: str = DEFAULT_LANG) -> RoundDetails:
    """Read, in four queries however many rounds, the names and the counts the rounds' wire shapes carry."""
    release_ids = {r.release_id for r in rounds if r.release_id is not None}
    environment_ids = {r.environment_id for r in rounds if r.environment_id is not None}
    release_names = dict(session.execute(select(Release.id, Release.name).where(Release.id.in_(release_ids))).all())
    environment_names = dict(session.execute(
        select(Environment.id, Environment.name).where(Environment.id.in_(environment_ids))).all())
    # the sections and branches, or the checks, each round's scope picked: one query, whose rows also give the scope's size
    picked = session.execute(
        select(RoundScopeNode.round_id, RoundScopeNode.node_id, cast(null(), String)).where(
            RoundScopeNode.round_id.in_([r.id for r in rounds])).union_all(
            select(RoundScopeCheck.round_id, cast(null(), Integer), Check.code).join(Check, Check.id == RoundScopeCheck.check_id)
            .where(RoundScopeCheck.round_id.in_([r.id for r in rounds])))).all()
    scope_node_ids: dict[int, list[int]] = {}
    scope_check_codes: dict[int, list[str]] = {}
    for round_id, node_id, code in picked:
        if node_id is not None:
            scope_node_ids.setdefault(round_id, []).append(node_id)
        else:
            scope_check_codes.setdefault(round_id, []).append(code)
    scope_counts = {rid: len(scope_node_ids.get(rid, [])) + len(scope_check_codes.get(rid, [])) for rid in {r[0] for r in picked}}
    spoken = session.execute(select(RoundLanguage.round_id, ProductLanguage.id, ProductLanguage.name)
                             .join(ProductLanguage, ProductLanguage.id == RoundLanguage.product_language_id)
                             .where(RoundLanguage.round_id.in_([r.id for r in rounds]))
                             .order_by(ProductLanguage.sort_order, ProductLanguage.id)).all()
    languages: dict[int, list[Ref]] = {}
    for round_id, language_id, name in spoken:
        languages.setdefault(round_id, []).append(Ref(id=language_id, name=name))
    return RoundDetails(lang, release_names, environment_names, scope_counts, languages,
                        {rid: sorted(ids) for rid, ids in scope_node_ids.items()}, {rid: sorted(codes) for rid, codes in scope_check_codes.items()})


def round_title(rnd: Round, release_name: str | None, environment_name: str | None, scope_count: int, lang: str) -> str:
    """Return what a round is called wherever it is listed.

    A named round is its name, then " · " and its environment when it has one: the rounds started together in several
    environments share one typed name, and only the environment tells them apart **.
    Without a name, the parts that exist joined by " · ": its release, its environment, and the kind of its scope, never
    a place's or a check's name, which says nothing of why the round exists. With none of the three (the whole tree, no release, no environment), "Round N". Two
    rounds may share a title, so the number goes before it wherever a round is listed.

    Args:
        scope_count: the sections and branches, or the checks, the scope picked.
    """
    if rnd.name:
        return " · ".join([rnd.name] + ([environment_name] if environment_name else []))
    if rnd.scope == "tree" and not (release_name or environment_name):
        # Nothing was chosen: the whole tree is the default, and not a reason a round exists.
        return text("ROUND_N", lang, number=rnd.number)
    scope = text({"tree": "ROUND_SCOPE_TREE", "nodes": "ROUND_SCOPE_NODES", "list": "ROUND_SCOPE_CHECKS"}[rnd.scope],
                 lang, n=scope_count)
    return " · ".join(part for part in (release_name, environment_name, scope) if part)


def round_out(rnd: Round, counts: Counts, names: dict[int, str], details: RoundDetails,
              partial: list[str] | None = None, actions: list[str] | None = None,
              held: list[SectionHolder] | None = None) -> RoundOut:
    """Build a round's wire shape; a running round carries its partial check codes.

    Args:
        names: every person's display name by their id (`people.names_by_id`).
        details: the release and environment names and the scope counts of the page (`round_details`).
        actions: the round's actions the person who asks may take (`round_actions`); none for a read that draws no button.
        held: who holds how many checks of a running round (`holders_of_rounds`); none for a read that draws no holders.
    """
    release_name = details.release_names.get(rnd.release_id)
    environment_name = details.environment_names.get(rnd.environment_id)
    return RoundOut(
        id=rnd.id, number=rnd.number, name=rnd.name,
        title=round_title(rnd, release_name, environment_name, details.scope_counts.get(rnd.id, 0), details.lang),
        status=rnd.status, build=rnd.build,
        release=Ref(id=rnd.release_id, name=release_name) if release_name is not None else None,
        environment=Ref(id=rnd.environment_id, name=environment_name) if environment_name is not None else None,
        product_languages=details.languages.get(rnd.id, []),
        scope=rnd.scope, scope_node_ids=details.scope_node_ids.get(rnd.id, []), scope_check_codes=details.scope_check_codes.get(rnd.id, []),
        note=rnd.note, started_by=names[rnd.started_by], started_at=rnd.started_at,
        closed_at=rnd.closed_at, counts=counts, partial_codes=partial or [], allowed_actions=actions or [],
        held=held or [])


def round_brief(rnd: Round, details: RoundDetails) -> RoundBrief:
    """Build a round's link shape from its row and the page's names (`round_details`)."""
    release_name = details.release_names.get(rnd.release_id)
    environment_name = details.environment_names.get(rnd.environment_id)
    return RoundBrief(
        id=rnd.id, number=rnd.number,
        title=round_title(rnd, release_name, environment_name, details.scope_counts.get(rnd.id, 0), details.lang),
        build=rnd.build, environment=environment_name)


def round_menu(session: Session, in_view: Round | None, names: dict[int, str], lang: str = DEFAULT_LANG) -> RoundMenu:
    """Return the bar's rounds' menu: every running round by number, and the last closed round of the release in view.

    A fixed number of queries however many rounds: the rounds, `round_details`' four, `progress_of_rounds`' three.

    Args:
        names: every person's name by id (`people.names_by_id`), for who started each round.
    """
    running = list(session.scalars(select(Round).where(Round.status == "running").order_by(Round.number)))
    closed_stmt = select(Round).where(Round.status == "closed")
    if in_view is not None:  # the release in view's; with no round in view, the project's newest of any release
        closed_stmt = closed_stmt.where(Round.release_id.is_(None) if in_view.release_id is None
                                        else Round.release_id == in_view.release_id)
    closed = session.scalar(closed_stmt.order_by(Round.closed_at.desc(), Round.number.desc()).limit(1))
    rows = running + ([closed] if closed else [])
    details = round_details(session, rows, lang)
    counts = progress_of_rounds(session)

    def row(r: Round) -> RoundMenuRow:
        name = details.release_names.get(r.release_id)
        return RoundMenuRow(id=r.id, number=r.number, title=round_brief(r, details).title,
                            environment=details.environment_names.get(r.environment_id), build=r.build,
                            release=Ref(id=r.release_id, name=name) if name is not None else None,
                            status=r.status, counts=counts[r.id], started_by=names[r.started_by])
    return RoundMenu(running=[row(r) for r in running], last_closed=row(closed) if closed else None)


def _shown_partial(session: Session, rounds: list[Round]) -> dict[int, list[str]]:
    """Return {round id: its partial check codes} for the running rounds among these; a closed round shows none. One query."""
    return partial_codes(session, [rnd for rnd in rounds if rnd.status == "running"])


def show_round(session: Session, rnd: Round, person: Person | None, roles: frozenset[str],
               lang: str = DEFAULT_LANG) -> RoundOut:
    """Return one round as the wire shape, as list_rounds shows it: its own counts, and its partial codes while it runs.

    The round carries the actions the person may take on it; no person (the round report draws no button) sends none.
    """
    return round_shown(session, rnd, names_by_id(session, lang), round_details(session, [rnd], lang), person, roles)


def round_shown(session: Session, rnd: Round, names: dict[int, str], details: RoundDetails, person: Person | None,
                roles: frozenset[str]) -> RoundOut:
    """Return one round as `show_round` does, by the people's names and the rounds' details (`round_details`) the caller read.

    For a read that names other rounds too, as the round report does: each fact is read once.
    """
    actions = round_actions(rnd, person, roles) if person is not None else None
    return round_out(rnd, progress_of_round(session, rnd), names, details, _shown_partial(session, [rnd]).get(rnd.id),
                     actions, holders_of_rounds(session, [rnd], names).get(rnd.id))


def rounds_out(session: Session, rounds: list[Round], person: Person, roles: frozenset[str], names: dict[int, str],
               lang: str = DEFAULT_LANG) -> list[RoundOut]:
    """Return these rounds as the wire shape, in their order, with their counters and, while running, partial codes.

    Each round carries the actions the person may take on it (`round_actions`); `names` are the people's
    (`names_by_id`). The counters are read for these rounds alone, however many the project has.
    """
    counts = progress_of_rounds(session, [r.id for r in rounds])
    details = round_details(session, rounds, lang)
    held = holders_of_rounds(session, rounds, names)
    # every running round carries its own partial checks: each is closed on its own, and its close asks about them
    partial = _shown_partial(session, rounds)
    return [round_out(r, counts[r.id], names, details, partial.get(r.id), round_actions(r, person, roles),
                      held.get(r.id))
            for r in rounds]


def rounds_page(session: Session, person: Person, roles: frozenset[str], lang: str, where: list,
                offset: int = 0) -> RoundsPage:
    """Return the rounds that meet `where`, newest first: `ROUNDS_SHOWN` of them from `offset`, and how many in all.

    The releases page's "Show more" and a released release opened.
    """
    page, total = rounds_on_page(session, where, offset)
    return RoundsPage(rounds=rounds_out(session, page, person, roles, names_by_id(session, lang), lang), total=total,
                      offset=offset)


def rounds_on_page(session: Session, where: list, offset: int = 0) -> tuple[list[Round], int]:
    """Return the rounds that meet `where`, newest first, `ROUNDS_SHOWN` of them from `offset`, and how many in all.

    The one read of a page of rounds, which every list of rounds a page at a time reads. Two
    queries; the caller words the rounds with the others it shows, in one `rounds_out`.
    """
    page = list(session.scalars(select(Round).where(*where).order_by(Round.number.desc())
                                .offset(offset).limit(ROUNDS_SHOWN)))
    return page, session.scalar(select(func.count()).select_from(Round).where(*where))


def list_rounds(session: Session, person: Person, roles: frozenset[str], lang: str = DEFAULT_LANG,
                offset: int = 0) -> RoundsPage:
    """Return the running rounds and a page of the closed ones, newest first, with how many rounds are closed.

    The agent's `rounds`: every round of a project a few years old would fill its context.
    `offset` reads the next closed ones; the running rounds come with every page.
    """
    closed, total = rounds_on_page(session, [Round.status == "closed"], offset)
    running = list(session.scalars(select(Round).where(Round.status == "running").order_by(Round.number.desc())))
    return RoundsPage(rounds=rounds_out(session, running + closed, person, roles, names_by_id(session, lang), lang),
                      total=total, offset=offset)


def holders_of(counter: Counter, names: dict[int, str]) -> list[SectionHolder]:
    """Return who holds how many checks, by their count: the people most first, the pool (the key None) last.

    The one order of every holders list: a round's, a section's and a branch's.
    """
    people_first = sorted((h for h in counter if h is not None), key=lambda h: (-counter[h], names.get(h, "")))
    out = [SectionHolder(person_id=h, name=names.get(h), count=counter[h]) for h in people_first]
    return out + ([SectionHolder(person_id=None, name=None, count=counter[None])] if counter[None] else [])


def holders_of_rounds(session: Session, rounds: list[Round], names: dict[int, str]) -> dict[int, list[SectionHolder]]:
    """Return {round id: who holds how many of its checks} for the running rounds among these. One query, none for no round.

    From the balances: every counted check of a live place, finished included (design-system.md § 9.2: "Sara 12 · You 2 · Pool 3"
    of 17).
    """
    ids = [r.id for r in rounds if r.status == "running"]
    if not ids:
        return {}
    counts: dict[int, Counter] = {round_id: Counter() for round_id in ids}
    for round_id, holder, count in session.execute(
            select(RoundProgress.round_id, RoundProgress.holder_id, func.sum(RoundProgress.total))
            .join(Node, Node.id == RoundProgress.node_id)
            .where(RoundProgress.round_id.in_(ids), round_counts_place("running", Node))
            .group_by(RoundProgress.round_id, RoundProgress.holder_id)):
        counts[round_id][holder] += count
    return {round_id: holders_of(counter, names) for round_id, counter in counts.items()}


def _section_sums(rows, person: Person) -> tuple[dict[int, dict], Counter]:
    """Sum the round's balances per section and branch (depth 0 and 1; deeper branches count in theirs) and per holder.

    `rows` are (path, holder, total, waiting), one a place and holder. Returns the sums by node id, and the holders of
    the whole round. `left`, `pool` and `mine` count the checks not finished (`waiting`); `checks` and `holders` count
    them all.
    """
    per_row: dict[int, dict] = {}
    round_count: Counter = Counter()
    for path, holder, total, waiting in rows:
        if not total:
            continue  # a balance kept at zero (state._moves keeps a sum that stays) is no holder
        round_count[holder] += total
        for depth, node_id in enumerate(path_ids(path)[:2]):
            row = per_row.setdefault(node_id, {"depth": depth, "checks": 0, "left": 0, "holders": Counter(),
                                               "pool": 0, "mine": 0})
            row["checks"] += total
            row["left"] += waiting
            row["holders"][holder] += total
            if holder is None:
                row["pool"] += waiting
            elif is_mine(holder, person):
                row["mine"] += waiting
    return per_row, round_count


def round_sections(session: Session, rnd: Round, person: Person, roles: frozenset[str], lang: str) -> RoundSections:
    """Return who holds which section and branch of a running round, for the page "Round's sections".

    The counts are the round's balances (`round_progress`), summed per place and holder: one grouped statement,
    never a row a check.
    """
    rows = session.execute(
        select(Node.path, RoundProgress.holder_id, func.sum(RoundProgress.total), func.sum(RoundProgress.waiting))
        .join(Node, Node.id == RoundProgress.node_id)
        .where(RoundProgress.round_id == rnd.id, round_counts_place("running", Node))
        .group_by(Node.path, RoundProgress.holder_id)).all()
    ids = {i for path, *_ in rows for i in path_ids(path)[:2]}
    nodes = {n.id: n for n in session.scalars(select(Node).where(Node.id.in_(ids)))} if ids else {}
    per_row, round_count = _section_sums(rows, person)
    names = names_by_id(session, lang)
    order = [n for n in depth_first(list(nodes.values())) if n.id in per_row]
    return RoundSections(
        round=round_brief(rnd, round_details(session, [rnd], lang)), started_by_id=rnd.started_by,
        started_by=names[rnd.started_by], holders=holders_of(round_count, names),
        rows=[SectionRow(node=Crumb(id=n.id, title=n.title), depth=per_row[n.id]["depth"],
                      checks=per_row[n.id]["checks"], left=per_row[n.id]["left"],
                      holders=holders_of(per_row[n.id]["holders"], names), pool=per_row[n.id]["pool"],
                      mine=per_row[n.id]["mine"]) for n in order],
        allowed_actions=round_actions(rnd, person, roles))


def section_checks(session: Session, rnd: Round, node: Node, person: Person, held_by: str) -> list[CheckAt]:
    """Return the checks of a section or branch of a running round that wait, for the take and give back forms.

    Those in the pool (`held_by` "pool") or in the person's own queue ("mine"): sent by the act.
    In the order the page lists them; each with the branch it sits in (its section's title for a check on the section).
    One statement, and one for the titles.
    """
    h = holders.held([rnd.id])
    holder = h.c.holder_id.is_(None) if held_by == "pool" else h.c.holder_id == worker_id(person)
    rows = session.execute(
        select(Check.code, Node.path)
        .join(Node, Node.id == Check.node_id).join(h, h.c.check_id == Check.id)
        .outerjoin(CheckState, and_(CheckState.round_id == rnd.id, CheckState.check_id == Check.id))
        .where(Check.project_id == rnd.project_id, Node.path.like(node.path + "%"), holder,
               in_running_round(rnd.id, rnd.scope), is_live(), CheckState.finished.is_not(True))
        .order_by(Node.path, Check.sort_order, Check.id)).all()
    ids = {i for _, path in rows for i in path_ids(path)[:2]}
    titles = dict(session.execute(select(Node.id, Node.title).where(Node.id.in_(ids))).all()) if ids else {}
    return [CheckAt(code=code, branch=titles[place[1] if len(place) > 1 else place[0]])
            for code, path in rows for place in [path_ids(path)]]


def rounds_and_the_round_before():
    """Return a subquery of every round's `id` and `before`: the round before it on the same environment, or NULL.

    The one composition of "the round before": a round's report and the reports read it. Rounds are numbered in the
    order they start, so "before" is a lower number; two rounds started together share a start time, and the number
    still tells them apart. A partition holds the rounds with no environment together: None matches None.
    """
    before = func.lag(Round.id).over(partition_by=Round.environment_id, order_by=Round.number)
    return select(Round.id.label("id"), before.label("before")).subquery()


def previous_round(session: Session, rnd: Round) -> Round | None:
    """Return the round before this one on the same environment, or None for the first. One query."""
    pairs = rounds_and_the_round_before()
    return session.scalar(select(Round).join(pairs, Round.id == pairs.c.before).where(pairs.c.id == rnd.id))
