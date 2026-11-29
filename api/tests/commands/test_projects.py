"""The project list, a project's creation, My tasks and its counts, Home and its stuck work, My projects and its pulse,
the lookups and the last project, called in-process: outside any project, in the session that sees every one. What REST
adds (the identity a write needs, the health check, the frame that remembers the project) is in
`tests/entries/rest/test_projects.py`.
"""
from datetime import datetime, time, timedelta, timezone

import pytest
from sqlalchemy import select

from app.views import dashboard
from app.infrastructure.catalog import STALE_DAYS
from app.infrastructure.sessions import across_projects
from app.projects.world import in_project
from app.views import commands as commands_views
from app.projects import commands as commands_projects
from app.tickets import commands as commands_tickets
from app.infrastructure.db import utcnow
from app.infrastructure.errors import DomainError
from app.identity.models import Person
from app.tickets.shapes import FixerDoesNotJudge
from app.views.shapes import MyTasks
from app.projects.shapes import ProjectCreate, ProjectUpdate
from app.views import my_tasks as work_engine
from tests.build import AGENT_KEY, Build, proven
from tests.commands.conftest import read_ticket, refused
from app.workflows import projects as workflows_projects
from app.workflows import accounts as workflows_accounts


@pytest.fixture
def alpha_and_beta(build):
    """Alpha with one check in its section AAA, and beta, an empty project its owner made alone."""
    build.check(build.section("باب", "AAA").id)
    build.project("beta", "Beta", alone=True)
    return build


@pytest.fixture
def waiting_tickets(build, alpha_and_beta):
    """Alpha's tickets: one waits for the developer who started it, one for its opener (a question), one for its opener
    (a retest); with two developers, a tester and an owner beside the opener, each with an account."""
    for key, roles in (("dev-one", ("developer",)), ("dev-two", ("developer",)), ("tester", ("tester",)),
                       ("lead", ("owner",))):
        build.person(key, *roles)
        build.account(key)
    build.account("owner")
    section = _section(build)
    codes = [build.ticket(title=title, node=section) for title in "abc"]
    build.act(codes[1], "request_info", who="owner", body="؟")
    build.act(codes[0], "start_fix", who="dev-one")
    build.act(codes[2], "start_fix", who=AGENT_KEY, body="خطتي")
    build.mark_ready(codes[2], commit_ref="a1b2c3d", body="تم")


def _section(build) -> int:
    """Return the id of alpha's section AAA, the first of its tree."""
    with in_project(build.slug, proven("owner")) as ctx:
        return commands_views.counts(ctx).tree[0].id


def _pulses(key: str) -> dict:
    """Return {slug: pulse} of the person's "My projects"."""
    return {p.slug: p.pulse for p in commands_views.my_projects(proven(key)).projects}


def _acted_at(world, code: str, key: str) -> datetime:
    """Return the moment of the person's newest event on the ticket."""
    return [e.created_at for e in read_ticket(world, code).events if e.done_by_key == key][-1]


def _stuck(key: str, now: datetime) -> list[tuple]:
    """Return the person's stuck work on Home at `now`, as (code, why, since, agent, release, return date)."""
    return [(r.code, r.why, r.since, r.agent, r.release, r.return_date)
            for r in commands_views.home(proven(key), now=now).stuck]


def test_the_project_list_counts_each_project(alpha_and_beta):
    listed = commands_views.project_list(proven("owner"))
    assert [(p.slug, p.check_count) for p in listed] == [("alpha", 1), ("beta", 0)]


def test_creating_a_project_answers_it_and_makes_its_folder(build, isolated_data_dir):
    created = workflows_projects.create_project(proven("owner"), ProjectCreate(slug="gamma", name="  Gamma  ",
                                                                              description="x"))
    assert (created.slug, created.name, created.check_count, created.open_ticket_count) == ("gamma", "Gamma", 0, 0)
    assert (isolated_data_dir / "projects" / "gamma" / "attachments").is_dir()


def test_creating_a_project_twice_is_refused(build):
    workflows_projects.create_project(proven("owner"), ProjectCreate(slug="gamma", name="Gamma"))
    again = refused(workflows_projects.create_project, proven("owner"), ProjectCreate(slug="gamma", name="Other"))
    assert again.code == "PROJECT_EXISTS"
    assert [(p.slug, p.name) for p in commands_views.project_list(proven("owner"))] == [
        ("alpha", "مشروع ألفا"), ("gamma", "Gamma")]


@pytest.mark.parametrize("slug", ["Bad Slug", "../etc"])
def test_a_project_slug_that_is_not_lowercase_letters_digits_and_dashes_is_refused(build, slug):
    refusal = refused(workflows_projects.create_project, proven("owner"), ProjectCreate(slug=slug, name="x"))
    # the refusal words the bounds `config.SLUG_MIN` and `config.SLUG_MAX` give
    assert (refusal.code, refusal.message("en").rsplit(", ", 1)[-1]) == ("PROJECT_SLUG_INVALID", "2 to 40 characters")
    # the twin: a slug of lowercase letters, digits and a dash is a project
    assert workflows_projects.create_project(proven("owner"), ProjectCreate(slug="ok-1", name="x")).slug == "ok-1"


def test_the_project_list_of_a_person_holds_their_projects_alone(alpha_and_beta):
    Build("beta").person("sara", "tester")
    assert [p.slug for p in commands_views.project_list(proven("sara"))] == ["beta"]
    assert [p.slug for p in commands_views.project_list(proven("owner"))] == ["alpha", "beta"]


def test_the_admin_lists_their_own_projects_alone(alpha_and_beta):
    # The admin mark gives no project: the projects of the whole tool are the admin's overview.
    # Mutation: list every project for the admin; this goes red with both.
    admin = alpha_and_beta.admin()
    assert commands_views.project_list(admin) == []
    # the twin: a membership gives a project, through an invitation the admin accepts
    invitation = Build("beta").invite("root@example.com", "tester")
    commands_projects.accept_invitation(admin, invitation_id=invitation)
    assert [p.slug for p in commands_views.project_list(admin)] == ["beta"]


def test_a_repository_address_that_is_not_http_is_refused(world, build):
    # kept from the owner-only test the permission table replaces: what it asserted of the address itself
    with world("owner") as ctx:
        assert refused(commands_projects.update_project, ctx,
                       ProjectUpdate(repo_url="ftp://example.com/a")).code == "PROJECT_REPO_URL_INVALID"
    build.link_repo("https://example.com/a")  # the twin: an https address is kept
    assert [p.repo_url for p in commands_views.project_list(proven("owner"))] == ["https://example.com/a"]


def test_the_project_list_says_that_the_person_who_fixed_does_not_judge(world):
    # kept from the owner-only test the permission table replaces: the setting turned on reads on in the list
    assert [p.fixer_does_not_judge for p in commands_views.project_list(proven("owner"))] == [False]
    with world("owner") as ctx:
        commands_tickets.set_fixer_does_not_judge(ctx, FixerDoesNotJudge(on=True))
    assert [p.fixer_does_not_judge for p in commands_views.project_list(proven("owner"))] == [True]


@pytest.mark.parametrize("key, waiting", [
    pytest.param("dev-one", {"alpha": (["developer"], 1)}, id="the-developer-who-started"),
    pytest.param("dev-two", {"alpha": (["developer"], 0)}, id="another-developer"),
    pytest.param("tester", {"alpha": (["tester"], 0)}, id="a-tester"),
    # an owner waits for what waits on the owners; none does while the opener is here
    pytest.param("lead", {"alpha": (["owner"], 0)}, id="another-owner"),
    # the opener holds the question and the retest (they hold the tester role too)
    pytest.param("owner", {"alpha": (["owner", "tester"], 2), "beta": (["owner", "tester", "developer"], 0)},
                 id="the-opener"),
])
def test_waiting_count_is_the_persons_own(waiting_tickets, key, waiting):
    # the ball is a person, so two developers of one project read different numbers
    assert {p.slug: (p.roles, p.waiting) for p in commands_views.my_projects(proven(key)).projects} == waiting


@pytest.mark.parametrize("key", ["dev-one", "dev-two", "tester", "lead", "owner"])
def test_home_counts_what_waits_as_my_projects_does(waiting_tickets, key):
    # Mutation: read `waiting` as `len(p.checks)` alone in `member_projects`; this goes red, with the developer's tickets.
    assert {p.slug: p.waiting for p in commands_views.home(proven(key)).projects} == {
        p.slug: p.waiting for p in commands_views.my_projects(proven(key)).projects}


def test_home_carries_the_projects_by_name_and_the_tasks(build, alpha_and_beta):
    build.result(build.round(build="1.0").id, "AAA-001", "pass")
    build.account("owner")
    home = commands_views.home(proven("owner"))
    assert [(p.slug, p.pulse) for p in home.projects] == [("alpha", None), ("beta", None)]
    assert home.tasks == commands_views.my_tasks(proven("owner"))


def test_the_reads_of_my_tasks_and_its_counts_read_one_snapshot(build, alpha_and_beta, monkeypatch):
    # My tasks and the counts of what waits for the person are several statements each,
    # and every read of them reads those from one snapshot, so a save between two of them is not half seen. Mutation:
    # drop `snapshot=True` from one of `views.commands.my_tasks`, `home`, `agent_tasks`, `my_projects` or
    # `views.commands.counts`; its level is READ COMMITTED and this fails.
    build.account("owner")
    levels = []

    def watched(real):
        def read(session, *args, **kwargs):
            levels.append((real.__name__, session.connection().get_isolation_level()))
            return real(session, *args, **kwargs)
        return read

    # every read of My tasks, Home's with its timeline among them, goes through `my_tasks_with_timeline`
    monkeypatch.setattr(work_engine, "my_tasks_with_timeline", watched(work_engine.my_tasks_with_timeline))
    monkeypatch.setattr(work_engine, "counts", watched(work_engine.counts))
    commands_views.my_tasks(proven("owner"))
    commands_views.home(proven("owner"))
    commands_views.agent_tasks(proven(AGENT_KEY))
    commands_views.my_projects(proven("owner"))
    with in_project("alpha", proven("owner")) as ctx:
        commands_views.counts(ctx)
    assert levels == [("my_tasks_with_timeline", "REPEATABLE READ")] * 3 + [("counts", "REPEATABLE READ")] * 2


def test_a_project_joined_after_the_tasks_were_read_waits_for_nothing(alpha_and_beta):
    # The two reads of Home run as two statements, and a project joined between them is in the second alone.
    # Mutation: read `waiting[slug]`; this raises KeyError, the page's 500.
    with across_projects() as session:
        owner = session.scalar(select(Person).where(Person.key == "owner"))
        mine = dashboard.member_projects(session, owner, tasks=MyTasks(projects=[]))
    assert {p.slug: p.waiting for p in mine} == {"alpha": 0, "beta": 0}


def test_an_agents_tasks_are_its_owners_in_its_projects(build, alpha_and_beta):
    # An agent's work is its owner's, in the projects it is a member of, the rows its roles admit: the
    # developer agent sees its owner's fix, not its owner's retest (a tester's verdict), and nothing of beta.
    build.roles("owner", "owner", "tester", "developer")
    build.account("owner")
    section = _section(build)
    fix, retest = (build.ticket(title=title, node=section) for title in "ab")
    build.act(fix, "take", who="owner")
    build.act(retest, "start_fix", who=AGENT_KEY, body="خطتي")
    build.mark_ready(retest, commit_ref="a1b2c3d", body="تم")
    beta = Build("beta")
    elsewhere = beta.ticket(title="c", node=beta.section("باب", "BBB", who="owner").id)
    beta.act(elsewhere, "take", who="owner")

    mine = commands_views.agent_tasks(proven(AGENT_KEY))

    assert [(p.slug, p.roles) for p in mine.projects] == [("alpha", ["developer"])]
    (alpha,) = mine.projects
    assert [(t.code, t.lane) for t in alpha.tickets] == [(fix, "fix")]
    assert (alpha.checks, alpha.retests) == ([], [])
    assert mine.summary == "مشروع ألفا: 0 checks, 1 ticket, 0 retests"
    # the twin: the owner's own My tasks holds the retest and beta's ticket, so the agent's answer left them out
    owners = {p.slug: p for p in commands_views.my_tasks(proven("owner")).projects}
    assert [t.code for t in owners["alpha"].retests] == [retest]
    assert [t.code for t in owners["beta"].tickets] == [elsewhere]


def test_an_agent_sees_its_owners_checks_by_its_roles_and_never_an_assignment(build, alpha_and_beta):
    # The check lane asks a tester's act, and the assign lane the owner role's, which no
    # agent holds. Mutations: keep every check row in `agent_tasks`, or read the assign lane's act as "comment"; each
    # goes red here.
    build.take(build.round(build="1.0").id)
    pool = build.ticket(title="a", node=_section(build), who=AGENT_KEY)
    build.account("owner")
    owners = {p.slug: p for p in commands_views.my_tasks(proven("owner")).projects}["alpha"]
    assert [(row.row, row.lane) for row in owners.checks] == [("section", "check")]
    assert [(t.code, t.lane) for t in owners.tickets] == [(pool, "assign")]

    (alpha,) = commands_views.agent_tasks(proven(AGENT_KEY)).projects
    assert (alpha.checks, alpha.tickets) == ([], [])
    # the twin: an agent tester sees its owner's check, and still not the assignment
    build.roles("owner", "owner", "tester", "developer")  # an agent's role is one its owner holds
    build.roles(AGENT_KEY, "developer", "tester")
    (alpha,) = commands_views.agent_tasks(proven(AGENT_KEY)).projects
    assert ([(row.row, row.lane) for row in alpha.checks], alpha.tickets) == ([("section", "check")], [])


def test_an_agents_summary_counts_the_checks_left_not_the_rows(build, alpha_and_beta):
    # The line read "6 checks" for 6 sections holding 56 checks. Mutation: count the rows again; this goes red.
    section = _section(build)
    build.check(section)
    build.check(section)
    build.take(build.round(build="1.0").id)
    build.roles("owner", "owner", "tester", "developer")  # an agent's role is one its owner holds
    build.roles(AGENT_KEY, "developer", "tester")

    mine = commands_views.agent_tasks(proven(AGENT_KEY))

    assert [row.left for row in mine.projects[0].checks] == [3]
    assert mine.summary == "مشروع ألفا: 3 checks, 0 tickets, 0 retests"


def test_an_agents_summary_counts_an_unclear_check_as_one(build, alpha_and_beta):
    # Mutation: count an unclear row as 0; this goes red, and the section's test above stays green.
    build.result(build.round(build="1.0").id, "AAA-001", "unclear", note="أين الزر؟")

    mine = commands_views.agent_tasks(proven(AGENT_KEY))

    assert [row.row for row in mine.projects[0].checks] == ["unclear"]
    assert mine.summary == "مشروع ألفا: 1 check, 0 tickets, 0 retests"


@pytest.mark.parametrize("who, code", [
    pytest.param("owner", "AGENT_ONLY", id="a-human"),
    pytest.param(None, "SIGN_IN_REQUIRED", id="nobody"),
])
def test_an_agents_tasks_need_an_agent(build, who, code):
    assert refused(commands_views.agent_tasks, proven(who)).code == code


@pytest.mark.parametrize("who, code", [
    pytest.param(None, "SIGN_IN_REQUIRED", id="nobody"),
    pytest.param(AGENT_KEY, "AGENT_NOT_ALLOWED", id="an-agent"),  # an agent has no Home
])
def test_home_needs_a_proven_human(build, who, code):
    assert refused(commands_views.home, proven(who)).code == code


def test_my_projects_needs_a_proven_person(build):
    assert refused(commands_views.my_projects, proven(None)).code == "SIGN_IN_REQUIRED"


def test_the_lookups_outside_a_project_are_the_frames(world):
    with world("owner") as ctx:
        frame = commands_views.bootstrap(ctx).lookups
    outside = commands_views.lookups(proven("owner"))
    assert outside.ticket_statuses, "the read answered no status: the comparison below proves nothing"
    assert outside == frame


def test_the_lookups_need_a_proven_person(build):
    assert refused(commands_views.lookups, proven(None)).code == "SIGN_IN_REQUIRED"


def test_the_lookups_are_refused_to_an_agent(build):
    # The twin of the human's read above: an agent has no account, and the plugin does not need the catalog's names.
    assert refused(commands_views.lookups, proven(AGENT_KEY)).code == "AGENT_NOT_ALLOWED"


def test_the_last_project_is_the_one_a_member_opened(alpha_and_beta):
    Build("beta").person("sara", "tester")
    alpha_and_beta.account("sara")
    sara = proven("sara")
    assert commands_views.my_projects(sara).last_project is None
    commands_projects.remember_last_project(sara, "beta")
    assert commands_views.my_projects(sara).last_project == "beta"


@pytest.mark.parametrize("who, slug", [
    pytest.param(AGENT_KEY, "beta", id="an-agent-has-no-account"),
    pytest.param("sara", "no-such-project", id="no-such-project"),
    pytest.param("sara", "alpha", id="a-project-not-theirs"),
])
def test_opening_what_is_not_kept_keeps_the_last_project(alpha_and_beta, who, slug):
    # nothing kept, nothing refused
    Build("beta").person("sara", "tester")
    alpha_and_beta.account("sara")
    commands_projects.remember_last_project(proven("sara"), "beta")
    commands_projects.remember_last_project(proven(who), slug)
    assert commands_views.my_projects(proven("sara")).last_project == "beta"


def test_opening_another_project_stamps_its_membership(build):
    build.project("beta", "Beta")
    build.account("owner")

    def opened() -> dict:
        return {p.slug: p.last_opened_at for p in commands_views.my_projects(proven("owner")).projects}

    assert opened() == {"alpha": None, "beta": None}
    commands_projects.remember_last_project(proven("owner"), "alpha")
    commands_projects.remember_last_project(proven("owner"), "beta")
    first = opened()
    assert first["alpha"] is not None
    assert first["beta"] > first["alpha"]
    # the twin: opening the project already last opened writes nothing
    commands_projects.remember_last_project(proven("owner"), "beta")
    assert opened() == first


def test_my_projects_carries_the_waiting_invitations(build):
    build.person("sara")
    build.account("sara")
    sent = build.invite("sara@example.com", "tester")
    mine = commands_views.my_projects(proven("sara"))
    assert [(i.id, i.project_slug) for i in mine.invitations] == [(sent, build.slug)]
    assert mine.invitations == commands_projects.my_invitations(proven("sara"))


def test_my_projects_carries_each_projects_pulse(build, alpha_and_beta):
    section = _section(build)
    build.check(section, "ثانٍ")
    build.result(build.round(build="1.0").id, "AAA-001", "pass")
    for title in "ab":
        build.ticket(title=title, node=section)
    build.act("BUG-001", "set_priority", who="owner", priority="urgent")
    build.account("owner")
    pulses = _pulses("owner")
    alpha_pulse = pulses["alpha"]
    assert (alpha_pulse.round_number, alpha_pulse.round_title, alpha_pulse.tested, alpha_pulse.total) == (1, "Round 1", 1, 2)
    assert (alpha_pulse.open_tickets, alpha_pulse.urgent_tickets) == (2, 1)
    beta_pulse = pulses["beta"]  # the twin: a project with no round and no ticket
    assert (beta_pulse.round_number, beta_pulse.round_title, beta_pulse.tested, beta_pulse.total) == (None, None, 0, 0)
    assert (beta_pulse.open_tickets, beta_pulse.urgent_tickets) == (0, 0)


def test_the_frames_project_list_leaves_the_pulse_out(world, build):
    build.round(build="1.0")
    with world("owner") as ctx:
        assert [p.pulse for p in commands_views.counts(ctx).my_projects] == [None]


def test_a_project_with_two_running_rounds_and_none_entered_has_no_round_in_its_pulse(build, alpha_and_beta):
    first = build.round(build="1.0")
    second = build.round(build="2.0")
    build.account("owner")
    assert _pulses("owner")["alpha"].round_number is None
    build.enter(first.id)  # the twin: entering one of them puts it in the pulse
    assert _pulses("owner")["alpha"].round_number == first.number
    build.enter(second.id)
    assert _pulses("owner")["alpha"].round_number == second.number


def test_the_pulse_counts_the_persons_projects_alone(build, alpha_and_beta):
    # Mutation: read the projects of every member (drop `Membership.person_id == person.id` in
    # `projects.member_projects`); sara then reads alpha's pulse too, and this goes red. A round's total is its own
    # balance, which the state check after each test compares with the history.
    build.result(build.round(build="1.0").id, "AAA-001", "pass")
    beta = Build("beta")
    beta.person("dev", "developer")
    beta.check(beta.section("باب", "BBB").id)
    beta.round(build="1.0")
    beta.person("sara", "tester")
    build.account("sara")
    build.account("owner")
    pulses = _pulses("sara")
    assert list(pulses) == ["beta"]
    assert (pulses["beta"].round_number, pulses["beta"].tested, pulses["beta"].total) == (1, 0, 1)
    assert (_pulses("owner")["alpha"].tested, _pulses("owner")["alpha"].total) == (1, 1)  # the twin: alpha's own


def test_me_names_the_last_project(build):
    build.account("owner")
    assert workflows_accounts.me(proven("owner")).last_project is None  # the twin: no project opened yet
    commands_projects.remember_last_project(proven("owner"), "alpha")
    assert workflows_accounts.me(proven("owner")).last_project == "alpha"


# Mutation: compare with `<` in place of `<=` for the own stall's days in `stuck.stuck`; the first assert goes red.
def test_home_tells_a_person_their_own_stall(build, world):
    code = build.ticket(title="bug major", node=build.section().id)
    build.account("dev")
    build.act(code, "start_fix")
    started = _acted_at(world, code, "dev")
    assert _stuck("dev", started + timedelta(days=STALE_DAYS)) == [(code, "own", started, None, None, None)]
    assert _stuck("dev", started + timedelta(days=STALE_DAYS, seconds=-1)) == []


def test_home_counts_a_stall_by_the_persons_own_days(build, world):
    code = build.ticket(title="bug major", node=build.section().id)
    build.profile("dev", name="المبرمج", lang="en", stall_days=3, time_zone=None)
    build.act(code, "start_fix")
    started = _acted_at(world, code, "dev")
    assert [row[1] for row in _stuck("dev", started + timedelta(days=3))] == ["own"]
    assert _stuck("dev", started + timedelta(days=3, seconds=-1)) == []


# Mutation: drop the reopenings from `my_tasks._COMING_EVENTS`; the card's moment and the first Home assert go red.
def test_a_reopened_ticket_came_back_at_its_reopening(build, world):
    code = build.ticket(title="bug major", node=build.section().id)
    build.account("dev")
    build.act(code, "start_fix")
    build.act(code, "ready_for_retest", body="أصلحته", commit_ref="abc1234")
    ready = _acted_at(world, code, "dev")
    build.act(code, "not_fixed", who="owner", body="ما زال", build="1.2")
    reopened = _acted_at(world, code, "owner")
    assert [(row.code, row.since) for p in commands_views.my_tasks(proven("dev")).projects for row in p.tickets] \
        == [(code, reopened)]
    assert _stuck("dev", ready + timedelta(days=STALE_DAYS)) == []
    assert _stuck("dev", reopened + timedelta(days=STALE_DAYS)) == [(code, "own", reopened, None, None, None)]


def test_home_tells_the_owner_their_agents_stall(build, world):
    code = build.ticket(title="bug major", node=build.section().id)
    build.act(code, "start_fix", who=AGENT_KEY, body="خطتي")
    acted = _acted_at(world, code, AGENT_KEY)
    build.person("lead", "owner", name="القائد")
    build.account("lead")
    build.account("owner")
    assert _stuck("owner", acted + timedelta(days=1)) == [(code, "agent", acted, "المطوّر", None, None)]
    assert _stuck("owner", acted + timedelta(days=1, seconds=-1)) == []
    assert _stuck("lead", acted + timedelta(days=1)) == []  # the agent's owner alone


def test_home_counts_an_agents_stall_from_the_reopening(build, world):
    code = build.ticket(title="bug major", node=build.section().id)
    build.act(code, "start_fix", who=AGENT_KEY, body="خطتي")
    build.mark_ready(code, commit_ref="abc1234", body="أصلحته")
    ready = _acted_at(world, code, AGENT_KEY)
    build.act(code, "not_fixed", who="owner", body="ما زال", build="1.2")
    reopened = _acted_at(world, code, "owner")
    build.account("owner")
    assert _stuck("owner", ready + timedelta(days=1)) == []
    assert _stuck("owner", reopened + timedelta(days=1)) == [(code, "agent", reopened, "المطوّر", None, None)]


def _deferred_to_a_release(build) -> tuple[str, int]:
    """Defer an enhancement of alpha to the release 2.5 as the owner, with another owner and a tester beside them."""
    code = build.ticket(kind="enhancement", title="enhancement major", node=build.section().id)
    release = build.release("2.5")
    build.act(code, "defer", who="owner", body="لاحقاً", return_release_id=release)
    build.person("lead", "owner", name="القائد")
    build.person("sara", "tester", name="سارة")
    return code, release


@pytest.mark.parametrize("key", [pytest.param("owner", id="the-owner-who-deferred"),
                                 pytest.param("lead", id="another-owner")])
def test_home_tells_the_owners_a_deferral_came_back(build, key):
    code, release = _deferred_to_a_release(build)
    build.account(key)
    later = utcnow() + timedelta(days=1)
    assert _stuck(key, later) == []  # nothing while the release is open
    build.verdict(release)
    released_at = build.mark_released(release).release.released_at
    assert _stuck(key, later) == [(code, "release", released_at, None, "2.5", None)]


def test_home_tells_a_tester_nothing_of_a_deferral(build):
    # Mutation: drop the owner-role filter of `stuck._deferrals`; this goes red.
    _code, release = _deferred_to_a_release(build)
    build.account("sara")
    build.verdict(release)
    build.mark_released(release)
    assert _stuck("sara", utcnow() + timedelta(days=1)) == []


def test_home_tells_the_owners_a_deferral_by_date_came_back(build):
    code = build.ticket(kind="enhancement", title="enhancement major", node=build.section().id)
    tomorrow = utcnow().date() + timedelta(days=1)
    build.act(code, "defer", who="owner", body="لاحقاً", return_date=tomorrow.isoformat())
    build.account("owner")
    midnight = datetime.combine(tomorrow, time.min, tzinfo=timezone.utc)
    assert _stuck("owner", midnight - timedelta(seconds=1)) == []
    assert _stuck("owner", midnight) == [(code, "date", midnight, None, None, tomorrow)]


def test_home_orders_the_stuck_work(build):
    section = build.section().id
    deferred = build.ticket(kind="enhancement", title="enhancement major", node=section)
    build.act(deferred, "defer", who="owner", body="لاحقاً", return_date=(utcnow().date() + timedelta(days=1)).isoformat())
    by_agent, by_owner = build.ticket(node=section), build.ticket(node=section)
    build.act(by_agent, "start_fix", who=AGENT_KEY, body="خطتي")
    build.roles("owner", "owner", "tester", "developer")
    build.act(by_owner, "start_fix", who="owner")
    build.account("owner")
    # the two stalls first, the oldest first (the agent's act came before the owner's), then the deferral
    assert [(code, why) for code, why, *_ in _stuck("owner", utcnow() + timedelta(days=30))] == [
        (by_agent, "agent"), (by_owner, "own"), (deferred, "date")]


def test_the_pulse_carries_the_nearest_release_and_the_severities(build, alpha_and_beta):
    section = _section(build)
    for severity in ("blocker", "major", "minor"):
        build.ticket(title=f"bug {severity}", node=section, severity=severity)
    build.release("undated")
    build.release("dated", target_date=utcnow().date() + timedelta(days=4))
    build.release("later", target_date=utcnow().date() + timedelta(days=9))
    build.account("owner")
    pulses = _pulses("owner")
    alpha = pulses["alpha"]
    assert (alpha.open_tickets, alpha.open_blocker, alpha.open_major, alpha.open_minor) == (3, 1, 1, 1)
    assert (alpha.release.name, alpha.release.verdict) == ("dated", None)
    assert (pulses["beta"].release, pulses["beta"].open_blocker) == (None, 0)  # the twin: no release, no ticket


def test_the_pulses_release_carries_its_verdict_until_a_round_drops_it(build):
    dated = build.release("dated", target_date=utcnow().date() + timedelta(days=4))
    build.account("owner")
    build.verdict(dated)
    assert _pulses("owner")["alpha"].release.verdict == "ready"
    build.round(build="1.0", release=dated)  # a round that starts after the verdict drops it
    assert _pulses("owner")["alpha"].release.verdict is None


def test_two_projects_never_see_each_others_tree_checks_or_tickets(build):
    build.project("beta", "Beta")
    build.check(build.section("باب ألفا", "AAA").id)
    build.result(build.round().id, "AAA-001", "fail", severity="major", note="مكسور")
    with in_project("beta", proven("owner")) as ctx:
        assert commands_views.counts(ctx).tree == []
        assert commands_tickets.ticket_list(ctx, commands_tickets.TicketFilters(status="all")).total == 0
        assert refused(commands_views.check_page, ctx, "AAA-001", "all").code == "CHECK_NOT_FOUND"
    # the twin: alpha reads its own check
    with in_project("alpha", proven("owner")) as ctx:
        assert commands_views.check_page(ctx, "AAA-001", "all").code == "AAA-001"


def test_the_same_codes_are_free_in_another_project(build):
    beta = build.project("beta", "Beta")
    build.check(build.section("باب ألفا", "AAA").id)
    assert beta.check(beta.section("باب بيتا", "AAA").id).code == "AAA-001"


def test_the_project_list_counts_each_projects_open_tickets(build):
    build.project("beta", "Beta")
    build.check(build.section("باب ألفا", "AAA").id)
    build.result(build.round().id, "AAA-001", "fail", severity="major", note="مكسور")
    listed = {p.slug: p.open_ticket_count for p in commands_views.project_list(proven("owner"))}
    assert listed == {"alpha": 1, "beta": 0}


def test_an_unknown_project_is_not_found_and_creates_no_row_or_folder(build, isolated_data_dir):
    with pytest.raises(DomainError) as caught, in_project("ghost", proven("owner")):
        pass
    assert caught.value.code == "PROJECT_NOT_FOUND"
    assert [p.slug for p in commands_views.project_list(proven("owner"))] == ["alpha"]
    assert not (isolated_data_dir / "projects" / "ghost").exists()

