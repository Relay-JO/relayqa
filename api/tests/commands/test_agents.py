"""The agents' commands, called in-process with no HTTP: what an entry other than REST would get. Time is passed in, so
the once-a-minute write of a token's use is proven without waiting. What the entries add to the token (the 401, the
header, the security log's line) is in `tests/entries/mcp_door/test_agents.py` and `tests/entries/rest/test_agents.py`.
"""
import dataclasses
import re
from datetime import datetime, timedelta, timezone

import pytest

from app.identity import commands as commands_identity
from app.identity.proven import agent_of_token
from app.projects.world import in_project
from app.infrastructure.sessions import outside_projects
from app.projects import commands as commands_projects
from app.views import commands as commands_views
from app.rounds import commands as commands_rounds
from app.tickets import commands as commands_tickets
from app.infrastructure.errors import DomainError
from app.identity.models import Person
from app.rounds.shapes import ResultIn, RoundCreate, RoundUpdate
from app.projects.shapes import AgentName, InviteByLinkIn
from app.identity import agents as agents_engine
from app.identity.people import display_name, own_name
from tests.build import AGENT_KEY, AGENT_TEXT, person_id, proven
from tests.commands.conftest import refused
from app.admin import commands as commands_admin
from app.workflows import members as workflows_members
from app.workflows import record_result as workflows_record_result
from app.workflows import accounts as workflows_accounts

CLOCK_START = datetime(2026, 10, 10, 9, 0, tzinfo=timezone.utc)


def _agent(token: str, now: datetime) -> int:
    """Return the id of the agent the token proves, as an entry would prove it."""
    return agent_of_token(token, ip=None, lang="en", now=now).person_id


def _members(slug: str) -> list[int]:
    """Return the ids of a project's members, as its owner reads them."""
    with in_project(slug, proven("owner")) as ctx:
        return [m.id for m in commands_views.member_list(ctx).members]


def _team(build):
    """Give the owner of alpha all three roles and the agent the tester role beside its developer role.

    The agent holds the tester and developer roles and its owner all three: the agent's rule is then the only thing that
    refuses it, and each test ends with its human twin, the owner.
    """
    build.roles("owner", "owner", "tester", "developer")
    build.roles(AGENT_KEY, "developer", "tester")


def _bug(build, who="owner"):
    """Open a bug in a new place of alpha as the person, and return its code."""
    return build.ticket(node=build.section("المستخدمون", "USR").id, title="x", who=who)


def test_a_human_creates_renames_and_lists_their_agents(build):
    me = build.admin()
    assert commands_projects.my_agents(me) == []
    claude = commands_projects.create_agent(me, AgentName(name="  Claude "), now=CLOCK_START)
    assert (claude.name, claude.display_name) == ("Claude", "Claude (Root's agent)")
    assert (claude.token_issued_at, claude.token_revoked_at, claude.last_used_at, claude.projects) \
        == (None, None, None, [])
    scout = commands_projects.create_agent(dataclasses.replace(me, lang="ar"), AgentName(name="Scout"), now=CLOCK_START)
    assert scout.display_name == "Scout (وكيل Root)"
    renamed = commands_projects.rename_agent(me, scout.id, AgentName(name="Scout 2"))
    assert renamed.name == "Scout 2"
    assert [a.name for a in commands_projects.my_agents(me)] == ["Claude", "Scout 2"]


def test_an_agent_must_be_named(build):
    me = build.admin()
    scout = commands_projects.create_agent(me, AgentName(name="Scout"), now=CLOCK_START)
    assert refused(commands_projects.rename_agent, me, scout.id, AgentName(name="   ")).code == "PERSON_NAME_REQUIRED"
    assert commands_projects.rename_agent(me, scout.id, AgentName(name="Scout 2")).name == "Scout 2"  # the twin


def test_nobody_lists_agents(build):
    assert refused(commands_projects.my_agents, proven(None)).code == "SIGN_IN_REQUIRED"


@pytest.mark.parametrize("taken", ["Claude", " claude ", "CLAUDE"])
def test_an_owners_agents_carry_different_names(build, taken):
    me = proven("owner")
    commands_projects.create_agent(me, AgentName(name="Claude"), now=CLOCK_START)
    assert refused(commands_projects.create_agent, me, AgentName(name=taken), now=CLOCK_START).code == "AGENT_NAME_TAKEN"


def test_an_agents_name_is_taken_once_spaces_are_squeezed(build):
    me = proven("owner")
    commands_projects.create_agent(me, AgentName(name="Claude Code"), now=CLOCK_START)
    assert refused(commands_projects.create_agent, me, AgentName(name="claude   code"), now=CLOCK_START).code == "AGENT_NAME_TAKEN"


def test_a_rename_to_another_agents_name_is_refused(build):
    me = proven("owner")
    commands_projects.create_agent(me, AgentName(name="Claude"), now=CLOCK_START)
    code = commands_projects.create_agent(me, AgentName(name="Claude Code"), now=CLOCK_START)
    assert refused(commands_projects.rename_agent, me, code.id, AgentName(name="claude")).code == "AGENT_NAME_TAKEN"


def test_an_agent_keeps_its_own_name_in_another_case(build):
    me = proven("owner")
    claude = commands_projects.create_agent(me, AgentName(name="Claude"), now=CLOCK_START)
    assert commands_projects.rename_agent(me, claude.id, AgentName(name="CLAUDE")).name == "CLAUDE"


def test_another_humans_agent_may_carry_the_name(build):
    commands_projects.create_agent(proven("owner"), AgentName(name="Claude"), now=CLOCK_START)
    build.person("other")
    assert commands_projects.create_agent(proven("other"), AgentName(name="Claude"), now=CLOCK_START).name == "Claude"


def test_a_retired_agent_stops_and_leaves_the_list(build):
    claude = build.agent("owner", name="Claude")
    build.account("owner")
    token = build.token(claude)
    day = datetime(2026, 10, 23, 9, 0, tzinfo=timezone.utc)
    assert _agent(token, day) == person_id(claude)  # the twin: the token works until the agent is retired
    commands_projects.retire_agent(proven("owner"), person_id(claude), now=day)
    assert refused(_agent, token, day).code == "TOKEN_INVALID"
    assert [a.name for a in commands_projects.my_agents(proven("owner"))] == ["المطوّر"]


@pytest.mark.parametrize("act", [
    pytest.param(lambda me, agent, day: commands_projects.rename_agent(me, agent, AgentName(name="Old")), id="rename"),
    pytest.param(lambda me, agent, day: commands_projects.create_token(me, agent, now=day), id="issue-a-token"),
    pytest.param(lambda me, agent, day: commands_projects.retire_agent(me, agent, now=day), id="retire-again"),
])
def test_a_retired_agent_is_refused_every_act(build, act):
    day = datetime(2026, 10, 23, 9, 0, tzinfo=timezone.utc)
    claude = person_id(build.agent("owner", name="Claude"))
    commands_projects.retire_agent(proven("owner"), claude, now=day)
    assert refused(act, proven("owner"), claude, day).code == "AGENT_RETIRED"


def test_a_retired_agents_name_is_free_and_carries_a_mark(build):
    # the name is free, and the second of the day carries a letter
    day = datetime(2026, 10, 23, 9, 0, tzinfo=timezone.utc)
    me = proven("owner")
    claude = person_id(build.agent("owner", name="Claude"))
    commands_projects.retire_agent(me, claude, now=day)
    again = commands_projects.create_agent(me, AgentName(name="claude"), now=day)
    commands_projects.retire_agent(me, again.id, now=day + timedelta(hours=2))
    with outside_projects() as session:
        first, second = session.get(Person, claude), session.get(Person, again.id)
        assert [display_name(p, "en") for p in (first, second)] == [
            "Claude-R-261023 (ليث's agent)", "claude-R-261023A (ليث's agent)"]
        assert [own_name(p, "ar") for p in (first, second)] == ["Claude-م-261023", "claude-م-261023أ"]


def test_a_name_retired_another_day_starts_again_with_no_letter(build):
    day = datetime(2026, 10, 23, 9, 0, tzinfo=timezone.utc)
    me = proven("owner")
    third = person_id(build.agent("owner", name="Claude"))
    commands_projects.retire_agent(me, third, now=day + timedelta(days=1))
    with outside_projects() as session:
        assert own_name(session.get(Person, third), "en") == "Claude-R-261024"


def test_retiring_ends_every_membership_and_logs_it_once(build):
    # Mutation: drop the `agent_retired` line `retire_agent` writes to the security log; this goes red.
    admin = build.admin()
    claude = build.agent("owner", "tester", name="Claude")
    build.token(claude)
    beta = build.project("beta", "Beta")
    beta.add_agent(claude, "tester")
    commands_projects.retire_agent(proven("owner"), person_id(claude))
    assert (person_id(claude) in _members("alpha"), person_id(claude) in _members("beta")) == (False, False)
    log = commands_admin.admin_security_log(admin).events
    assert sorted((e.event_type, e.detail) for e in log
                  if e.subject_id == person_id(claude) and e.event_type in ("agent_retired", "token_revoked")) \
        == [("agent_retired", "beta, alpha"), ("token_revoked", None)]  # the projects in the order of their names


def test_an_agent_removed_from_one_project_stays_in_the_other(build):
    claude = build.agent("owner", "tester", name="Claude")
    build.project("beta", "Beta").add_agent(claude, "tester")
    with in_project("alpha", proven("owner")) as ctx:
        commands_projects.remove_my_agent(ctx, person_id(claude))
    assert (person_id(claude) in _members("alpha"), person_id(claude) in _members("beta")) == (False, True)


# Mutation: in `project_agents.agents_of`, drop the `Membership.removed_at.is_(None)` condition; this fails.
def test_my_agents_lists_only_the_projects_an_agent_still_belongs_to(build):
    claude = build.agent("owner", "tester", name="Claude")
    build.project("beta", "Beta").add_agent(claude, "tester")
    with in_project("alpha", proven("owner")) as ctx:
        commands_projects.remove_my_agent(ctx, person_id(claude))
    (listed,) = [agent for agent in commands_projects.my_agents(proven("owner")) if agent.id == person_id(claude)]
    assert listed.projects == ["Beta"]


def test_a_token_is_issued_and_proves_its_agent(build):
    build.account("owner")
    issued = commands_projects.create_token(proven("owner"), person_id(AGENT_KEY), now=CLOCK_START)
    assert re.fullmatch(r"rqa_[A-Za-z0-9_-]{43}", issued.token) and issued.agent.token_issued_at == CLOCK_START
    assert _agent(issued.token, CLOCK_START) == person_id(AGENT_KEY)


def test_an_agent_is_proven_by_its_token_and_by_no_session(build):
    build.account("owner")
    token = build.token()
    assert agent_of_token(token, ip=None, lang="en", now=CLOCK_START).session_id is None


def test_a_token_revoked_stops_proving_its_agent(build):
    build.account("owner")
    token = build.token()
    later = CLOCK_START + timedelta(hours=1)
    revoked = commands_projects.revoke_token(proven("owner"), person_id(AGENT_KEY), now=later)
    assert (revoked.token_issued_at, revoked.token_revoked_at) == (None, later)
    assert refused(_agent, token, later).code == "TOKEN_INVALID"


def test_revoking_an_agent_that_holds_no_token_is_no_error(build):
    # as signing out twice is none
    build.token()
    revoked = build.revoke_token()
    later = CLOCK_START + timedelta(hours=1)
    assert commands_projects.revoke_token(proven("owner"), person_id(AGENT_KEY), now=later) == revoked


def test_a_token_issued_again_is_another_token(build):
    build.account("owner")
    first = build.token()
    second = commands_projects.create_token(proven("owner"), person_id(AGENT_KEY), now=CLOCK_START).token
    assert second != first and _agent(second, CLOCK_START) == person_id(AGENT_KEY)


def test_a_use_of_the_token_is_written_at_most_once_a_minute(build):
    build.account("owner")
    token = commands_projects.create_token(proven("owner"), person_id(AGENT_KEY), now=CLOCK_START).token

    def last_used():
        return commands_projects.my_agents(proven("owner"))[0].last_used_at

    assert last_used() is None
    _agent(token, CLOCK_START)
    assert last_used() == CLOCK_START
    _agent(token, CLOCK_START + timedelta(seconds=59))
    assert last_used() == CLOCK_START  # inside the minute: the use is not written again
    _agent(token, CLOCK_START + timedelta(seconds=60))
    assert last_used() == CLOCK_START + timedelta(seconds=60)


def test_an_agent_never_creates_an_agent(build):
    # The permissions table refuses an agent before the engine does (`test_an_agent_is_refused_the_commands_of_a_humans_
    # own_account`), so the engine's own rule is called where it stands alone, with no command in front of it.
    # Mutation: delete the `AGENT_CANNOT_CREATE_AGENT` refusal of `agents.create_agent`; this goes red.
    with outside_projects() as session:
        agent, human = session.get(Person, person_id(AGENT_KEY)), session.get(Person, person_id("owner"))
        assert refused(agents_engine.create_agent, session, agent, "Child", CLOCK_START).code == "AGENT_CANNOT_CREATE_AGENT"
        # the positive twin: the same call by the human
        assert agents_engine.create_agent(session, human, "Child", CLOCK_START).owner_id == human.id


def test_my_agents_costs_the_same_with_many_agents_and_tokens(build, count_queries):
    def cost(agents: int) -> int:
        for i in range(agents):
            made = build.agent("owner", name=f"Agent {agents}.{i}")
            for _ in range(agents):
                build.token(made)
        with count_queries("") as statements:
            assert len(commands_projects.my_agents(proven("owner"))) >= agents
        return len(statements)

    assert cost(2) == cost(9) > 0


@pytest.mark.parametrize("command", [
    pytest.param(lambda as_agent, agent: commands_projects.my_agents(as_agent), id="my_agents"),
    pytest.param(lambda as_agent, agent: workflows_accounts.me(as_agent), id="me"),
    pytest.param(lambda as_agent, agent: commands_identity.sign_out(as_agent), id="sign_out"),
    pytest.param(lambda as_agent, agent: commands_views.my_projects(as_agent), id="my_projects"),
    pytest.param(lambda as_agent, agent: commands_projects.create_agent(as_agent, AgentName(name="Child"), now=CLOCK_START),
                 id="create_agent"),
    pytest.param(lambda as_agent, agent: commands_projects.rename_agent(as_agent, agent, AgentName(name="x")),
                 id="rename_agent"),
    pytest.param(lambda as_agent, agent: commands_projects.create_token(as_agent, agent, now=CLOCK_START), id="create_token"),
    pytest.param(lambda as_agent, agent: commands_projects.revoke_token(as_agent, agent, now=CLOCK_START), id="revoke_token"),
])
def test_an_agent_is_refused_the_commands_of_a_humans_own_account(build, command):
    # The permissions table refuses an agent on an account's row; before, such a command asked for a cookie an agent
    # never had. Mutation: give "my_agents" (or "create_agent") the row Permission(ANY_PERSON) in permissions.py; this
    # goes red.
    assert refused(command, proven(AGENT_KEY), person_id(AGENT_KEY)).code == "AGENT_NOT_ALLOWED"


def test_the_human_twin_of_an_agents_refused_commands_is_served(build):
    me = build.admin()
    before = workflows_accounts.me(me)
    claude = commands_projects.create_agent(me, AgentName(name="Claude"), now=CLOCK_START)
    assert [a.name for a in commands_projects.my_agents(me)] == ["Claude"]
    assert workflows_accounts.me(me) == before.model_copy(update={"agents": 1})  # the agent made above counts
    assert commands_views.my_projects(me).projects == []
    assert commands_projects.rename_agent(me, claude.id, AgentName(name="x")).name == "x"


# ── an agent does its role's work ──


def test_an_agent_opens_a_ticket_and_sets_its_severity(build):
    build.roles("owner", "owner", "tester", "developer")
    build.roles(AGENT_KEY, "tester")
    code = _bug(build, AGENT_KEY)
    assert code == "BUG-001"
    assert build.act(code, "set_severity", who=AGENT_KEY, severity="minor").severity == "minor"


def test_an_agent_tester_records_a_result_and_its_failure_opens_a_bug(build):
    build.roles(AGENT_KEY, "tester")
    build.section("المستخدمون", "USR", checks=("أول",))
    rnd = build.round()
    build.take(rnd.id, "USR-001", who=AGENT_KEY)
    with in_project("alpha", proven(AGENT_KEY)) as ctx:
        saved = workflows_record_result.record_result(ctx, rnd.id, "USR-001", ResultIn(result="fail", note="سقط", severity="major"))
    assert saved.ticket_changes[0].code == "BUG-001"


def test_an_agent_judges_the_retest_of_its_owners_fix(build):
    # the retest waits for the ticket's pool owner, the agent's owner, and an agent's work is its owner's
    build.roles("owner", "owner", "tester", "developer")
    build.roles(AGENT_KEY, "tester")
    code = _bug(build)
    build.act(code, "take", who="owner")
    build.act(code, "start_fix", who="owner")
    build.act(code, "ready_for_retest", who="owner", commit_ref="a1b2c3d")
    assert build.act(code, "fixed", who=AGENT_KEY, build="2.4.1").status == "closed"


def test_an_agent_with_no_tester_role_records_nothing(build):
    build.section("المستخدمون", "USR", checks=("أول",))
    rnd = build.round()
    data = ResultIn(result="fail", note="سقط", severity="major")
    with pytest.raises(DomainError) as denied, in_project("alpha", proven(AGENT_KEY)) as ctx:
        workflows_record_result.record_result(ctx, rnd.id, "USR-001", data)
    assert denied.value.code == "PERMISSION_DENIED" and denied.value.params["roles"] == ["tester"]
    build.result(rnd.id, "USR-001", "fail", note="سقط", severity="major")  # the twin: its owner records


def test_an_agent_tester_starts_a_round_and_ticks_its_prerequisite(build):
    build.roles(AGENT_KEY, "tester")
    node = build.section("المستخدمون", "USR", checks=("أول",)).id
    prerequisite = build.prerequisite(node)
    with in_project("alpha", proven(AGENT_KEY)) as ctx:
        (rnd,) = commands_rounds.start_rounds(ctx, RoundCreate())
        commands_rounds.tick_prerequisite(ctx, rnd.id, prerequisite, True)
        ticked = commands_rounds.round_list(ctx).rounds
    assert [r.id for r in ticked] == [rnd.id]


def test_an_agent_edits_no_round(build):
    build.roles(AGENT_KEY, "tester")
    build.section("المستخدمون", "USR", checks=("أول",))
    rnd = build.round(who=AGENT_KEY)
    data = RoundUpdate(release_id=None, name=None, build="b2")
    with pytest.raises(DomainError) as denied, in_project("alpha", proven(AGENT_KEY)) as ctx:
        commands_rounds.update_round(ctx, rnd.id, data)
    assert denied.value.code == "AGENT_NOT_ALLOWED"
    with in_project("alpha", proven("owner")) as ctx:  # the twin
        assert commands_rounds.update_round(ctx, rnd.id, data).build == "b2"


def test_an_agent_gives_no_ticket_back(build):
    build.roles("owner", "owner", "tester", "developer")
    code = _bug(build)
    build.act(code, "take", who=AGENT_KEY)
    build.act(code, "start_fix", who=AGENT_KEY, body=AGENT_TEXT)
    with pytest.raises(DomainError) as denied:
        build.act(code, "give_back", who=AGENT_KEY, body="ليست من اختصاصي")
    assert denied.value.code == "AGENT_NOT_ALLOWED"
    # the twin: the agent's work is its owner's, who gives it back once they pause it
    build.act(code, "pause", who="owner", body="x", reached="y")
    assert build.act(code, "give_back", who="owner", body="ليست من اختصاصي").assignee_id is None


# ── an agent is refused what a person decides ──


def test_agent_cannot_close(build):
    _team(build)
    bug = _bug(build)
    with pytest.raises(DomainError) as denied:
        build.act(bug, "close", who=AGENT_KEY, close_reason="fixed")
    assert denied.value.code == "AGENT_NOT_ALLOWED"
    with in_project("alpha", proven("owner")) as ctx:
        assert commands_tickets.ticket_page(ctx, bug).status == "new"
    # the human twin: the same request by its owner, who holds the same roles and more
    assert build.act(bug, "close", who="owner", close_reason="fixed").status == "closed"


def test_agent_cannot_set_priority(build):
    _team(build)
    bug = _bug(build)
    with pytest.raises(DomainError) as denied:
        build.act(bug, "set_priority", who=AGENT_KEY, priority="urgent")
    assert denied.value.code == "AGENT_NOT_ALLOWED"
    with in_project("alpha", proven("owner")) as ctx:
        assert commands_tickets.ticket_page(ctx, bug).priority == "soon"
    assert build.act(bug, "set_priority", who="owner", priority="urgent").priority == "urgent"


# The product's verdicts: intended behaviour, a duplicate and won't do are closes with a reason; deferred is its own
# action. Each is (the ticket's kind, the action, what it carries given the bug a duplicate names).
@pytest.mark.parametrize("kind, action, carries", [
    pytest.param("bug", "close", lambda original: {"close_reason": "by_design"}, id="by-design"),
    pytest.param("bug", "close", lambda original: {"close_reason": "duplicate", "duplicate_of": original}, id="duplicate"),
    pytest.param("feature", "close", lambda original: {"close_reason": "wont_do"}, id="wont-do"),
    pytest.param("feature", "defer", lambda original: {"body": "later"}, id="defer"),
])
def test_agent_cannot_give_product_verdict(build, kind, action, carries):
    _team(build)
    node = build.section("المستخدمون", "USR").id
    original = build.ticket(node=node, title="y")
    code = build.ticket(kind=kind, title="x", node=node)
    with pytest.raises(DomainError) as denied:
        build.act(code, action, who=AGENT_KEY, **carries(original))
    assert denied.value.code == "AGENT_NOT_ALLOWED"
    with in_project("alpha", proven("owner")) as ctx:
        assert commands_tickets.ticket_page(ctx, code).status == "new"
    assert build.act(code, action, who="owner", **carries(original)).status in ("closed", "deferred")  # the human twin


@pytest.mark.parametrize("leaves, human", [
    pytest.param(lambda ctx, fresh: workflows_members.leave_project(ctx), "dev", id="leave-the-project"),
    pytest.param(lambda ctx, fresh: commands_projects.add_my_agent(ctx, fresh, ["tester"]), "owner", id="add-an-agent"),
    pytest.param(lambda ctx, fresh: commands_projects.invite_by_link(ctx, InviteByLinkIn(roles=["tester"])), "owner",
                 id="invite-by-link"),
])
def test_an_agent_adds_no_agent_and_leaves_no_project(build, leaves, human):
    fresh = person_id(build.agent("owner"))
    with pytest.raises(DomainError) as denied, in_project("alpha", proven(AGENT_KEY)) as ctx:
        leaves(ctx, fresh)
    assert denied.value.code == "AGENT_NOT_ALLOWED"
    with in_project("alpha", proven(human)) as ctx:  # the twin: the same call by a human
        leaves(ctx, fresh)


# ── what a human reads of their agents ──


def test_my_agents_shows_the_active_tokens_ending_alone(build):
    # Mutation: drop `.filter(active)` from the ending's max in `agents_of`; the revoked token's ending shows.
    def ending():
        return commands_projects.my_agents(proven("owner"))[0].token_ending

    first = build.token()
    assert ending() == first[-4:]
    second = build.token()
    assert ending() == second[-4:]
    build.revoke_token()
    assert ending() is None


def test_an_agent_in_no_project_is_told_so(build):
    scout = build.agent("owner")  # a member of no project
    summary = commands_views.agent_tasks(proven(scout))
    assert summary.summary == "You are a member of no project. Ask your owner to add you on the project's members page."
    assert summary.projects == []


def test_an_agent_with_nothing_waiting_hears_that_nothing_waits(build):
    assert commands_views.agent_tasks(proven(AGENT_KEY)).summary == "Nothing waits for you."


@pytest.mark.parametrize("act", [
    pytest.param(lambda sara, agent: commands_projects.rename_agent(sara, agent, AgentName(name="Hijacked")), id="rename"),
    pytest.param(lambda sara, agent: commands_projects.create_token(sara, agent), id="issue-a-token"),
    pytest.param(lambda sara, agent: commands_projects.revoke_token(sara, agent), id="revoke-the-token"),
])
def test_only_the_owner_manages_the_agent(build, act):
    build.account("owner")
    build.token()
    build.person("sara")
    before = commands_projects.my_agents(proven("owner"))
    assert refused(act, proven("sara"), person_id(AGENT_KEY)).code == "AGENT_NOT_YOURS"
    assert commands_projects.my_agents(proven("owner")) == before  # nothing changed: the name, and the token
    act(proven("owner"), person_id(AGENT_KEY))  # the positive twin: the same request by the agent's owner


def test_another_humans_agents_are_not_listed(build):
    build.person("sara")
    assert commands_projects.my_agents(proven("sara")) == []


@pytest.mark.parametrize("missing", [pytest.param(lambda: person_id("owner"), id="a-human"),
                                     pytest.param(lambda: 10**6, id="an-id-nobody-has")])
def test_a_human_is_no_agent_and_neither_is_an_id_nobody_has(build, missing):
    assert refused(commands_projects.create_token, proven("owner"), missing()).code == "AGENT_NOT_FOUND"


def test_my_agents_shows_the_agent_with_no_token_and_its_projects(build):
    (listed,) = commands_projects.my_agents(proven("owner"))
    assert (listed.id, listed.name, listed.display_name) == (person_id(AGENT_KEY), "المطوّر", "المطوّر (ليث's agent)")
    assert (listed.token_issued_at, listed.token_ending, listed.token_revoked_at, listed.last_used_at,
            listed.drafts_on) == (None, None, None, None, False)
    assert listed.projects == ["مشروع ألفا"]


def test_my_agents_shows_the_token_and_its_use(build):
    build.account("owner")
    token = build.token()
    agent_of_token(token, ip=None, lang="en")
    (used,) = commands_projects.my_agents(proven("owner"))
    assert (used.token_issued_at is not None, used.last_used_at is not None, used.token_revoked_at) == (True, True, None)
    assert used.token_ending == token[-4:]


# ── the name an agent shows by ──


@pytest.fixture
def agent_at_work(build):
    """Let the owner's agent do what names it: it makes a place, comments on a ticket and on a bug a result opened."""
    build.token()
    node = build.section("Section", "AGT", who=AGENT_KEY)
    bug = build.ticket(node=node.id, title="x")
    build.act(bug, "comment", who=AGENT_KEY, body="on it")
    build.check(node.id, "x")
    rnd = build.round()
    found = build.result(rnd.id, "AGT-001", "fail", severity="major").ticket_changes[0].code
    build.act(found, "comment", who=AGENT_KEY, body="on it")
    return {"node": node.id, "bug": bug}


SHOWN = [pytest.param("en", "المطوّر (ليث's agent)", id="en"), pytest.param("ar", "المطوّر (وكيل ليث)", id="ar")]


@pytest.mark.parametrize("lang, shown", SHOWN)
def test_timeline_names_the_agent_with_its_owner(build, agent_at_work, lang, shown):
    with in_project("alpha", proven("owner", lang=lang)) as ctx:
        page = commands_tickets.ticket_page(ctx, agent_at_work["bug"])
    assert [(e.done_by_name, e.done_by_kind) for e in page.events] == [("ليث", "human"), (shown, "agent")]


# Every other answer that names a person names the agent the same way: each reads its name as the owner does.
READS = [
    pytest.param(lambda ctx, lang, work: commands_views.round_page(ctx).activity[0].done_by_name, id="the-rounds-activity"),
    pytest.param(lambda ctx, lang, work: commands_views.node_page(ctx, work["node"]).created.by, id="the-places-creator"),
    pytest.param(lambda ctx, lang, work: {p.kind: p.name for p in commands_views.bootstrap(ctx).people}["agent"],
                 id="the-projects-people"),
    pytest.param(lambda ctx, lang, work: commands_projects.my_agents(ctx.proven)[0].display_name, id="my-agents"),
]


@pytest.mark.parametrize("lang, shown", SHOWN)
@pytest.mark.parametrize("read", READS)
def test_every_answer_that_names_the_agent_names_it_with_its_owner(build, agent_at_work, read, lang, shown):
    with in_project("alpha", proven("owner", lang=lang)) as ctx:
        assert read(ctx, lang, agent_at_work) == shown


@pytest.mark.parametrize("lang, shown", SHOWN)
def test_the_security_log_names_the_agent_with_its_owner(build, lang, shown):
    admin = build.admin()
    build.token()
    log = commands_admin.admin_security_log(dataclasses.replace(admin, lang=lang)).events
    assert [e.subject_name for e in log if e.event_type == "token_issued"] == [shown]
