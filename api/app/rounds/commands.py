"""The rounds' commands: start, correct and read a round, and ask where save and next goes.

A round command answers with the round as the list shows it (`RoundOut`), built once in the engine. Closing a round and
recording a result are workflows (`app/workflows`).
"""
from datetime import datetime

from app.projects.world import InProject
from app.infrastructure import permissions
from app.infrastructure.db import utcnow
from app.infrastructure.errors import DomainError
from app.rounds.models import Round
from app.checks.models import Check, Node
from app.rounds.shapes import (
    CheckAt,
    NextTarget,
    PartAssign,
    PartGiveBack,
    PartIn,
    RoundCreate,
    RoundSections,
    RoundLanguageIn,
    RoundLanguagePreview,
    RoundOut,
    RoundsPage,
    RoundReleaseIn,
    RoundUpdate,
    UnclearCheck,
)
from app.infrastructure import bell
from app.rounds import parts, results
from app.projects import memberships
from app.rounds import rounds as engine
from app.checks.checks import get_check, get_checks
from app.rounds.rounds import get_round
from app.checks.tree import get_node
from app.identity.people import names_by_id


def start_rounds(ctx: InProject, data: RoundCreate) -> list[RoundOut]:
    """Start one round per environment given, all or none, and answer them as the list shows them."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "start_rounds")
    started = engine.start_rounds(ctx.session, ctx.person, data, lang=ctx.lang)
    return engine.rounds_out(ctx.session, started, ctx.person, ctx.roles, names_by_id(ctx.session, ctx.lang), ctx.lang)


def _target(ctx: InProject, data: PartIn) -> tuple[Node | None, list[Check]]:
    """Return the place a request names: a section or branch, the checks named (one, or several picked), or neither for the whole round.

    The picked checks resolve in one query, each once whatever the case of its code (`checks.get_checks`).

    Raises:
        DomainError: PART_NOT_IN_ROUND for a request that names more than one kind.
    """
    named = sum((data.node_id is not None, bool(data.check_code), bool(data.check_codes)))
    if named > 1:
        raise DomainError("PART_NOT_IN_ROUND", number=0)
    if data.check_codes:
        return None, get_checks(ctx.session, data.check_codes)
    node = get_node(ctx.session, data.node_id) if data.node_id is not None else None
    return node, [get_check(ctx.session, data.check_code)] if data.check_code else []


def _place_title(ctx: InProject, rnd: Round, node: Node | None, checks: list[Check]) -> str:
    """Return how a request's place reads in the bell: the section or branch's title, the check's code, or the round's number.

    Picked checks read as the branch of the first one.
    """
    if len(checks) > 1:
        return ctx.session.get(Node, checks[0].node_id).title
    if node is not None:
        return node.title
    return checks[0].code if checks else f"#{rnd.number}"


def _place_node(node: Node | None, checks: list[Check]) -> int | None:
    """Return the id of the section or branch a request's place names, as `_place_title` reads it; None for the whole round.

    Picked checks, or one check, are their first check's branch.
    """
    if node is not None:
        return node.id
    return checks[0].node_id if checks else None


def assign_part(ctx: InProject, round_id: int, data: PartAssign, *, now: datetime | None = None) -> RoundOut:
    """Assign a section, a branch, a check or the whole of a running round to a tester."""
    rnd = engine.hold_running(ctx.session, engine.get_round(ctx.session, round_id))
    permissions.require(ctx.person, ctx.roles_under_lock(), "assign_part", parts.round_relations(rnd, ctx.person))
    holder = memberships.member_person(ctx.session, ctx.project_id, data.person_id)
    at = now or utcnow()
    node, checks = _target(ctx, data)
    count = parts.assign_part(ctx.session, rnd, node, checks, holder, ctx.person, at)
    parts.parts_assigned(ctx.session, rnd, _place_title(ctx, rnd, node, checks), count, holder.id, ctx.person, at,
                         node_id=_place_node(node, checks))
    return engine.show_round(ctx.session, rnd, ctx.person, ctx.roles, ctx.lang)


def take_part(ctx: InProject, round_id: int, data: PartIn, *, now: datetime | None = None) -> RoundOut:
    """Take a section, a branch, a check or the whole of a running round from its pool, or from an away person."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "take_part")
    rnd = engine.hold_running(ctx.session, engine.get_round(ctx.session, round_id))
    at = now or utcnow()
    node, checks = _target(ctx, data)
    for holder_id, count in parts.take_part(ctx.session, rnd, node, checks, ctx.person, at).items():
        bell.taken_while_away(ctx.session, ctx.project_id, holder_id, ctx.person.id, at, checks=count,
                              place=_place_title(ctx, rnd, node, checks), round=rnd.number, round_id=rnd.id,
                              node_id=_place_node(node, checks))
    return engine.show_round(ctx.session, rnd, ctx.person, ctx.roles, ctx.lang)


def give_back_part(ctx: InProject, round_id: int, data: PartGiveBack, *, now: datetime | None = None) -> RoundOut:
    """Give back what one holds of a running round to its pool, with a written reason."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "give_back_part")
    rnd = engine.hold_running(ctx.session, engine.get_round(ctx.session, round_id))
    at = now or utcnow()
    node, checks = _target(ctx, data)
    count = parts.give_back_part(ctx.session, rnd, node, checks, ctx.person, data.reason, at)
    parts.parts_given_back(ctx.session, rnd, count, data.reason.strip(), ctx.person, at)
    return engine.show_round(ctx.session, rnd, ctx.person, ctx.roles, ctx.lang)


def set_round_release(ctx: InProject, round_id: int, data: RoundReleaseIn) -> RoundOut:
    """Put a running round in another release, or in none, and answer it as the list shows it."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "set_round_release")
    return engine.show_round(ctx.session, engine.set_round_release(ctx.session, round_id, data.release_id), ctx.person,
                             ctx.roles, ctx.lang)


def update_round(ctx: InProject, round_id: int, data: RoundUpdate) -> RoundOut:
    """Correct a running round's release, name and build, and answer it as the list shows it."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "update_round")
    return engine.show_round(ctx.session, engine.update_round(ctx.session, round_id, data, ctx.lang), ctx.person, ctx.roles, ctx.lang)


def add_round_language(ctx: InProject, round_id: int, data: RoundLanguageIn) -> RoundOut:
    """Add a product language to a running round, and answer the round as the list shows it."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "add_round_language")
    return engine.show_round(ctx.session, engine.add_round_language(ctx.session, round_id, data.product_language_id),
                             ctx.person, ctx.roles, ctx.lang)


def preview_round_language(ctx: InProject, round_id: int, product_language_id: int) -> RoundLanguagePreview:
    """Read a running round's counts now and with a product language added, without adding it.

    Raises:
        DomainError: as add_round_language.
    """
    permissions.require(ctx.person, ctx.roles, "preview_round_language")
    return engine.preview_round_language(ctx.session, round_id, product_language_id)


def enter_round(ctx: InProject, round_id: int) -> RoundOut:
    """Put a round in the person's view, in place of the one they had, and answer it as the list shows it."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "enter_round")
    return engine.show_round(ctx.session, engine.enter_round(ctx.session, ctx.person, round_id), ctx.person,
                             ctx.roles, ctx.lang)


def leave_round(ctx: InProject) -> None:
    """Take the person's round out of view."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "leave_round")
    engine.leave_round(ctx.session, ctx.person)


def tick_prerequisite(ctx: InProject, round_id: int, prerequisite_id: int, ticked: bool) -> None:
    """Tick or untick a prerequisite in the round given."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "tick_prerequisite")
    engine.tick_prerequisite(ctx.session, ctx.person, engine.get_round(ctx.session, round_id), prerequisite_id, ticked)


def round_list(ctx: InProject, offset: int = 0) -> RoundsPage:
    """Return the running rounds and the newest closed ones from `offset`, with how many rounds are closed."""
    permissions.require(ctx.person, ctx.roles, "round_list")
    return engine.list_rounds(ctx.session, ctx.person, ctx.roles, ctx.lang, max(offset, 0))


def round_sections(ctx: InProject, round_id: int) -> RoundSections:
    """Return who holds which section and branch of a running round."""
    permissions.require(ctx.person, ctx.roles, "round_sections")
    rnd = engine.require_running(engine.get_round(ctx.session, round_id))
    return engine.round_sections(ctx.session, rnd, ctx.person, ctx.roles, ctx.lang)


def section_checks(ctx: InProject, round_id: int, node_id: int, held_by: str) -> list[CheckAt]:
    """Return the checks of a section or branch of a running round that wait in the pool or in the person's queue."""
    permissions.require(ctx.person, ctx.roles, "section_checks")
    rnd = engine.require_running(engine.get_round(ctx.session, round_id))
    return engine.section_checks(ctx.session, rnd, get_node(ctx.session, node_id), ctx.person, held_by)


def next_check(ctx: InProject, round_id: int, code: str) -> NextTarget | None:
    """Return where "save and next" goes from this check in the round given, or None.

    Ask it after the result is saved, in the same transaction: asked before, it points at the check just saved.
    """
    permissions.require(ctx.person, ctx.roles, "next_check")
    return results.next_target(ctx.session, get_check(ctx.session, code),
                              get_round(ctx.session, round_id), ctx.person)


def unclear_queue(ctx: InProject) -> list[UnclearCheck]:
    """Return the "unclear" queue of every running round, one row per check, in check order; each names whose turn it is."""
    permissions.require(ctx.person, ctx.roles, "unclear_queue")
    return results.unclear_queue(ctx.session)
