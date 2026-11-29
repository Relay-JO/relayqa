"""Checks' REST entry for prerequisites and rejecting waiting drafts."""
from typing import Literal

from fastapi import APIRouter, Depends

from app.checks import commands as commands_checks
from app.checks.shapes import DraftIds, PrerequisiteIn, PrerequisiteOut
from app.deps import ProjectCtx, RepeatKeyHeader, who
from app.projects.world import answer_once

router = APIRouter(prefix="/api/p/{slug}", tags=["project"], dependencies=[Depends(who)])


@router.post("/prerequisites", response_model=PrerequisiteOut, status_code=201)
def add_root_prerequisite(ctx: ProjectCtx, data: PrerequisiteIn, key: RepeatKeyHeader = None):
    """Add a prerequisite of the project's own, which reaches every section. A repeat key sent again gets the first answer."""
    return answer_once(ctx, key, PrerequisiteOut, commands_checks.add_root_prerequisite, data)


@router.post("/nodes/{node_id}/prerequisites", response_model=PrerequisiteOut, status_code=201)
def add_prerequisite(ctx: ProjectCtx, node_id: int, data: PrerequisiteIn, key: RepeatKeyHeader = None):
    """Add a prerequisite to a node. A repeat key sent again gets the first answer."""
    return answer_once(ctx, key, PrerequisiteOut, commands_checks.add_prerequisite, node_id, data)


@router.patch("/prerequisites/{prerequisite_id}", response_model=PrerequisiteOut)
def update_prerequisite(ctx: ProjectCtx, prerequisite_id: int, data: PrerequisiteIn):
    """Edit a prerequisite."""
    return commands_checks.update_prerequisite(ctx, prerequisite_id, data)


@router.post("/prerequisites/{prerequisite_id}/{state}", status_code=204)
def set_prerequisite_active(ctx: ProjectCtx, prerequisite_id: int, state: Literal["activate", "deactivate"]):
    """Deactivate or activate a prerequisite. Answer 204."""
    commands_checks.set_prerequisite_active(ctx, prerequisite_id, state == "activate")


@router.post("/drafts/reject", status_code=204)
def reject_drafts(ctx: ProjectCtx, data: DraftIds, key: RepeatKeyHeader = None):
    """Reject waiting drafts, once for its repeat key."""
    answer_once(ctx, key, type(None), commands_checks.reject_drafts, data)
