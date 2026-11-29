"""Rounds’ REST entry, with project scope and repeat keys."""
from typing import Literal

from fastapi import APIRouter, Depends

from app.rounds.shapes import PrerequisiteTick
from app.deps import ProjectCtx, RepeatKeyHeader, who
from app.projects.world import answer_once
from app.rounds import commands as commands_rounds
from app.rounds.shapes import (
    CheckAt, PartAssign, PartGiveBack, PartIn, RoundCreate, RoundLanguageIn, RoundLanguagePreview,
    RoundOut, RoundReleaseIn, RoundSections, RoundUpdate, RoundsPage, UnclearCheck,
)

router = APIRouter(prefix="/api/p/{slug}", tags=["project"], dependencies=[Depends(who)])


@router.put("/rounds/{round_id}/prerequisites/{prerequisite_id}", status_code=204)
def tick_prerequisite(ctx: ProjectCtx, round_id: int, prerequisite_id: int, data: PrerequisiteTick):
    """Tick or untick a prerequisite in a round. Answer 204."""
    commands_rounds.tick_prerequisite(ctx, round_id, prerequisite_id, data.ticked)


@router.get("/unclear", response_model=list[UnclearCheck])
def unclear_queue(ctx: ProjectCtx):
    """Return the "unclear" checks on their current text in every running round: the /qa-triage queue."""
    return commands_rounds.unclear_queue(ctx)


@router.get("/rounds", response_model=RoundsPage)
def list_rounds(ctx: ProjectCtx, offset: int = 0):
    """List the running rounds and the newest closed ones from `offset`."""
    return commands_rounds.round_list(ctx, offset)


@router.post("/rounds", response_model=list[RoundOut], status_code=201)
def start_rounds(ctx: ProjectCtx, data: RoundCreate, key: RepeatKeyHeader = None):
    """Start one round per environment given, all or none. A repeat key sent again gets the first answer."""
    return answer_once(ctx, key, list[RoundOut], commands_rounds.start_rounds, data)


@router.post("/rounds/{round_id}/parts/assign", response_model=RoundOut)
def assign_part(ctx: ProjectCtx, round_id: int, data: PartAssign):
    """Assign a section, a branch, a check or the whole of a running round to a tester. For an owner or its starter."""
    return commands_rounds.assign_part(ctx, round_id, data)


@router.post("/rounds/{round_id}/parts/take", response_model=RoundOut)
def take_part(ctx: ProjectCtx, round_id: int, data: PartIn):
    """Take a place of a running round from its pool, or from an away person. For a tester."""
    return commands_rounds.take_part(ctx, round_id, data)


@router.post("/rounds/{round_id}/parts/give-back", response_model=RoundOut)
def give_back_part(ctx: ProjectCtx, round_id: int, data: PartGiveBack):
    """Give back a place of one's queue to the round's pool, with a written reason. For its holder."""
    return commands_rounds.give_back_part(ctx, round_id, data)


@router.patch("/rounds/{round_id}", response_model=RoundOut)
def update_round(ctx: ProjectCtx, round_id: int, data: RoundUpdate):
    """Correct a running round's release, name and build."""
    return commands_rounds.update_round(ctx, round_id, data)


@router.patch("/rounds/{round_id}/release", response_model=RoundOut)
def set_round_release(ctx: ProjectCtx, round_id: int, data: RoundReleaseIn):
    """Put a running round in another release, or in none."""
    return commands_rounds.set_round_release(ctx, round_id, data)


@router.post("/rounds/{round_id}/product-languages", response_model=RoundOut)
def add_round_language(ctx: ProjectCtx, round_id: int, data: RoundLanguageIn):
    """Add a product language to a running round."""
    return commands_rounds.add_round_language(ctx, round_id, data)


@router.get("/rounds/{round_id}/product-languages/{product_language_id}/preview", response_model=RoundLanguagePreview)
def preview_round_language(ctx: ProjectCtx, round_id: int, product_language_id: int):
    """Read a running round's counts with a product language added, without adding it."""
    return commands_rounds.preview_round_language(ctx, round_id, product_language_id)


@router.post("/rounds/{round_id}/enter", response_model=RoundOut)
def enter_round(ctx: ProjectCtx, round_id: int):
    """Put a round in the caller's view."""
    return commands_rounds.enter_round(ctx, round_id)


@router.post("/rounds/leave", status_code=204)
def leave_round(ctx: ProjectCtx):
    """Take the caller's round out of view."""
    commands_rounds.leave_round(ctx)


@router.get("/rounds/{round_id}/sections", response_model=RoundSections)
def round_sections(ctx: ProjectCtx, round_id: int):
    """Who holds which section and branch of a running round."""
    return commands_rounds.round_sections(ctx, round_id)


@router.get("/rounds/{round_id}/sections/{node_id}/checks", response_model=list[CheckAt])
def section_checks(ctx: ProjectCtx, round_id: int, node_id: int, held: Literal["pool", "mine"]):
    """Return the checks a section's or branch's take or give back form lists: sent by the act."""
    return commands_rounds.section_checks(ctx, round_id, node_id, held)
