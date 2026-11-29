"""A check that joins a part someone holds in a running round tells its holder.

What REST adds (the page after a write carries what joined) is in `tests/entries/rest/test_joins.py`.
"""
from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest
from sqlalchemy import event, text

from app.checks import tree
from app.workflows import checks as workflows_checks
from app.infrastructure.db import get_engine, utcnow
from app.rounds.shapes import RoundScopeIn
from app.checks.shapes import CheckUpdate, JoinedRound
from app.rounds import joins
from app.checks.checks import get_check
from app.projects.write_lock import hold_write_lock
from tests.build import person_id
from tests.commands.conftest import read_bell, wait_for_contender


@pytest.fixture
def team(build):
    """Add Sara and Omar, testers with an account each, and the owner's account: the bell is read by an account."""
    for key in ("sara", "omar"):
        build.person(key, "tester")
        build.account(key)
    build.account("owner")


@pytest.fixture
def users(build):
    """Return the section USR, with one check."""
    return build.section("Users", "USR", checks=("first",))


@pytest.fixture
def sales(build):
    """Return the section SAL, with one check."""
    return build.section("Sales", "SAL", checks=("first",))


def _lines(key):
    """Return the facts of the lines of the person's bell that tell of checks that joined their part."""
    return [line.facts.model_dump(exclude_none=True) for line in read_bell(key).notifications
            if line.kind == "checks_joined"]


def _facts(rnd, checks, place):
    """Return the facts of a line that tells `checks` joined this place in the round."""
    return {"checks": checks, "place": place.title, "round": rnd.number, "round_id": rnd.id, "node_id": place.id}


def test_a_check_written_under_a_held_section_tells_its_holder(build, team, users):
    rnd = build.round()
    build.assign(rnd.id, person_id("sara"), node=users.id)
    build.check(users.id, "new", who="owner")
    assert _lines("sara") == [_facts(rnd, 1, users)]


def test_a_batch_tells_each_holder_once_a_round(build, team, users, sales):
    rnd = build.round()
    build.assign(rnd.id, person_id("sara"), node=users.id)
    build.assign(rnd.id, person_id("omar"), node=sales.id)
    made = build.batch(*[(users.id, f"u{i}") for i in range(12)], *[(sales.id, f"s{i}") for i in range(3)],
                       who="owner")
    assert _lines("sara") == [_facts(rnd, 12, users)]
    assert _lines("omar") == [_facts(rnd, 3, sales)]
    # the toast is one for the act: its count rides on the first answer alone
    assert made[0].joined == [JoinedRound(round=rnd.number, checks=15)]
    assert [m.joined for m in made[1:]] == [[]] * 14


def test_a_place_in_the_pool_tells_no_one(build, team, users):
    rnd = build.round()
    build.assign(rnd.id, person_id("sara"), node=users.id)
    build.give_back(rnd.id, node=users.id, reason="not mine", who="sara")
    build.check(users.id, "new", who="owner")
    assert _lines("sara") == []


def test_a_hand_picked_round_takes_nothing_and_tells_no_one(build, team, users):
    rnd = build.round(scope=RoundScopeIn(kind="list", check_codes=["USR-001"]))
    build.assign(rnd.id, person_id("sara"))
    answer = build.check(users.id, "new", who="owner")
    assert _lines("sara") == []
    assert answer.joined == []


def test_the_holder_who_acts_gets_no_line_and_a_joined_answer(build, team, users):
    # Mutation: drop the skip of `done_by` in `parts.checks_joined`; a line reaches the holder and this fails.
    rnd = build.round()
    build.assign(rnd.id, person_id("sara"), node=users.id)
    answer = build.check(users.id, "new", who="sara")
    assert _lines("sara") == []
    assert answer.joined == [JoinedRound(round=rnd.number, checks=1)]


def test_the_answer_counts_what_joined_another_part_and_the_pool(build, team, users, sales):
    rnd = build.round()
    build.assign(rnd.id, person_id("sara"), node=users.id)
    made = build.batch((users.id, "u1"), (users.id, "u2"), (sales.id, "s1"), who="owner")
    assert _lines("sara") == [_facts(rnd, 2, users)]
    assert made[0].joined == [JoinedRound(round=rnd.number, checks=3)]


def test_a_check_enabled_again_tells_its_holder(build, team, users):
    rnd = build.round()
    build.assign(rnd.id, person_id("sara"), node=users.id)
    build.check_active("USR-001", False, who="owner")
    answer = build.check_active("USR-001", True, who="owner")
    assert _lines("sara") == [_facts(rnd, 1, users)]
    assert answer.joined == [JoinedRound(round=rnd.number, checks=1)]


def test_a_place_enabled_again_tells_its_holder(build, team, users):
    branch = build.branch(users.id, "Login", checks=("b0", "b1", "b2"))
    rnd = build.round()
    build.assign(rnd.id, person_id("sara"), node=users.id)
    build.node_active(branch.id, False, who="owner")
    answer = build.node_active(branch.id, True, who="owner")
    assert _lines("sara") == [_facts(rnd, 3, branch)]
    assert answer.joined == [JoinedRound(round=rnd.number, checks=3)]


def test_a_section_enabled_again_tells_the_holder_of_the_checks_in_its_branches(build, team, users):
    # A place names its checks by the places at it and under it (`tree.places_under`): the section's own check and the
    # branch's three. Mutation: `places_under` returns the node alone (`Node.id == node.id`); one check is told, not 4.
    build.branch(users.id, "Login", checks=("b0", "b1", "b2"))
    rnd = build.round()
    build.assign(rnd.id, person_id("sara"), node=users.id)
    build.node_active(users.id, False, who="owner")
    answer = build.node_active(users.id, True, who="owner")
    assert _lines("sara") == [_facts(rnd, 4, users)]
    assert answer.joined == [JoinedRound(round=rnd.number, checks=4)]


def test_deactivating_tells_no_one(build, team, users):
    rnd = build.round()
    build.assign(rnd.id, person_id("sara"), node=users.id)
    answer = build.check_active("USR-001", False, who="owner")
    assert _lines("sara") == []
    assert answer.joined == []


def test_concurrent_place_activations_tell_the_holder_once(build, world, team, users):
    # Removing protection before the pairs' read makes both answers count the same check and sends two lines.
    rnd = build.round()
    build.assign(rnd.id, person_id("sara"), node=users.id)
    build.node_active(users.id, False, who="owner")
    contender_pid = []
    loaded = Event()

    def activate():
        with world("owner") as ctx:
            ctx.session.execute(text("SET LOCAL statement_timeout = '10s'"))
            contender_pid.append(ctx.session.scalar(text("SELECT pg_backend_pid()")))
            cached = tree.get_node(ctx.session, users.id)
            assert cached.is_active is False
            loaded.set()
            return workflows_checks.set_node_active(ctx, users.id, True)

    with ThreadPoolExecutor(max_workers=1) as pool:
        with world("owner") as ctx:
            ctx.session.execute(text("SET LOCAL statement_timeout = '10s'"))
            hold_write_lock(ctx.session)
            winner = workflows_checks.set_node_active(ctx, users.id, True)
            future = pool.submit(activate)
            assert loaded.wait(15), "the contender did not load the inactive place"
            wait_for_contender(contender_pid[0], future)
        contender = future.result(timeout=15)
    assert winner.joined == [JoinedRound(round=rnd.number, checks=1)]
    assert contender.joined == []
    assert _lines("sara") == [_facts(rnd, 1, users)]


def test_an_edit_tells_no_one(build, team, users):
    # Mutation: drop the `- before` in `joins._tell`; the edit tells every counted pair and this fails.
    rnd = build.round()
    build.assign(rnd.id, person_id("sara"), node=users.id)
    answer = build.edit_check("USR-001", who="owner", element="edited", change_reason="wrong_steps")
    assert _lines("sara") == []
    assert answer.joined == []


def _outside_the_round(build, node):
    """Start a round with one language, and write a check that names only another: outside its count.

    Return the round and the check's code.
    """
    build.product_language("Arabic")
    rnd = build.round()
    english = build.product_language("English")
    code = build.check(node, "only english", languages="some", product_language_ids=[english], who="owner").code
    return rnd, code


def test_a_language_change_into_the_count_tells_its_holder(build, team, users):
    rnd, code = _outside_the_round(build, users.id)
    build.assign(rnd.id, person_id("sara"), node=users.id)
    answer = build.edit_check(code, who="owner", languages="all")
    assert _lines("sara") == [_facts(rnd, 1, users)]
    assert answer.joined == [JoinedRound(round=rnd.number, checks=1)]


def test_a_rewrite_into_the_count_tells_its_holder(build, world, team, users):
    rnd, code = _outside_the_round(build, users.id)
    build.assign(rnd.id, person_id("sara"), node=users.id)
    with world("owner") as ctx:
        workflows_checks.rewrite_unclear_check(ctx, code, CheckUpdate(element="clearer", languages="all"))
    assert _lines("sara") == [_facts(rnd, 1, users)]


def test_a_round_not_split_yet_tells_no_one(build, team, users):
    rnd = build.round()
    answer = build.check(users.id, "new", who="owner")
    assert _lines("sara") == [] and _lines("owner") == []
    assert answer.joined == [JoinedRound(round=rnd.number, checks=1)]


def test_checks_in_two_sections_of_one_holder_make_one_line_of_the_round(build, team, users, sales):
    rnd = build.round()
    build.assign(rnd.id, person_id("sara"), node=users.id)
    build.assign(rnd.id, person_id("sara"), node=sales.id)
    build.batch((users.id, "u1"), (users.id, "u2"), (sales.id, "s1"), (sales.id, "s2"), who="owner")
    assert _lines("sara") == [{"checks": 4, "place": f"#{rnd.number}", "round": rnd.number, "round_id": rnd.id}]


def test_two_branches_of_a_section_name_the_section(build, team, users):
    login, signup = build.branch(users.id, "Login"), build.branch(users.id, "Signup")
    rnd = build.round()
    build.assign(rnd.id, person_id("sara"), node=users.id)
    build.batch((login.id, "l"), (signup.id, "s"), who="owner")
    assert _lines("sara") == [_facts(rnd, 2, users)]


def test_two_running_rounds_each_tell_their_holder(build, team, users):
    one, two = build.rounds(environments=[build.environment("Chrome"), build.environment("Firefox")])
    build.assign(one.id, person_id("sara"), node=users.id)
    build.assign(two.id, person_id("omar"), node=users.id)
    answer = build.check(users.id, "new", who="owner")
    assert _lines("sara") == [_facts(one, 1, users)]
    assert _lines("omar") == [_facts(two, 1, users)]
    assert answer.joined == [JoinedRound(round=one.number, checks=1), JoinedRound(round=two.number, checks=1)]


def test_activating_a_place_sends_no_list_of_its_checks(build, team, users):
    # PostgreSQL takes 65,535 parameters: a list of the place's checks refuses a section larger than that.
    def largest_statement():
        sizes = []

        def listener(_conn, _cursor, _statement, parameters, *_args):
            sizes.append(len(parameters))

        build.node_active(users.id, False, who="owner")
        event.listen(get_engine(), "before_cursor_execute", listener)
        try:
            build.node_active(users.id, True, who="owner")
        finally:
            event.remove(get_engine(), "before_cursor_execute", listener)
        return max(sizes)

    rnd = build.round()
    build.assign(rnd.id, person_id("sara"), node=users.id)
    few = largest_statement()
    build.checks(users.id, *[f"more{i}" for i in range(30)], who="owner")
    assert largest_statement() == few


def test_joining_reads_a_fixed_number_of_queries(build, world, team, users, count_queries, project):
    # `tell_new` alone: writing each check of a batch costs its own statements, which `create_check` owns
    rnd = build.round()
    build.assign(rnd.id, person_id("sara"), node=users.id)

    def statements(n):
        codes = [made.code for made in build.checks(users.id, *[f"c{n}{i}" for i in range(n)], who="owner")]
        with world("owner") as ctx:
            ids = [get_check(ctx.session, code).id for code in codes]
            with count_queries(project) as sent:
                joins.tell_new(ctx.session, ctx.person, ids, utcnow())
        return len(sent)

    assert statements(1) == statements(50)
