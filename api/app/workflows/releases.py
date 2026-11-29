"""The workflows of a release: it is written, then answered with the rounds that checked it.

Releases creates, corrects and judges a release; the read side answers it with its rounds and its page. Marking one
released also asks rounds what its rounds are doing.
"""
from app.projects.world import InProject
from app.infrastructure import permissions
from app.releases.models import Release
from app.views.shapes import ReleaseOut, ReleasePage
from app.releases.shapes import ReleaseIn, VerdictIn
from app.views import release_pages
from app.rounds import rounds
from app.releases import releases
from app.identity.people import names_by_id


def _one(ctx: InProject, release: Release) -> ReleaseOut:
    """Return one release as the wire shows it."""
    return release_pages.releases_out(ctx.session, [release], names_by_id(ctx.session, ctx.lang))[0]


def create_release(ctx: InProject, data: ReleaseIn) -> ReleaseOut:
    """Create an open release, and answer it."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "create_release")
    return _one(ctx, releases.create_release(ctx.session, ctx.person, data))


def update_release(ctx: InProject, release_id: int, data: ReleaseIn) -> ReleaseOut:
    """Correct an open release's name and target date, and answer it."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "update_release")
    return _one(ctx, releases.update_release(ctx.session, release_id, data))


def give_verdict(ctx: InProject, release_id: int, data: VerdictIn) -> ReleasePage:
    """Give an open release its readiness verdict, and answer its page."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "give_verdict")
    releases.give_verdict(ctx.session, ctx.person, release_id, data)
    return release_pages.release_page(ctx.session, release_id, names_by_id(ctx.session, ctx.lang), ctx.lang)


def mark_released(ctx: InProject, release_id: int) -> ReleasePage:
    """Mark an open release released, and answer its page.

    Rounds answers the number of the release's lowest running round and when its last round started; releases refuses
    on a running round or on a verdict that does not count as "ready", and marks. The project's write lock comes first,
    as a round's start holds it: a round that starts at the same moment is seen, or waits for the mark.
    """
    permissions.require(ctx.person, ctx.roles_under_lock(), "mark_released")
    running = rounds.lowest_running_number(ctx.session, release_id)
    last_start = rounds.last_starts(ctx.session, [release_id]).get(release_id)
    releases.mark_released(ctx.session, ctx.person, release_id, running, last_start)
    return release_pages.release_page(ctx.session, release_id, names_by_id(ctx.session, ctx.lang), ctx.lang)
