"""The read side's routes, an entry of the REST API: the pages and reads a person opens.

Each route reads the request, calls a command of `app.views.commands` and returns its shape. The accounts' reads, the
bell's list and the projects' list answer under the paths of the routers that hold their writes.
"""
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query

from app.views import commands as commands_views
from app.deps import Offset, PageSize, ProjectCtx, Proven, ProvenQuiet, TilesLimit, who, who_quiet
from app.tickets.shapes import PlaceClosedTickets
from app.views.shapes import (
    Bootstrap, CheckDetail, CheckHistory, CompareOut, DraftReview, FrameCounts, Home, Library, Lookups, Members,
    MyProjects, MyTasks, NodeDetail, Notifications, PlaceChecks, ProjectOut, ProjectSettings, ReleasePage, Releases,
    RoundPage, SearchHits, SecurityLogOut, TileCardFacts, TilePage,
)
from app.rounds.shapes import RoundsPage

accounts_router = APIRouter(prefix="/api", tags=["accounts"], dependencies=[Depends(who)])
# The bell's own router: its polling route proves the person without renewing their session, so the router asks
# for no identity itself and each route asks for its own.
notifications_router = APIRouter(prefix="/api/me/notifications", tags=["notifications"])
projects_router = APIRouter(prefix="/api/projects", tags=["projects"], dependencies=[Depends(who)])
router = APIRouter(prefix="/api/p/{slug}", tags=["project"], dependencies=[Depends(who)])

IdParam = Annotated[int, Query(ge=1, le=10**9)]

# The id the page after starts under.
BeforeId = Annotated[int | None, Query(ge=1, le=10**9)]


@accounts_router.get("/me/security-log", response_model=SecurityLogOut)
def my_sign_ins(proven: Proven, offset: Offset = None, limit: PageSize = None):
    """Return the person's own sign-in attempts, newest first."""
    return commands_views.my_sign_ins(proven, offset=offset or 0, limit=limit)


@accounts_router.get("/me/projects", response_model=MyProjects)
def my_projects(proven: Proven):
    """Return the person's projects, with their roles and what waits in each, and the project they opened last."""
    return commands_views.my_projects(proven)


@accounts_router.get("/me/tasks", response_model=MyTasks)
def my_tasks(proven: Proven):
    """Return everything whose ball is the person's, across their projects."""
    return commands_views.my_tasks(proven)


@accounts_router.get("/me/home", response_model=Home)
def home(proven: Proven):
    """Return the person's projects with their pulse, and their tasks: what the page "Home" shows."""
    return commands_views.home(proven)


@accounts_router.get("/lookups", response_model=Lookups)
def lookups(proven: Proven):
    """Return the names and colours of the catalog's values, which every project shares."""
    return commands_views.lookups(proven)


@notifications_router.get("", response_model=Notifications, dependencies=[Depends(who_quiet)])
def my_notifications(proven: ProvenQuiet):
    """Return the person's newest notifications across their projects; this request never renews their session."""
    return commands_views.my_notifications(proven)


@projects_router.get("", response_model=list[ProjectOut])
def list_projects(proven: Proven):
    """List the active projects the person is a member of."""
    return commands_views.project_list(proven)


@router.get("/security-log", response_model=SecurityLogOut)
def get_security_log(ctx: ProjectCtx, offset: Offset = None, limit: PageSize = None):
    """Return the events that concern the project, newest first. For its owners."""
    return commands_views.project_security_log(ctx, offset=offset or 0, limit=limit)


@router.get("/members", response_model=Members)
def list_members(ctx: ProjectCtx):
    """Return the project's members with their roles, and the owner grants that wait for an answer."""
    return commands_views.member_list(ctx)


@router.get("/settings", response_model=ProjectSettings)
def get_settings(ctx: ProjectCtx):
    """Return the project's environments, and whether the person who asks may change them."""
    return commands_views.project_settings(ctx)


@router.get("/bootstrap", response_model=Bootstrap)
def get_bootstrap(ctx: ProjectCtx):
    """Return the frame's shell: the project, the roles, the people and the lookup tables."""
    return commands_views.bootstrap(ctx)


@router.get("/counts", response_model=FrameCounts)
def get_counts(ctx: ProjectCtx):
    """Return what the frame shows that a save changes: what waits, the round in view, the menu, the tree."""
    return commands_views.counts(ctx)


@router.get("/round", response_model=RoundPage)
def get_round_page(ctx: ProjectCtx, open_node: Annotated[int | None, Query(ge=1)] = None,
                   at: Annotated[str | None, Query(max_length=20)] = None,
                   scope: Literal["all", "mine", "pool"] = "all", with_window: bool = True):
    """Return the round's page: the round in view as a map, the card `open_node` open at `at` in the scope.

    `with_window` false leaves out the open card's tiles: a reload after a write, whose pane reads its own page.
    """
    return commands_views.round_page(ctx, open_node, at, scope, with_window)


@router.get("/tiles/{code}", response_model=TileCardFacts)
def get_tile_card(ctx: ProjectCtx, code: str):
    """Return what a tile's hover card shows, in the person's round in view: sent when the card opens."""
    return commands_views.tile_card(ctx, code)


@router.get("/nodes/{node_id}/tiles", response_model=TilePage)
def get_tile_page(ctx: ProjectCtx, node_id: int, scope: Literal["all", "mine", "pool", "round"] = "all",
                  offset: Annotated[int, Query(ge=0)] = 0,
                  limit: TilesLimit = 104,
                  at: Annotated[str | None, Query(max_length=20)] = None):
    """Return a window of a place's tiles in the person's round in view: sent by the act that shows them."""
    return commands_views.tile_page(ctx, node_id, scope, offset, limit, at)


@router.get("/search", response_model=SearchHits)
def search(ctx: ProjectCtx, q: Annotated[str, Query(max_length=100)] = ""):
    """Search the checks and the tickets."""
    return commands_views.search(ctx, q)


@router.get("/library", response_model=Library)
def get_library(ctx: ProjectCtx, place: Annotated[int | None, Query(ge=1)] = None,
                check: Annotated[str | None, Query(max_length=20)] = None, pre: bool = False):
    """Return the library: the tree, the checks of the place chosen, the coverage and the check chosen.

    With `pre` it also returns the place's prerequisites panel.
    """
    return commands_views.library(ctx, place, check, pre)


@router.get("/nodes/{node_id}", response_model=NodeDetail)
def get_node(ctx: ProjectCtx, node_id: int, at: Annotated[str | None, Query(max_length=20)] = None,
             scope: Literal["all", "mine", "pool"] = "all"):
    """Return a section or branch page; `at`, the check the person came back from, opens its place on it, in `scope`."""
    return commands_views.node_page(ctx, node_id, at, scope)


@router.get("/nodes/{node_id}/checks", response_model=PlaceChecks)
def get_place_checks(ctx: ProjectCtx, node_id: int, place: int,
                     chip: Literal["all", "pass", "fail", "note", "unclear", "blocked", "untested", "retest", "changed",
                                   "partial"] = "all",
                     scope: Literal["all", "mine", "pool"] = "all",
                     offset: Annotated[int, Query(ge=0)] = 0,
                     limit: TilesLimit = 104,
                     at: Annotated[str | None, Query(max_length=20)] = None):
    """Return a window of one place's checks on a section's or branch's page: sent by the act."""
    return commands_views.place_checks(ctx, node_id, place, chip, scope, offset, limit, at)


@router.get("/nodes/{node_id}/tickets/closed", response_model=PlaceClosedTickets)
def get_place_closed_tickets(ctx: ProjectCtx, node_id: int,
                             kind: Annotated[Literal["bug", "enhancement", "feature"], Query()],
                             priority: Annotated[str | None, Query(max_length=20)] = None,
                             severity: Annotated[str | None, Query(max_length=20)] = None,
                             before_id: BeforeId = None):
    """Return a page of a section's or branch's closed tickets of one kind, newest closed first."""
    return commands_views.place_closed_tickets(ctx, node_id, kind, priority, severity, before_id)


@router.get("/checks/{code}/history", response_model=CheckHistory)
def get_check_history(ctx: ProjectCtx, code: str, offset: int = 0):
    """Return the next rounds of the check's history from `offset`: the check page's "Show more"."""
    return commands_views.check_history(ctx, code, offset)


@router.get("/checks/{code}", response_model=CheckDetail)
def get_check(ctx: ProjectCtx, code: str, scope: Literal["all", "mine", "pool"] = "all"):
    """Return the check page, its strip's line in the scope."""
    return commands_views.check_page(ctx, code, scope)


@router.get("/releases", response_model=Releases)
def list_releases(ctx: ProjectCtx, card: str | None = None):
    """Return the project's releases and rounds, and the page of the release chosen (`card=rel:1`; `rnd:2` for a round)."""
    return commands_views.release_list(ctx, card)


@router.get("/releases/rounds", response_model=RoundsPage)
def list_release_rounds(ctx: ProjectCtx, release_id: int | None = None, offset: int = 0):
    """Return a page of a release's rounds, or of "No release" with no release named: the list's "Show more"."""
    return commands_views.release_rounds(ctx, release_id, offset)


@router.get("/releases/{release_id}", response_model=ReleasePage)
def release_page(ctx: ProjectCtx, release_id: int):
    """Read a release's page: each environment's latest round in it, and the open tickets found in it."""
    return commands_views.release_page(ctx, release_id)


@router.get("/rounds/compare", response_model=CompareOut)
def compare_rounds(ctx: ProjectCtx, a: IdParam | None = None, b: IdParam | None = None, all: bool = False):
    """Compare two rounds; with none given, the round in view against the one before it. `all` adds the unchanged checks."""
    return commands_views.compare(ctx, a, b, all)


@router.get("/drafts/{batch_id}", response_model=DraftReview)
def draft_review(ctx: ProjectCtx, batch_id: int):
    """Read a waiting batch whole for its review page."""
    return commands_views.draft_review(ctx, batch_id)
