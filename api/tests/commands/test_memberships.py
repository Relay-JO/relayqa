"""Membership and roles per project, called in-process: a role belongs to a membership, the creator
of a project is its first owner, and a person sees their own projects with what waits for their roles.

What REST adds (a project needs a person to own it) is in `tests/entries/rest/test_memberships.py`; a transfer that
keeps the memberships in `tests/cli/test_transfer.py`.
"""
import pytest

from app.projects.world import in_project
from app.views import commands as commands_views
from app.tickets import commands as commands_tickets
from app.projects.shapes import ProjectCreate
from app.checks.shapes import StepIn
from tests.build import Build, proven
from tests.commands.conftest import refused
from app.rounds import commands as commands_rounds
from app.workflows import projects as workflows_projects


@pytest.fixture
def sara_in_two_projects(build):
    """Alpha and beta, each with a section and one bug; Sara is an owner in alpha and a developer in beta."""
    beta = build.project("beta", "beta")
    for each, prefix in ((build, "AAA"), (beta, "BBB")):
        each.ticket(node=each.section(f"باب {each.slug}", prefix).id)
    build.person("sara", "owner")
    beta.person("sara", "developer")
    return {"alpha": build, "beta": beta}


def _ticket_page(slug: str, code: str):
    """Return the ticket's page in the project as its owner reads it."""
    with in_project(slug, proven("owner")) as ctx:
        return commands_tickets.ticket_page(ctx, code)


def _frame_of(slug: str, who):
    """Return the project's frame as the person reads it."""
    with in_project(slug, proven(who)) as ctx:
        return commands_views.bootstrap(ctx)


# ── roles ──


def test_roles_are_per_project(sara_in_two_projects):
    # Mutation: make `roles_in` return the roles of every project the person is in; the refusal in beta
    # must then go green, and this test red.
    alpha, beta = sara_in_two_projects["alpha"], sara_in_two_projects["beta"]
    error = refused(beta.act, "BUG-001", "set_priority", who="sara", priority="urgent")
    assert (error.code, error.params) == ("PERMISSION_DENIED", {"command": "set_priority", "roles": ["owner"]})
    assert _ticket_page("beta", "BUG-001").priority == "soon"
    # the positive twin: the same request by the same person, in the project where they are an owner
    assert alpha.act("BUG-001", "set_priority", who="sara", priority="urgent").priority == "urgent"
    # and what the developer role gives them in beta, the owner role does not give them in alpha
    assert beta.act("BUG-001", "start_fix", who="sara").status == "in_progress"
    assert refused(alpha.act, "BUG-001", "start_fix", who="sara").code == "PERMISSION_DENIED"


def test_an_ticket_is_born_with_the_priority_of_its_severity_in_each_project(sara_in_two_projects):
    priorities = {}
    for slug, each in sara_in_two_projects.items():
        with in_project(slug, proven("owner")) as ctx:
            section = commands_views.counts(ctx).tree[0].id
        code = each.ticket(kind="enhancement", title="x", node=section, who="sara")
        priorities[slug] = _ticket_page(slug, code).priority
    assert priorities == {"alpha": "soon", "beta": "soon"}


def test_any_role_of_the_person_allows_the_row(build):
    # one person with the three roles, as the migrated owner has them: they fix, they check and they close
    build.roles("owner", "owner", "tester", "developer")
    check = build.check(build.section().id)
    round_id = build.round().id
    opened = build.result(round_id, check.code, "fail", severity="major", note="سقط").ticket_changes[0].code
    assert build.act(opened, "start_fix", who="owner").status == "in_progress"
    assert build.act(opened, "ready_for_retest", commit_ref="a1b2c3d", who="owner").ball.owners is False
    assert build.act(opened, "fixed", who="owner", build="2.4.1").status == "closed"
    assert build.act(opened, "reopen", who="owner", body="لم يُصلح").status == "reopened"


def test_a_person_with_no_membership_takes_no_row(build):
    build.person("sara")
    section = build.section().id
    # a person who is no member gets the answer of a project that does not exist
    assert refused(build.ticket, node=section, who="sara").code == "PROJECT_NOT_FOUND"
    build.person("sara", "tester")
    assert build.ticket(node=section, who="sara")  # the twin


def test_the_frame_names_the_members_with_their_roles_and_the_persons_own(build):
    build.person("sara", name="سارة")  # a person of the tool who is no member of this project
    frame = _frame_of("alpha", "owner")
    assert [(p.key, p.roles) for p in frame.people] == [("owner", ["owner", "tester"]), ("dev", ["developer"]),
                                                        ("developer", ["developer"])]
    assert frame.my_roles == ["owner", "tester"]
    assert _frame_of("alpha", "dev").my_roles == ["developer"]
    assert refused(_frame_of, "alpha", "sara").code == "PROJECT_NOT_FOUND"


def test_the_second_unclear_is_told_by_who_wrote_the_text_and_who_asks(build):
    section = build.section().id
    first, second = build.check(section), build.check(section, "آخر")
    round_id = build.round().id
    build.result(round_id, first.code, "unclear", note="؟")
    build.result(round_id, second.code, "unclear", note="؟")
    rewrite = {"steps": [StepIn(action="نص أوضح", expected="نتيجة")], "change_reason": "unclear"}
    build.edit_check(first.code, who="dev", **rewrite)  # another person rewrote it
    build.edit_check(second.code, who="owner", **rewrite)  # the person who asks rewrote it themself
    build.result(round_id, first.code, "unclear", note="ما زال")
    build.result(round_id, second.code, "unclear", note="ما زال")
    with in_project("alpha", proven("owner")) as ctx:
        queue = {q.code: q.rewritten_before for q in commands_rounds.unclear_queue(ctx)}
    assert queue == {first.code: True, second.code: False}


# ── creating a project ──


def test_creating_a_project_makes_the_creator_its_owner(build):
    build.person("sara", name="سارة")
    workflows_projects.create_project(proven("sara"), ProjectCreate(slug="gamma", name="Gamma",
                                                                    repo_url=" https://example.com/acme/gamma "))
    gamma = Build("gamma")
    # the first owner takes the three roles: alone in the project, they write, check and fix
    frame = _frame_of("gamma", "sara")
    assert ([(p.key, p.roles) for p in frame.people], frame.my_roles) == (
        [("sara", ["owner", "tester", "developer"])], ["owner", "tester", "developer"])
    assert frame.project.repo_url == "https://example.com/acme/gamma"
    bug = gamma.ticket(node=gamma.section("باب", "GAM", who="sara").id, who="sara")
    assert gamma.act(bug, "start_fix", who="sara").status == "in_progress"


@pytest.mark.parametrize("link", ["http://example.com/x", "example.com/x", "https://exa mple.com", "https://"])
def test_a_repo_link_that_is_not_https_is_refused(build, link):
    refusal = refused(workflows_projects.create_project, proven("owner"),
                      ProjectCreate(slug="gamma", name="Gamma", repo_url=link))
    assert refusal.code == "PROJECT_REPO_URL_INVALID"
    assert [p.slug for p in commands_views.project_list(proven("owner"))] == ["alpha"]
    # the positive twin: the same request with a link the rule accepts
    workflows_projects.create_project(proven("owner"), ProjectCreate(slug="gamma", name="Gamma",
                                                                     repo_url="https://example.com/x"))
    assert [p.slug for p in commands_views.project_list(proven("owner"))] == ["alpha", "gamma"]


def test_an_empty_repo_link_clears_it(build):
    link = "https://example.com/acme/alpha"
    assert _frame_of("alpha", "owner").project.repo_url is None
    build.link_repo(link)
    assert _frame_of("alpha", "owner").project.repo_url == link
    build.link_repo("")
    assert _frame_of("alpha", "owner").project.repo_url is None


def test_the_frames_switcher_lists_the_persons_projects(build, sara_in_two_projects):
    build.person("omar")
    workflows_projects.create_project(proven("omar"), ProjectCreate(slug="gamma", name="gamma"))
    with in_project("alpha", proven("sara")) as ctx:
        assert [p.slug for p in commands_views.counts(ctx).my_projects] == ["alpha", "beta"]
    with in_project("gamma", proven("omar")) as ctx:
        assert [p.slug for p in commands_views.counts(ctx).my_projects] == ["gamma"]


# ── a person's own projects ──


def test_my_projects_names_the_persons_roles_in_each_project(build, sara_in_two_projects):
    # the owner, who is a member of both projects, and has opened none yet
    build.account("owner")
    mine = commands_views.my_projects(proven("owner"))
    assert [(p.slug, p.roles) for p in mine.projects] == [("alpha", ["owner", "tester"]), ("beta", ["owner", "tester"])]
    assert mine.last_project is None


def test_the_admin_of_the_first_run_has_no_project(build):
    # the admin mark gives no project, so the admin lands on none
    admin = build.admin()
    assert commands_views.my_projects(admin).model_dump() == {"projects": [], "last_project": None,
                                                                 "invitations": []}


def test_a_tester_alone_judges_nothing_and_the_retest_waits_for_the_opener(build, world):
    build.person("tester", "tester")
    bug = build.ticket(node=build.section().id)
    build.act(bug, "start_fix")
    build.act(bug, "ready_for_retest", commit_ref="a1b2c3d")

    def mine(who):
        with world(who) as ctx:
            return [row.code for row in commands_tickets.ticket_list(
                ctx, commands_tickets.TicketFilters(status="all", scope="mine")).rows]

    assert (mine("tester"), mine("owner")) == ([], [bug])
    assert refused(build.act, bug, "close", who="tester", close_reason="fixed").code == "PERMISSION_DENIED"

