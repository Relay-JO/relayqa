"""The reads that span a project's areas, the page frame and the board, called in-process."""
from typing import NamedTuple

import pytest

from app.views import commands as commands_views
from app.checks.shapes import NodeOut
from app.admin import commands as commands_admin
from app.admin.shapes import SuspendIn
from tests.build import AGENT_KEY, Build, person_id


class AlphaAndBeta(NamedTuple):
    """Alpha's section and beta's build."""
    section: NodeOut
    beta: Build


@pytest.fixture
def frame_alpha_and_beta(build):
    """Alpha, with a section, a check and a running round, and an empty beta that only the owner belongs to."""
    section = build.section("باب", "AAA", checks=["عنصر"])
    build.round()
    return AlphaAndBeta(section, build.project("beta", "Beta", alone=True))


@pytest.fixture
def two_releases(build):
    """Alpha with a section of one check, and two releases: 2.4 and 2.5, answered as their ids."""
    build.section("أبواب", "RRR", checks=["عنصر"])
    return build.release("2.4"), build.release("2.5")


def _my_projects(world):
    """Return the owner's projects as the frame lists them: slug, roles, and how many rows wait."""
    with world() as ctx:
        return [(p.slug, p.roles, p.waiting) for p in commands_views.counts(ctx).my_projects]


def test_the_bootstrap_lists_projects_and_shows_one(world, frame_alpha_and_beta):
    with world() as ctx:
        frame = commands_views.bootstrap(ctx)
        counts = commands_views.counts(ctx)
    assert frame.project.slug == "alpha" and frame.project.check_count == 1
    assert [p.slug for p in counts.my_projects] == ["alpha", "beta"]
    assert counts.round_in_view is not None and [n.title for n in counts.tree] == ["باب"]


def test_the_frame_lists_the_commands_the_person_may_use(world):
    with world("owner") as ctx:  # owner and tester
        owner = commands_views.bootstrap(ctx).allowed_commands
    with world(AGENT_KEY) as ctx:  # the owner's agent, a developer
        developer = commands_views.bootstrap(ctx).allowed_commands
    assert {"start_rounds", "close_round", "record_result", "create_release"} <= set(owner)
    assert not {"start_rounds", "close_round", "set_round_release", "add_round_language"} & set(developer)
    # the positive twin of the developer's refusals: what every member may run, they may
    assert {"round_list", "check_page", "enter_round"} <= set(developer)


def test_the_bootstrap_counts_the_open_tickets_of_each_kind(build, world):
    section = build.section("باب", "AAA")
    for kind in ("bug", "bug", "feature"):
        build.ticket(kind=kind, node=section.id, title="x")
    with world() as ctx:
        frame = commands_views.counts(ctx)
    assert frame.open_by_kind == {"bug": 2, "enhancement": 0, "feature": 1}
    assert frame.open_ticket_count == 3


def test_the_round_page_counts_the_rounds_checks(build, world):
    build.section("باب", "AAA", checks=["عنصر"])
    build.round()
    with world() as ctx:
        page = commands_views.round_page(ctx)
    assert page.counts.total == 1


def test_the_frame_lists_the_persons_projects_with_what_waits(world, frame_alpha_and_beta):
    # alpha's running round puts its one check in the owner's queue; beta was created with the three roles
    assert _my_projects(world) == [("alpha", ["owner", "tester"], 1), ("beta", ["owner", "tester", "developer"], 0)]
    beta = frame_alpha_and_beta.beta
    # the owner's: their agent is no member of beta
    beta.ticket(kind="bug", node=beta.section("باب", "BBB", who="owner").id, title="x", steps="1. Pay")
    assert _my_projects(world) == [("alpha", ["owner", "tester"], 1), ("beta", ["owner", "tester", "developer"], 1)]


def test_the_rounds_menu_holds_the_running_rounds_and_the_last_closed_one(build, world, two_releases):
    first, other = two_releases
    envs = [build.environment(name) for name in ("Chrome", "Firefox", "Safari")]
    one, two, three = build.rounds(release=first, environments=envs)
    build.close(one.id)
    (elsewhere,) = build.rounds(release=other, environments=envs[:1])
    build.close(elsewhere.id)  # closed later, in another release
    build.enter(two.id)
    with world() as ctx:
        menu = commands_views.counts(ctx).round_menu
    assert [(r.number, r.environment, r.release.name, r.counts.total) for r in menu.running] == [
        (two.number, "Firefox", "2.4", 1), (three.number, "Safari", "2.4", 1)]
    assert (menu.last_closed.id, menu.last_closed.status) == (one.id, "closed")


def test_with_no_round_in_view_the_last_closed_round_is_the_projects_newest(build, world, two_releases):
    for release in two_releases:
        (started,) = build.rounds(release=release)
        build.close(started.id)
    with world(AGENT_KEY) as ctx:  # the agent entered no round, and none runs
        frame = commands_views.counts(ctx)
    assert frame.round_in_view is None and frame.round_menu.running == []
    assert frame.round_menu.last_closed.release.name == "2.5"


def test_the_frame_carries_the_active_environments_and_languages(build, world):
    chrome, firefox = build.environment("Chrome"), build.environment("Firefox")
    build.environment_active(firefox, False)
    arabic, english = build.product_language("Arabic"), build.product_language("English")
    build.product_language_active(english, False)
    with world("owner") as ctx:
        frame = commands_views.bootstrap(ctx)
    assert [(e.id, e.name) for e in frame.environments] == [(chrome, "Chrome")]
    assert [(lang.id, lang.name) for lang in frame.product_languages] == [(arabic, "Arabic")]


# The work each person of the frame can be assigned: read from the permission rows a ticket's
# fix and a test (a retest, a question, a part of a round) ask, never by a role named in the UI.
def test_the_frame_names_the_work_each_person_can_be_assigned(build, world):
    # Mutation: in `dashboard.bootstrap`, give every person `assignable_to=["fix", "test"]`; the agent's row fails.
    with world() as ctx:
        people = {p.key: p.assignable_to for p in commands_views.bootstrap(ctx).people}
    assert people == {"owner": ["test"], "dev": ["fix"], AGENT_KEY: []}


def test_the_frame_leaves_a_suspended_person_out_of_the_work_assigned(build, world):
    admin = build.admin()  # the first run comes before any other account
    build.account("dev")
    commands_admin.suspend_account(admin, person_id("dev"), SuspendIn())
    with world() as ctx:
        people = {p.key: p.assignable_to for p in commands_views.bootstrap(ctx).people}
    assert people["dev"] == [] and people["owner"] == ["test"]


def test_only_the_deferred_status_names_the_kinds_it_takes(world):
    # Mutation: in `dashboard.lookups`, give every status the kinds; the open status's row fails.
    with world() as ctx:
        statuses = {s.code: s.kinds for s in commands_views.bootstrap(ctx).lookups.ticket_statuses}
    assert statuses["deferred"] == ["enhancement", "feature"]
    assert statuses["in_progress"] is None
