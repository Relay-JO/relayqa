"""The read side's commands: the pages and the reads a person or an agent opens, the page frame and the library among them.

None of them writes. The one exception to "a read sees its own project alone" is the frame's counts: the bar's "where"
menu, with what waits in each project, is read in the session that sees every project (`sessions.across_projects`),
opened beside the project's own and never handed to an engine of the project.
"""
import re
from datetime import datetime

from sqlalchemy import func, or_, select

from app.projects import registry
from app.infrastructure.catalog import SIGN_IN_EVENT_TYPES, STRIP_WINDOW
from app.projects.world import InProject
from app.identity.proven import ProvenPerson, signed_in
from app.identity.people import names_by_id
from app.infrastructure.sessions import across_projects
from app.infrastructure import permissions
from app.infrastructure.db import utcnow
from app.infrastructure.errors import DomainError
from app.rounds.models import Round
from app.checks.models import Node
from app.releases.models import Release
from app.views.shapes import (
    AgentTasks, Bootstrap, CheckDetail, CheckHistory, CompareOut, DraftReview, FrameCounts, Home, Library, Lookups,
    Members, MyProjects, MyTasks, NodeDetail, Notifications, PlaceChecks, ProjectOut, ProjectSettings, ReleasePage,
    Releases, RoundPage, SearchHits, SecurityLogOut, TileCardFacts, TilePage,
)
from app.tickets.shapes import PlaceClosedTickets
from app.rounds.shapes import RoundsPage
from app.identity import accounts as accounts_engine
from app.views import bell as bell_engine
from app.views import check_page as check_page_engine
from app.checks import checks as checks_engine
from app.views import dashboard, release_pages
from app.views import library as library_engine
from app.projects import invitations, owner_grants
from app.views import draft_review as draft_review_engine
from app.checks import drafts as drafts_engine
from app.projects import environments as environments_engine
from app.views import members_page as members_page_engine
from app.views import my_tasks as work_engine
from app.views import node_page as node_page_engine
from app.projects import product_languages as languages_engine
from app.releases import releases
from app.views import round_compare as round_compare_engine
from app.views import round_page as round_page_engine
from app.rounds import rounds as rounds_engine
from app.views import rows as rows_engine
from app.views import security_log_page as security_log_page_engine
from app.views import settings_page as settings_page_engine
from app.views import stuck as stuck_engine
from app.tickets import tickets as tickets_engine
from app.checks import tree as tree_engine
from app.tickets import stalls as stalls_engine
from app.checks.checks import get_check
from app.checks.tree import crumbs_for_paths
from app.rounds.progress import progress_of_round
from app.rounds.rounds import round_for
from app.tickets.tickets import ticket_brief


def _detail(ctx: InProject, code: str, rnd: Round | None) -> tuple[CheckDetail, Node]:
    """Return the shared check details and their node, with the round's counts and the place's prerequisites.

    Keep the node alive for the page's strip: SQLAlchemy's identity map holds weak references, so releasing it here
    would make the strip load it again.
    """
    check = get_check(ctx.session, code)
    node = tree_engine.get_node(ctx.session, check.node_id)
    detail = check_page_engine.check_detail(ctx.session, check, node, rnd, ctx.person, ctx.roles, ctx.lang)
    return detail.model_copy(update={
        "round_counts": progress_of_round(ctx.session, rnd) if rnd else None,
        "prerequisites": node_page_engine.prerequisites_for(ctx.session, node, rnd, detail.crumbs),
    }), node


def check_page(ctx: InProject, code: str, scope: str = "all") -> CheckDetail:
    """Return the check page, with the round's strip over it and its place's prerequisites.

    The strip and the prerequisites are the page's, not the engine's: the library reads a check's card through
    `check_page.check_detail`. The strip is the round's places without tiles, and a window of the check's branch in
    `scope` centred on it.
    """
    permissions.require(ctx.person, ctx.roles, "check_page")
    rnd = round_for(ctx.session, ctx.person)
    detail, node = _detail(ctx, code, rnd)
    return detail.model_copy(update={
        "strip": round_page_engine.map_places(ctx.session, rnd, ctx.person, ctx.lang) if rnd else [],
        "strip_line": (round_page_engine.tile_page(ctx.session, rnd, ctx.person, node.id, scope, 0,
                                                   STRIP_WINDOW, detail.code, centred=True) if rnd else None),
    })


def check_history(ctx: InProject, code: str, offset: int = 0) -> CheckHistory:
    """Return the next rounds of the check's history from `offset`: the check page's "Show more"."""
    permissions.require(ctx.person, ctx.roles, "check_history")
    return check_page_engine.check_history(ctx.session, code, offset, ctx.lang)


def check_read(ctx: InProject, code: str) -> CheckDetail:
    """Return the check as an agent reads it: the check page without the round's strip.

    The strip is the page's way between places, which an agent does not walk; at P12's size it
    was 43% of the page's buffers. The round's counts and the place's prerequisites stay.
    """
    permissions.require(ctx.person, ctx.roles, "check_read")
    detail, _ = _detail(ctx, code, round_for(ctx.session, ctx.person))
    return detail


def search(ctx: InProject, q: str) -> SearchHits:
    """Search the active checks by code or current text, and the tickets by code or title; matching codes first."""
    permissions.require(ctx.person, ctx.roles, "search")
    return SearchHits(checks=checks_engine.search_checks(ctx.session, q),
                      tickets=[ticket_brief(t, None) for t in tickets_engine.search_tickets(ctx.session, q)])


def node_page(ctx: InProject, node_id: int, at: str | None = None, scope: str = "all") -> NodeDetail:
    """Return the section or branch page: its tickets from the tickets engine, the rest from the tree engine.

    `at` is the check the person came back from: its place opens on it; `scope` is the person's, which the open place's
    window keeps.
    """
    permissions.require(ctx.person, ctx.roles, "node_page")
    # The node is loaded once and handed to both engines: the session keeps only a weak reference to a loaded row, so
    # loading it again by id after dropping it costs a second query.
    node = tree_engine.get_node(ctx.session, node_id)
    names = names_by_id(ctx.session, ctx.lang)
    crumbs = crumbs_for_paths(ctx.session, [node.path])[node.path]
    rows, counts, closed = tickets_engine.node_tickets(ctx.session, node, ctx.person, names, {node.path: crumbs})
    return node_page_engine.node_detail(ctx.session, node, round_for(ctx.session, ctx.person), ctx.person, rows, counts, closed,
                                        names, crumbs, ctx.lang, at, scope)


def place_checks(ctx: InProject, node_id: int, place_id: int, chip: str, scope: str, offset: int, limit: int,
                 at: str | None) -> PlaceChecks:
    """Return a window of one place's checks on a section's or branch's page: sent by the act."""
    permissions.require(ctx.person, ctx.roles, "place_checks")
    node = tree_engine.get_node(ctx.session, node_id)
    return rows_engine.place_checks(ctx.session, round_for(ctx.session, ctx.person), ctx.person, node, place_id, chip,
                                    scope, offset, limit, at)


def place_closed_tickets(ctx: InProject, node_id: int, kind: str, priority: str | None, severity: str | None,
                         before_id: int | None) -> PlaceClosedTickets:
    """Return a page of a section's or branch's closed tickets of one kind: sent by the act."""
    permissions.require(ctx.person, ctx.roles, "place_closed_tickets")
    node = tree_engine.get_node(ctx.session, node_id)
    return tickets_engine.node_closed_tickets(ctx.session, node, kind, priority, severity, before_id,
                                              names=names_by_id(ctx.session, ctx.lang))


def draft_review(ctx: InProject, batch_id: int) -> DraftReview:
    """Return a waiting batch for its review page, and the person's next batch in any project."""
    permissions.require(ctx.person, ctx.roles, "draft_review")
    review = draft_review_engine.review(ctx.session, ctx.person, batch_id, ctx.lang)
    with across_projects() as session:
        review.next_batch = drafts_engine.next_waiting(session, ctx.person, batch_id, ctx.lang)
    return review


def project_settings(ctx: InProject) -> ProjectSettings:
    """Return the project's environments and product languages."""
    permissions.require(ctx.person, ctx.roles, "project_settings")
    return ProjectSettings(
        environments=settings_page_engine.environments_out(ctx.session, environments_engine.list_environments(ctx.session)),
        product_languages=settings_page_engine.languages_out(ctx.session, languages_engine.list_product_languages(ctx.session)))


def member_list(ctx: InProject, *, now: datetime | None = None) -> Members:
    """Return the project's members with their roles, and the owner grants and the invitations that wait for an answer.

    The invitations are for a person who may read `pending_invitations` (an owner), empty for anyone else: the members'
    page loads in one request.
    """
    permissions.require(ctx.person, ctx.roles, "member_list")
    now = now or utcnow()
    may_see = permissions.may(ctx.person, ctx.roles, "pending_invitations")
    waiting = invitations.waiting(ctx.session, ctx.lang, now) if may_see else []
    return Members(members=members_page_engine.member_rows(ctx.session, ctx.person, ctx.roles, ctx.lang),
                   owner_grants=owner_grants.waiting(ctx.session, ctx.lang, now), invitations=waiting)


def my_sign_ins(proven: ProvenPerson, *, offset: int = 0, limit: int | None = None) -> SecurityLogOut:
    """Return the sign-in attempts made as the person signed in, newest first: the ones that worked, and the ones that did not."""
    with signed_in(proven, "my_sign_ins") as (session, person):
        return security_log_page_engine.page(session, done_by=person.id, event_types=SIGN_IN_EVENT_TYPES, offset=offset,
                           limit=limit)


def project_security_log(ctx: InProject, *, offset: int = 0, limit: int | None = None) -> SecurityLogOut:
    """Return the events that concern the project, newest first, for its owners."""
    permissions.require(ctx.person, ctx.roles, "project_security_log")
    return security_log_page_engine.page(ctx.session, project_id=ctx.project_id, offset=offset, limit=limit, lang=ctx.lang)


def my_notifications(proven: ProvenPerson, *, now: datetime | None = None) -> Notifications:
    """Return the newest notifications of the person signed in, across all their projects, and their unread count.

    The bell asks this every 30 seconds, so it never renews the session: a tab left open must not keep itself signed in.
    The entry proves the person without renewing their session (`deps.ProvenQuiet`).
    """
    now = now or utcnow()
    with signed_in(proven, "my_notifications", across=True) as (session, person):
        return bell_engine.page(session, person.id, proven.lang, now)


def project_list(proven: ProvenPerson) -> list[ProjectOut]:
    """Return the active projects the person is a member of, with their counters, ordered by slug.

    The admin too: the admin mark gives no project, and the projects of the whole tool are the admin's overview
    (`admin.commands.projects_overview`).
    """
    with signed_in(proven, "project_list", across=True) as (session, person):
        return dashboard.summaries(session, person.id)


def my_projects(proven: ProvenPerson, *, now: datetime | None = None) -> MyProjects:
    """Return the projects of the person, with their roles, what waits in each and its pulse, their last project, and invitations.

    The invitations are the ones `projects.commands.my_invitations` lists, read with the same engine in this session, so
    "My projects" loads in one request.
    """
    now = now or utcnow()
    with signed_in(proven, "my_projects", across=True, snapshot=True) as (session, person):
        account = accounts_engine.own_account(session, person.id)
        return MyProjects(projects=dashboard.member_projects(session, person, pulse=True, lang=proven.lang),
                          last_project=registry.last_project_slug(session, account),
                          invitations=invitations.mine(session, person.id, proven.lang, now))


def my_tasks(proven: ProvenPerson) -> MyTasks:
    """Return everything whose ball is the person's, across their projects."""
    with signed_in(proven, "my_tasks", across=True, snapshot=True) as (session, person):
        return work_engine.my_tasks(session, person, proven.lang)


def agent_tasks(proven: ProvenPerson) -> AgentTasks:
    """Return what waits for the agent who asks, with its one line: the first call of its session."""
    with signed_in(proven, "agent_tasks", across=True, snapshot=True) as (session, person):
        return work_engine.agent_tasks(session, person, proven.lang)


def home(proven: ProvenPerson, *, now: datetime | None = None) -> Home:
    """Return the page "Home": the person's projects by name, their tasks for the day's line, and their stuck work.

    What's New is the bell's, a frame read. One read for the page: the tasks are found once, and
    the projects' waiting counts and the stalls are read from them.
    """
    now = now or utcnow()
    with signed_in(proven, "home", across=True, snapshot=True) as (session, person):
        account = accounts_engine.own_account(session, person.id)
        queue = stalls_engine.fixes_held(session, person.id)
        tasks, timeline = work_engine.my_tasks_with_timeline(session, person, [t for t, _ in queue], proven.lang)
        stalled = stalls_engine.stalls_in(queue, timeline.stamps, timeline.at_work, now)
        return Home(projects=dashboard.member_projects(session, person, pulse=False, lang=proven.lang, tasks=tasks),
                    tasks=tasks, stuck=stuck_engine.stuck(session, person, account, tasks, stalled, now))


def lookups(proven: ProvenPerson) -> Lookups:
    """Return the names and colours of the catalog's values (statuses, priorities, kinds…), which every project shares.

    The pages outside a project read them here; a project's frame carries the same values.
    """
    with signed_in(proven, "lookups") as (session, _person):
        return dashboard.lookups(session)


def compare(ctx: InProject, a: int | None = None, b: int | None = None, include_same: bool = False) -> CompareOut:
    """Return the checks whose result changed between round a and round b, and with `include_same` the others too.

    With no b it is the round in view; with no a it is the round before b on the same environment, and b itself when it
    is the first (every check then reads "same").

    Raises:
        DomainError: ROUND_NOT_FOUND (also when no b is given and no round is in view).
    """
    permissions.require(ctx.person, ctx.roles, "compare")
    if b is None:
        viewed = rounds_engine.round_for(ctx.session, ctx.person)
        if viewed is None:
            raise DomainError("ROUND_NOT_FOUND", round_id=0)
        b = viewed.id
    if a is None:
        previous = rounds_engine.previous_round(ctx.session, rounds_engine.get_round(ctx.session, b))
        a = previous.id if previous else b
    return round_compare_engine.compare_rounds(ctx.session, a, b, ctx.lang, include_same)


def release_list(ctx: InProject, card: str | None = None) -> Releases:
    """Return the project's releases, open first, with their rounds, and the page of the release the card chosen names.

    `card` is `rel:{id}` (a release's card, whose page is read too) or `rnd:{id}` (a round's card, which the rounds
    already carry); the page of a round's card needs nothing more.

    Raises:
        DomainError: RELEASES_CARD_INVALID.
    """
    permissions.require(ctx.person, ctx.roles, "release_list")
    chosen = re.fullmatch(r"(rel|rnd):(\d{1,9})", card) if card is not None else None
    if card is not None and chosen is None:
        raise DomainError("RELEASES_CARD_INVALID", card=card)
    names = names_by_id(ctx.session, ctx.lang)
    page = release_pages.release_page(ctx.session, int(chosen.group(2)), names, ctx.lang) if chosen and chosen.group(1) == "rel" else None
    card_round = int(chosen.group(2)) if chosen and chosen.group(1) == "rnd" else None
    shown = _shown_open(ctx, card_round)
    none, none_total = rounds_engine.rounds_on_page(ctx.session, [Round.release_id.is_(None)])
    # both lists are worded in one pass: a running round of "No release" is in both
    worded = {r.id: r for r in rounds_engine.rounds_out(ctx.session, list({r.id: r for r in shown + none}.values()),
                                                        ctx.person, ctx.roles, names, ctx.lang)}
    return Releases(releases=release_pages.releases_out(ctx.session, releases.list_releases(ctx.session), names),
                    rounds=[worded[r.id] for r in shown],
                    no_release=RoundsPage(rounds=[worded[r.id] for r in none], total=none_total, offset=0),
                    newest_round_number=ctx.session.scalar(select(func.max(Round.number))), release_page=page)


def _shown_open(ctx: InProject, card_round: int | None) -> list[Round]:
    """Return the rounds the releases' list shows open beside "No release"'s page, newest first, and the card's round.

    The running rounds and those of the open releases: a released release is folded, and its rounds are read when it
    opens. One query.
    """
    open_releases = select(Release.id).where(Release.status == "open")
    return list(ctx.session.scalars(select(Round).where(or_(
        Round.status == "running", Round.release_id.in_(open_releases), Round.id == card_round))
        .order_by(Round.number.desc())))


def release_rounds(ctx: InProject, release_id: int | None = None, offset: int = 0) -> RoundsPage:
    """Return a page of a release's rounds, newest first, or of "No release" with no release named.

    The act of opening a released release, or of "Show more" under a group of the releases' list.
    """
    permissions.require(ctx.person, ctx.roles, "release_rounds")
    if release_id is not None:
        releases.get_release(ctx.session, release_id)
    where = [Round.release_id.is_(None) if release_id is None else Round.release_id == release_id]
    return rounds_engine.rounds_page(ctx.session, ctx.person, ctx.roles, ctx.lang, where, max(offset, 0))


def release_page(ctx: InProject, release_id: int) -> ReleasePage:
    """Return a release's page: its verdict, each environment's latest round in it, and the open tickets found in it."""
    permissions.require(ctx.person, ctx.roles, "release_page")
    return release_pages.release_page(ctx.session, release_id, names_by_id(ctx.session, ctx.lang), ctx.lang)


def bootstrap(ctx: InProject) -> Bootstrap:
    """Return the project's page frame's shell: the project, the person's roles and permissions, the people, the lookups.

    The project itself is one of the person's: `in_project` opens a world for its members alone.
    """
    permissions.require(ctx.person, ctx.roles, "bootstrap")
    with across_projects() as session:
        current = next(p for p in dashboard.summaries(session, ctx.person.id) if p.slug == ctx.slug)
    return dashboard.bootstrap(ctx.session, current, ctx.roles, ctx.person, permissions.allowed_commands(ctx.person, ctx.roles),
                               ctx.lang)


def counts(ctx: InProject) -> FrameCounts:
    """Return what the frame shows that a save changes: what waits in the person's projects, the round, the tree."""
    permissions.require(ctx.person, ctx.roles, "counts")
    with across_projects(snapshot=True) as session:  # its counts are several statements that must agree
        mine = dashboard.member_projects(session, ctx.person)
    return dashboard.frame_counts(ctx.session, round_for(ctx.session, ctx.person), mine, ctx.roles, ctx.person, ctx.lang)


def round_page(ctx: InProject, open_node: int | None = None, at: str | None = None, scope: str = "all",
               with_window: bool = True) -> RoundPage:
    """Return the round's page in the round the person works in, the card `open_node` open at `at`."""
    permissions.require(ctx.person, ctx.roles, "round_page")
    return round_page_engine.round_page(ctx.session, round_for(ctx.session, ctx.person), ctx.person, ctx.roles, ctx.lang,
                                        open_node, at, scope, with_window)


def tile_page(ctx: InProject, node_id: int, scope: str, offset: int, limit: int, at: str | None = None) -> TilePage:
    """Return a window of a place's tiles in the round the person works in: a read its act sends."""
    permissions.require(ctx.person, ctx.roles, "tile_page")
    return round_page_engine.tile_page(ctx.session, round_for(ctx.session, ctx.person), ctx.person, node_id, scope,
                                       offset, limit, at)


def tile_card(ctx: InProject, code: str) -> TileCardFacts:
    """Return what a tile's hover card shows, in the round the person works in: a read its act sends."""
    permissions.require(ctx.person, ctx.roles, "tile_card")
    return round_page_engine.tile_card(ctx.session, round_for(ctx.session, ctx.person), ctx.person, code, ctx.roles,
                                       ctx.lang)


def library(ctx: InProject, place: int | None, check: str | None, panel: bool = False) -> Library:
    """Return the library with the place and the check chosen: the tree, the place's checks, the coverage and the text.

    The place's prerequisites panel comes with it when `panel` asks for it.
    """
    permissions.require(ctx.person, ctx.roles, "library")
    return library_engine.library(ctx.session, place, check, round_for(ctx.session, ctx.person), ctx.person, ctx.roles, ctx.lang,
                                  panel)
