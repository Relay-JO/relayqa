"""Releases' route, an entry of the REST API.

The list of the releases' names, for a form's menu. An entry: it reads the request, calls a releases command and
returns its shape. The other release routes call a workflow or the views, and are in `app/workflows/routes.py`.
"""
from fastapi import APIRouter, Depends

from app.deps import ProjectCtx, who
from app.projects.shapes import Ref
from app.releases import commands as commands_releases

router = APIRouter(prefix="/api/p/{slug}", tags=["project"], dependencies=[Depends(who)])


@router.get("/releases/names", response_model=list[Ref])
def release_names(ctx: ProjectCtx):
    """List the project's releases by name, for a form's menu."""
    return commands_releases.release_names(ctx)
