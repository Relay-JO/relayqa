"""The project's releases, called in-process: no HTTP between the test and the
command. A release is released through its verdict and "released", as the owner marks it: its rounds closed first."""
from datetime import date

import pytest
from sqlalchemy import select

from app.views import commands as commands_views
from app.releases import commands as commands_releases
from app.rounds import commands as commands_rounds
from app.releases.models import ReadinessVerdict
from app.views.shapes import ReleaseOut, Releases
from app.rounds.shapes import RoundCreate
from app.releases.shapes import ReleaseIn, VerdictIn
from tests.build import AGENT_KEY
from tests.commands.conftest import refused
from app.workflows import releases as workflows_releases


def _listed(world, who="owner"):
    """Return the releases as the person reads them, open first."""
    with world(who) as ctx:
        return commands_views.release_list(ctx).releases


def _names(listed):
    """Return the names of the releases, in order."""
    return [r.name for r in listed]


def _released(build, release):
    """Give the release "ready" and mark it released: what a test needs of a release that shipped."""
    build.verdict(release)
    build.mark_released(release)


def _start(build, release, *environments, close=True):
    """Start rounds of the release in the environments given (none: one with no environment), and close them."""
    started = build.rounds(release=release, environments=environments)
    if close:
        for one in started:
            build.close(one.id)
    return started


def _page(world, release, who="owner"):
    """Return the release's page as the person reads it."""
    with world(who) as ctx:
        return commands_views.release_page(ctx, release)


def _rows(page):
    """Return the page's rows as (environment, the number of its latest round or None, rounds)."""
    return [(row.environment, row.latest.number if row.latest else None, row.rounds) for row in page.environments]


def _checks(build):
    """Write a section with three checks, USR-001 to USR-003, for the rounds of the release to record on."""
    build.section("المستخدمون", "USR", checks=("أول", "ثان", "ثالث"))


def test_an_owner_creates_a_release_with_a_target_date_or_none(world):
    with world("owner") as ctx:
        dated = workflows_releases.create_release(ctx, ReleaseIn(name="2.4", target_date=date(2026, 12, 1)))
        undated = workflows_releases.create_release(ctx, ReleaseIn(name="2.5"))
    assert dated == ReleaseOut(id=dated.id, name="2.4", target_date=date(2026, 12, 1), status="open", released_at=None,
                               released_by=None, created=dated.created, round_count=0, verdict=None)
    assert undated == ReleaseOut(id=undated.id, name="2.5", target_date=None, status="open", released_at=None,
                                 released_by=None, created=undated.created, round_count=0, verdict=None)
    # who made it is the owner who asked
    assert dated.created.by == undated.created.by
    assert {r.id: r for r in _listed(world)} == {dated.id: dated, undated.id: undated}


def test_a_release_name_is_trimmed(build, world):
    build.release("  2.4 \n")
    assert _names(_listed(world)) == ["2.4"]


@pytest.mark.parametrize("blank", ["", "   ", "\t\n"])
@pytest.mark.parametrize("act", [
    pytest.param(lambda ctx, release, data: workflows_releases.create_release(ctx, data), id="create"),
    pytest.param(lambda ctx, release, data: workflows_releases.update_release(ctx, release, data), id="correct"),
])
def test_a_blank_release_name_is_refused(build, world, blank, act):
    release = build.release("2.4")
    with world("owner") as ctx:
        assert refused(act, ctx, release, ReleaseIn(name=blank)).code == "RELEASE_NAME_REQUIRED"
    assert _names(_listed(world)) == ["2.4"]


@pytest.mark.parametrize("same", ["2.4", " 2.4 "])
def test_a_release_name_taken_is_refused(build, world, same):
    build.release("2.4")
    with world("owner") as ctx:
        taken = refused(workflows_releases.create_release, ctx, ReleaseIn(name=same))
    assert (taken.code, taken.params) == ("RELEASE_NAME_TAKEN", {"name": "2.4"})
    assert _names(_listed(world)) == ["2.4"]


def test_a_release_corrected_to_another_ones_name_is_refused(build, world):
    build.release("2.4")
    second = build.release("Hotfix")
    with world("owner") as ctx:
        assert refused(workflows_releases.update_release, ctx, second, ReleaseIn(name="2.4")).code == "RELEASE_NAME_TAKEN"
        # the twin: a release keeps its own name whatever its case, and a free name is accepted
        assert workflows_releases.update_release(ctx, second, ReleaseIn(name="HOTFIX")).name == "HOTFIX"
        assert workflows_releases.update_release(ctx, second, ReleaseIn(name="hotfix")).name == "hotfix"
        # a name taken in any case
        assert refused(workflows_releases.create_release, ctx, ReleaseIn(name="HotFix")).code == "RELEASE_NAME_TAKEN"
    assert sorted(_names(_listed(world))) == ["2.4", "hotfix"]


def test_an_owner_corrects_an_open_release(build, world):
    release = build.release("2.4", target_date=date(2026, 12, 1))
    created = _listed(world)[0].created
    with world("owner") as ctx:
        renamed = workflows_releases.update_release(ctx, release, ReleaseIn(name="2.4.1", target_date=date(2027, 1, 5)))
        assert renamed == ReleaseOut(id=release, name="2.4.1", target_date=date(2027, 1, 5), status="open",
                                     released_at=None, released_by=None, created=created, round_count=0, verdict=None)
        cleared = workflows_releases.update_release(ctx, release, ReleaseIn(name="2.4.1"))
    assert cleared.target_date is None  # a correction without a date takes the date away
    assert _listed(world) == [cleared]


def test_correcting_a_release_that_does_not_exist_is_refused(build, world):
    release = build.release("2.4")
    with world("owner") as ctx:
        gone = refused(workflows_releases.update_release, ctx, release + 999, ReleaseIn(name="x"))
    assert (gone.code, gone.params) == ("RELEASE_NOT_FOUND", {"release_id": release + 999})
    assert _names(_listed(world)) == ["2.4"]


def test_a_released_release_changes_no_more(build, world):
    open_one, shipped = build.release("2.4"), build.release("2.3")
    _released(build, shipped)
    with world("owner") as ctx:
        taken = refused(workflows_releases.update_release, ctx, shipped, ReleaseIn(name="2.3.1"))
        assert (taken.code, taken.params) == ("RELEASE_RELEASED", {"name": "2.3"})
        # the twin: the open one is corrected, and the released one still reads as it was
        assert workflows_releases.update_release(ctx, open_one, ReleaseIn(name="2.4.1")).name == "2.4.1"
        listed = commands_views.release_list(ctx).releases
    assert [(r.name, r.status) for r in listed] == [("2.4.1", "open"), ("2.3", "released")]
    assert listed[1].released_at is not None


def test_open_releases_come_before_released_ones(build, world):
    # The releases are created in this order, and the list orders by creation, then by id, newest first: a release
    # created in the same second as another is still the newer by its id. Mutation: order oldest first in
    # `releases/releases.py`; this goes red.
    ids = {name: build.release(name) for name in ("2.1", "2.2", "2.3", "2.4")}
    _released(build, ids["2.2"])
    # open ones newest first (2.4, 2.3, 2.1), then the released (2.2)
    assert _names(_listed(world)) == ["2.4", "2.3", "2.1", "2.2"]
    _released(build, ids["2.4"])
    assert _names(_listed(world)) == ["2.3", "2.1", "2.4", "2.2"]


@pytest.mark.parametrize("who, may", [
    pytest.param("owner", True, id="owner"),
    pytest.param("tester", False, id="tester"),
    pytest.param("dev", False, id="developer"),
    pytest.param(AGENT_KEY, False, id="agent"),
])
def test_the_releases_say_whether_the_person_may_change_them(build, world, who, may):
    build.person("tester", "tester")
    build.release("2.4")
    with world(who) as ctx:
        releases = commands_views.release_list(ctx)
        allowed = "create_release" in commands_views.bootstrap(ctx).allowed_commands
    assert (isinstance(releases, Releases), _names(releases.releases), allowed) == (True, ["2.4"], may)


def test_a_release_counts_the_rounds_that_belong_to_it(build, world):
    first = build.release("2.4")
    build.release("2.5")
    build.close(build.round(release=first).id)
    build.round(release=first)
    assert {r.name: r.round_count for r in _listed(world)} == {"2.4": 2, "2.5": 0}


# ── a release's page ──


def test_the_release_page_shows_each_environments_latest_round(build, world):
    _checks(build)
    release = build.release("2.4")
    chrome, firefox = build.environment("Chrome"), build.environment("Firefox")
    _start(build, release, chrome)
    _start(build, release, firefox)
    third, = _start(build, release, chrome, close=False)
    build.result(third.id, "USR-001", "fail", severity="major")
    page = _page(world, release)
    # Chrome's latest is the third round, with its own counts; Firefox's only round is the second
    assert _rows(page) == [("Chrome", 3, 2), ("Firefox", 2, 1)]
    latest = page.environments[0].latest
    assert (latest.id, latest.status, latest.counts.failed, latest.environment.name) == (third.id, "running", 1, "Chrome")
    assert (page.release.id, page.release.round_count) == (release, 3)


def test_an_active_environment_with_no_round_shows_as_not_checked_yet(build, world):
    _checks(build)
    release, other = build.release("2.4"), build.release("2.5")
    chrome, firefox, _edge, old, retired = (build.environment(name)
                                            for name in ("Chrome", "Firefox", "Edge", "Old", "Retired"))
    _start(build, other, firefox)  # a round of another release does not check Firefox for this one
    _start(build, release, chrome)
    _start(build, release, retired)
    for environment in (old, retired):
        build.environment_active(environment, False)
    page = _page(world, release)
    # Firefox and Edge are active and unchecked: a row with no round; Old is disabled and unchecked: no row; Retired is
    # disabled but a round of the release checked it, so it keeps its row
    assert _rows(page) == [("Chrome", 2, 1), ("Firefox", None, 0), ("Edge", None, 0), ("Retired", 3, 1)]
    assert page.environments[1].latest is None


def test_an_environments_row_says_what_its_latest_round_left_unchecked(build, world):
    _checks(build)
    release = build.release("2.4")
    chrome = build.environment("Chrome")
    build.environment("Firefox")
    started, = _start(build, release, chrome, close=False)
    build.result(started.id, "USR-001", "pass")
    build.result(started.id, "USR-002", "unclear", note="أين؟")  # unclear counts as not checked; USR-003 has none
    page = _page(world, release)
    # the twin: Firefox, which no round took, answers None
    assert [(row.environment, row.not_checked) for row in page.environments] == [("Chrome", 2), ("Firefox", None)]


def test_rounds_with_no_environment_show_in_one_row(build, world):
    _checks(build)
    release = build.release("2.4")
    # a project that has environments asks every round for one, so these two began before it had any
    _start(build, release)
    _start(build, release)
    _start(build, release, build.environment("Chrome"))
    page = _page(world, release)
    # the row of no environment is last, and counts both of its rounds
    assert _rows(page) == [("Chrome", 3, 1), (None, 2, 2)]
    assert page.environments[1].latest.environment is None


def test_the_open_tickets_are_those_found_in_the_releases_rounds(build, world):
    _checks(build)
    release, other = build.release("2.4"), build.release("2.5")
    chrome = build.environment("Chrome")
    first, = _start(build, release, chrome, close=False)
    build.result(first.id, "USR-001", "fail", severity="major", note="مقلوب")  # BUG-001
    build.result(first.id, "USR-002", "fail", severity="minor", note="مائل")  # BUG-002
    build.result(first.id, "USR-001", "pass")  # the failed row is history now; its ticket is still open
    build.close(first.id)
    elsewhere, = _start(build, other, chrome, close=False)
    build.result(elsewhere.id, "USR-003", "fail", severity="major", note="ناقص")  # BUG-003, of 2.5
    build.act("BUG-002", "close", who="owner", close_reason="by_design")
    assert [(i.code, i.status) for i in _page(world, release).open_tickets] == [("BUG-001", "new")]
    # the twin: the other release shows its own ticket, and the closed one stays out of both
    assert [i.code for i in _page(world, other).open_tickets] == ["BUG-003"]


@pytest.fixture
def found_in_a_released_release(build):
    """Return (the released release 2.3, the open 2.4): BUG-001 and BUG-002 were found in 2.3, BUG-002 is closed since."""
    _checks(build)
    released, open_one = build.release("2.3"), build.release("2.4")
    first, = _start(build, released, build.environment("Chrome"), close=False)
    build.result(first.id, "USR-001", "fail", severity="major", note="مقلوب")  # BUG-001
    build.result(first.id, "USR-002", "fail", severity="minor", note="مائل")  # BUG-002
    build.close(first.id)
    build.act("BUG-002", "close", who="owner", close_reason="by_design")
    _released(build, released)
    return released, open_one


def test_an_open_release_carries_the_open_tickets_of_the_released_ones(world, found_in_a_released_release):
    _released_one, open_one = found_in_a_released_release
    page = _page(world, open_one)
    # BUG-001 is open and was found in 2.3, which is released; BUG-002 is closed
    assert [(c.ticket.code, c.release) for c in page.carried_tickets] == [("BUG-001", "2.3")]
    # the twin: an open release's own tickets stay in `open_tickets`, never in the carried ones
    assert page.open_tickets == []


def test_a_released_release_carries_none(world, found_in_a_released_release):
    released, _open_one = found_in_a_released_release
    page = _page(world, released)
    assert page.carried_tickets == []
    # the twin: the same ticket is in the released release's own open tickets
    assert [t.code for t in page.open_tickets] == ["BUG-001"]


def _by_hand(build, release):
    """Open a bug by hand on USR-003 that names the release it was found in, and return its code."""
    return build.ticket(title="رآه العميل", check="USR-003", steps="1. افتح", found_in_release_id=release)


def test_an_open_bug_naming_a_release_shows_on_its_page(build, world):
    _checks(build)
    release = build.release("2.4")
    first, = _start(build, release, build.environment("Chrome"), close=False)
    build.result(first.id, "USR-001", "fail", severity="major", note="مقلوب")  # BUG-001, found in a round
    named = _by_hand(build, release)  # BUG-002
    assert [t.code for t in _page(world, release).open_tickets] == ["BUG-001", named]
    # the twin: closed, it shows no more
    build.act(named, "close", who="owner", close_reason="by_design")
    assert [t.code for t in _page(world, release).open_tickets] == ["BUG-001"]


def test_a_ticket_found_in_a_round_keeps_its_rounds_release(build, world):
    _checks(build)
    release, other = build.release("2.4"), build.release("2.5")
    first, = _start(build, release, build.environment("Chrome"), close=False)
    build.result(first.id, "USR-001", "fail", severity="major", note="مقلوب")  # BUG-001, names no release
    assert [t.code for t in _page(world, release).open_tickets] == ["BUG-001"]
    assert _page(world, other).open_tickets == []


def test_a_bug_naming_a_released_release_is_carried(build, world):
    _checks(build)
    released, open_one = build.release("2.3"), build.release("2.4")
    named = _by_hand(build, released)
    _released(build, released)
    page = _page(world, open_one)
    assert [(c.ticket.code, c.release) for c in page.carried_tickets] == [(named, "2.3")]
    assert page.open_tickets == []


def test_the_names_are_every_release_newest_first(build, world):
    old, new = build.release("2.3"), build.release("2.4")
    _released(build, old)
    with world("owner") as ctx:
        names = commands_releases.release_names(ctx)
    assert [(r.id, r.name) for r in names] == [(new, "2.4"), (old, "2.3")]


def test_the_releases_read_carries_the_rounds_and_the_chosen_release(world, found_in_a_released_release):
    released, open_one = found_in_a_released_release
    with world("owner") as ctx:
        by_release = commands_views.release_list(ctx, f"rel:{open_one}")
        folded = commands_views.release_rounds(ctx, released).rounds[0]
        by_round = commands_views.release_list(ctx, f"rnd:{folded.id}")
        bare = commands_views.release_list(ctx)
    # round 1 is of 2.3, released and folded: the read carries it only as the card chosen
    assert (by_release.rounds, bare.rounds) == ([], [])
    assert by_release.release_page.release.id == open_one
    assert by_release.release_page.carried_tickets[0].ticket.code == "BUG-001"
    # a round's card needs nothing more than its round; no card, no page
    assert (by_round.release_page, bare.release_page) == (None, None)
    assert [r.number for r in by_round.rounds] == [1]


def test_a_releases_card_that_names_no_release_or_round_is_refused(world):
    with world("owner") as ctx:
        assert refused(commands_views.release_list, ctx, "rel:one").code == "RELEASES_CARD_INVALID"


@pytest.mark.parametrize("who, may", [
    pytest.param("owner", True, id="owner"),
    pytest.param("tester", False, id="tester"),
    pytest.param(AGENT_KEY, False, id="agent"),
])
def test_the_frame_says_whether_the_person_may_change_the_release(build, world, who, may):
    build.person("tester", "tester")
    build.release("2.4")
    with world(who) as ctx:
        assert ("update_release" in commands_views.bootstrap(ctx).allowed_commands) is may


# What a release write a tester and a developer may not send leaves behind (the permission table proves the refusal of
# each, `pure/test_permissions.py`).
_WRITES = {
    "create": lambda ctx, release: workflows_releases.create_release(ctx, ReleaseIn(name="2.5")),
    "update": lambda ctx, release: workflows_releases.update_release(
        ctx, release, ReleaseIn(name="2.4.1", target_date=date(2026, 12, 1))),
}


@pytest.mark.parametrize("write", _WRITES.values(), ids=_WRITES)
def test_a_refused_release_write_changes_nothing(world, build, write):
    build.person("tester", "tester")
    release = build.release("2.4")
    before = _listed(world)
    codes = []
    for who in ("tester", "dev"):
        with world(who) as ctx:
            codes.append(refused(write, ctx, release).code)
    assert (codes, _listed(world)) == (["PERMISSION_DENIED"] * 2, before)


@pytest.mark.parametrize("act", [
    pytest.param(lambda ctx, release: workflows_releases.give_verdict(ctx, release, VerdictIn(verdict="ready")),
                 id="verdict"),
    pytest.param(workflows_releases.mark_released, id="release"),
])
def test_a_refused_verdict_or_release_changes_nothing(world, build, act):
    build.person("tester", "tester")
    release = build.release("2.4")
    before = _page(world, release)
    codes = []
    for who in ("tester", "dev"):
        with world(who) as ctx:
            codes.append(refused(act, ctx, release).code)
    after = _page(world, release)
    assert (codes, after, after.verdict, after.release.status) == (["PERMISSION_DENIED"] * 2, before, None, "open")


def test_the_page_of_a_release_that_does_not_exist_is_refused(build, world):
    release = build.release("2.4")
    with world("owner") as ctx:
        assert refused(commands_views.release_page, ctx, release + 999).code == "RELEASE_NOT_FOUND"


def test_the_release_pages_query_count_is_the_same_for_2_rounds_and_for_8(build, world, project, count_queries):
    _checks(build)
    release = build.release("2.4")
    _start(build, release)
    _start(build, release)
    environments = [build.environment(f"بيئة {i}") for i in range(3)]

    def count():
        with count_queries(project) as statements:
            _page(world, release)
        return len(statements)

    two = count()
    for environment in environments:
        _start(build, release, environment)
    for environment in environments:
        started, = _start(build, release, environment, close=False)
        build.result(started.id, "USR-001", "fail", severity="major", note="x")
    assert _page(world, release).release.round_count == 8
    assert count() == two


# ── the readiness verdict and "released" ──


def _give(world, release, verdict="ready", reason=None):
    """Give the release a verdict as the owner, and answer the page it answers."""
    with world("owner") as ctx:
        return workflows_releases.give_verdict(ctx, release, VerdictIn(verdict=verdict, reason=reason))


def _release_it(world, release):
    """Mark the release released as the owner, and answer the page it answers."""
    with world("owner") as ctx:
        return workflows_releases.mark_released(ctx, release)


def test_an_owner_gives_a_release_ready_or_not_ready_with_a_reason(build, world):
    release = build.release("2.4")
    assert _page(world, release).verdict is None
    ready = _give(world, release).verdict
    assert (ready.verdict, ready.reason, ready.given.by) == ("ready", None, "ليث")
    not_ready = _give(world, release, "not_ready", "  the login still fails \n").verdict
    assert (not_ready.verdict, not_ready.reason) == ("not_ready", "the login still fails")
    # the latest counts, the page and the list agree, and the earlier verdicts are still rows
    assert (_page(world, release).verdict, _listed(world)[0].verdict) == (not_ready, not_ready)
    with world("owner") as ctx:
        kept = ctx.session.scalars(select(ReadinessVerdict.verdict).order_by(ReadinessVerdict.id)).all()
    assert kept == ["ready", "not_ready"]


@pytest.mark.parametrize("blank", [None, "", "  \n"])
def test_not_ready_needs_a_reason(build, world, blank):
    release = build.release("2.4")
    build.verdict(release)
    with world("owner") as ctx:
        assert refused(workflows_releases.give_verdict, ctx, release,
                       VerdictIn(verdict="not_ready", reason=blank)).code == "VERDICT_REASON_REQUIRED"
    assert _page(world, release).verdict.verdict == "ready"  # a refused verdict changed nothing


def test_a_round_opened_after_the_verdict_drops_it(build, world):
    release, other = build.release("2.4"), build.release("2.5")
    given = _give(world, release).verdict
    build.round(release=other, build="1.0")  # another release's round drops nothing
    assert _page(world, release).verdict == given
    build.close(build.round(release=release).id)
    page = _page(world, release)
    # closing the round does not bring the verdict back: it was dropped when the round started
    assert (page.verdict, page.dropped_verdict) == (None, given)
    assert page.dropped_by_round == 2  # the round of the other release was number 1
    assert (page.release.verdict, _listed(world)[1].verdict) == (None, None)
    # the twin: a verdict given after the round counts, and nothing is dropped
    again = _give(world, release, "not_ready", "a new crash").verdict
    page = _page(world, release)
    assert (page.verdict, page.dropped_verdict, page.dropped_by_round) == (again, None, None)


def test_the_last_round_to_start_decides_whether_a_verdict_counts(build, world):
    # Mutation: `rounds.last_starts` takes the first start in place of the last; the verdict then counts and this fails.
    release = build.release("2.4")
    build.close(build.round(release=release).id)
    given = _give(world, release).verdict  # after the first round started: it counts
    assert _page(world, release).verdict == given
    build.close(build.round(release=release, build="2.0").id)  # the second round starts after the verdict: it drops it
    page = _page(world, release)
    assert (page.verdict, page.dropped_verdict, page.dropped_by_round) == (None, given, 2)
    assert _listed(world)[0].verdict is None


def test_a_release_with_a_running_round_is_not_released(build, world):
    release = build.release("2.4")
    build.verdict(release)
    running = build.round(release=release)
    # a round still runs: its number is named, and the page says what stops the release
    stopped = refused(_release_it, world, release)
    assert (stopped.code, stopped.params) == ("RELEASE_ROUND_RUNNING", {"number": running.number})
    # the round dropped the verdict as well, so both stop it until the owner gives a new one
    assert _page(world, release).release_blockers == ["round_running", "not_ready"]


@pytest.mark.parametrize("verdict, reason, round_after", [
    pytest.param("ready", None, True, id="ready-dropped-by-a-round"),
    pytest.param("not_ready", "crashes", False, id="not-ready"),
    pytest.param(None, None, False, id="no-verdict"),
])
def test_a_release_that_is_not_ready_is_not_released(build, world, verdict, reason, round_after):
    release = build.release("2.4")
    if verdict:
        build.verdict(release, verdict, reason)
    if round_after:
        build.close(build.round(release=release).id)  # its round dropped the verdict
    assert refused(_release_it, world, release).code == "RELEASE_NOT_READY"
    assert _page(world, release).release_blockers == ["not_ready"]


def test_a_ready_release_with_its_rounds_closed_is_released(build, world):
    release = build.release("2.4")
    build.release("2.5")
    build.close(build.round(release=release).id)
    _give(world, release)  # given "ready" after the round, with the round closed
    assert _page(world, release).release_blockers == []
    released = _release_it(world, release)
    assert (released.release.status, released.release.released_by, released.verdict.verdict) == (
        "released", "ليث", "ready")
    assert released.release.released_at is not None
    assert {r.name: r.status for r in _listed(world)} == {"2.4": "released", "2.5": "open"}


@pytest.mark.parametrize("act", [
    pytest.param(lambda ctx, release: commands_rounds.start_rounds(ctx, RoundCreate(release_id=release)), id="round"),
    pytest.param(lambda ctx, release: workflows_releases.update_release(ctx, release, ReleaseIn(name="2.4.1")),
                 id="correction"),
    pytest.param(lambda ctx, release: workflows_releases.give_verdict(ctx, release, VerdictIn(verdict="not_ready",
                                                                                              reason="x")),
                 id="verdict"),
    pytest.param(lambda ctx, release: workflows_releases.mark_released(ctx, release), id="released-again"),
])
def test_a_released_release_takes_no_round_no_verdict_and_no_correction(build, world, act):
    shipped = build.release("2.4")
    _released(build, shipped)
    with world("owner") as ctx:
        taken = refused(act, ctx, shipped)
    assert (taken.code, taken.params) == ("RELEASE_RELEASED", {"name": "2.4"})
    assert _page(world, shipped).verdict.verdict == "ready"  # it still reads as it was


def test_an_open_release_takes_a_round_a_correction_and_a_verdict(build, world):
    # the twin of the released release's refusals
    open_one = build.release("2.5")
    build.verdict(open_one)
    with world("owner") as ctx:
        assert [r.release.id for r in commands_rounds.start_rounds(ctx, RoundCreate(release_id=open_one))] == [open_one]
        assert workflows_releases.update_release(ctx, open_one, ReleaseIn(name="2.5.1")).name == "2.5.1"
        assert workflows_releases.give_verdict(ctx, open_one, VerdictIn(verdict="ready")).verdict.verdict == "ready"


@pytest.mark.parametrize("act", [
    pytest.param(lambda ctx: workflows_releases.give_verdict(ctx, 9999, VerdictIn(verdict="ready")), id="verdict"),
    pytest.param(lambda ctx: workflows_releases.mark_released(ctx, 9999), id="released"),
])
def test_a_verdict_names_a_release_of_the_project(world, act):
    with world("owner") as ctx:
        assert refused(act, ctx).code == "RELEASE_NOT_FOUND"


def test_the_release_lists_query_count_is_the_same_for_1_release_and_for_5(build, world, project, count_queries):
    first = build.release("2.0")
    build.verdict(first)

    def count():
        with count_queries(project) as statements:
            _listed(world)
        return len(statements)

    # the read carries the rounds too: one is running before the first count, as it is for the second
    build.round(release=first)
    one = count()
    for name in ("2.1", "2.2", "2.3", "2.4"):
        build.verdict(build.release(name), "not_ready", "no")
    assert (len(_listed(world)), count()) == (5, one)


def test_the_releases_page_carries_the_newest_ten_of_no_release(build, world):
    # The page carried every round of the project. Mutation: `release_list` carries every round
    # as before; the test fails, and the budget's bytes go over by name.
    _checks(build)
    rounds = [_start(build, None)[0] for _ in range(12)]
    released, open_one = build.release("2.3"), build.release("2.4")
    in_released = _start(build, released)[0]
    _released(build, released)
    in_open = _start(build, open_one)[0]
    running = _start(build, None, close=False)[0]
    with world("owner") as ctx:
        listed = commands_views.release_list(ctx)
    # the running round and the open release's round; "No release" its newest 10, the running one among them
    assert [r.number for r in listed.rounds] == [running.number, in_open.number]
    assert [r.number for r in listed.no_release.rounds] == [running.number, *[r.number for r in rounds[:2:-1]]]
    assert (listed.no_release.total, listed.no_release.offset) == (13, 0)
    assert in_released.id not in {r.id for r in listed.rounds + listed.no_release.rounds}
    assert listed.newest_round_number == running.number


def test_the_rounds_of_a_release_are_read_when_it_opens(build, world):
    _checks(build)
    rounds = [_start(build, None)[0] for _ in range(12)]
    released = build.release("2.3")
    in_released = _start(build, released)[0]
    _released(build, released)
    with world("owner") as ctx:
        opened = commands_views.release_rounds(ctx, released)
        more = commands_views.release_rounds(ctx, None, offset=10)
    assert ([r.id for r in opened.rounds], opened.total) == ([in_released.id], 1)
    # "Show more" under "No release": the 2 oldest of its 12
    assert ([r.number for r in more.rounds], more.total, more.offset) == ([r.number for r in rounds[1::-1]], 12, 10)


def test_the_rounds_of_a_release_that_does_not_exist_are_refused(world):
    with world("owner") as ctx:
        assert refused(commands_views.release_rounds, ctx, 9999).code == "RELEASE_NOT_FOUND"
