# The pools' engine, called in-process: a person's state, and who holds what and whose turn it is.
import json
from typing import NamedTuple

import pytest
from sqlalchemy import event, func, select

from app.projects import commands as commands_projects
from app.infrastructure.sessions import across_projects, outside_projects
from app.views import commands as commands_views
from app.rounds import commands as commands_rounds
from app.tickets import commands as commands_tickets
from app.infrastructure.errors import DomainError
from app.infrastructure.models import Notification
from app.rounds.models import Result, RoundPart
from app.checks.models import Check
from app.tickets.models import TimelineEvent
from app.tickets.shapes import FixerDoesNotJudge, HeldBy, TicketAction
from app.projects.shapes import RolesIn
from app.rounds.shapes import PartAssign, PartGiveBack, PartIn, ResultIn, RoundCreate, RoundScopeIn
from app.checks.shapes import (CheckUpdate, NodeOut,
                               StepIn)
from app.tickets.found import get_ticket
from tests.build import AGENT_TEXT, CHECK_ELEMENT, proven
from tests.commands.conftest import refused
from app.rounds import results
from app.workflows import members as workflows_members
from app.workflows import checks as workflows_checks
from app.workflows import record_result as workflows_record_result
from app.workflows import rounds as workflows_rounds
from app.projects.team import teams
from app.projects.world import in_project


@pytest.fixture
def tester(build):
    build.person("tester", "tester", name="الفاحص")


def _state(world, key):
    with world("owner") as ctx:
        rows = commands_views.member_list(ctx).members
    name = {"owner": "ليث", "tester": "الفاحص"}.get(key) or _name(world, key)
    return next(m.away_since for m in rows if m.name == name)


def test_a_person_sets_themself_away_and_available(world, tester):
    with world("tester") as ctx:
        commands_projects.set_my_state(ctx, True)
    assert _state(world, "tester") is not None
    with world("tester") as ctx:
        commands_projects.set_my_state(ctx, False)
    assert _state(world, "tester") is None


def test_away_keeps_its_first_moment(world, tester):
    with world("tester") as ctx:
        commands_projects.set_my_state(ctx, True)
    first = _state(world, "tester")
    with world("tester") as ctx:
        commands_projects.set_my_state(ctx, True)
    assert _state(world, "tester") == first


def test_an_owner_sets_a_member_away_and_a_tester_may_not(world, tester):
    with world("tester") as ctx:
        with pytest.raises(DomainError) as refused:
            workflows_members.set_member_away(ctx, ctx.person.id)
    assert refused.value.code == "PERMISSION_DENIED_RELATION"
    with world("tester") as ctx:
        tester_id = ctx.person.id
    with world("owner") as ctx:  # the twin
        workflows_members.set_member_away(ctx, tester_id)
    assert _state(world, "tester") is not None


def test_an_agent_has_no_state(world):
    with world("developer") as ctx:
        with pytest.raises(DomainError) as own:
            commands_projects.set_my_state(ctx, True)
    assert own.value.code == "AGENT_NOT_ALLOWED"


def test_an_owner_cannot_set_an_agent_away(world):
    with world("developer") as ctx:
        agent_id = ctx.person.id
    with world("owner") as ctx:
        with pytest.raises(DomainError) as other:
            workflows_members.set_member_away(ctx, agent_id)
    assert other.value.code == "AGENT_HAS_NO_STATE"


def test_the_frame_says_the_persons_own_state(world, tester):
    from app.views import commands as commands_views
    with world("tester") as ctx:
        commands_projects.set_my_state(ctx, True)
    with world("tester") as ctx:
        frame = commands_views.bootstrap(ctx)
        assert frame.away is True and frame.away_since is not None
    with world("owner") as ctx:
        frame = commands_views.bootstrap(ctx)
        assert frame.away is False and frame.away_since is None


def test_my_projects_says_the_persons_own_state(build, world):
    build.account("owner")  # My projects reads the person's account
    assert [p.away for p in commands_views.my_projects(proven("owner")).projects] == [False]
    with world("owner") as ctx:
        commands_projects.set_my_state(ctx, True)
    assert [p.away for p in commands_views.my_projects(proven("owner")).projects] == [True]


class Places(NamedTuple):
    """The file's tree: a section holding USR-001, and its branch holding USR-002."""

    section: NodeOut
    branch: NodeOut


@pytest.fixture
def places(build):
    section = build.section("المستخدمون", "USR", checks=("أول",))
    branch = build.branch(section.id, "الدخول", checks=("ثان",))
    return Places(section, branch)


@pytest.fixture
def team(build):
    build.person("sara", "tester", name="سارة")
    build.person("omar", "tester", name="عمر")
    build.person("lead", "owner", name="المدير")


def _id(world, key):
    with world(key) as ctx:
        return ctx.person.id


def _name(world, key):
    with world(key) as ctx:
        return ctx.person.name


def _start_held(build, key):
    # A round starts in its pool: a test about a held check starts one, then takes it whole.
    rnd = build.round(who=key)
    build.take(rnd.id, who=key)
    return rnd


# Mutation: in `services/rounds.start_rounds`, after `session.flush()` of the round, write the old act
# `parts._act(session, rnd, None, None, done_by.id, "start", done_by, rnd.started_at)`; the first assert fails.
def test_a_round_starts_in_its_pool_whoever_starts_it(build, world, places, team):
    with world("sara") as ctx:
        (rnd,) = commands_rounds.start_rounds(ctx, RoundCreate())
        assert commands_views.check_page(ctx, "USR-001").holder_id is None
    build.result(rnd.id, "USR-001", who="omar")  # a check no one holds: any tester records it


def test_a_part_taken_in_a_round_is_locked_to_its_holder(build, world, places, team):
    rnd = build.round(who="sara")
    build.result(rnd.id, "USR-001", who="omar")  # the twin: a check no one holds
    with world("sara") as ctx:  # a part taken is locked to its holder
        commands_rounds.take_part(ctx, rnd.id, PartIn(node_id=places.branch.id))
    held = refused(build.result, rnd.id, "USR-002", who="omar")
    assert held.code == "HELD_BY_ANOTHER" and held.params["name"] == "سارة"


def test_an_away_holders_check_opens_to_another_tester(build, world, places, team):
    rnd = _start_held(build, "sara")
    with world("sara") as ctx:
        commands_projects.set_my_state(ctx, True)
    build.result(rnd.id, "USR-001", who="omar")


def test_a_round_started_by_an_owner_with_no_tester_role_waits_in_its_pool(build, world, places, team):
    with world("lead") as ctx:
        (rnd,) = commands_rounds.start_rounds(ctx, RoundCreate())
    build.result(rnd.id, "USR-001", who="omar")
    with world("sara") as ctx:
        # a check is recorded on once it is taken
        assert commands_views.check_page(ctx, "USR-001").holder_id == _id(world, "omar")
        assert commands_views.check_page(ctx, "USR-002").holder_id is None


def test_assigning_a_branch_takes_every_check_under_it(build, world, places, team):
    rnd = _start_held(build, "sara")
    with world("sara") as ctx:
        commands_rounds.assign_part(ctx, rnd.id, PartAssign(node_id=places.branch.id, person_id=_id(world, "omar")))
    with world("omar") as ctx:
        assert commands_views.check_page(ctx, "USR-002").holder_id == ctx.person.id
        assert commands_views.check_page(ctx, "USR-001").holder_id == _id(world, "sara")
    build.result(rnd.id, "USR-002", who="omar")
    assert refused(build.result, rnd.id, "USR-001", who="omar").code == "HELD_BY_ANOTHER"


def test_a_check_added_under_an_assigned_branch_is_its_holders(build, world, places, team):
    rnd = build.round(who="sara")
    with world("sara") as ctx:
        commands_rounds.assign_part(ctx, rnd.id, PartAssign(node_id=places.branch.id, person_id=_id(world, "omar")))
    build.check(places.branch.id, "ثالث")
    with world("omar") as ctx:
        assert commands_views.check_page(ctx, "USR-003").holder_id == ctx.person.id


def test_giving_back_one_check_returns_it_alone_to_the_pool(build, world, places, team):
    rnd = _start_held(build, "sara")
    with world("sara") as ctx:
        with pytest.raises(DomainError) as no_reason:
            commands_rounds.give_back_part(ctx, rnd.id, PartGiveBack(check_code="USR-001", reason=" "))
        commands_rounds.give_back_part(ctx, rnd.id, PartGiveBack(check_code="USR-001", reason="لا أعرف هذه الشاشة"))
        assert commands_views.check_page(ctx, "USR-001").holder_id is None
        assert commands_views.check_page(ctx, "USR-002").holder_id == ctx.person.id
    assert no_reason.value.code == "GIVE_BACK_REASON_REQUIRED"


# My tasks reads the balances, then the first check left of each row, in two
# statements. Both read one snapshot (`across_projects(snapshot=True)`): a check finished by a save committed between
# them is not seen, and the row is drawn as the first read found it. Mutation: in `views.commands.my_tasks`, drop
# `snapshot=True`; the second read sees the save, finds no check left, and the page fails with a KeyError.
def test_a_save_between_the_reads_of_my_tasks_is_not_seen(build, places, team, monkeypatch):
    from app.views import my_tasks as my_tasks_engine

    rnd = _start_held(build, "sara")
    build.result(rnd.id, "USR-001", who="sara")
    real = my_tasks_engine._first_of
    raced = []

    def first_of(session, rows, condition):
        if not raced:  # the first lookup, of the rows' first check left: another save commits just before it
            raced.append(True)
            build.result(rnd.id, "USR-002", who="sara")
        return real(session, rows, condition)

    monkeypatch.setattr(my_tasks_engine, "_first_of", first_of)
    (row,) = [r for p in _work("sara").projects for r in p.checks if r.row == "section"]
    assert raced and (row.left, row.next_code) == (1, "USR-002")


# A pool's row dates from the give-back of its checks, not from the round's start; the
# balances keep it. Mutation: in `my_tasks._groups`, take `since` from the balance's part (`RoundPart.at`) again; the
# pool's row dates from the round's start and this fails.
def test_a_pool_row_dates_from_its_checks_give_back(build, world, places, team):
    rnd = _start_held(build, "sara")
    with world("sara") as ctx:
        commands_rounds.give_back_part(ctx, rnd.id, PartGiveBack(check_code="USR-001", reason="لا أعرف هذه الشاشة"))
    with across_projects() as session:
        given = session.scalar(select(RoundPart.at).where(RoundPart.round_id == rnd.id, RoundPart.act == "give_back"))
    (pool,) = [r for p in _work("sara").projects for r in p.checks if r.row == "section" and r.how.code == "pool"]
    assert pool.since == given != rnd.started_at


def test_only_the_holder_gives_back(build, world, places, team):
    rnd = _start_held(build, "sara")
    with world("omar") as ctx:
        with pytest.raises(DomainError) as not_yours:
            commands_rounds.give_back_part(ctx, rnd.id, PartGiveBack(check_code="USR-001", reason="x"))
    assert not_yours.value.code == "PART_NOT_YOURS"
    with world("sara") as ctx:  # the twin: its holder
        commands_rounds.give_back_part(ctx, rnd.id, PartGiveBack(check_code="USR-001", reason="x"))


def test_a_held_check_is_not_taken(build, world, places, team):
    rnd = _start_held(build, "sara")
    with world("omar") as ctx:
        with pytest.raises(DomainError) as held:
            commands_rounds.take_part(ctx, rnd.id, PartIn(check_code="USR-001"))
    assert held.value.code == "HELD_BY_ANOTHER"
    with world("sara") as ctx:
        commands_rounds.give_back_part(ctx, rnd.id, PartGiveBack(check_code="USR-001", reason="x"))
    with world("omar") as ctx:  # the twin: from the pool
        commands_rounds.take_part(ctx, rnd.id, PartIn(check_code="USR-001"))
        assert commands_views.check_page(ctx, "USR-001").holder_id == ctx.person.id


def test_only_a_tester_is_assigned(build, world, places, team):
    rnd = build.round(who="sara")
    with world("sara") as ctx:
        with pytest.raises(DomainError) as not_tester:
            commands_rounds.assign_part(ctx, rnd.id, PartAssign(check_code="USR-001", person_id=_id(world, "lead")))
    assert not_tester.value.code == "ASSIGNEE_NOT_A_TESTER"


def test_only_the_starter_or_an_owner_assigns(build, world, places, team):
    rnd = build.round(who="sara")
    with world("omar") as ctx:
        with pytest.raises(DomainError) as not_starter:
            commands_rounds.assign_part(ctx, rnd.id, PartAssign(check_code="USR-001", person_id=ctx.person.id))
    assert not_starter.value.code == "PERMISSION_DENIED_RELATION"
    with world("lead") as ctx:  # the twin: an owner assigns, whoever holds it
        commands_rounds.assign_part(ctx, rnd.id, PartAssign(check_code="USR-001", person_id=_id(world, "omar")))


# Mutation: delete the two lines of `parts.assign_part` that refuse an agent; the first `pytest.raises` fails, for the
# part is saved with the agent as its holder.
def test_a_rounds_part_is_never_assigned_to_an_agent(build, world, places, team):
    agent = build.agent("owner", "tester")
    rnd = build.round()
    owner_id = _id(world, "owner")
    with world("owner") as ctx:
        with pytest.raises(DomainError) as refused:
            commands_rounds.assign_part(ctx, rnd.id, PartAssign(person_id=_id(world, agent)))
        assert refused.value.code == "ASSIGNEE_IS_AN_AGENT"
        assert {h.person_id for h in commands_rounds.round_sections(ctx, rnd.id).holders} == {None}
        commands_rounds.assign_part(ctx, rnd.id, PartAssign(person_id=owner_id))  # the twin
        assert {h.person_id for h in commands_rounds.round_sections(ctx, rnd.id).holders} == {owner_id}


def test_a_check_offers_what_the_person_may_do_to_it(build, world, places, team):
    _start_held(build, "sara")
    with world("sara") as ctx:
        assert commands_views.check_page(ctx, "USR-001").allowed_actions == ["record_result", "assign_part",
                                                                             "give_back_part"]
    with world("omar") as ctx:
        assert commands_views.check_page(ctx, "USR-001").allowed_actions == []
    with world("sara") as ctx:
        commands_projects.set_my_state(ctx, True)
    with world("omar") as ctx:
        # a check is recorded on once it is taken
        assert commands_views.check_page(ctx, "USR-001").allowed_actions == ["take_part"]


def _meets_in_the_pool(build, world):
    return build.round(who="sara")


def _meets_as_his(build, world):
    rnd = _start_held(build, "sara")
    with world("sara") as ctx:
        commands_rounds.assign_part(ctx, rnd.id, PartAssign(check_code="USR-001", person_id=_id(world, "omar")))
    return rnd


def _meets_as_saras(build, world):
    return _start_held(build, "sara")


def _meets_while_she_is_away(build, world):
    rnd = _start_held(build, "sara")
    with world("sara") as ctx:
        commands_projects.set_my_state(ctx, True)
    return rnd


# Sara starts the round; then USR-001 is left as Omar will meet it: in the pool, his, Sara's (she took the round
# whole), or Sara's while she is away.
_MEETS = {"pool": _meets_in_the_pool, "mine": _meets_as_his, "sara": _meets_as_saras, "away": _meets_while_she_is_away}

# Each act of the work on one check, as its command runs it.
_CHECK_WORK = {
    "record_result": lambda ctx, rnd: workflows_record_result.record_result(ctx, rnd.id, "USR-001", ResultIn(result="pass")),
    "take_part": lambda ctx, rnd: commands_rounds.take_part(ctx, rnd.id, PartIn(check_code="USR-001")),
    "give_back_part": lambda ctx, rnd: commands_rounds.give_back_part(
        ctx, rnd.id, PartGiveBack(check_code="USR-001", reason="x")),
}


# What a check offers and what its commands accept read one lock: Omar, a tester who did not
# start the round, tries each act of the work on USR-001 in each state, and it is accepted exactly when the check
# offered it. Mutation: in `parts.CHECK_LOCKS`, give "give_back_part" the word "free"; the pair ("pool",
# "give_back_part") fails.
# Taking one's own check is accepted and not offered (parts.CHECK_LOCKS), so that pair is left out.
@pytest.mark.parametrize(("state", "action"), [("pool", "take_part"), ("mine", "record_result"),
                                               ("mine", "give_back_part"), ("away", "take_part")])
def test_a_check_offers_and_accepts_what_its_lock_admits(build, world, places, team, state, action):
    rnd = _MEETS[state](build, world)
    with world("omar") as ctx:
        assert action in commands_views.check_page(ctx, "USR-001").allowed_actions
        _CHECK_WORK[action](ctx, rnd)


# A check is recorded on once it is taken
@pytest.mark.parametrize(("state", "action", "code"), [
    ("pool", "record_result", "CHECK_NOT_TAKEN"), ("pool", "give_back_part", "PART_NOT_YOURS"),
    ("sara", "record_result", "HELD_BY_ANOTHER"), ("sara", "take_part", "HELD_BY_ANOTHER"),
    ("sara", "give_back_part", "PART_NOT_YOURS"), ("away", "record_result", "CHECK_NOT_TAKEN"),
    ("away", "give_back_part", "PART_NOT_YOURS")])
def test_a_check_neither_offers_nor_accepts_what_its_lock_refuses(build, world, places, team, state, action, code):
    rnd = _MEETS[state](build, world)
    with world("omar") as ctx:
        assert action not in commands_views.check_page(ctx, "USR-001").allowed_actions
        assert refused(_CHECK_WORK[action], ctx, rnd).code == code


# A row of a place's page offers what the check's own page offers, and so "Take it" shows on a check whose holder is away.
# Mutation: in `rows.place_checks`, pass no `acts`; every row offers nothing and "away" fails.
@pytest.mark.parametrize("state", ["pool", "mine", "sara", "away"])
def test_a_row_of_a_place_offers_what_the_checks_page_offers(build, world, places, team, state):
    _MEETS[state](build, world)
    with world("omar") as ctx:
        (row,) = [r for r in commands_views.place_checks(ctx, places.section.id, places.section.id, "all", "all", 0, 50,
                                                          None).rows if r.code == "USR-001"]
        assert row.allowed_actions == commands_views.check_page(ctx, "USR-001").allowed_actions


def test_a_row_of_a_place_whose_holder_is_away_offers_taking_it(build, world, places, team):
    _meets_while_she_is_away(build, world)
    with world("omar") as ctx:
        rows = commands_views.place_checks(ctx, places.section.id, places.section.id, "all", "all", 0, 50, None).rows
    assert [row.allowed_actions for row in rows] == [["take_part"]]


def _record_directly(world, key, round_id, code):
    # A save with no take before it: `build.result` takes first.
    with world(key) as ctx:
        return workflows_record_result.record_result(ctx, round_id, code, ResultIn(result="pass"))


# A result is recorded on a check once it is taken. Mutations: in `parts.CHECK_LOCKS`, give
# "record_result" the word "free"; in `parts.require_taken`, return when `holder_id is None`; in `results.check_save`,
# call `require_free` again; this test fails.
def test_a_result_on_a_check_of_the_pool_waits_for_its_take(build, world, places, team):
    rnd = build.round(who="sara")
    with pytest.raises(DomainError) as refused:
        _record_directly(world, "omar", rnd.id, "USR-001")
    assert refused.value.code == "CHECK_NOT_TAKEN"
    build.take(rnd.id, "USR-001", who="omar")
    _record_directly(world, "omar", rnd.id, "USR-001")  # the twin
    with world("omar") as ctx:
        assert commands_views.check_page(ctx, "USR-001").holder_id == ctx.person.id


def test_a_result_on_an_away_holders_check_waits_for_its_take(build, world, places, team):
    rnd = _start_held(build, "sara")
    with world("sara") as ctx:
        commands_projects.set_my_state(ctx, True)
    with pytest.raises(DomainError) as refused:
        _record_directly(world, "omar", rnd.id, "USR-001")
    assert refused.value.code == "CHECK_NOT_TAKEN"
    build.take(rnd.id, "USR-001", who="omar")
    _record_directly(world, "omar", rnd.id, "USR-001")  # the twin


# Mutation: in `parts.require_taken`, remove the `require_free` line; the refusal is CHECK_NOT_TAKEN and names no one.
def test_a_result_on_an_available_colleagues_check_names_them(build, world, places, team):
    rnd = _start_held(build, "sara")
    with pytest.raises(DomainError) as refused:
        _record_directly(world, "omar", rnd.id, "USR-001")
    assert refused.value.code == "HELD_BY_ANOTHER"
    assert refused.value.params["name"] == _name(world, "sara")


def test_an_agent_records_on_its_owners_check_once_taken(build, world, places, team, sara_agent):
    rnd = build.round(who="sara")
    with pytest.raises(DomainError) as refused:
        _record_directly(world, sara_agent, rnd.id, "USR-001")
    assert refused.value.code == "CHECK_NOT_TAKEN"
    build.take(rnd.id, "USR-001", who=sara_agent)
    _record_directly(world, sara_agent, rnd.id, "USR-001")  # the twin


# An agent's work is its owner's on a check too (CONTEXT.md, Agent). Mutation: in `parts.free_holder`, compare the
# holder with `person.id`; both asserts fail.
def test_an_agent_reads_its_owners_checks_as_its_own(build, world, places):
    rnd = _start_held(build, "owner")  # an owner who holds the tester role and took the whole round
    with world("developer") as ctx:  # the owner's agent
        assert commands_views.check_page(ctx, "USR-001").held_elsewhere == []
        assert commands_rounds.next_check(ctx, rnd.id, "USR-001").code == "USR-002"


# An agent's "mine" is its owner's in every read that says it. Each assert fails under the
# mutation of its own line in "What is built", step 3.
def test_an_agents_mine_in_a_round_is_its_owners(build, world, places):
    rnd = _start_held(build, "owner")  # the owner holds USR-001 (the section) and USR-002 (its branch)
    place, branch = places.section.id, places.branch.id
    with world("developer") as ctx:  # the owner's agent
        assert commands_views.round_page(ctx).mine == 2
        mine = commands_views.tile_page(ctx, place, "mine", 0, 50)
        assert (mine.total, [tile.code for tile in mine.tiles]) == (1, ["USR-001"])
        assert [tile.mine for tile in commands_views.tile_page(ctx, place, "all", 0, 50).tiles] == [True]
        assert {row.node.id: row.mine for row in commands_rounds.round_sections(ctx, rnd.id).rows} == {
            place: 2, branch: 1}
        assert [c.code for c in commands_rounds.section_checks(ctx, rnd.id, place, "mine")] == ["USR-001", "USR-002"]
        page = commands_views.node_page(ctx, place)
        assert (page.mine, page.held_left) == (2, 0)
        kept = commands_views.place_checks(ctx, place, place, "all", "mine", 0, 50, None)
        assert (kept.total, [row.code for row in kept.rows]) == (1, ["USR-001"])


def test_an_agent_holds_its_owners_ticket_as_its_own(build, world, places, team, devs):
    code = _ready(build, places, who="owner")  # its retest waits in the owner's queue
    (row,) = [r for r in _list(world, "developer").rows if r.code == code]
    assert row.held_by == HeldBy(name=_name(world, "owner"), you=True, away=False)


def _board_mine(world, key, code):
    """Return whether this ticket's card is Mine on the person's board."""
    with world(key) as ctx:
        return next(card.mine for card in commands_tickets.board(ctx).cards if card.code == code)


# A closed card is Mine for whose work it was, an agent's acts its owner's. Each test reaches
# `_worked_on` by one path alone: no one of the reader's work both opened the ticket and acted on it. Mutations: in
# `_worked_on`, compare `done_by` with `person.id` (the first two fail), or `created_by` (the third fails).
def test_a_closed_ticket_an_agent_fixed_stays_its_owners(build, world, places, team, devs):
    code = _agent_started(build, places)  # Sara opened it, the owner's agent started it
    build.mark_ready(code)
    build.act(code, "done", who="sara", build="2.4.1")  # an enhancement's verdict (test_an_enhancement_is_judged_done_and_closes_as_done)
    assert (_board_mine(world, "owner", code), _board_mine(world, "dev_a", code)) == (True, False)


def test_a_closed_ticket_its_owner_closed_is_the_agents(build, world, places, team, devs):
    code = _opened(build, places, "sara", "bug")
    build.act(code, "close", who="owner", close_reason="cannot_reproduce")
    assert (_board_mine(world, "developer", code), _board_mine(world, "dev_a", code)) == (True, False)


def test_a_closed_ticket_an_agent_opened_is_its_owners(build, world, places, team, devs):
    # the owner's agent opens it, as an agent opens one for its owner
    code = build.ticket(title="x", node=places.section.id, steps="1. x", who="developer")
    build.act(code, "close", who="lead", close_reason="cannot_reproduce")
    assert (_board_mine(world, "owner", code), _board_mine(world, "dev_a", code)) == (True, False)


# Mutation: in `parts.take_part`, write `done_by.id` as the holder, and the first assert fails.
def test_what_an_agent_takes_its_owner_holds(build, world, places, team):
    rnd = build.round(who="lead")  # an owner with no tester role: the round waits in its pool
    owner_id = _id(world, "owner")
    agent = build.agent("owner", "tester")
    with world(agent) as ctx:
        commands_rounds.take_part(ctx, rnd.id, PartIn(check_code="USR-001"))
        assert commands_views.check_page(ctx, "USR-001").holder_id == owner_id


# The permissions table refuses an agent the give back (`give_back_part` admits a tester, not an agent): its owner gives it back.
def test_the_owner_gives_back_what_their_agent_took(build, world, places, team):
    rnd = build.round(who="lead")
    agent = build.agent("owner", "tester")
    build.take(rnd.id, "USR-001", who=agent)
    with world("owner") as ctx:
        commands_rounds.give_back_part(ctx, rnd.id, PartGiveBack(check_code="USR-001", reason="x"))
        assert commands_views.check_page(ctx, "USR-001").holder_id is None


def test_the_starter_of_a_round_sets_away_the_tester_who_holds_its_checks(build, world, places, team):
    rnd = build.round(who="sara")
    with world("sara") as ctx:
        commands_rounds.assign_part(ctx, rnd.id, PartAssign(node_id=places.branch.id, person_id=_id(world, "omar")))
    with world("omar") as ctx:
        with pytest.raises(DomainError) as refused:
            workflows_members.set_member_away(ctx, _id(world, "sara"))
    assert refused.value.code == "PERMISSION_DENIED_RELATION"
    with world("sara") as ctx:  # the twin: the pool's owner
        workflows_members.set_member_away(ctx, _id(world, "omar"))


def test_save_and_next_skips_a_colleagues_checks(build, world, places, team):
    rnd = build.round(who="sara")
    with world("sara") as ctx:
        commands_rounds.assign_part(ctx, rnd.id, PartAssign(node_id=places.branch.id, person_id=_id(world, "omar")))
        assert commands_rounds.next_check(ctx, rnd.id, "USR-001") is None  # USR-002 is Omar's
    with world("omar") as ctx:
        commands_projects.set_my_state(ctx, True)
    with world("sara") as ctx:  # the twin: Omar is away, so his check is open to her
        assert commands_rounds.next_check(ctx, rnd.id, "USR-001").code == "USR-002"


# Mutation: drop the condition from `next_target`'s own query (the same branch); this test fails, the one above does not.
def test_save_and_next_skips_a_colleagues_check_in_the_same_branch(build, world, places, team):
    build.check(places.section.id, "ثالث")  # USR-003, beside USR-001 in the section
    rnd = build.round(who="sara")
    with world("sara") as ctx:
        commands_rounds.assign_part(ctx, rnd.id, PartAssign(check_code="USR-003", person_id=_id(world, "omar")))
        assert commands_rounds.next_check(ctx, rnd.id, "USR-001").code == "USR-002"
    with world("omar") as ctx:
        commands_projects.set_my_state(ctx, True)
    with world("sara") as ctx:  # the twin: Omar is away, so his check is the next one in the branch
        assert commands_rounds.next_check(ctx, rnd.id, "USR-001").code == "USR-003"


@pytest.fixture
def devs(build):
    build.person("dev_a", "developer", name="أحمد")
    build.person("dev_b", "developer", name="بلال")


def _bug(build, places, who="sara"):
    return build.ticket(kind="bug", title="x", node=places.section.id, steps="1. x", who=who)


def _agent_starts(build, code, agent="developer"):
    """Start the fix as the agent, with its plan."""
    return build.act(code, "start_fix", who=agent, body=AGENT_TEXT)


def test_starting_a_ticket_no_one_holds_takes_it(build, world, places, team, devs):
    code = _bug(build, places)
    assert build.act(code, "start_fix", who="dev_a").assignee_id == _id(world, "dev_a")


def test_only_the_holder_of_a_started_ticket_marks_it_ready(build, places, team, devs):
    code = _bug(build, places)
    build.act(code, "start_fix", who="dev_a")
    assert refused(build.act, code, "ready_for_retest", who="dev_b", commit_ref="abc").code == "HELD_BY_ANOTHER"
    build.act(code, "ready_for_retest", who="dev_a", commit_ref="abc")  # the twin: its holder


def test_an_away_developers_ticket_is_taken_and_keeps_its_status(build, world, places, team, devs):
    code = _bug(build, places)
    build.act(code, "start_fix", who="dev_a")
    with world("dev_a") as ctx:
        commands_projects.set_my_state(ctx, True)
    taken = build.act(code, "take", who="dev_b")
    assert (taken.status, taken.assignee_id) == ("in_progress", _id(world, "dev_b"))


def test_my_tasks_reads_each_projects_ball_by_its_own_team(build):
    # Mutation: `my_tasks._found` hands every project the first project's team; the developer is not away there, so
    # the zeta ticket stays theirs and leaves the owner's tasks.
    other = build.project("zeta")
    code = other.ticket(title="عيب في مشروع آخر")
    other.act(code, "start_fix", who="dev", body="خطتي")
    with in_project("zeta", proven("dev")) as ctx:
        commands_projects.set_my_state(ctx, True)
    tasks = commands_views.my_tasks(proven("owner"))
    zeta = next(p for p in tasks.projects if p.slug == "zeta")
    assert [(t.code, t.why) for t in zeta.tickets] == [(code, "assign")]


def test_my_tasks_names_a_retests_environment_from_the_closed_round_that_found_it(build):
    # Mutation: `my_tasks._found` reads the names of the running rounds alone; the round that found the ticket is
    # closed, so the retest loses its environment.
    section = build.section("باب", "RTS")
    build.check(section.id, "فحص")
    rnd = build.round(environments=(build.environment("الإنتاج"),))
    code = build.result(rnd.id, "RTS-001", "fail", severity="major").ticket_changes[0].code
    build.close(rnd.id)
    build.act(code, "start_fix", who="dev", body="خطتي")
    build.mark_ready(code, who="dev")
    tasks = commands_views.my_tasks(proven("owner"))
    assert [(r.code, r.environment) for p in tasks.projects for r in p.retests] == [(code, "الإنتاج")]


def _frame_waiting(world, key, project):
    """Return what waits for the person in the project, as the frame's counts carry it."""
    with world(key) as ctx:
        return next(p.waiting for p in commands_views.counts(ctx).my_projects if p.slug == project)


def test_setting_a_member_away_moves_the_frames_waiting_count(build, world, places, team, devs, project):
    """The fact behind the row of `POST …/members/{person_id}/away` in web/src/lib/stale.ts (COUNTS)."""
    code = _bug(build, places, who="owner")
    build.act(code, "take", who="dev_a")
    before = _frame_waiting(world, "owner", project)
    with world("owner") as ctx:
        workflows_members.set_member_away(ctx, _id(world, "dev_a"))
    assert (before, _frame_waiting(world, "owner", project)) == (0, 1)


def test_the_pools_owner_assigns(build, world, places, team, devs):
    code = _bug(build, places)
    not_owner = refused(build.act, code, "assign", who="omar", assignee_id=_id(world, "dev_a"))
    assert not_owner.code == "PERMISSION_DENIED_RELATION"
    assert build.act(code, "assign", who="sara", assignee_id=_id(world, "dev_a")).assignee_id == _id(world, "dev_a")


def test_only_the_holder_gives_a_ticket_back_with_a_reason(build, world, places, team, devs):
    code = _bug(build, places)
    build.act(code, "assign", who="sara", assignee_id=_id(world, "dev_a"))
    assert refused(build.act, code, "give_back", who="dev_b", body="x").code == "TICKET_NOT_YOURS"
    back = build.act(code, "give_back", who="dev_a", body="ليست من اختصاصي")
    assert (back.status, back.assignee_id) == ("new", None)


# ── a ticket in progress is locked to its holder ──


def _enhancement_in_progress(build, places, who="dev_a"):
    """Open an enhancement in sara's pool, start it as this person, and return its code."""
    code = build.ticket(kind="enhancement", title="x", node=places.section.id, who="sara")
    build.act(code, "start_fix", who=who)
    return code


# Proven by mutation: drop "holder_in_progress" from the "close" row's locks and the close below is accepted.
@pytest.mark.parametrize(("who", "action", "fields"), [
    ("sara", "assign", lambda world: {"assignee_id": _id(world, "dev_b")}),
    ("lead", "close", lambda world: {"close_reason": "wont_do"}),
    ("lead", "defer", lambda world: {"body": "later"})], ids=["assign", "close", "defer"])
def test_a_ticket_in_progress_refuses_assign_close_and_defer_to_others(build, world, places, team, devs, who, action,
                                                                      fields):
    code = _enhancement_in_progress(build, places)
    assert refused(build.act, code, action, who=who, **fields(world)).code == "HELD_BY_ANOTHER"


def test_a_ticket_in_progress_offers_no_assign_close_or_defer_to_others(build, world, places, team, devs):
    code = _enhancement_in_progress(build, places)
    with world("lead") as ctx:
        offered = commands_tickets.ticket_page(ctx, code).allowed_actions
    assert not {"assign", "close", "defer"} & set(offered)


def test_a_new_ticket_another_holds_may_still_be_assigned(build, world, places, team, devs):
    code = build.ticket(kind="enhancement", title="x", node=places.section.id, who="sara")
    build.act(code, "assign", who="sara", assignee_id=_id(world, "dev_a"))
    assert build.act(code, "assign", who="sara", assignee_id=_id(world, "dev_b")).assignee_id == _id(world, "dev_b")


def test_the_lock_opens_when_the_holder_is_away(build, world, places, team, devs):
    code = _enhancement_in_progress(build, places)
    with world("dev_a") as ctx:
        commands_projects.set_my_state(ctx, True)
    assert build.act(code, "close", who="lead", close_reason="wont_do").status == "closed"


# ── the holder pauses a ticket in progress ──


def _paused(build, places):
    """Start a bug as dev_a, pause it, and return its code."""
    code = _bug(build, places)
    build.act(code, "start_fix", who="dev_a")
    build.act(code, "pause", who="dev_a", body="أنتظر الجواب", reached="الخطوة 2")
    return code


def _pause_columns(world, code):
    """Return the ticket's four pause columns."""
    with world("owner") as ctx:
        ticket = get_ticket(ctx.session, code)
        return ticket.paused_at is not None, ticket.paused_by, ticket.pause_reason, ticket.pause_reached


def test_the_holder_pauses_with_a_reason_and_where_they_reached(build, world, places, team, devs):
    code = _paused(build, places)
    assert _pause_columns(world, code) == (True, _id(world, "dev_a"), "أنتظر الجواب", "الخطوة 2")
    with world("dev_a") as ctx:
        page = commands_tickets.ticket_page(ctx, code)
    assert page.status == "in_progress"
    assert (page.pause.by, page.pause.by_kind, page.pause.reason, page.pause.reached) == (
        "أحمد", "human", "أنتظر الجواب", "الخطوة 2")
    assert page.events[-1].event_type == "paused"
    assert page.events[-1].body == "أنتظر الجواب\n\nWhere it reached: الخطوة 2"
    assert "resume" in page.allowed_actions and "pause" not in page.allowed_actions


def test_a_pause_without_where_it_reached_is_refused(build, world, places, team, devs):
    code = _bug(build, places)
    build.act(code, "start_fix", who="dev_a")
    no_reach = refused(build.act, code, "pause", who="dev_a", body="أنتظر الجواب", reached="  ")
    assert no_reach.code == "TICKET_REACHED_REQUIRED"
    assert _pause_columns(world, code)[0] is False


def test_another_developer_cannot_pause(build, places, team, devs):
    code = _bug(build, places)
    build.act(code, "start_fix", who="dev_a")
    assert refused(build.act, code, "pause", who="dev_b", body="x", reached="y").code == "HELD_BY_ANOTHER"


def test_a_paused_ticket_cannot_be_paused_again(build, places, team, devs):
    code = _paused(build, places)
    assert refused(build.act, code, "pause", who="dev_a", body="x", reached="y").code == "TICKET_ALREADY_PAUSED"


def test_resume_clears_the_mark(build, world, places, team, devs):
    code = _paused(build, places)
    build.act(code, "resume", who="dev_a")
    assert _pause_columns(world, code) == (False, None, None, None)


def test_a_ticket_not_paused_cannot_resume(build, places, team, devs):
    code = _paused(build, places)
    build.act(code, "resume", who="dev_a")
    assert refused(build.act, code, "resume", who="dev_a").code == "TICKET_NOT_PAUSED"


def test_ready_clears_the_pause(build, world, places, team, devs):
    code = _paused(build, places)
    build.act(code, "ready_for_retest", who="dev_a", commit_ref="abc")
    assert _pause_columns(world, code) == (False, None, None, None)


# Proven by mutation: in `lifecycle._move`, drop the holder's comparison and this goes red.
def test_give_back_clears_the_pause(build, world, places, team, devs):
    given = _bug(build, places)
    build.act(given, "start_fix", who="dev_a")
    build.act(given, "pause", who="dev_a", body="x", reached="y")
    build.act(given, "give_back", who="dev_a", body="لا أستطيع")
    assert _pause_columns(world, given) == (False, None, None, None)


def test_a_pause_tells_the_pool_owner_once(build, world, places, team, devs):
    code = _paused(build, places)
    assert _lines(world, "sara", "ticket_paused") == [{"code": code, "reason": "أنتظر الجواب"}]
    assert _lines(world, "dev_a", "ticket_paused") == []  # no line of one's own act


def test_a_resume_tells_the_pool_owner(build, world, places, team, devs):
    code = _paused(build, places)
    assert _lines(world, "sara", "ticket_resumed") == []
    build.act(code, "resume", who="dev_a")
    assert _lines(world, "sara", "ticket_resumed") == [{"code": code}]
    (line,) = [l for l in _bell(world, "sara") if l.kind == "ticket_resumed"]
    assert line.done_by_kind == "human"


# ── a ticket an agent works on is refused to its owner until they pause it ──

AT_WORK = ("ready_for_retest", "give_back", "assign", "close", "defer")


def _agent_started(build, places, kind="enhancement"):
    """Open a ticket in sara's pool, start it as the owner's agent, and return its code."""
    code = build.ticket(kind=kind, title="x", node=places.section.id, steps="1. x", who="sara")
    _agent_starts(build, code)
    return code


def _owner_tries(world, code, action):
    """Return the code of the refusal the owner meets when they ask for this act, or None when it was accepted."""
    kw = {"ready_for_retest": {"commit_ref": "abc"}, "give_back": {"body": "x"}, "assign": {"assignee_id": _id(world, "dev_a")},
          "close": {"close_reason": "wont_do"}, "defer": {"body": "later"}}[action]
    try:
        with world("owner") as ctx:
            commands_tickets.act_on_ticket(ctx, code, TicketAction(action=action, **kw))
    except DomainError as refused:
        return refused.code
    return None


def test_the_page_of_a_ticket_an_agent_works_on_tells_the_owner_why(build, world, places, team, devs):
    build.person("owner", "developer")
    code = _agent_started(build, places)
    with world("owner") as ctx:
        page = commands_tickets.ticket_page(ctx, code)
    offered = set(page.allowed_actions)
    assert not offered & set(AT_WORK) and {"comment", "pause"} <= offered
    assert page.agent_at_work == "المطوّر"  # the page tells the UI why, so the UI works nothing out
    with world("sara") as ctx:  # the twin: someone who is not the holder is told nothing of it
        assert commands_tickets.ticket_page(ctx, code).agent_at_work is None


# Proven by mutation: drop "agent_at_work" from the "close" row's locks and the close case is accepted.
@pytest.mark.parametrize("action", AT_WORK)
def test_the_owner_cannot_act_on_a_ticket_their_agent_works_on(build, world, places, team, devs, action):
    build.person("owner", "developer")
    code = _agent_started(build, places)
    assert _owner_tries(world, code, action) == "AGENT_AT_WORK"


def test_the_owners_pause_gives_them_back_the_ticket_their_agent_works_on(build, world, places, team, devs):
    build.person("owner", "developer")
    code = _agent_started(build, places)
    build.act(code, "pause", who="owner", body="x", reached="y")  # the way out: the owner's own pause
    with world("owner") as ctx:
        page = commands_tickets.ticket_page(ctx, code)
    assert set(AT_WORK) <= set(page.allowed_actions) and page.agent_at_work is None
    assert _owner_tries(world, code, "close") is None


def test_the_owner_acts_on_a_ticket_they_started_themself(build, world, places, team, devs):
    build.person("owner", "developer")
    code = _enhancement_in_progress(build, places, who="owner")
    assert _owner_tries(world, code, "close") is None


def test_a_retired_agents_ticket_is_the_owners_again(build, world, places, team, devs):
    build.person("owner", "developer")
    code = _agent_started(build, places)
    assert _owner_tries(world, code, "defer") == "AGENT_AT_WORK"
    commands_projects.retire_agent(proven("owner"), _id(world, "developer"))
    assert _owner_tries(world, code, "defer") is None


# ── the holder of a ticket in progress pauses before assigning it ──

# Proven by mutation: drop "holder_at_work" from the "assign" row's locks and the assign below is accepted.
def test_the_holder_of_a_ticket_in_progress_pauses_before_assigning_it(build, world, places, team, devs):
    build.person("owner", "developer")
    code = _enhancement_in_progress(build, places, who="owner")
    with world("owner") as ctx:
        offered = set(commands_tickets.ticket_page(ctx, code).allowed_actions)
    assert "assign" not in offered and "pause" in offered
    assert _owner_tries(world, code, "assign") == "HOLDER_AT_WORK"
    build.act(code, "pause", who="owner", body="x", reached="y")
    with world("owner") as ctx:
        assert "assign" in commands_tickets.ticket_page(ctx, code).allowed_actions
    assert _owner_tries(world, code, "assign") is None


def test_an_assign_clears_the_pause(build, world, places, team, devs):
    build.person("owner", "developer")
    code = _enhancement_in_progress(build, places, who="owner")
    build.act(code, "pause", who="owner", body="x", reached="y")
    assert _owner_tries(world, code, "assign") is None
    with world("owner") as ctx:
        assert get_ticket(ctx.session, code).paused_at is None  # the assign clears the pause


def test_the_holder_assigns_a_new_ticket_with_no_pause(build, world, places, team, devs):
    build.person("owner", "developer")
    code = build.ticket(kind="enhancement", title="x", node=places.section.id, who="sara")
    build.act(code, "assign", who="sara", assignee_id=_id(world, "owner"))
    assert _owner_tries(world, code, "assign") is None


# ── an agent takes over a ticket its owner started ──

def _start_refusal(build, who, code, **fields):
    """Return the code of the refusal this person meets when they start the ticket, or None when it was accepted."""
    try:
        build.act(code, "start_fix", who=who, **fields)
    except DomainError as refused:
        return refused.code
    return None


# Proven by mutation: in `_lock_started`, return the refusal for an agent too, and the take-over below is refused.
def test_an_agent_takes_over_a_ticket_its_owner_started(build, world, places, team, devs):
    build.person("owner", "developer")
    code = _enhancement_in_progress(build, places, who="owner")
    with world("developer") as ctx:
        assert "start_fix" in commands_tickets.ticket_page(ctx, code).allowed_actions
    _agent_starts(build, code)
    with world("owner") as ctx:
        ticket = get_ticket(ctx.session, code)
        event = ctx.session.scalars(select(TimelineEvent).where(TimelineEvent.ticket_id == ticket.id)
                                    .order_by(TimelineEvent.id.desc())).first()
        assert (event.event_type, event.done_by, event.from_status, event.to_status, event.body) == (
            "start_fix", _id(world, "developer"), None, None, "نصّ الوكيل")
        assert (ticket.status, ticket.assignee_id) == ("in_progress", _id(world, "owner"))
        page = commands_tickets.ticket_page(ctx, code)
    assert page.agent_at_work == "المطوّر" and not set(page.allowed_actions) & set(AT_WORK)


def test_a_start_on_a_ticket_in_progress_is_refused_to_all_but_its_owners_agent(build, world, places, team, devs):
    build.person("owner", "developer")
    code = _enhancement_in_progress(build, places, who="owner")
    with world("owner") as ctx:
        assert "start_fix" not in commands_tickets.ticket_page(ctx, code).allowed_actions
    assert _start_refusal(build, "owner", code) == "TICKET_ALREADY_STARTED"
    # the twin: its owner's agent takes it over
    assert _start_refusal(build, "developer", code, body="نصّ الوكيل") is None
    assert _start_refusal(build, "developer", code, body="نصّ الوكيل") == "TICKET_ALREADY_STARTED"  # once, not twice


def test_an_agent_cannot_take_over_a_ticket_another_person_holds(build, places, team, devs):
    build.person("owner", "developer")
    held = _enhancement_in_progress(build, places)
    assert _start_refusal(build, "developer", held, body="نصّ الوكيل") == "HELD_BY_ANOTHER"


def test_an_agent_cannot_take_over_a_paused_ticket(build, places, team, devs):
    build.person("owner", "developer")
    paused = _enhancement_in_progress(build, places, who="owner")
    build.act(paused, "pause", who="owner", body="x", reached="y")
    assert _start_refusal(build, "developer", paused, body="نصّ الوكيل") == "TICKET_ALREADY_PAUSED"


def test_the_take_over_tells_no_one(build, world, places, team, devs):
    build.person("owner", "developer")
    code = _enhancement_in_progress(build, places, who="owner")
    with world("owner") as ctx:
        before = ctx.session.scalar(select(func.count()).select_from(Notification))
    _agent_starts(build, code)
    with world("owner") as ctx:
        assert ctx.session.scalar(select(func.count()).select_from(Notification)) == before


def _ready_refusal(build, who, code):
    """Return the code of the refusal this agent meets when it readies the ticket, or None when it was accepted."""
    try:
        build.mark_ready(code, who=who)
    except DomainError as refused:
        return refused.code
    return None


# Proven by mutation: drop "started_by_you" from the "ready_for_retest" row's requires, and the first ready is accepted.
def test_an_agent_readies_only_a_ticket_it_started(build, world, places, team, devs):
    build.person("owner", "developer")
    code = _enhancement_in_progress(build, places, who="owner")
    assert _ready_refusal(build, "developer", code) == "AGENT_NOT_STARTED"
    _agent_starts(build, code)
    assert _ready_refusal(build, "developer", code) is None


def test_a_second_agent_takes_over_and_the_first_cannot_ready(build, world, places, team, devs):
    build.person("owner", "developer")
    code = _enhancement_in_progress(build, places, who="owner")
    _agent_starts(build, code)
    second = build.agent("owner", "developer", name="Scout")
    _agent_starts(build, code, agent=second)
    assert _ready_refusal(build, "developer", code) == "AGENT_NOT_STARTED"
    assert _ready_refusal(build, second, code) is None


def test_a_ticket_is_assigned_to_a_developer_only(build, world, places, team, devs):
    code = _bug(build, places)
    not_developer = refused(build.act, code, "assign", who="sara", assignee_id=_id(world, "omar"))
    assert not_developer.code == "ASSIGNEE_NOT_A_DEVELOPER"


def test_a_ticket_is_never_assigned_to_an_agent(build, world, places, team, devs):
    code = _bug(build, places)
    # the agent holds the developer role, and its work is its owner's
    agent = refused(build.act, code, "assign", who="sara", assignee_id=_id(world, "developer"))
    assert agent.code == "ASSIGNEE_IS_AN_AGENT"


def test_a_reopened_ticket_goes_to_the_last_developer_who_marked_it_ready(build, world, places, team, devs):
    code = _bug(build, places)
    build.act(code, "start_fix", who="dev_a")
    build.act(code, "ready_for_retest", who="dev_a", commit_ref="abc")
    closed = build.act(code, "close", who="lead", close_reason="fixed")
    assert closed.assignee_id is None
    assert build.act(code, "reopen", who="lead", body="عاد").assignee_id == _id(world, "dev_a")
    # the twin: the same developer away, and the reopened ticket waits in its pool
    build.act(code, "close", who="lead", close_reason="fixed")
    with world("dev_a") as ctx:
        commands_projects.set_my_state(ctx, True)
    assert build.act(code, "reopen", who="lead", body="عاد").assignee_id is None


def test_the_ticket_offers_what_its_holder_and_the_others_may_do(build, world, places, team, devs):
    code = _bug(build, places)
    build.act(code, "start_fix", who="dev_a")
    with world("dev_a") as ctx:
        mine = commands_tickets.ticket_page(ctx, code).allowed_actions
    with world("dev_b") as ctx:
        theirs = commands_tickets.ticket_page(ctx, code).allowed_actions
    assert "give_back" in mine and "ready_for_retest" in mine and "take" not in mine
    assert not {"give_back", "ready_for_retest", "take"} & set(theirs)


def test_a_given_back_ticket_in_progress_offers_take_alone_and_refuses_ready(build, world, places, team, devs):
    # Another developer may take it, and only its holder marks it ready
    code = _bug(build, places)
    build.act(code, "start_fix", who="dev_a")
    build.act(code, "give_back", who="dev_a", body="لا أعرف السبب")
    with world("dev_b") as ctx:
        offered = commands_tickets.ticket_page(ctx, code).allowed_actions
    assert "take" in offered and "ready_for_retest" not in offered and "start_fix" not in offered
    assert refused(build.act, code, "ready_for_retest", who="dev_b", commit_ref="abc").code == "TICKET_NOT_YOURS"
    build.act(code, "take", who="dev_b")  # the twin: once it is theirs, they may mark it ready
    assert build.act(code, "ready_for_retest", who="dev_b", commit_ref="abc").status == "awaiting_retest"


def test_the_opener_of_a_ticket_sets_away_its_developer(build, world, places, team, devs):
    code = _bug(build, places)
    build.act(code, "start_fix", who="dev_a")
    with world("omar") as ctx:
        with pytest.raises(DomainError) as refused:
            workflows_members.set_member_away(ctx, _id(world, "dev_a"))
    assert refused.value.code == "PERMISSION_DENIED_RELATION"
    with world("sara") as ctx:  # the twin: the ticket's pool's owner
        workflows_members.set_member_away(ctx, _id(world, "dev_a"))


def test_a_ticket_that_needs_information_waits_for_the_answer_before_it_starts(build, world, places, team, devs):
    # opened by the lead, an owner: the lead's comment is the answer here (the owners hold the question's ball) and
    # the opener holds it
    code = _bug(build, places, who="lead")
    build.act(code, "request_info", who="dev_a", body="أي شاشة؟")
    assert refused(build.act, code, "start_fix", who="dev_a").code == "TICKET_ACTION_NOT_ALLOWED"
    with world("dev_a") as ctx:
        assert "start_fix" not in commands_tickets.ticket_page(ctx, code).allowed_actions
    build.act(code, "comment", who="lead", body="شاشة البيع")  # the answer: back to "new"
    assert build.act(code, "start_fix", who="dev_a").status == "in_progress"  # the twin


def test_an_agents_work_is_its_owners(build, world, places, team, devs):
    code = _bug(build, places)
    started = _agent_starts(build, code)  # the test project's agent, whose owner is "owner"
    assert started.assignee_id == _id(world, "owner")
    held = refused(build.act, code, "ready_for_retest", who="dev_a", commit_ref="abc")
    assert held.code == "HELD_BY_ANOTHER" and held.params["name"] == "ليث"
    assert build.mark_ready(code).status == "awaiting_retest"  # the twin


def test_a_new_ticket_waits_for_its_opener_not_for_every_developer(build, world, places, team, devs):
    code = _bug(build, places)
    assert _waiting(world, "sara") == [code]
    assert _waiting(world, "dev_a") == []


def test_an_owner_assigns_the_retest_to_another_tester(build, world, places, team, devs):
    code = _bug(build, places, who="lead")  # the opener holds no tester role: the retest is the owners'
    build.act(code, "start_fix", who="dev_a")
    out = build.act(code, "ready_for_retest", who="dev_a", commit_ref="abc")
    assert (out.ball.people, out.ball.owners) == ([], True)
    out = build.act(code, "assign", who="lead", assignee_id=_id(world, "omar"))
    assert (out.ball.people, out.ball.owners) == ([_id(world, "omar")], False)
    not_tester = refused(build.act, code, "assign", who="lead", assignee_id=_id(world, "dev_a"))
    assert not_tester.code == "ASSIGNEE_NOT_A_TESTER"


def test_a_question_assigned_is_answered_and_emptied(build, world, places, team, devs):
    code = _bug(build, places)
    build.act(code, "start_fix", who="dev_a")
    build.act(code, "request_info", who="dev_a", body="أي متصفح؟")
    build.act(code, "assign", who="lead", assignee_id=_id(world, "omar"))
    build.act(code, "comment", who="omar", body="Chrome")  # Omar holds the question's ball: his comment is the reply
    with world("owner") as ctx:
        page = commands_tickets.ticket_page(ctx, code)
    assert (page.status, page.answer_assignee_id, page.assignee_id) == ("in_progress", None, _id(world, "dev_a"))


def test_every_open_status_has_a_ball_that_someone_sees(build, world, places, team, devs):
    # every open status, and a held one whose holder is away, is in someone's queue
    code = _bug(build, places)
    seen = {}

    def look(label):
        seen[label] = [key for key in ("sara", "omar", "lead", "dev_a", "dev_b", "owner")
                       if code in _waiting(world, key)]

    look("new")
    for action, who, kw in (("start_fix", "dev_a", {}), ("request_info", "dev_a", {"body": "؟"}),
                            ("comment", "sara", {"body": "هذا"}), ("ready_for_retest", "dev_a", {"commit_ref": "abc"})):
        build.act(code, action, who=who, **kw)
        with world("owner") as ctx:
            status = commands_tickets.ticket_page(ctx, code).status
        look(status)  # outside the owner's context: `look` opens one per person
    build.act(code, "close", who="lead", close_reason="fixed")
    build.act(code, "reopen", who="lead", body="عاد")  # back with dev_a, who marked it ready
    look("reopened")
    with world("dev_a") as ctx:
        commands_projects.set_my_state(ctx, True)
    look("reopened, its holder away")
    assert set(seen) == {"new", "in_progress", "needs_info", "awaiting_retest", "reopened", "reopened, its holder away"}
    assert [label for label, keys in seen.items() if keys == []] == []


def _waiting(world, key):
    """Return the codes of the open tickets whose ball is this person's: their tickets in My tasks."""
    with world(key) as ctx:
        return [row.code for kind in ("bug", "enhancement", "feature") for row in commands_tickets.ticket_list(
            ctx, commands_tickets.TicketFilters(kind=kind, status="all", scope="mine")).rows]


def _ready(build, places, kind="bug", who="sara"):
    """Open a ticket as `who`, fix it as Ahmad, and return its code: it awaits its retest, in `who`'s queue."""
    code = build.ticket(kind=kind, title="x", node=places.section.id, steps="1. x", who=who)
    build.act(code, "start_fix", who="dev_a")
    build.act(code, "ready_for_retest", who="dev_a", commit_ref="abc")
    return code


@pytest.mark.parametrize(("action", "fields", "code"), [
    ("done", {"build": "2.4.1"}, "TICKET_ACTION_KIND"),
    ("fixed", {"build": "  "}, "TICKET_BUILD_REQUIRED"),
    ("not_fixed", {"build": "2.4.1"}, "TICKET_BODY_REQUIRED")])
def test_a_bug_verdict_is_refused_without_its_kind_build_or_body(build, places, team, devs, action, fields, code):
    ticket = _ready(build, places)
    assert refused(build.act, ticket, action, who="sara", **fields).code == code


def test_a_bug_judged_not_fixed_goes_back_to_its_developer(build, world, places, team, devs):
    code = _ready(build, places)
    back = build.act(code, "not_fixed", who="sara", build="2.4.1", body="ما زال يسقط")
    assert (back.status, back.assignee_id) == ("reopened", _id(world, "dev_a"))


def test_a_bug_judged_fixed_closes_and_its_verdicts_carry_their_builds(build, world, places, team, devs):
    code = _ready(build, places)
    build.act(code, "not_fixed", who="sara", build="2.4.1", body="ما زال يسقط")
    build.act(code, "start_fix", who="dev_a")
    build.act(code, "ready_for_retest", who="dev_a", commit_ref="def")
    closed = build.act(code, "fixed", who="sara", build="2.4.2")
    assert (closed.status, closed.close_reason) == ("closed", "fixed")
    with world("sara") as ctx:
        events = commands_tickets.ticket_page(ctx, code).events
    assert [(e.event_type, e.build) for e in events if e.build] == [("not_fixed", "2.4.1"), ("fixed", "2.4.2")]


def test_an_enhancement_is_judged_done_and_closes_as_done(build, places, team, devs):
    code = _ready(build, places, kind="enhancement")
    assert refused(build.act, code, "fixed", who="sara", build="2.4.1").code == "TICKET_ACTION_KIND"
    closed = build.act(code, "done", who="sara", build="2.4.1")
    assert (closed.status, closed.close_reason) == ("closed", "done")


def test_the_retest_is_its_holders_while_they_are_available(build, world, places, team, devs):
    code = _ready(build, places)
    held = refused(build.act, code, "fixed", who="omar", build="2.4.1")
    assert held.code == "HELD_BY_ANOTHER" and held.params["name"] == "سارة"
    with world("sara") as ctx:
        commands_projects.set_my_state(ctx, True)
    assert build.act(code, "fixed", who="omar", build="2.4.1").status == "closed"  # away: the lock opens


def test_an_assigned_retest_is_judged_by_its_assignee(build, world, places, team, devs):
    code = _ready(build, places)
    build.act(code, "assign", who="lead", assignee_id=_id(world, "omar"))
    assert refused(build.act, code, "fixed", who="sara", build="2.4.1").params["name"] == "عمر"
    assert build.act(code, "fixed", who="omar", build="2.4.1").status == "closed"


def test_a_retest_whose_pool_owner_is_no_tester_is_open_to_any_tester(build, places, team, devs):
    code = _ready(build, places, who="lead")  # the lead holds no tester role: no one holds the retest
    assert build.act(code, "fixed", who="omar", build="2.4.1").status == "closed"


def test_the_ticket_offers_the_verdicts_of_its_kind_to_the_retests_holder(build, world, places, team, devs):
    bug, enhancement = _ready(build, places), _ready(build, places, kind="enhancement")
    with world("sara") as ctx:
        on_bug = set(commands_tickets.ticket_page(ctx, bug).allowed_actions)
        on_enhancement = set(commands_tickets.ticket_page(ctx, enhancement).allowed_actions)
    with world("omar") as ctx:
        theirs = set(commands_tickets.ticket_page(ctx, bug).allowed_actions)
    assert {"fixed", "not_fixed"} <= on_bug and not {"done", "not_done"} & on_bug
    assert {"done", "not_done"} <= on_enhancement and not {"fixed", "not_fixed"} & on_enhancement
    assert not {"fixed", "not_fixed"} & theirs


def _unclear_for(world, key):
    with world(key) as ctx:
        return [q.code for q in results.unclear_queue(ctx.session, ctx.person)]


def test_an_unclear_check_waits_for_the_owners_its_starter_and_its_writer(build, world, places, team, devs):
    code = build.check(places.branch.id, "غامض", action="افعل", expected="يحدث", who="dev_a").code
    rnd = build.round(who="sara")
    build.result(rnd.id, code, "unclear", who="sara", note="أين الزر؟")
    waiting = {key: _unclear_for(world, key) for key in ("owner", "lead", "sara", "dev_a", "omar", "dev_b")}
    assert waiting == {"owner": [code], "lead": [code], "sara": [code], "dev_a": [code], "omar": [], "dev_b": []}
    with world("dev_a") as ctx:  # the first rewrite settles it for the three
        workflows_checks.update_check(ctx, code, CheckUpdate(element="زر التعطيل في آخر الصف", change_reason="unclear"))
    assert [_unclear_for(world, key) for key in ("owner", "sara", "dev_a")] == [[], [], []]


def test_an_agents_text_returns_to_its_owner(build, world, places, team):
    # the owner's agent writes the check; the owner, no longer an owner of the project, is still its writer
    code = build.check(places.section.id, "ثالث", action="أ", expected="ب", who="developer").code
    owner_id = _id(world, "owner")
    with world("owner") as ctx:  # an owner's roles are that owner's alone to change; the lead stays an owner
        workflows_members.change_roles(ctx, owner_id, RolesIn(roles=["tester"]))
    rnd = build.round(who="sara")
    build.result(rnd.id, code, "unclear", who="sara", note="ما المقصود؟")
    assert (_unclear_for(world, "owner"), _unclear_for(world, "omar")) == ([code], [])
    with world("owner") as ctx:  # the queue's answer names the round and whose turn it is
        (row,) = commands_rounds.unclear_queue(ctx)
    assert (row.round_number, row.ball.people, row.ball.owners) == (rnd.number, sorted([_id(world, "sara"), _id(world, "owner")]), True)


def _remove(world, key):
    member_id = _id(world, key)
    with world("owner") as ctx:
        workflows_members.remove_member(ctx, member_id)


def _set_roles(world, key, roles):
    member_id = _id(world, key)
    with world("owner") as ctx:
        workflows_members.change_roles(ctx, member_id, RolesIn(roles=roles))


def test_a_removed_developers_ticket_returns_to_its_pool_with_its_status_and_the_reason(build, world, places, team, devs):
    code = _bug(build, places)
    build.act(code, "start_fix", who="dev_a")
    _remove(world, "dev_a")
    with world("sara") as ctx:
        page = commands_tickets.ticket_page(ctx, code)
    assert (page.status, page.assignee_id, page.ball.people) == ("in_progress", None, [_id(world, "sara")])
    assert (page.events[-1].event_type, page.events[-1].done_by_name, page.events[-1].body) == (
        "given_back", "أحمد", "Left the project")


def test_a_removed_testers_checks_return_to_the_pool_and_a_colleagues_part_stays(build, world, places, team):
    rnd = _start_held(build, "sara")
    with world("sara") as ctx:
        commands_rounds.assign_part(ctx, rnd.id, PartAssign(node_id=places.branch.id, person_id=_id(world, "omar")))
    _remove(world, "sara")
    with world("omar") as ctx:
        assert commands_views.check_page(ctx, "USR-001").holder_id is None
        assert commands_views.check_page(ctx, "USR-002").holder_id == ctx.person.id
    build.result(rnd.id, "USR-001", who="omar")  # the pool's: anyone records it


def test_a_check_added_under_a_removed_testers_part_waits_in_the_pool(build, world, places, team):
    rnd = build.round(who="sara")
    with world("sara") as ctx:
        commands_rounds.assign_part(ctx, rnd.id, PartAssign(node_id=places.branch.id, person_id=_id(world, "omar")))
    _remove(world, "omar")
    added = build.check(places.branch.id, "بعد المغادرة").code
    with world("sara") as ctx:
        assert commands_views.check_page(ctx, added).holder_id is None


def test_a_retest_assigned_to_a_removed_tester_returns_to_its_pools_owner(build, world, places, team, devs):
    code = _ready(build, places)
    build.act(code, "assign", who="lead", assignee_id=_id(world, "omar"))
    _remove(world, "omar")
    with world("sara") as ctx:
        page = commands_tickets.ticket_page(ctx, code)
    assert (page.answer_assignee_id, page.ball.people) == (None, [_id(world, "sara")])


def test_a_member_who_leaves_gives_back_what_their_agent_took(build, world, places, team):
    code = _bug(build, places)
    # the owner's agent takes the fix: it is the owner's
    build.act(code, "start_fix", who="developer", body="خطتي")
    with world("owner") as ctx:  # the lead stays an owner, so the owner may leave
        workflows_members.leave_project(ctx)
    with world("sara") as ctx:
        page = commands_tickets.ticket_page(ctx, code)
    assert (page.assignee_id, page.events[-1].event_type) == (None, "given_back")


def test_a_developer_who_loses_the_role_gives_back_their_tickets(build, world, places, team, devs):
    code = _bug(build, places)
    build.act(code, "start_fix", who="dev_a")
    _set_roles(world, "dev_a", ["tester"])
    with world("sara") as ctx:
        page = commands_tickets.ticket_page(ctx, code)
    assert (page.status, page.assignee_id, page.events[-1].body) == ("in_progress", None, "Lost the role")


def test_a_tester_who_loses_the_role_gives_back_their_checks_and_retests(build, world, places, team, devs):
    code = _ready(build, places)
    build.act(code, "assign", who="lead", assignee_id=_id(world, "omar"))
    rnd = _start_held(build, "sara")
    with world("sara") as ctx:
        commands_rounds.assign_part(ctx, rnd.id, PartAssign(node_id=places.branch.id, person_id=_id(world, "omar")))
    _set_roles(world, "omar", ["developer"])
    with world("sara") as ctx:
        assert commands_views.check_page(ctx, "USR-002").holder_id is None
        assert commands_views.check_page(ctx, "USR-001").holder_id == ctx.person.id  # Sara's stays hers
        assert commands_tickets.ticket_page(ctx, code).answer_assignee_id is None


def test_a_member_who_keeps_the_role_keeps_the_work(build, world, places, team, devs):
    code = _bug(build, places)
    build.act(code, "start_fix", who="dev_a")
    _set_roles(world, "dev_a", ["developer", "tester"])
    with world("sara") as ctx:
        assert commands_tickets.ticket_page(ctx, code).assignee_id == _id(world, "dev_a")


def test_a_member_with_both_roles_who_loses_one_keeps_what_the_other_holds(build, world, places, team, devs):
    _set_roles(world, "dev_a", ["developer", "tester"])
    fix = _bug(build, places)
    build.act(fix, "start_fix", who="dev_a")
    retest = _ready(build, places)
    build.act(retest, "assign", who="lead", assignee_id=_id(world, "dev_a"))
    _set_roles(world, "dev_a", ["tester"])
    with world("sara") as ctx:
        assert commands_tickets.ticket_page(ctx, fix).assignee_id is None
        assert commands_tickets.ticket_page(ctx, retest).answer_assignee_id == _id(world, "dev_a")


def _holds(world, key):
    """Return what the members' page says the person holds, as the owner reads it."""
    member_id = _id(world, key)
    with world("owner") as ctx:
        return next(m.holds for m in commands_views.member_list(ctx).members if m.id == member_id)


# A member's count is the "Held by" rule (`ball.holder_of_ticket`): the fix, the question and the retest each in its
# holder's count. Mutation: in `ball.tickets_held_by`, keep the fix's statuses alone; the second and third asserts fail.
def test_a_member_holds_the_fix_the_question_and_the_retest_that_wait_for_them(build, world, places, team, devs):
    fix = _bug(build, places)
    build.act(fix, "start_fix", who="dev_a")
    question = _bug(build, places, who="lead")
    build.act(question, "request_info", who="dev_a", body="أي شاشة؟")
    retest = _ready(build, places)  # opened by Sara, a tester: the retest waits in her queue
    assert _holds(world, "dev_a").tickets == [fix]
    assert _holds(world, "lead").tickets == [question]
    assert _holds(world, "sara").tickets == [retest]
    assert _holds(world, "omar").tickets == []


# Mutation: in `round_counts_place`, count a disabled place in a running round; the second assert fails.
def test_a_members_checks_in_a_disabled_place_are_not_held(build, world, places, team):
    _start_held(build, "sara")
    assert _holds(world, "sara").checks == 2
    build.node_active(places.branch.id, False)
    assert _holds(world, "sara").checks == 1


def _work(key):
    return commands_views.my_tasks(proven(key))


def _sections(work):
    return [(r.section.title, r.left, r.total, r.why, r.how and r.how.code) for p in work.projects for r in p.checks
            if r.row == "section"]


def _omar_holds_a_branch_with_one_left(build, world, places):
    """Give Omar the branch of USR-002 and USR-003 in a round Sara took whole; he records USR-002, so one is left."""
    build.check(places.branch.id, "ثالث")  # USR-003: the branch holds two checks, so Omar keeps one left
    rnd = _start_held(build, "sara")
    with world("sara") as ctx:
        commands_rounds.assign_part(ctx, rnd.id, PartAssign(node_id=places.branch.id, person_id=_id(world, "omar")))
    build.result(rnd.id, "USR-002", who="omar")  # a result: it leaves his "left", not his "total"


def test_my_tasks_groups_a_rounds_checks_by_section_and_says_why_and_how(build, world, places, team):
    _omar_holds_a_branch_with_one_left(build, world, places)
    title = places.section.title
    assert _sections(_work("sara")) == [(title, 1, 1, "queue", "taken")]
    assert _sections(_work("omar")) == [(title, 1, 2, "queue", "assigned")]
    assert _work("omar").projects[0].checks[0].how.person == _name(world, "sara")


def test_my_tasks_leaves_out_the_checks_of_a_place_disabled_since(build, world, places, team):
    # Mutation: in `round_counts_place`, count a disabled place in a running round; this test fails.
    _omar_holds_a_branch_with_one_left(build, world, places)
    assert _sections(_work("omar")) != []
    build.node_active(places.branch.id, False)
    assert _sections(_work("omar")) == []


def test_my_tasks_sends_an_away_holders_checks_to_the_assigner_and_the_owners(build, world, places, team):
    _omar_holds_a_branch_with_one_left(build, world, places)
    title = places.section.title
    with world("omar") as ctx:
        commands_projects.set_my_state(ctx, True)
    assert (title, 1, 2, "assign", "away") in _sections(_work("sara"))
    assert (title, 1, 2, "owners", "away") in _sections(_work("lead"))
    assert next(p.away for p in _work("omar").projects) is True


# A pool's checks are in no tester's "My tasks", and in its owner's lane "Assign".
def test_a_new_rounds_checks_wait_in_its_starters_lane_assign_alone(build, places, team):
    build.round(who="sara")
    title = places.section.title
    assert _sections(_work("sara")) == [(title, 2, 2, "assign", "pool")]
    assert (_sections(_work("omar")), _sections(_work("lead"))) == ([], [])


def test_a_partial_check_stays_and_a_blocked_one_leaves(build, places, team):
    scenario = build.check(places.section.id, "بيع", check_kind="scenario", check_type="scenario",
                           steps=(StepIn(action="أ", expected="ب"), StepIn(action="ج", expected="د"))).code
    rnd = _start_held(build, "sara")  # a check is recorded on once it is taken
    build.result(rnd.id, scenario, "note", who="sara", severity="minor", note="x", ticket_kind="enhancement",
                 steps=[{"step_no": 1, "result": "note", "severity": "minor", "ticket_kind": "enhancement"}])  # step 2 left
    build.result(rnd.id, "USR-001", "blocked", who="sara", note="الخادم متوقف")
    (row,) = [r for r in _work("sara").projects[0].checks if r.row == "section"]
    assert (row.left, row.total) == (2, 3)  # the scenario and USR-002 wait; USR-001 is blocked
    assert row.next_code in (scenario, "USR-002")
    # Sara started the round: the block by a note is hers to decide on
    assert [(r.first_code, r.count, r.note, r.why) for r in _work("sara").projects[0].checks if r.row == "blocked"] == [
        ("USR-001", 1, "الخادم متوقف", "assign")]


def test_a_check_blocked_by_a_note_goes_to_the_rounds_starter_until_a_new_result(build, world, places, team):
    rnd = build.round(who="sara")
    with world("sara") as ctx:
        commands_rounds.assign_part(ctx, rnd.id, PartAssign(node_id=places.branch.id, person_id=_id(world, "omar")))
    build.result(rnd.id, "USR-002", "blocked", who="omar", note="البيئة متوقفة")
    build.result(rnd.id, "USR-001", "blocked", who="sara", note="ينتظر الإصلاح",
                 blocked_by=_bug(build, places))  # a block by a ticket: that ticket's ball, no one's row here

    def blocked(key):
        return [(r.first_code, r.why) for p in _work(key).projects for r in p.checks if r.row == "blocked"]

    assert (blocked("sara"), blocked("omar"), blocked("lead")) == ([("USR-002", "assign")], [], [])
    with world("sara") as ctx:
        commands_projects.set_my_state(ctx, True)
    assert blocked("lead") == [("USR-002", "owners")]  # the starter away: the owners
    build.result(rnd.id, "USR-002", who="omar")  # a new result: no one's to decide on now
    assert (blocked("sara"), blocked("lead")) == ([], [])


def test_the_tickets_and_retests_tabs_say_why_and_how(build, places, team, devs):
    pooled, taken, retest = _bug(build, places), _bug(build, places), _ready(build, places)
    build.act(taken, "start_fix", who="dev_a")
    hers, his = _work("sara").projects[0], _work("dev_a").projects[0]
    assert [(t.code, t.why, t.how.code) for t in hers.tickets] == [(pooled, "assign", "opened")]
    assert [(t.code, t.why, t.how.code) for t in his.tickets] == [(taken, "queue", "taken")]
    assert [(r.code, r.why, r.how.code, r.commit_ref) for r in hers.retests] == [(retest, "queue", "opened", "abc")]


def test_a_ticket_given_back_carries_its_reason_and_who(build, world, places, team, devs):
    code = _bug(build, places)
    build.act(code, "start_fix", who="dev_a")
    build.act(code, "give_back", who="dev_a", body="ليس من اختصاصي")
    (row,) = _work("sara").projects[0].tickets
    assert (row.given_back, row.given_back_by) == ("ليس من اختصاصي", _name(world, "dev_a"))


def _work_in_two_projects(build, project, places):
    """Give the owner work in two projects: a check in their round and a ticket in beta, a ticket in the test project."""
    build.account("owner")  # My projects reads the person's account
    beta = build.project("beta", "Beta")
    beta_section = beta.section("المبيعات", "SAL", checks=(CHECK_ELEMENT,))
    beta.round()
    beta.ticket(title="x", node=beta_section.id, steps="1. x")
    build.ticket(title="x", node=places.section.id, steps="1. x")


def test_my_tasks_crosses_the_persons_projects(build, project, places):
    _work_in_two_projects(build, project, places)
    work = {p.slug: p for p in _work("owner").projects}
    assert ([r.row for r in work["beta"].checks], [t.code for t in work["beta"].tickets]) == (["section"], ["BUG-001"])
    assert [t.code for t in work[project].tickets] == ["BUG-001"]


def test_my_projects_counts_what_waits_in_each_project(build, project, places):
    _work_in_two_projects(build, project, places)
    counted = {p.slug: p.waiting for p in commands_views.my_projects(proven("owner")).projects}
    assert counted == {"beta": 2, project: 1}


def test_my_tasks_names_the_persons_roles_in_each_project(build, project, places):
    # the page draws the lanes the roles can fill: the owner holds owner and tester in both projects and,
    # the twin, a developer holds the developer's alone in beta
    beta = build.project("beta", "Beta")
    beta.person("coder", "developer", name="مطوّر")
    assert {p.slug: p.roles for p in _work("owner").projects} == {
        "beta": ["owner", "tester"], project: ["owner", "tester"]}
    assert {p.slug: p.roles for p in _work("coder").projects} == {"beta": ["developer"]}


def test_every_waiting_check_is_in_someones_work(build, world, places, team):
    # the checks of a running round, in each place one waits: held, in the pool, held by an
    # away person, and in the pool of an away starter; the test above holds it for the tickets
    rnd = _start_held(build, "sara")

    def _as(key, act):
        with world(key) as ctx:
            act(ctx)

    acts = [lambda: None,
            lambda: _as("sara", lambda ctx: commands_rounds.assign_part(
                ctx, rnd.id, PartAssign(node_id=places.branch.id, person_id=_id(world, "omar")))),
            lambda: _as("omar", lambda ctx: commands_projects.set_my_state(ctx, True)),
            lambda: _as("sara", lambda ctx: commands_rounds.give_back_part(
                ctx, rnd.id, PartGiveBack(check_code="USR-001", reason="ليس لي"))),
            lambda: _as("sara", lambda ctx: commands_projects.set_my_state(ctx, True))]
    # how many checks wait in the four people's work after each act: Sara alone holds both (2); Omar holds USR-002
    # (2); Omar away, USR-002 is Sara's to assign and the two owners' (4); USR-001 in the pool, Sara's to assign (4);
    # Sara away too, both are the two owners' (4). Never 0 for a check: each is in someone's work (success measure 1)
    left = []
    for act in acts:
        act()
        works = {key: _work(key) for key in ("owner", "lead", "sara", "omar")}
        left.append(sum(r.left for w in works.values() for p in w.projects for r in p.checks if r.row == "section"))
    assert left == [2, 2, 4, 4, 4]


def test_an_owner_who_did_not_start_the_round_reads_its_pool_with_no_how(build, world, places, team):
    # "pool" reads "You started round N", true of the starter alone
    rnd = _start_held(build, "sara")
    with world("sara") as ctx:
        commands_rounds.give_back_part(ctx, rnd.id, PartGiveBack(check_code="USR-001", reason="ليس لي"))
        commands_projects.set_my_state(ctx, True)
    title = places.section.title
    assert sorted(_sections(_work("lead")), key=str) == sorted([(title, 1, 1, "owners", None), (title, 1, 1, "owners", "away")],
                                                          key=str)
    with world("sara") as ctx:
        commands_projects.set_my_state(ctx, False)
    # the twin: the starter, back, reads the pool as hers ("You started round N") and USR-002 as her round's
    assert sorted(_sections(_work("sara")), key=str) == sorted([(title, 1, 1, "assign", "pool"), (title, 1, 1, "queue", "taken")],
                                                          key=str)


def test_a_part_a_person_assigned_to_themself_is_taken_not_assigned(build, world, places, team):
    rnd = build.round(who="lead")
    with world("omar") as ctx:
        commands_rounds.take_part(ctx, rnd.id, PartIn(check_code="USR-001"))
    assert [(r.why, r.how.code) for p in _work("omar").projects for r in p.checks if r.row == "section"] == [("queue", "taken")]


def test_a_block_by_a_note_ends_when_the_check_is_rewritten(build, world, places, team):
    rnd = _start_held(build, "sara")  # a check is recorded on once it is taken
    build.result(rnd.id, "USR-001", "blocked", who="sara", note="الخادم متوقف")
    assert [r.first_code for r in _work("sara").projects[0].checks if r.row == "blocked"] == ["USR-001"]
    with world("owner") as ctx:  # a new text: the block was on the old one, and the check waits for its holder again
        workflows_checks.update_check(ctx, "USR-001", CheckUpdate(element="نص جديد", change_reason="wording"))
    work = _work("sara").projects[0]
    assert [r for r in work.checks if r.row == "blocked"] == []
    assert [(r.left, r.total) for r in work.checks if r.row == "section"] == [(2, 2)]


def test_my_tasks_reads_the_unclear_checks_with_why_and_how(build, places, team, devs):
    code = build.check(places.branch.id, "غامض", action="افعل", expected="يحدث", who="dev_a").code
    rnd = build.round(who="omar")
    build.result(rnd.id, code, "unclear", who="omar", note="أين الزر؟")

    def unclear(key):
        return [(r.code, r.question, r.why, r.how and r.how.code) for p in _work(key).projects for r in p.checks
                if r.row == "unclear"]

    assert unclear("dev_a") == [(code, "أين الزر؟", "queue", "wrote")]
    assert unclear("omar") == [(code, "أين الزر؟", "queue", "starter")]
    assert unclear("lead") == [(code, "أين الزر؟", "owners", None)]
    assert unclear("sara") == []


def test_a_round_an_agent_started_is_its_owners_in_my_tasks(build, places, team):
    # an agent with the tester role starts the round: the checks tab reads such a
    # round as its owner's, as the "unclear" rows do. Mutation: in `my_tasks`, read the starter as `Person.id` in place
    # of `func.coalesce(Person.owner_id, Person.id)`; the first assert fails.
    agent = build.agent("owner", "tester")
    build.round(who=agent)
    api_title = places.section.title
    assert _sections(_work("owner")) == [(api_title, 2, 2, "assign", "pool")]  # its owner starts it, in effect
    assert _sections(_work("lead")) == []  # the starter is here: the ball is theirs by name, not the owners'


# Mutation: in `ball.fix_taker`, return None; the first two asserts fail.
def test_my_tasks_says_which_agent_took_a_ticket(build, world, places, team, devs):
    by_agent, by_dev = _bug(build, places), _bug(build, places)
    _agent_starts(build, by_agent)  # the owner's agent: the fix sits in the owner's queue
    build.act(by_dev, "start_fix", who="dev_a")
    assert [(r.code, r.how.code, r.taken_by) for p in _work("owner").projects for r in p.tickets] == [
        (by_agent, "taken", "المطوّر")]  # the agent's own name, with no owner tail
    with world("owner") as ctx:
        assert commands_tickets.ticket_page(ctx, by_agent).taken_by == "المطوّر"
    # the twin: a ticket its holder took themself
    assert [(r.code, r.how.code, r.taken_by) for p in _work("dev_a").projects for r in p.tickets] == [
        (by_dev, "taken", None)]
    with world("dev_a") as ctx:
        assert commands_tickets.ticket_page(ctx, by_dev).taken_by is None


# Mutation: in `ball._works`, drop `person.retired_at is None`; the first assert (My tasks) and the second (the page)
# fail, and `test_stalls.py::test_a_retired_agent_stalls_nothing` with them.
def test_a_retired_agents_ticket_is_no_longer_its_work(build, world, places, team, devs):
    code = _bug(build, places)
    _agent_starts(build, code)
    commands_projects.retire_agent(proven("owner"), _id(world, "developer"))
    assert [(r.code, r.taken_by) for p in _work("owner").projects for r in p.tickets] == [(code, None)]
    with world("owner") as ctx:
        assert commands_tickets.ticket_page(ctx, code).taken_by is None


# Mutation: in `timeline.tickets_last_acts`, group by the ticket alone; the row's moment becomes the owner's comment.
# In `ball.agent_at_work`, drop `if e.done_by == taker`; the page's does. (Dropping `done_by.in_(…)` alone stays green:
# the grouping by `done_by` keeps the owner's act apart.)
def test_the_agents_mark_carries_its_last_act_on_the_ticket(build, world, places, team, devs):
    code = _bug(build, places)
    _agent_starts(build, code)
    build.act(code, "comment", who="owner", body="أي جديد؟")  # the owner's act is not the agent's

    def acted_at(kind):
        with world("owner") as ctx:
            page = commands_tickets.ticket_page(ctx, code)
        mine = [e.created_at for e in page.events if e.done_by_key == "developer" and e.event_type == kind]
        return page.taken_by_acted_at, mine[-1]

    shown, started = acted_at("start_fix")
    assert shown == started
    (row,) = [r for p in _work("owner").projects for r in p.tickets]
    assert row.taken_by_acted_at == started
    build.act(code, "comment", who="developer", body="أعمل عليها")
    shown, commented = acted_at("comment")
    assert shown == commented > started
    # the twin: a ticket its holder took themself carries no mark and no moment
    by_dev = _bug(build, places)
    build.act(by_dev, "start_fix", who="dev_a")
    assert [(r.taken_by, r.taken_by_acted_at) for p in _work("dev_a").projects for r in p.tickets] == [(None, None)]


# Mutation: in `ball.fix_taker`, keep "new" and "in_progress" alone; both asserts fail.
def test_my_tasks_says_which_agent_worked_on_a_reopened_ticket(build, world, places, team, devs):
    code = _bug(build, places)
    _agent_starts(build, code)  # the owner's agent fixes it; the tester finds it still broken
    build.mark_ready(code)
    build.act(code, "not_fixed", who="sara", build="2.4.1", body="ما زال يسقط")
    assert [(r.code, r.status, r.how.code, r.taken_by) for p in _work("owner").projects for r in p.tickets] == [
        (code, "reopened", "back", "المطوّر")]
    with world("owner") as ctx:
        assert commands_tickets.ticket_page(ctx, code).taken_by == "المطوّر"


# Mutation: in `my_tasks._checks`, drop `taken_by` from the group's key; the section's two rows become one.
def test_my_tasks_says_which_agent_took_a_rounds_part(build, world, places, team, sara_agent):
    rnd = build.round(who="lead")  # an owner with no tester role: the round waits in its pool
    with world(sara_agent) as ctx:
        commands_rounds.take_part(ctx, rnd.id, PartIn(node_id=places.branch.id))
    with world("sara") as ctx:  # the twin: the check she took herself
        commands_rounds.take_part(ctx, rnd.id, PartIn(check_code="USR-001"))
    rows = [(r.next_code, r.how.code, r.taken_by) for p in _work("sara").projects for r in p.checks if r.row == "section"]
    assert sorted(rows, key=lambda row: row[0]) == [("USR-001", "taken", None), ("USR-002", "taken", "Claude")]


# Mutation: in `state._acted`, leave `done_by_last_act_at` as it was; the take's moment is older than the result.
def test_the_agents_mark_on_a_section_carries_its_newest_result(build, world, places, team, sara_agent):
    build.check(places.branch.id, "ثالث")  # the section's row stays once the agent's result finishes USR-002
    rnd = build.round(who="lead")
    with world(sara_agent) as ctx:
        commands_rounds.take_part(ctx, rnd.id, PartIn(node_id=places.branch.id))
    with world("sara") as ctx:  # the twin: the check she took herself
        commands_rounds.take_part(ctx, rnd.id, PartIn(check_code="USR-001"))
    build.result(rnd.id, "USR-002", who=sara_agent)
    with world("sara") as ctx:
        taken = ctx.session.scalar(select(func.max(RoundPart.at)).where(
            RoundPart.round_id == rnd.id, RoundPart.done_by == _id(world, sara_agent)))
        tested = ctx.session.scalar(select(Result.tested_at).where(Result.round_id == rnd.id))
    rows = {r.next_code: (r.taken_by, r.taken_by_acted_at) for p in _work("sara").projects for r in p.checks
            if r.row == "section"}
    assert rows["USR-001"] == (None, None)
    (agents,) = [row for code, row in rows.items() if code != "USR-001"]
    assert agents == ("Claude", tested) and tested > taken


def test_the_agents_time_is_its_newest_take(build, world, places, team, sara_agent):
    # Two one-check takes are one balance, kept by the first; My tasks' time is the newest take
    # (`round_progress.acted_at`). Mutation: `my_tasks._groups` reads `RoundPart.at` again; the first take's time shows.
    rnd = build.round(who="lead")
    for code in ("USR-001", "USR-002"):
        with world(sara_agent) as ctx:
            commands_rounds.take_part(ctx, rnd.id, PartIn(check_code=code))
    with world("sara") as ctx:
        taken = ctx.session.scalar(select(func.max(RoundPart.at)).where(
            RoundPart.round_id == rnd.id, RoundPart.done_by == _id(world, sara_agent)))
    rows = [(r.taken_by, r.taken_by_acted_at) for p in _work("sara").projects for r in p.checks if r.row == "section"]
    assert rows == [("Claude", taken)]


# Mutation: in `my_tasks._checks`, drop `done_by_retired is None`; the section's row says "Claude" again.
def test_a_retired_agents_part_is_no_longer_its_work(build, world, places, team, sara_agent):
    rnd = build.round(who="lead")
    with world(sara_agent) as ctx:
        commands_rounds.take_part(ctx, rnd.id, PartIn(node_id=places.branch.id))
    commands_projects.retire_agent(proven("sara"), _id(world, sara_agent))
    rows = [(r.next_code, r.taken_by) for p in _work("sara").projects for r in p.checks if r.row == "section"]
    assert rows == [("USR-002", None)]


def _list(world, key, scope="all", status="open"):
    with world(key) as ctx:
        return commands_tickets.ticket_list(ctx, commands_tickets.TicketFilters(status=status, scope=scope))


def test_the_pool_scope_is_the_triage_queue(build, world, places, team, devs):
    pooled, held, away = _bug(build, places), _bug(build, places), _bug(build, places)
    build.act(held, "start_fix", who="dev_a")
    build.act(away, "start_fix", who="dev_b")
    with world("dev_b") as ctx:
        commands_projects.set_my_state(ctx, True)
    listed = _list(world, "dev_a", "pool")
    assert [r.code for r in listed.rows] == [pooled, away]
    assert listed.scope_counts.pool == 2 and listed.kind_counts["bug"].open == 2


def test_the_mine_scope_is_my_tasks_tickets(build, world, places, team, devs):
    taken, other, retest = _bug(build, places), _bug(build, places), _ready(build, places)
    build.act(taken, "start_fix", who="dev_a")
    assert [r.code for r in _list(world, "dev_a", "mine").rows] == [taken]
    sara = _list(world, "sara", "mine")
    assert set(r.code for r in sara.rows) == {other, retest}  # her pool's new ticket, and her retest
    assert sara.scope_counts.mine == 2 and sara.kind_counts["bug"].open == 2  # the kinds' tabs count the scope


def test_held_by_names_the_holder_you_away_or_the_pool(build, world, places, team, devs):
    pooled, held = _bug(build, places), _bug(build, places)
    build.act(held, "start_fix", who="dev_a")
    rows = {r.code: r.held_by for r in _list(world, "dev_a").rows}
    assert rows[held] == HeldBy(name=_name(world, "dev_a"), you=True, away=False)
    assert rows[pooled] == HeldBy(pool_of=_name(world, "sara"))
    with world("dev_a") as ctx:
        commands_projects.set_my_state(ctx, True)
    assert {r.code: r.held_by for r in _list(world, "sara").rows}[held].away is True


def test_the_ticket_page_says_who_holds_it(build, world, places, team, devs):
    pooled, held = _bug(build, places), _bug(build, places)
    build.act(held, "start_fix", who="dev_a")
    with world("dev_b") as ctx:
        page = commands_tickets.ticket_page(ctx, held)
        pool = commands_tickets.ticket_page(ctx, pooled)
    assert page.held_by == HeldBy(name=_name(world, "dev_a"))
    assert pool.held_by == HeldBy(pool_of=_name(world, "sara"))


def test_a_retests_holder_is_its_tester(build, world, places, team, devs):
    code = _ready(build, places)
    (row,) = [r for r in _list(world, "dev_a").rows if r.code == code]
    assert row.held_by == HeldBy(name=_name(world, "sara"))


def test_a_closed_ticket_has_no_holder(build, world, places, team, devs):
    code = _bug(build, places)
    build.act(code, "close", who="owner", close_reason="by_design", body="سلوك مقصود")
    (row,) = [r for r in _list(world, "sara", status="all").rows if r.code == code]
    assert row.held_by is None


def test_an_act_of_work_makes_an_away_person_available_and_a_comment_does_not(build, world, places, team, devs):
    code = _bug(build, places)
    build.act(code, "start_fix", who="dev_a")
    with world("dev_a") as ctx:
        commands_projects.set_my_state(ctx, True)
    build.act(code, "comment", who="dev_a", body="سأعود")
    assert _state(world, "dev_a") is not None  # still away
    build.act(code, "ready_for_retest", who="dev_a", commit_ref="abc")
    assert _state(world, "dev_a") is None


def test_recording_a_result_while_away_makes_the_tester_available(build, world, places, team):
    rnd = build.round(who="sara")
    with world("sara") as ctx:
        commands_projects.set_my_state(ctx, True)
    build.result(rnd.id, "USR-001", who="sara")
    assert _state(world, "sara") is None


def test_the_members_page_says_what_each_member_holds(build, world, places, team, devs):
    code = _bug(build, places)
    build.act(code, "start_fix", who="dev_a")
    _start_held(build, "sara")
    with world("owner") as ctx:
        rows = {m.name: m.holds for m in commands_views.member_list(ctx).members}
    assert rows[_name(world, "dev_a")].tickets == [code]
    assert rows[_name(world, "sara")].checks == 2  # the section fixture's two checks


# Mutation: in `commands/rounds._places`, return `[(node, check)]` for picked codes too; this test fails.
def test_taking_picked_checks_takes_them_alone(build, world, places, team):
    rnd = build.round(who="sara")
    with world("omar") as ctx:
        commands_rounds.take_part(ctx, rnd.id, PartIn(check_codes=["USR-001"]))
        (section_row, *_) = commands_rounds.round_sections(ctx, rnd.id).rows
        pool, mine = (commands_rounds.section_checks(ctx, rnd.id, section_row.node.id, held) for held in ("pool", "mine"))
        assert [c.code for c in pool] == ["USR-002"] and [c.code for c in mine] == ["USR-001"]
    assert [h.count for h in section_row.holders] == [1, 1]  # Omar 1, the pool 1


def test_picked_checks_are_given_back_only_when_all_are_yours(build, world, places, team):
    rnd = _start_held(build, "sara")
    with world("sara") as ctx:
        commands_rounds.assign_part(ctx, rnd.id, PartAssign(check_codes=["USR-002"], person_id=_id(world, "omar")))
    # USR-002 is Omar's and goes first; USR-001 is Sara's and is refused after it, which must undo the first
    with pytest.raises(DomainError) as refused:
        with world("omar") as ctx:
            commands_rounds.give_back_part(ctx, rnd.id, PartGiveBack(check_codes=["USR-002", "USR-001"], reason="x"))
    assert refused.value.code == "PART_NOT_YOURS"
    with world("sara") as ctx:
        held = {h.person_id: h.count for h in commands_rounds.round_sections(ctx, rnd.id).holders}
    assert held == {_id(world, "sara"): 1, _id(world, "omar"): 1}  # nothing was given back
    with world("omar") as ctx:  # the twin: every picked check is his
        commands_rounds.give_back_part(ctx, rnd.id, PartGiveBack(check_codes=["USR-002"], reason="x"))
        assert commands_rounds.round_sections(ctx, rnd.id).holders[-1].person_id is None


def test_a_request_that_names_two_kinds_of_place_is_refused(build, world, places, team):
    rnd = build.round(who="sara")
    with world("sara") as ctx:
        with pytest.raises(DomainError) as refused:
            commands_rounds.give_back_part(ctx, rnd.id, PartGiveBack(
                node_id=places.section.id, check_codes=["USR-001"], reason="x"))
    assert refused.value.code == "PART_NOT_IN_ROUND"


def test_the_sections_count_every_check_and_leave_out_the_finished(build, world, places, team):
    rnd = _start_held(build, "sara")
    build.result(rnd.id, "USR-001", who="sara")
    with world("sara") as ctx:
        commands_rounds.give_back_part(ctx, rnd.id, PartGiveBack(check_code="USR-002", reason="x"))
        rows = commands_rounds.round_sections(ctx, rnd.id).rows
        assert [(r.checks, r.left, r.mine, r.pool) for r in rows] == [
            (2, 1, 0, 1), (1, 1, 0, 1)]  # the section, then its branch: USR-001 has its result
        assert [c.code for c in commands_rounds.section_checks(ctx, rnd.id, rows[0].node.id, "pool")] == ["USR-002"]
    assert [h.count for h in rows[0].holders] == [1, 1]  # the finished check is still Sara's, and counted


# Mutations: in `rounds._section_sums`, `row["pool"] += total` in place of `waiting`; the first assert fails.
# `CheckState.finished.is_not(True)` deleted from `rounds.section_checks`; the second fails.
def test_a_finished_check_in_the_pool_is_left_out_of_its_count_and_its_list(build, world, places, team):
    rnd = build.round(who="sara")
    build.result(rnd.id, "USR-001", who="sara")  # recorded while in the pool: it stays there, finished
    with world("sara") as ctx:
        rows = commands_rounds.round_sections(ctx, rnd.id).rows
        assert [(r.checks, r.left, r.pool) for r in rows] == [(2, 1, 1), (1, 1, 1)]
        assert [c.code for c in commands_rounds.section_checks(ctx, rnd.id, rows[0].node.id, "pool")] == ["USR-002"]


# Mutation: `Node.path.like(node.path + "%")` deleted from `rounds.section_checks`; this test fails.
def test_a_sections_checks_are_its_own_alone(build, world, places, team):
    other = build.section("المبيعات", "SAL")
    build.check(other.id)
    rnd = build.round(who="sara")
    with world("sara") as ctx:
        listed = commands_rounds.section_checks(ctx, rnd.id, places.section.id, "pool")
    assert [c.code for c in listed] == ["USR-001", "USR-002"]


# Mutation: `RoundProgress.round_id == rnd.id` deleted from `rounds.round_sections`; this test fails.
def test_the_sections_count_their_own_round_alone(build, world, places, team):
    first = build.round(who="sara")
    build.close(first.id, who="sara")
    rnd = build.round(who="sara")
    with world("sara") as ctx:
        rows = commands_rounds.round_sections(ctx, rnd.id).rows
    assert [(r.checks, r.left, r.pool) for r in rows] == [(2, 2, 2), (1, 1, 1)]


def test_the_sections_list_the_section_then_its_branch_with_the_branch_title(build, world, places, team):
    rnd = _start_held(build, "sara")
    with world("sara") as ctx:
        page = commands_rounds.round_sections(ctx, rnd.id)
        assert [c.branch for c in commands_rounds.section_checks(ctx, rnd.id, page.rows[0].node.id, "mine")] == [
            places.section.title, places.branch.title]
    assert [(r.node.title, r.depth) for r in page.rows] == [(places.section.title, 0), (places.branch.title, 1)]


def test_the_sections_page_names_its_starter_and_what_may_be_done(build, world, places, team):
    rnd = _start_held(build, "sara")
    with world("sara") as ctx:
        page = commands_rounds.round_sections(ctx, rnd.id)
    assert page.started_by_id == _id(world, "sara") and {"assign_part", "close_round"} <= set(page.allowed_actions)


def test_a_sections_checks_are_read_only_in_its_project(build, world, places, team):
    other_project = build.project("beta", "Beta").section("المبيعات", "SAL").id
    rnd = build.round(who="sara")
    with world("sara") as ctx:
        with pytest.raises(DomainError) as foreign:
            commands_rounds.section_checks(ctx, rnd.id, other_project, "pool")
    assert foreign.value.code == "NODE_NOT_FOUND"


def test_a_sections_checks_are_read_only_in_its_round(build, world, places, team):
    rnd = build.round(who="sara")
    with world("sara") as ctx:
        workflows_rounds.close_round(ctx, rnd.id)
        with pytest.raises(DomainError) as closed:
            commands_rounds.section_checks(ctx, rnd.id, places.section.id, "pool")
    assert closed.value.code == "ROUND_NONE_RUNNING"


def test_the_sections_of_a_closed_round_are_refused(build, world, places, team):
    rnd = build.round(who="sara")
    with world("sara") as ctx:
        workflows_rounds.close_round(ctx, rnd.id)
        with pytest.raises(DomainError) as refused:
            commands_rounds.round_sections(ctx, rnd.id)
    assert refused.value.code == "ROUND_NONE_RUNNING"


def test_the_frames_people_say_who_is_away(world, places, team):
    with world("omar") as ctx:
        commands_projects.set_my_state(ctx, True)
    with world("sara") as ctx:
        away = {p.name: p.away for p in commands_views.bootstrap(ctx).people}
    assert away[_name(world, "omar")] is True and away[_name(world, "sara")] is False


def test_the_check_page_does_not_name_the_checks_of_another_branch(build, world, places, team):
    rnd = build.round(who="sara")
    with world("sara") as ctx:
        commands_rounds.assign_part(ctx, rnd.id, PartAssign(check_codes=["USR-002"], person_id=_id(world, "omar")))
        page = commands_views.check_page(ctx, "USR-001")  # USR-001 sits in the section, USR-002 in its branch
    assert page.held_elsewhere == []


def test_the_check_page_names_whose_queue_holds_the_rest_of_its_branch(build, world, places, team):
    build.check(places.section.id, "ثالث")  # USR-003, beside USR-001 in the section
    rnd = build.round(who="sara")
    with world("sara") as ctx:
        commands_rounds.assign_part(ctx, rnd.id, PartAssign(check_codes=["USR-003"], person_id=_id(world, "omar")))
        page = commands_views.check_page(ctx, "USR-001")
    assert [(h.name, h.codes) for h in page.held_elsewhere] == [(_name(world, "omar"), ["USR-003"])]
    with world("omar") as ctx:
        commands_projects.set_my_state(ctx, True)
    with world("sara") as ctx:  # the twin: an away colleague's check is open to her, so it is not "elsewhere"
        assert commands_views.check_page(ctx, "USR-001").held_elsewhere == []


# ── the bell's pools lines ──

def _bell(world, key):
    return commands_views.my_notifications(proven(key)).notifications


def _lines(world, key, kind):
    return [line.facts.model_dump(exclude_none=True) if line.facts else None for line in _bell(world, key) if line.kind == kind]


def test_assigning_a_branch_tells_its_tester_once_with_the_count(build, world, places, team):
    rnd = build.round(who="sara")
    with world("sara") as ctx:
        commands_rounds.assign_part(ctx, rnd.id, PartAssign(node_id=places.branch.id, person_id=_id(world, "omar")))
    (line,) = [l for l in _bell(world, "omar") if l.kind == "parts_assigned"]
    assert line.facts.model_dump(exclude_none=True) == {"checks": 1, "place": places.branch.title, "round": rnd.number,
                                                        "round_id": rnd.id, "node_id": places.branch.id}
    assert not [l for l in _bell(world, "sara") if l.kind == "parts_assigned"]  # no line of one's own act


def test_assigning_a_part_to_oneself_tells_no_one(build, world, places, team):
    rnd = build.round(who="sara")
    with world("sara") as ctx:
        commands_rounds.assign_part(ctx, rnd.id, PartAssign(node_id=places.branch.id, person_id=ctx.person.id))
    assert _lines(world, "sara", "parts_assigned") == []


def test_picked_checks_assigned_tell_their_tester_once_with_the_count_of_the_codes(build, world, places, team):
    rnd = build.round(who="sara")
    with world("sara") as ctx:
        commands_rounds.assign_part(ctx, rnd.id, PartAssign(check_codes=["USR-001", "USR-002"], person_id=_id(world, "omar")))
    assert _lines(world, "omar", "parts_assigned") == [{"checks": 2, "place": places.section.title, "round": rnd.number,
                                                        "round_id": rnd.id, "node_id": places.section.id}]


# Mutation: in `checks.get_checks`, take the codes as typed, without trimming and upper-casing them; the second
# spelling is another check, refused, and the first assert fails.
def test_two_spellings_of_one_check_in_a_pick_make_one_part_and_a_count_of_one(build, world, places, team):
    rnd = build.round(who="sara")
    with world("sara") as ctx:
        commands_rounds.assign_part(
            ctx, rnd.id, PartAssign(check_codes=["USR-001", " usr-001", "USR-002"], person_id=_id(world, "omar")))
    with across_projects() as session:
        written = session.scalar(select(func.count()).select_from(RoundPart).where(
            RoundPart.round_id == rnd.id, RoundPart.act == "assign"))
    assert written == 2
    assert _lines(world, "omar", "parts_assigned") == [{"checks": 2, "place": places.section.title, "round": rnd.number,
                                                        "round_id": rnd.id, "node_id": places.section.id}]


# Mutation: in `parts._checks_held`, refuse a pick only when none of its checks is counted (`not counts`); the pick
# with USR-001, which this round leaves out, is accepted and this fails.
def test_a_pick_with_a_check_the_round_does_not_count_is_refused_and_nothing_is_written(build, world, places, team):
    rnd = build.round(scope=RoundScopeIn(kind="list", check_codes=["USR-002"]), who="sara")
    with world("sara") as ctx:
        refusal = refused(commands_rounds.assign_part, ctx, rnd.id,
                          PartAssign(check_codes=["USR-001", "USR-002"], person_id=_id(world, "omar")))
    assert refusal.code == "PART_NOT_IN_ROUND"
    with across_projects() as session:
        assert session.scalar(select(func.count()).select_from(RoundPart).where(RoundPart.round_id == rnd.id)) == 0


def test_a_pick_names_a_check_of_another_project_and_nothing_is_written(build, world, places, team):
    build.project("other-project").section("قسم", "OTH", checks=("فحص",))  # OTH-001
    rnd = build.round(who="sara")
    with world("sara") as ctx:
        refusal = refused(commands_rounds.assign_part, ctx, rnd.id,
                          PartAssign(check_codes=["USR-001", "OTH-001"], person_id=_id(world, "omar")))
    assert (refusal.code, refusal.params["code"]) == ("CHECK_NOT_FOUND", "OTH-001")
    with across_projects() as session:
        assert session.scalar(select(func.count()).select_from(RoundPart).where(RoundPart.round_id == rnd.id)) == 0


def test_an_agent_takes_picked_checks_as_its_owners_work_in_one_class(build, world, places, team, sara_agent):
    rnd = build.round(who="lead")
    with world(sara_agent) as ctx:
        commands_rounds.take_part(ctx, rnd.id, PartIn(check_codes=["USR-001", "USR-002"]))
    with across_projects() as session:
        rows = session.execute(select(RoundPart.id, RoundPart.holder_id, RoundPart.done_by, RoundPart.kept_part_id).where(
            RoundPart.round_id == rnd.id, RoundPart.act == "take").order_by(RoundPart.id)).all()
    sara, agent = _id(world, "sara"), _id(world, sara_agent)
    assert [(row.holder_id, row.done_by) for row in rows] == [(sara, agent)] * 2
    assert [row.kept_part_id for row in rows] == [None, rows[0].id]  # a class is its first part's: one balance
    assert _holds(world, "sara").checks == 2


def test_the_whole_round_assigned_is_named_by_its_number(build, world, places, team):
    rnd = build.round(who="sara")
    with world("sara") as ctx:
        commands_rounds.assign_part(ctx, rnd.id, PartAssign(person_id=_id(world, "omar")))
    assert _lines(world, "omar", "parts_assigned") == [{"checks": 2, "place": f"#{rnd.number}", "round": rnd.number,
                                                        "round_id": rnd.id}]


def test_a_check_assigned_alone_names_its_branch(build, world, places, team):
    rnd = build.round(who="sara")
    with world("sara") as ctx:
        commands_rounds.assign_part(ctx, rnd.id, PartAssign(check_code="USR-001", person_id=_id(world, "omar")))
    assert _lines(world, "omar", "parts_assigned") == [{"checks": 1, "place": "USR-001", "round": rnd.number,
                                                        "round_id": rnd.id, "node_id": places.section.id}]


@pytest.fixture
def sara_agent(build, team):
    """An agent of Sara's, who holds the tester role alone, and holds the tester role too: a round it starts is Sara's."""
    return build.agent("sara", "tester")


def test_the_owner_of_an_agent_that_started_a_round_assigns_its_parts(build, world, places, team, sara_agent):
    rnd = build.round(who=sara_agent)
    with world("omar") as ctx:  # the twin: a tester who started nothing
        with pytest.raises(DomainError) as not_assign:
            commands_rounds.assign_part(ctx, rnd.id, PartAssign(person_id=ctx.person.id))
    assert not_assign.value.code == "PERMISSION_DENIED_RELATION"
    with world("sara") as ctx:
        commands_rounds.assign_part(ctx, rnd.id, PartAssign(person_id=_id(world, "omar")))


def test_the_owner_of_an_agent_that_started_a_round_closes_it(build, world, places, team, sara_agent):
    rnd = build.round(who=sara_agent)
    with world("omar") as ctx:  # the twin: a tester who started nothing
        with pytest.raises(DomainError) as not_close:
            workflows_rounds.close_round(ctx, rnd.id)
    assert not_close.value.code == "PERMISSION_DENIED_RELATION"
    with world("sara") as ctx:
        assert workflows_rounds.close_round(ctx, rnd.id).status == "closed"


# Mutation: in `parts.round_relations`, keep `rnd.started_by == person.id` alone; the assert fails.
def test_a_round_an_agent_started_offers_its_owner_what_its_starter_may_do(build, world, places, team, sara_agent):
    build.round(who=sara_agent)
    with world("sara") as ctx:
        assert commands_rounds.round_list(ctx).rounds[0].allowed_actions == ["assign_part", "add_round_language",
                                                                      "set_round_release", "update_round", "close_round"]


# Mutation: in `parts.starter_has_check_held_by`, compare `Round.started_by == done_by.id` alone; the owner's `set_member_away` fails.
def test_the_owner_of_an_agent_that_started_a_round_sets_away_a_tester_who_holds_its_check(build, world, places, team,
                                                                                          sara_agent):
    rnd = build.round(who=sara_agent)
    with world("omar") as ctx:
        commands_rounds.take_part(ctx, rnd.id, PartIn(check_code="USR-001"))
    with world("sara") as ctx:
        workflows_members.set_member_away(ctx, _id(world, "omar"))
    assert _state(world, "omar") is not None


# Mutation: in `parts.parts_given_back`, tell `rnd.started_by` again; the first assert fails.
def test_a_check_given_back_in_an_agents_round_tells_its_owner(build, world, places, team, sara_agent):
    rnd = build.round(who=sara_agent)
    with world("omar") as ctx:
        commands_rounds.take_part(ctx, rnd.id, PartIn(check_code="USR-001"))
        commands_rounds.give_back_part(ctx, rnd.id, PartGiveBack(check_code="USR-001", reason="لا أعرفها"))
    assert _lines(world, "sara", "parts_given_back") == [{"checks": 1, "round": rnd.number, "round_id": rnd.id,
                                                          "reason": "لا أعرفها"}]
    with outside_projects() as session:  # an agent has no bell: a line for its id is a line no one reads
        assert session.scalar(select(func.count()).select_from(Notification).where(
            Notification.person_id == _id(world, sara_agent))) == 0


def test_giving_back_checks_tells_the_rounds_starter_with_the_reason(build, world, places, team):
    rnd = _start_held(build, "sara")
    with world("sara") as ctx:
        commands_rounds.assign_part(ctx, rnd.id, PartAssign(node_id=places.branch.id, person_id=_id(world, "omar")))
    with world("omar") as ctx:
        commands_rounds.give_back_part(ctx, rnd.id, PartGiveBack(node_id=places.branch.id, reason="لا أعرفها"))
    assert _lines(world, "sara", "parts_given_back") == [{"checks": 1, "round": rnd.number, "round_id": rnd.id,
                                                          "reason": "لا أعرفها"}]
    with world("sara") as ctx:  # the starter gives back to no one
        commands_rounds.give_back_part(ctx, rnd.id, PartGiveBack(check_code="USR-001", reason="x"))
    assert len(_lines(world, "sara", "parts_given_back")) == 1


def test_taking_from_an_away_tester_tells_them_once_for_the_whole_request(build, world, places, team):
    rnd = _start_held(build, "sara")
    with world("sara") as ctx:
        commands_projects.set_my_state(ctx, True)
    with world("omar") as ctx:
        commands_rounds.take_part(ctx, rnd.id, PartIn(check_codes=["USR-001", "USR-002"]))
    assert _lines(world, "sara", "taken_while_away") == [
        {"checks": 2, "place": places.section.title, "round": rnd.number, "round_id": rnd.id,
         "node_id": places.section.id}]


def test_taking_from_the_pool_tells_no_one(build, world, places, team):
    rnd = build.round(who="lead")
    with world("omar") as ctx:
        commands_rounds.take_part(ctx, rnd.id, PartIn(check_code="USR-001"))
    assert _lines(world, "lead", "taken_while_away") == []


def test_giving_back_a_ticket_tells_its_pools_owner_with_the_reason(build, world, places, team, devs):
    code = _bug(build, places)
    build.act(code, "start_fix", who="dev_a")
    build.act(code, "give_back", who="dev_a", body="ليس من اختصاصي")
    (line,) = [l for l in _bell(world, "sara") if l.kind == "ticket_given_back"]
    assert line.facts.model_dump(exclude_none=True) == {"code": code, "reason": "ليس من اختصاصي"}


def test_assigning_a_ticket_tells_its_assignee_what_was_assigned(build, world, places, team, devs):
    fix = _bug(build, places)
    build.act(fix, "assign", who="sara", assignee_id=_id(world, "dev_a"))
    retest = _ready(build, places)
    build.act(retest, "assign", who="lead", assignee_id=_id(world, "omar"))
    assert _lines(world, "dev_a", "ticket_assigned") == [{"code": fix, "what": "fix"}]
    assert _lines(world, "omar", "ticket_assigned") == [{"code": retest, "what": "retest"}]
    assert _lines(world, "sara", "ticket_assigned") == []  # Sara assigned: no line of one's own act


def test_taking_from_an_away_queue_tells_its_holder(build, world, places, team, devs):
    code = _bug(build, places)
    build.act(code, "start_fix", who="dev_a")
    with world("dev_a") as ctx:
        commands_projects.set_my_state(ctx, True)
    build.act(code, "take", who="dev_b")
    assert [l.facts.code for l in _bell(world, "dev_a") if l.kind == "taken_while_away"] == [code]


def test_taking_a_ticket_from_the_pool_tells_no_one(build, world, places, team, devs):
    code = _bug(build, places)
    build.act(code, "start_fix", who="dev_a")
    build.act(code, "give_back", who="dev_a", body="x")
    build.act(code, "take", who="dev_b")
    assert _lines(world, "dev_a", "taken_while_away") == []


def test_not_fixed_tells_the_developer_it_is_back(build, world, places, team, devs):
    code = _ready(build, places)
    build.act(code, "not_fixed", who="sara", build="2.4.1", body="ما زال")
    assert [l.facts.why for l in _bell(world, "dev_a") if l.kind == "ticket_back"] == ["not_fixed"]


def test_a_reopened_ticket_is_back_with_the_developer_who_marked_it_ready(build, world, places, team, devs):
    code = _ready(build, places)
    build.act(code, "fixed", who="sara", build="2.4.1")
    build.act(code, "reopen", who="lead", body="عاد")
    assert _lines(world, "dev_a", "ticket_back") == [{"code": code, "why": "reopened"}]


def test_a_long_reason_is_cut_to_fit(build, world, places, team, devs):
    code = _bug(build, places)
    build.act(code, "start_fix", who="dev_a")
    build.act(code, "give_back", who="dev_a", body="س" * 400)
    (line,) = [l for l in _bell(world, "sara") if l.kind == "ticket_given_back"]
    facts = line.facts.model_dump(exclude_none=True)  # the same keys and values the column keeps, so the same length
    assert len(json.dumps(facts, ensure_ascii=False)) <= 300 and facts["reason"].endswith("…")


def test_a_ticket_an_agent_opens_for_its_owner_tells_the_owner_and_a_persons_own_tells_no_one(build, world, places, team):
    _bug(build, places)
    assert _lines(world, "sara", "ticket_in_your_pool") == []
    opened = build.ticket(title="x", node=places.section.id, steps="1. x", who="developer")
    assert _lines(world, "owner", "ticket_in_your_pool") == [{"code": opened}]


def test_setting_a_member_away_tells_them_once(world, places, team, devs):
    for _ in range(2):
        with world("lead") as ctx:
            workflows_members.set_member_away(ctx, _id(world, "dev_a"))
    assert _lines(world, "dev_a", "set_away") == [None]


def test_an_owner_who_sets_themself_away_is_not_told(world, places, team):
    # Mutation: `availability.set_away` drops `member.id != done_by.id`; the owner is told and this goes red.
    with world("lead") as ctx:
        workflows_members.set_member_away(ctx, _id(world, "lead"))
    assert _lines(world, "lead", "set_away") == []


def test_a_leavers_work_coming_back_tells_the_pools_owners_and_the_owners(build, world, places, team, devs):
    code = _bug(build, places)
    build.act(code, "start_fix", who="dev_a")
    _remove(world, "dev_a")
    fact = {"why": "left", "checks": 0, "tickets": 1}
    assert _lines(world, "sara", "work_returned") == [fact]  # the ticket pool's owner
    assert _lines(world, "lead", "work_returned") == [fact]  # an owner
    assert _lines(world, "omar", "work_returned") == []  # a tester with no pool of it
    assert _lines(world, "dev_a", "work_returned") == []  # never the member


def test_a_tester_who_loses_the_role_tells_the_starter_of_the_round_that_got_the_checks(build, world, places, team):
    rnd = build.round(who="sara")
    with world("sara") as ctx:
        commands_rounds.assign_part(ctx, rnd.id, PartAssign(node_id=places.branch.id, person_id=_id(world, "omar")))
    _set_roles(world, "omar", ["developer"])
    assert _lines(world, "sara", "work_returned") == [{"why": "lost_role", "checks": 1, "tickets": 0}]


def test_an_owner_who_loses_the_tester_role_is_not_told_of_their_own_work(build, world, places, team):
    # The member is told only when they are an owner too. Mutation: `memberships.work_returned` keeps the member among
    # the people told; this goes red.
    build.person("lead_tester", "owner", "tester")
    rnd = build.round(who="sara")
    with world("sara") as ctx:
        commands_rounds.assign_part(ctx, rnd.id, PartAssign(node_id=places.branch.id, person_id=_id(world, "lead_tester")))
    with world("lead_tester") as ctx:
        workflows_members.change_roles(ctx, ctx.person.id, RolesIn(roles=["owner"]))
    assert _lines(world, "sara", "work_returned") == [{"why": "lost_role", "checks": 1, "tickets": 0}]
    assert _lines(world, "lead_tester", "work_returned") == []


def test_a_member_who_holds_no_work_leaves_and_no_one_is_told(world, places, team, devs):
    # Mutation: `memberships.work_returned` drops its return when nothing came back; the owners are told and this goes
    # red.
    _remove(world, "dev_a")
    assert _lines(world, "lead", "work_returned") == []
    assert _lines(world, "owner", "work_returned") == []


def test_a_member_whose_roles_change_without_a_loss_tells_no_one(world, places, team, devs):
    _set_roles(world, "dev_a", ["developer", "tester"])
    assert _lines(world, "sara", "work_returned") == []


# ── the lanes of My tasks ──


def test_a_tester_who_loses_the_developer_role_alone_keeps_their_checks(build, world, places, team):
    # Only the tester role holds a round's checks. Mutation: `parts.give_back_all_parts` gives back for any lost
    # role; the checks come back to the starter's pool and this goes red.
    build.person("both", "tester", "developer")
    rnd = build.round(who="sara")
    with world("sara") as ctx:
        commands_rounds.assign_part(ctx, rnd.id, PartAssign(node_id=places.branch.id, person_id=_id(world, "both")))
    _set_roles(world, "both", ["tester"])
    assert _lines(world, "sara", "work_returned") == []


def _lanes(key):
    """Return {(kind of row, why, lane)} for everything in the person's My tasks, in the test project."""
    work = _work(key).projects[0]
    return ({(r.row, r.why, r.lane) for r in work.checks} | {("ticket", t.why, t.lane) for t in work.tickets}
            | {("retest", r.why, r.lane) for r in work.retests})


def test_each_row_names_its_lane(build, world, places, team, devs):
    build.check(places.branch.id, "ثالث")  # USR-003: Sara holds USR-001, Omar the branch's two
    rnd = _start_held(build, "sara")
    with world("sara") as ctx:
        commands_rounds.assign_part(ctx, rnd.id, PartAssign(node_id=places.branch.id, person_id=_id(world, "omar")))
    assert ("section", "queue", "check") in _lanes("sara") and ("section", "queue", "check") in _lanes("omar")
    with world("omar") as ctx:
        commands_projects.set_my_state(ctx, True)
    assert ("section", "assign", "assign") in _lanes("sara")  # the away holder's checks, to the round's starter
    assert ("section", "owners", "assign") in _lanes("lead")
    with world("omar") as ctx:
        commands_projects.set_my_state(ctx, False)
    build.result(rnd.id, "USR-001", "unclear", who="sara", note="أين الزر؟")
    assert ("unclear", "queue", "answer") in _lanes("sara") and ("unclear", "owners", "answer") in _lanes("lead")
    build.result(rnd.id, "USR-002", "blocked", who="omar", note="الخادم متوقف")
    assert ("blocked", "assign", "assign") in _lanes("sara")
    # tickets: a new one is its pool owner's to assign, one in progress its holder's fix
    fix, asking, given = _bug(build, places), _bug(build, places), _bug(build, places)
    assert ("ticket", "assign", "assign") in _lanes("sara")
    build.act(fix, "start_fix", who="dev_a")
    assert ("ticket", "queue", "fix") in _lanes("dev_a")
    with world("dev_a") as ctx:
        commands_projects.set_my_state(ctx, True)
    assert ("ticket", "assign", "assign") in _lanes("sara")  # an away developer's: the owner's to assign
    with world("dev_a") as ctx:
        commands_projects.set_my_state(ctx, False)
    build.act(asking, "start_fix", who="dev_a")
    build.act(asking, "request_info", who="dev_a", body="أي متصفح؟")
    assert ("ticket", "queue", "answer") in _lanes("sara")  # a question waits for its answer
    build.act(given, "start_fix", who="dev_a")
    build.act(given, "give_back", who="dev_a", body="ليس من اختصاصي")
    assert {t.lane for t in _work("sara").projects[0].tickets if t.given_back} == {"answer"}
    retest, owners_retest = _ready(build, places), _ready(build, places, who="lead")
    work = _work("sara").projects[0]
    assert {t.row for t in work.tickets} == {"ticket"} and {r.row for r in work.retests} == {"retest"}  # the UI narrows by it
    assert ("retest", "queue", "verdict") in _lanes("sara") and ("retest", "owners", "assign") in _lanes("lead")
    assert retest != owners_retest


def test_a_section_carries_its_first_partial_check(build, places, team):
    scenario = build.check(places.section.id, "بيع", check_kind="scenario", check_type="scenario",
                           steps=(StepIn(action="أ", expected="ب"), StepIn(action="ج", expected="د"))).code
    rnd = _start_held(build, "sara")  # a check is recorded on once it is taken
    build.result(rnd.id, "USR-001", "pass", who="sara")
    build.result(rnd.id, scenario, "note", who="sara", severity="minor", note="x", ticket_kind="enhancement",
                 steps=[{"step_no": 1, "result": "note", "severity": "minor", "ticket_kind": "enhancement"}])  # step 2 left
    (row,) = [r for r in _work("sara").projects[0].checks if r.row == "section"]
    assert (row.partial.code, row.partial.steps_recorded, row.partial.steps_total, row.partial.languages_left) == (
        scenario, 1, 2, [])
    build.result(rnd.id, "USR-002", "pass", who="sara")  # the twin: a section with nothing left is not a row
    build.result(rnd.id, scenario, "note", who="sara", severity="minor", note="x", ticket_kind="enhancement",
                 steps=[{"step_no": 1, "result": "note", "severity": "minor", "ticket_kind": "enhancement"},
                        {"step_no": 2, "result": "pass"}])
    assert [r for r in _work("sara").projects[0].checks if r.row == "section"] == []


# The first partial check is looked up where a check is partial, and "Continue"
# opens a check after the one last recorded, never that one. The section's own check waits first in the tree; the
# scenario, partial and last recorded, ends the branch. Mutations: in `my_tasks._checks`, look the partial up with
# `_first_places(groups, "waiting")`, and the partial is None; in `_first_of`, compare (sort order, id) with `>=`, and
# "Continue" opens the scenario again.
def test_the_first_partial_check_and_continue_are_read_from_their_own_places(build, places, team):
    scenario = build.check(places.branch.id, "بيع", check_kind="scenario", check_type="scenario",
                           steps=(StepIn(action="أ", expected="ب"), StepIn(action="ج", expected="د"))).code
    rnd = _start_held(build, "sara")  # a check is recorded on once it is taken
    build.result(rnd.id, "USR-002", "pass", who="sara")
    build.result(rnd.id, scenario, "note", who="sara", severity="minor", note="x", ticket_kind="enhancement",
                 steps=[{"step_no": 1, "result": "note", "severity": "minor", "ticket_kind": "enhancement"}])  # step 2 left
    (row,) = [r for r in _work("sara").projects[0].checks if r.row == "section"]
    assert (row.next_code, row.partial and row.partial.code, row.continue_code) == ("USR-001", scenario, "USR-001")


def test_a_sections_check_whose_text_changed_after_its_result_waits_again(build, world, places, team):
    rnd = build.round(who="sara")
    build.result(rnd.id, "USR-001", "pass", who="sara")
    build.result(rnd.id, "USR-002", "pass", who="sara")
    assert [r for r in _work("sara").projects[0].checks if r.row == "section"] == []  # both finished
    with world("owner") as ctx:  # a new text: the result was on the old one
        workflows_checks.update_check(ctx, "USR-001", CheckUpdate(element="نص جديد", change_reason="wording"))
    (row,) = [r for r in _work("sara").projects[0].checks if r.row == "section"]
    assert (row.left, row.next_code) == (1, "USR-001")


def test_a_ticket_counts_the_checks_it_blocks(build, places, team):
    rnd = build.round(who="sara")
    bug = _bug(build, places)
    assert _work("sara").projects[0].tickets[0].waits_on == 0
    for code in ("USR-001", "USR-002"):
        build.result(rnd.id, code, "blocked", who="sara", note="ينتظر الإصلاح", blocked_by=bug)
    (row,) = _work("sara").projects[0].tickets
    assert (row.code, row.waits_on) == (bug, 2)


# Every section of the person's with a result of theirs is started, and says when they last recorded there.
# Mutation: in `my_tasks._checks`, put back `started=` for the newest section alone; the last assert fails.
def test_every_section_with_a_result_of_the_persons_is_started_with_its_last_act(build, world, places, team):
    second = build.section("الإعدادات", "SET")
    build.check(second.id, "أول")
    build.check(second.id, "ثان")
    build.check(places.section.id, "ثالث")
    rnd = _start_held(build, "sara")  # a check is recorded on once it is taken

    def rows():
        return {r.section.title: (r.started, r.last_act_at) for r in _work("sara").projects[0].checks
                if r.row == "section"}

    assert rows() == {places.section.title: (False, None), "الإعدادات": (False, None)}
    build.result(rnd.id, "SET-001", "pass", who="sara")
    with world("sara") as ctx:
        tested_at = ctx.session.scalar(select(func.max(Result.tested_at)).where(Result.round_id == rnd.id))
    assert rows() == {places.section.title: (False, None), "الإعدادات": (True, tested_at)}
    build.result(rnd.id, "USR-001", "pass", who="sara")
    assert {title: started for title, (started, _) in rows().items()} == {places.section.title: True,
                                                                         "الإعدادات": True}


# "Continue" opens the first check left after the one last recorded, then the first gap when none is left after it.
# Mutation: in `my_tasks._continue`, return `checks[0]`'s code; the first assert fails.
def test_a_section_continues_after_the_check_last_recorded(build, places, team):
    build.check(places.branch.id, "ثالث")  # USR-003
    rnd = _start_held(build, "sara")
    build.result(rnd.id, "USR-002", who="sara")

    def row():
        (found,) = [r for r in _work("sara").projects[0].checks if r.row == "section"]
        return found.continue_code, found.next_code

    assert row() == ("USR-003", "USR-001")
    build.result(rnd.id, "USR-003", who="sara")
    assert row() == ("USR-001", "USR-001")


# "Continue" starts after the person's own newest result, never their agent's, though the agent recorded later in the
# row; the agent's mark carries the agent's. Mutation: in `state._acted`, let any tester's result move the
# holder's last act (`mine = later`); "Continue" opens USR-004, after the agent's.
def test_a_section_continues_after_the_persons_own_result_not_their_agents(build, places, team, sara_agent):
    for name in ("ثالث", "رابع"):
        build.check(places.branch.id, name)  # USR-003, USR-004
    rnd = build.round(who="lead")
    build.take(rnd.id, node=places.section.id, who=sara_agent)
    build.result(rnd.id, "USR-001", who="sara")
    build.result(rnd.id, "USR-003", who=sara_agent)
    mine, agents = (_tested(rnd.id, code) for code in ("USR-001", "USR-003"))
    (row,) = [r for r in _work("sara").projects[0].checks if r.row == "section"]
    assert (row.taken_by, row.continue_code, row.last_act_at, row.taken_by_acted_at) == ("Claude", "USR-002", mine,
                                                                                          agents)


# A row whose balances the person does not hold is never started: a balance keeps its holder's last act, never its
# reader's. Here the round's starter reads an away tester's checks. Mutation: in `my_tasks._groups`, keep a place's last
# act whoever holds it; Omar's result starts Sara's row.
def test_an_away_testers_row_is_not_started_by_their_result(build, world, places, team):
    build.check(places.branch.id, "ثالث")  # USR-003: the branch keeps a check left
    rnd = build.round(who="sara")
    build.assign(rnd.id, _id(world, "omar"), node=places.branch.id, who="sara")
    build.result(rnd.id, "USR-002", who="omar")
    with world("omar") as ctx:
        commands_projects.set_my_state(ctx, True)
    rows = {r.how.code: (r.lane, r.started, r.last_act_at, r.continue_code) for r in _work("sara").projects[0].checks
            if r.row == "section"}
    assert rows["away"] == ("assign", False, None, None)


# My tasks spans the person's projects: each row keeps the last act of its own round. Mutation: in `my_tasks._last_acts`,
# take every row's newest over all the rows; the alpha row says the beta result's moment.
def test_each_projects_row_keeps_its_own_last_act(build, places, team):
    beta = build.project("beta", "Beta")
    beta.person("sara", "tester", name="سارة")
    beta.section("المبيعات", "SAL", checks=("أ", "ب"))
    alpha_round, beta_round = _start_held(build, "sara"), _start_held(beta, "sara")
    build.result(alpha_round.id, "USR-001", who="sara")
    beta.result(beta_round.id, "SAL-001", who="sara")
    rows = {p.slug: [(r.last_act_at, r.continue_code) for r in p.checks if r.row == "section"]
            for p in _work("sara").projects}
    assert rows == {"alpha": [(_tested(alpha_round.id, "USR-001"), "USR-002")],
                    "beta": [(_tested(beta_round.id, "SAL-001"), "SAL-002")]}


def _tested(round_id, code):
    with across_projects() as session:
        return session.scalar(select(func.max(Result.tested_at)).join(Check, Check.id == Result.check_id)
                              .where(Result.round_id == round_id, Check.code == code))


# A statement My tasks sends is compiled once per shape: its values are bound, never written into its text, so a second
# call finds each of its statements in SQLAlchemy's cache. Mutation: in `my_tasks._first_of`, write the places into the
# statement's text again (`values(...).data(rows)`); the second call compiles it again and this names it.
def test_my_tasks_compiles_each_statement_once(build, places, team):
    from app.infrastructure.db import get_engine

    scenario = build.check(places.branch.id, "بيع", check_kind="scenario", check_type="scenario",
                           steps=(StepIn(action="أ", expected="ب"), StepIn(action="ج", expected="د"))).code
    rnd = _start_held(build, "sara")
    build.result(rnd.id, "USR-002", "pass", who="sara")
    build.result(rnd.id, scenario, "note", who="sara", severity="minor", note="x", ticket_kind="enhancement",
                 steps=[{"step_no": 1, "result": "note", "severity": "minor", "ticket_kind": "enhancement"}])
    _work("sara")  # the first call compiles each shape
    compiled = []

    def listener(_conn, _cursor, statement, _parameters, context, _many):
        if context.cache_hit != context.dialect.CACHE_HIT:
            compiled.append(statement)

    event.listen(get_engine(), "after_cursor_execute", listener)
    try:
        (row,) = [r for r in _work("sara").projects[0].checks if r.row == "section"]
    finally:
        event.remove(get_engine(), "after_cursor_execute", listener)
    assert (row.partial and row.partial.code, row.continue_code) == (scenario, "USR-001")
    assert compiled == []


# A ticket's last act is the person's own newest event on it; opening it is not one.
# Mutation: in `my_tasks._own_ticket_acts`, drop the `event_type != "opened"` condition; the first assert fails.
def test_a_tickets_last_act_is_the_persons_own_its_opening_aside(build, world, places, team, devs):
    code = _bug(build, places)
    assert _work("sara").projects[0].tickets[0].last_act_at is None
    build.act(code, "assign", who="lead", assignee_id=_id(world, "dev_a"))
    build.act(code, "start_fix", who="dev_a")
    with world("owner") as ctx:
        started = next(e for e in commands_tickets.ticket_page(ctx, code).events if e.event_type == "start_fix")
    (row,) = _work("dev_a").projects[0].tickets
    assert (row.last_act_at, row.started) == (started.created_at, True)


def test_each_row_says_since_when(build, world, places, team, devs):
    code = _bug(build, places)
    assert _work("sara").projects[0].tickets[0].since is not None  # a new ticket: since it was opened
    build.act(code, "assign", who="lead", assignee_id=_id(world, "dev_a"))
    with world("owner") as ctx:
        assigned = next(e for e in commands_tickets.ticket_page(ctx, code).events if e.event_type == "assigned")
    (row,) = _work("dev_a").projects[0].tickets
    assert row.since == assigned.created_at
    build.act(code, "start_fix", who="dev_a")
    build.act(code, "ready_for_retest", who="dev_a", commit_ref="abc")
    with world("owner") as ctx:
        ready = next(e for e in commands_tickets.ticket_page(ctx, code).events if e.event_type == "ready_for_retest")
    (retest,) = _work("sara").projects[0].retests
    assert (retest.since, retest.priority) == (ready.created_at, "soon")


# ── the person who fixed does not judge ──


def _bar_the_fixer(world, on=True):
    with world("owner") as ctx:
        return commands_tickets.set_fixer_does_not_judge(ctx, FixerDoesNotJudge(on=on))


def _a_fixer(world, key="sara"):
    """Give this tester the developer role too: the person the fixer-does-not-judge setting is about."""
    _set_roles(world, key, ["tester", "developer"])


def _opened(build, places, who, kind):
    """Open a ticket of this kind as `who`, in their own pool, and return its code."""
    return build.ticket(kind=kind, title="x", node=places.section.id, steps="1. x", who=who)


def _fixed_by(build, world, places, who="sara", kind="bug"):
    """Open a ticket as `who`, fix it and mark it ready as `who`, and return its code: its retest is in their own pool."""
    if who == "owner":
        _set_roles(world, "owner", ["owner", "tester", "developer"])
    code = _opened(build, places, who, kind)
    build.act(code, "start_fix", who=who)
    build.act(code, "ready_for_retest", who=who, commit_ref="abc")
    return code


def _fixed_by_the_owners_agent(build, places, kind="enhancement"):
    """Open a ticket in the owner's pool, and return its code once their agent has fixed it and marked it ready."""
    code = _opened(build, places, "owner", kind)
    _agent_starts(build, code)
    build.mark_ready(code)
    return code


def _refused(build, who, code, action, /, **kw):
    return refused(build.act, code, action, who=who, **kw).code


def _allowed(world, who, code):
    with world(who) as ctx:
        return set(commands_tickets.ticket_page(ctx, code).allowed_actions)


def _one_person_left(world):
    """Remove the test project's second human, leaving the owner and their agent."""
    _remove(world, "dev")


def test_with_the_setting_off_the_person_who_fixed_judges_as_before(build, world, places, team):
    _a_fixer(world)
    code = _fixed_by(build, world, places)
    assert {"fixed", "not_fixed"} <= _allowed(world, "sara", code)
    assert build.act(code, "fixed", who="sara", build="2.4.1").status == "closed"


@pytest.mark.parametrize(("action", "fields"), [("fixed", {"build": "2.4.1"}),
                                                ("not_fixed", {"build": "2.4.1", "body": "x"})])
def test_with_the_setting_on_the_person_who_fixed_gets_no_verdict_buttons_and_is_refused(
        build, world, places, team, action, fields):
    _a_fixer(world)
    code = _fixed_by(build, world, places)
    _bar_the_fixer(world)
    assert not {"fixed", "not_fixed"} & _allowed(world, "sara", code)
    assert _refused(build, "sara", code, action, **fields) == "VERDICT_BY_THE_FIXER"


def test_with_the_setting_on_another_tester_gives_the_verdict(build, world, places, team):
    _a_fixer(world)
    code = _fixed_by(build, world, places)
    _bar_the_fixer(world)
    assert {"fixed", "not_fixed"} <= _allowed(world, "omar", code)
    assert build.act(code, "fixed", who="omar", build="2.4.1").status == "closed"


def test_the_project_owner_who_fixed_is_refused_too(build, world, places, team):
    code = _fixed_by(build, world, places, who="owner")
    _bar_the_fixer(world)
    assert not {"fixed", "not_fixed"} & _allowed(world, "owner", code)
    assert _refused(build, "owner", code, "fixed", build="2.4.1") == "VERDICT_BY_THE_FIXER"


def test_the_owner_of_an_agent_that_fixed_judges_with_the_setting_on(build, world, places, team):
    code = _fixed_by_the_owners_agent(build, places)
    _bar_the_fixer(world)
    assert build.act(code, "done", who="owner", build="2.4.1").status == "closed"


def test_an_agent_that_fixed_is_refused_its_own_verdict(build, world, places, team):
    _set_roles(world, "owner", ["owner", "tester", "developer"])
    _set_roles(world, "developer", ["developer", "tester"])
    code = _fixed_by_the_owners_agent(build, places)
    _bar_the_fixer(world)
    assert "done" not in _allowed(world, "developer", code)
    assert _refused(build, "developer", code, "done", build="2.4.1") == "VERDICT_BY_THE_FIXER"


def test_a_retest_that_would_reach_the_fixer_is_the_owners_and_shows_in_their_tasks(build, world, places, team):
    _a_fixer(world)
    code = _fixed_by(build, world, places)
    assert code in _waiting(world, "sara") and code not in _waiting(world, "lead")  # the twin: the setting off
    _bar_the_fixer(world)
    assert code not in _waiting(world, "sara")
    assert code in _waiting(world, "lead") and code in _waiting(world, "owner")


def test_the_fixer_cannot_be_assigned_the_retest(build, world, places, team):
    _a_fixer(world)
    code = _fixed_by(build, world, places)
    _bar_the_fixer(world)
    assert _refused(build, "lead", code, "assign", assignee_id=_id(world, "sara")) == "ASSIGNEE_IS_THE_FIXER"
    assert _id(world, "omar") in build.act(code, "assign", who="lead", assignee_id=_id(world, "omar")).ball.people


def test_the_owners_are_told_of_a_retest_the_fixer_would_hold(build, world, places, team, devs):
    _a_fixer(world)
    _bar_the_fixer(world)
    _ready(build, places)  # the twin: Ahmad fixed it, it is Sara's to judge, and the owners are not told
    assert _lines(world, "lead", "ticket_ready") == []
    code = _fixed_by(build, world, places)
    assert [line["code"] for line in _lines(world, "lead", "ticket_ready")] == [code]
    assert [line["code"] for line in _lines(world, "owner", "ticket_ready")] == [code]


def test_a_retest_row_of_my_tasks_names_who_is_barred_from_judging(build, world, places, team, devs):
    # Mutation: in `my_tasks._tickets_and_retests`, leave `barred_from_judging` out of the row; it names no one.
    _a_fixer(world)
    code = _ready(build, places)  # Ahmad fixed it: Sara's retest

    def barred():
        return [r.barred_from_judging for p in _work("sara").projects for r in p.retests if r.code == code]

    off = barred()
    _bar_the_fixer(world)
    assert (off, barred()) == ([None], [_id(world, "dev_a")])


def test_turning_it_on_moves_waiting_retests_counts_them_and_tells_the_other_owners(build, world, places, team, devs):
    _a_fixer(world)
    moved = _fixed_by(build, world, places), _fixed_by(build, world, places)
    stays = _ready(build, places)  # Ahmad fixed this one: it does not move
    assert _bar_the_fixer(world).retests_moved == 2
    assert not set(moved) & set(_waiting(world, "sara")) and stays in _waiting(world, "sara")
    assert set(moved) <= set(_waiting(world, "lead"))
    assert _lines(world, "lead", "retests_to_assign") == [{"tickets": 2}]
    assert _lines(world, "owner", "retests_to_assign") == []  # who turned it on


def test_turning_it_on_does_not_count_a_retest_already_with_the_owners(build, world, places, team):
    _a_fixer(world)
    code = _fixed_by(build, world, places)
    with world("sara") as ctx:
        commands_projects.set_my_state(ctx, True)
    assert code in _waiting(world, "lead"), "the retest of an away holder must already be the owners'"
    assert _bar_the_fixer(world).retests_moved == 0
    assert _lines(world, "lead", "retests_to_assign") == []


def test_turning_it_on_twice_moves_and_tells_once(build, world, places, team):
    _a_fixer(world)
    _fixed_by(build, world, places)
    assert _bar_the_fixer(world).retests_moved == 1
    assert _bar_the_fixer(world).retests_moved == 0
    assert len(_lines(world, "lead", "retests_to_assign")) == 1


def test_turning_it_off_returns_an_unassigned_retest_and_keeps_an_assigned_one(build, world, places, team):
    _a_fixer(world)
    free, assigned = _fixed_by(build, world, places), _fixed_by(build, world, places)
    _bar_the_fixer(world)
    build.act(assigned, "assign", who="lead", assignee_id=_id(world, "omar"))
    assert _bar_the_fixer(world, on=False).retests_moved == 0
    assert free in _waiting(world, "sara") and assigned not in _waiting(world, "sara")
    assert assigned in _waiting(world, "omar")


def test_a_second_fix_by_another_person_moves_the_bar_to_them(build, world, places, team, devs):
    _a_fixer(world)
    _bar_the_fixer(world)
    code = _fixed_by(build, world, places)
    build.act(code, "not_fixed", who="omar", build="2.4.1", body="ما زال")
    build.act(code, "give_back", who="sara", body="لغيري")
    build.act(code, "start_fix", who="dev_a")
    build.act(code, "ready_for_retest", who="dev_a", commit_ref="def")
    with world("sara") as ctx:
        assert commands_tickets.ticket_page(ctx, code).barred_from_judging == _id(world, "dev_a")
    assert build.act(code, "fixed", who="sara", build="2.4.2").status == "closed"


def test_an_agent_is_refused_the_verdict_on_its_owners_fix(build, world, places, team, devs, sara_agent):
    _a_fixer(world)
    _bar_the_fixer(world)
    code = _fixed_by(build, world, places)
    assert _refused(build, sara_agent, code, "fixed", build="2.4.1") == "VERDICT_BY_THE_FIXER"
    other = _ready(build, places)  # the twin: Ahmad fixed this one
    assert build.act(other, "fixed", who=sara_agent, build="2.4.1").status == "closed"


def test_a_project_of_one_person_cannot_turn_it_on_and_an_agent_is_no_second_person(build, world):
    with world("developer") as ctx:
        assert ctx.person.kind == "agent", "the project must hold an agent for this test to mean anything"
    _one_person_left(world)
    with pytest.raises(DomainError) as refused:
        _bar_the_fixer(world)
    assert refused.value.code == "FIXER_SETTING_NEEDS_TWO_PEOPLE"
    build.person("tester", "tester", name="الفاحص")
    assert _bar_the_fixer(world).retests_moved == 0  # the twin


def test_the_frame_says_two_people_only_with_two_humans(build, world):
    _one_person_left(world)
    with world("owner") as ctx:
        assert commands_views.bootstrap(ctx).two_people is False
    build.person("tester", "tester", name="الفاحص")
    with world("owner") as ctx:
        assert commands_views.bootstrap(ctx).two_people is True


def test_with_one_person_left_the_setting_stays_on_and_the_fixer_judges(build, world, places):
    _bar_the_fixer(world)
    code = _fixed_by(build, world, places, who="owner")
    assert _refused(build, "owner", code, "fixed", build="2.4.1") == "VERDICT_BY_THE_FIXER"  # the twin: two people
    _one_person_left(world)
    with world("owner") as ctx:
        assert commands_views.bootstrap(ctx).project.fixer_does_not_judge is True
    assert build.act(code, "fixed", who="owner", build="2.4.1").status == "closed"


def test_a_second_person_joining_applies_the_kept_setting_again(build, world, places):
    _bar_the_fixer(world)
    _one_person_left(world)
    code = _fixed_by(build, world, places, who="owner")
    assert {"fixed"} <= _allowed(world, "owner", code)  # the twin: one person left
    build.person("omar", "tester", name="عمر")
    assert _refused(build, "owner", code, "fixed", build="2.4.1") == "VERDICT_BY_THE_FIXER"


def test_a_member_with_two_roles_is_one_person(world):
    _bar_the_fixer(world)
    _one_person_left(world)
    with world("owner") as ctx:
        assert len(ctx.roles) >= 2, "the owner must hold two roles for this test to mean anything"
        assert next(iter(teams(ctx.session).values())).bars_the_fixer is False


@pytest.mark.parametrize(("kind", "refused_reason", "other_reason"), [("bug", "fixed", "by_design"),
                                                                      ("feature", "done", "wont_do")])
def test_the_owner_who_fixed_cannot_close_it_as_fixed_and_can_close_it_by_another_reason(
        build, world, places, team, kind, refused_reason, other_reason):
    code = _fixed_by(build, world, places, who="owner", kind=kind)
    _bar_the_fixer(world)
    assert _refused(build, "owner", code, "close", close_reason=refused_reason) == "VERDICT_BY_THE_FIXER"
    assert build.act(code, "close", who="owner", close_reason=other_reason).status == "closed"


def test_the_owner_of_an_agent_that_fixed_closes_it_as_fixed(build, world, places, team):
    code = _fixed_by_the_owners_agent(build, places, kind="bug")
    _bar_the_fixer(world)
    assert build.act(code, "close", who="owner", close_reason="fixed").status == "closed"


def test_with_the_setting_off_an_owner_who_fixed_closes_it_as_fixed(build, world, places, team):
    code = _fixed_by(build, world, places, who="owner")
    assert build.act(code, "close", who="owner", close_reason="fixed").status == "closed"


def test_the_tickets_detail_names_the_close_reasons_refused_to_the_fixer_alone(build, world, places, team):
    code = _fixed_by(build, world, places, who="owner")
    with world("owner") as ctx:
        assert commands_tickets.ticket_page(ctx, code).close_reasons_refused == []  # the twin: the setting off
    _bar_the_fixer(world)
    with world("owner") as ctx:
        assert set(commands_tickets.ticket_page(ctx, code).close_reasons_refused) == {"fixed", "done"}
    with world("lead") as ctx:
        page = commands_tickets.ticket_page(ctx, code)
    assert page.close_reasons_refused == [] and page.barred_from_judging == _id(world, "owner")


def test_a_reopened_ticket_goes_to_who_ready_by_id_names(build, world, places, team, devs):
    code = _bug(build, places)
    build.act(code, "start_fix", who="dev_a")
    build.act(code, "ready_for_retest", who="dev_a", commit_ref="abc")
    build.act(code, "close", who="lead", close_reason="by_design")
    with world("lead") as ctx:
        assert get_ticket(ctx.session, code).ready_by_id == _id(world, "dev_a")
    assert build.act(code, "reopen", who="lead", body="عاد").assignee_id == _id(world, "dev_a")


def test_a_ticket_awaiting_its_retest_cannot_be_deferred(build, world, places, team, devs):
    waiting = _ready(build, places, kind="feature")
    assert "defer" not in _allowed(world, "lead", waiting)
    assert _refused(build, "lead", waiting, "defer", body="لاحقًا") == "TICKET_ACTION_NOT_ALLOWED"
    # the twin: a new feature
    new = build.ticket(kind="feature", title="x", node=places.section.id, who="lead")
    assert build.act(new, "defer", who="lead", body="لاحقًا").status == "deferred"


def test_a_ticket_closed_and_reopened_starts_anew(build, world, places, team):
    _bar_the_fixer(world)
    anew = _fixed_by(build, world, places, who="owner")
    build.act(anew, "close", who="owner", close_reason="by_design")
    build.act(anew, "reopen", who="owner", body="عاد")
    assert build.act(anew, "close", who="owner", close_reason="fixed").status == "closed"


def test_the_bar_returns_with_the_next_ready_of_a_reopened_ticket(build, world, places, team):
    _bar_the_fixer(world)
    again = _fixed_by(build, world, places, who="owner")
    build.act(again, "close", who="owner", close_reason="by_design")
    build.act(again, "reopen", who="owner", body="عاد")
    build.act(again, "start_fix", who="owner")
    build.act(again, "ready_for_retest", who="owner", commit_ref="def")
    assert _refused(build, "owner", again, "close", close_reason="fixed") == "VERDICT_BY_THE_FIXER"
