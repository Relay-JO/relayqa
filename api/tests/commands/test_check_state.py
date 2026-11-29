"""A check's state in a round, kept as rows, for a check with a result alone.

Every test of the suite compares the rows with the history at its end (the root conftest's `_state_follows_the_history`).
These say what the rows hold in the cases a person reads them by, and that a closed round's are fixed at its close.
The asserts on the stored rows (`CheckState`, `RoundProgress`, `parts.holders`, `held`) stay reads in a session, as
`test_pools.py` reads `RoundPart`: no command shows them, and the rows themselves are what these tests prove.
"""
from sqlalchemy import func, select

from app.infrastructure.sessions import across_projects
from app.admin import commands as commands_admin
from app.views import commands as commands_views
from app.rounds.models import CheckState, Result, Round, RoundPart, RoundProgress
from app.checks.models import Check
from app.rounds import commands as commands_rounds
from app.rounds.shapes import RoundLanguageIn, RoundOut
from app.admin.shapes import SuspendIn
from app.checks.shapes import StepIn
from app.rounds import parts, state
from app.rounds.state import NO_ACTS
from app.rounds.holders import held
from tests.build import person_id, proven
from tests.commands.conftest import read_rounds
from app.workflows import members as workflows_members


def _states(round_id: int) -> dict[str, tuple]:
    """Return {code: (counted, outcome, partial, walked, finished)} of a round's rows."""
    with across_projects() as session:
        rows = session.execute(select(Check.code, CheckState.counted, CheckState.outcome, CheckState.partial,
                                      CheckState.walked, CheckState.finished)
                               .join(Check, Check.id == CheckState.check_id)
                               .where(CheckState.round_id == round_id)).all()
    return {code: tuple(rest) for code, *rest in rows}


def _counts(world, round_id: int):
    """Return the round's counts, as its row of the rounds page gives them (its balances)."""
    return next(r for r in read_rounds(world) if r.id == round_id).counts


def _round_checks(round_id: int) -> dict[int, str]:
    """Return {check id: code} of every check of a round's project, in or out of the round."""
    with across_projects() as session:
        project = session.scalar(select(Round.project_id).where(Round.id == round_id))
        return dict(session.execute(select(Check.id, Check.code).where(Check.project_id == project)).all())


def _remove(world, key: str) -> None:
    """Remove the member with this key from the project, as its owner."""
    with world("owner") as ctx:
        workflows_members.remove_member(ctx, person_id(key))


def test_a_running_round_keeps_a_row_for_a_check_with_a_result_alone(build, world):
    # A round's start writes no row; a result writes its pair's row, and a check rewritten
    # with no result none. Mutation: in state._computed, make `in_round` the running rule again; this test fails at the
    # rewrite.
    build.section(checks=("one", "two", "three"))
    rnd = build.round()
    assert _states(rnd.id) == {}
    build.result(rnd.id, "USR-001", "pass")
    assert _states(rnd.id) == {"USR-001": (True, "pass", False, True, True)}
    build.edit_check("USR-002", element="two, rewritten", change_reason="wrong_type")
    assert set(_states(rnd.id)) == {"USR-001"}
    assert _counts(world, rnd.id).total == 3


def test_a_result_moves_its_place_by_the_difference(build, world):
    # A pair's share before its first result is its share as not recorded. Mutation: in
    # state.post_result, take no old row for a first result (`before = old.get(pair)`); the place's total moves by one
    # and this test fails.
    build.section(checks=("one", "two", "three"))
    rnd = build.round()
    build.result(rnd.id, "USR-001", "pass")
    counts = _counts(world, rnd.id)
    assert (counts.tested, counts.total) == (1, 3)


def test_the_state_follows_each_change_of_a_check(build, world):
    # Mutation: in state._computed, `finished=bool(row[11] and not row[10])` → `finished=bool(row[11])`; this test
    # fails on the scenario left in the middle.
    section = build.section(checks=("a field",))  # USR-001
    steps = [StepIn(action=f"step {n}", expected=f"outcome {n}") for n in (1, 2)]
    build.check(section.id, "a scenario", check_kind="scenario", steps=steps)  # USR-002
    build.check(section.id, "left alone")  # USR-003
    rnd = build.round()
    build.result(rnd.id, "USR-001", "pass")
    build.result(rnd.id, "USR-002", "note", steps=[{"step_no": 1, "result": "note", "note": "slow",
                                                    "ticket_kind": "enhancement", "severity": "minor"}])
    assert _states(rnd.id) == {"USR-001": (True, "pass", False, True, True),
                               "USR-002": (True, "note", True, True, False)}
    assert _counts(world, rnd.id).total == 3
    build.edit_check("USR-001", element="a field, rewritten", change_reason="wrong_type")
    build.check_active("USR-003", False)
    assert _states(rnd.id)["USR-001"] == (True, "pass", False, False, False)  # its text changed: checked again
    assert _counts(world, rnd.id).total == 2  # USR-003 out of the count, still in the round


def test_a_check_created_in_a_running_round_joins_its_count(build, world):
    # The check write publishes ChecksChanged. Removing its handler leaves the count stale.
    section = build.section(checks=("first",))  # USR-001
    rnd = build.round()
    build.check(section.id, "second")  # USR-002
    assert _counts(world, rnd.id).total == 2


def test_a_save_of_a_checks_text_and_languages_works_its_state_out_once(build, monkeypatch):
    # The handler posts once even when a write changes both the text and the languages.
    build.section(checks=("أول",))  # USR-001
    build.round()
    calls = []
    real = state.post

    def counted(session, *args, **kwargs):
        calls.append(kwargs.get("check_ids"))
        return real(session, *args, **kwargs)

    monkeypatch.setattr(state, "post", counted)
    build.edit_check("USR-001", element="rewritten", change_reason="wrong_type", languages="all")
    assert len(calls) == 1, calls


def test_a_closed_round_keeps_the_state_it_closed_with(build):
    # A check rewritten after the close changes nothing of the closed round; a check holding
    # a result counts in it, deactivated or not. A check with no result has no row: the closed round counts it by
    # its log at the close (USR-003), and not USR-002, deactivated before. Mutation: in state.close, keep each row as it
    # is (`row` for `row._replace(counted=True)`); this test fails on USR-004's row.
    build.section(checks=("checked", "never checked, then deactivated", "never checked",
                          "checked, then deactivated"))  # USR-001 to USR-004
    rnd = build.round()
    build.result(rnd.id, "USR-001", "pass")
    build.result(rnd.id, "USR-004", "pass")
    build.check_active("USR-002", False)
    build.check_active("USR-004", False)
    build.close(rnd.id)
    closed = _states(rnd.id)
    assert closed == {"USR-001": (True, "pass", False, True, True), "USR-004": (True, "pass", False, True, True)}
    with across_projects() as session:
        assert session.scalar(select(func.sum(RoundProgress.total)).where(RoundProgress.round_id == rnd.id)) == 3
    build.edit_check("USR-001", element="checked, rewritten", change_reason="wrong_type")
    assert _states(rnd.id) == closed
    with across_projects() as session:
        assert session.scalar(select(Round.status).where(Round.id == rnd.id)) == "closed"


def _holders(round_id: int) -> dict[str, int | None]:
    """Return {code: holder id} of a round's checks, by the rule (`parts.holders`)."""
    codes = _round_checks(round_id)
    with across_projects() as session:
        rnd = session.get(Round, round_id)
        return {codes[check_id]: holder for check_id, holder in parts.holders(session, rnd, list(codes)).items()}


def _deciding_acts(round_id: int) -> dict[str, str | None]:
    """Return {code: the act of the part that decides who holds it} of a round's checks (`held`'s `part_id`)."""
    h = held([round_id])
    with across_projects() as session:
        return dict(session.execute(select(Check.code, RoundPart.act).select_from(h)
                                    .join(Check, Check.id == h.c.check_id)
                                    .outerjoin(RoundPart, RoundPart.id == h.c.part_id)).all())


def _rule_rows(round_id: int, node_ids=None, check_ids=None) -> set[tuple]:
    """Return `held`'s (check, holder, part) rows of a round's checks, at the places and of the checks given."""
    h = held([round_id], node_ids, check_ids)
    with across_projects() as session:
        return set(session.execute(select(h.c.check_id, h.c.holder_id, h.c.part_id)).all())


def test_who_holds_a_check_follows_each_act(build, world):
    # An assignment, a member who leaves, a closed round. Mutation: delete
    # `state.post(session, [rnd.id], place)` in parts._act; this test fails at the assignment.
    tester = build.person("tester", "tester")
    section = build.section(checks=("one", "two"))  # USR-001, USR-002
    rnd = build.round()
    assert _holders(rnd.id) == {"USR-001": None, "USR-002": None}
    build.assign(rnd.id, tester, node=section.id)
    assert _holders(rnd.id) == {"USR-001": tester, "USR-002": tester}
    _remove(world, "tester")
    assert _holders(rnd.id) == {"USR-001": None, "USR-002": None}
    owner = person_id("owner")
    build.assign(rnd.id, owner, node=section.id)
    assert _holders(rnd.id) == {"USR-001": owner, "USR-002": owner}
    build.result(rnd.id, "USR-001", "pass")
    build.close(rnd.id)
    assert _holders(rnd.id) == {"USR-001": None, "USR-002": None}  # no one holds a check of a closed round


def test_leaving_a_project_gives_back_the_checks_held_there_alone(build, world):
    # give_back_all_parts wrote its rows by an INSERT the scope does not reach, and gave
    # back the person's checks in every project. Mutation: delete `RoundProgress.project_id == session.info[PROJECT_KEY],`
    # from `ended` in give_back_all_parts; this test fails on the second project's check. The
    # assignment still decides the first project's check, ended by the give-back's row.
    tester = build.person("tester", "tester")
    beta = build.project("beta")
    beta.person("tester", "tester")
    rounds = {}
    for project in (build, beta):
        section = project.section(checks=("held",))
        rounds[project.slug] = project.round().id
        project.assign(rounds[project.slug], tester, node=section.id)
    _remove(world, "tester")
    assert _holders(rounds["alpha"]) == {"USR-001": None}
    assert _deciding_acts(rounds["alpha"]) == {"USR-001": "assign"}  # ended by the give-back's row
    assert _holders(rounds["beta"]) == {"USR-001": tester}
    with across_projects() as session:  # the history: no part was written in the other project
        assert list(session.scalars(select(RoundPart.act).where(RoundPart.round_id == rounds["beta"]))) == ["assign"]


def test_a_member_who_comes_back_holds_their_parts_again(build):
    # The admin's removal ends a membership with no part given back, so the same parts are the person's again
    # when they join again. Mutation: in `state.on_membership_changed`, skip the "joined" branch (return
    # at once); this test fails at its end (the balances).
    admin = build.admin()
    tester = build.person("tester", "tester")
    build.account("tester")
    section = build.section(checks=("held",))  # USR-001
    rnd = build.round()
    build.assign(rnd.id, tester, node=section.id)
    commands_admin.suspend_account(admin, tester, SuspendIn())
    commands_admin.remove_from_all_projects(admin, tester)
    assert _holders(rnd.id) == {"USR-001": None}
    build.person("tester", "tester")
    assert _holders(rnd.id) == {"USR-001": tester}


def test_a_member_who_comes_back_holds_again_the_checks_under_their_section(build):
    # The balances worked out again are the places their parts are on and under, never the round's every place: the
    # check here sits in a branch under the section they hold. Mutation: in `state.on_membership_changed`, rebalance
    # at the parts' own places (`list(tops)`); this test fails at its end (the balances).
    admin = build.admin()
    tester = build.person("tester", "tester")
    build.account("tester")
    section = build.section()
    build.branch(section.id, checks=("held",))  # USR-001
    rnd = build.round()
    build.assign(rnd.id, tester, node=section.id)
    commands_admin.suspend_account(admin, tester, SuspendIn())
    commands_admin.remove_from_all_projects(admin, tester)
    build.person("tester", "tester")
    assert _holders(rnd.id) == {"USR-001": tester}


def test_a_member_who_comes_back_holds_again_the_whole_round_they_held(build):
    # A part on a whole round is on every place, so every balance is worked out again. Mutation: in
    # `state.on_membership_changed`, skip the whole round's branch (`if False:`); this test fails at its end (the
    # balances).
    admin = build.admin()
    tester = build.person("tester", "tester")
    build.account("tester")
    build.section(checks=("held",))  # USR-001
    rnd = build.round()
    build.assign(rnd.id, tester)
    commands_admin.suspend_account(admin, tester, SuspendIn())
    commands_admin.remove_from_all_projects(admin, tester)
    build.person("tester", "tester")
    assert _holders(rnd.id) == {"USR-001": tester}


def test_a_member_the_admin_removes_leaves_the_checks_they_held_to_the_pool(build):
    # The admin's removal gives no part back, so the balances move when the membership ends: the person's
    # balances merge into the pool's. Mutation: in `state.on_membership_changed`, return before the "left" merge; this
    # test fails at its end (the balances).
    admin = build.admin()
    tester = build.person("tester", "tester")
    build.account("tester")
    section = build.section(checks=("held",))  # USR-001
    rnd = build.round()
    build.assign(rnd.id, tester, node=section.id)
    commands_admin.suspend_account(admin, tester, SuspendIn())
    commands_admin.remove_from_all_projects(admin, tester)
    assert _holders(rnd.id) == {"USR-001": None}


def test_a_deactivated_check_held_by_one_who_leaves_waits_in_the_pool(build, world):
    # The give-back writes parts for the round's counted checks alone, so a deactivated check is freed by the
    # end of the membership: the rule reads the holder while a member, and no balance holds it.
    tester = build.person("tester", "tester")
    section = build.section(checks=("held",))  # USR-001
    rnd = build.round()
    build.assign(rnd.id, tester, node=section.id)
    build.check_active("USR-001", False)
    assert _holders(rnd.id) == {"USR-001": tester}
    _remove(world, "tester")
    assert _holders(rnd.id) == {"USR-001": None}


def test_a_closed_rounds_places_keep_the_counts_they_closed_with(build, world):
    # A check added and one deactivated after the close move no count of the closed round's
    # tree. Mutation: in node_page.progress_by_node, read `Check.is_active` again for a closed round; this test fails.
    section = build.section(checks=("checked", "deactivated after"))  # USR-001, USR-002
    rnd = build.round()
    build.result(rnd.id, "USR-001", "pass")
    build.close(rnd.id)
    build.enter(rnd.id)

    def counts():
        with world() as ctx:
            return commands_views.node_page(ctx, section.id).counts

    before = counts()
    build.check(section.id, "added after")
    build.check_active("USR-002", False)
    after = counts()
    assert (before.total, before.tested) == (2, 1)
    assert after == before


def test_the_count_of_my_tasks_is_its_rows(build, world):
    # The frame's count of "My tasks" reads the balances, and gives the rows the page lists:
    # a section in the pool, one assigned, and a ticket; not a section whose checks are all finished. Mutation: in
    # my_tasks._check_groups, drop `RoundProgress.waiting > 0`; this test fails.
    section = build.section(checks=("in the pool",))
    other = build.section("الأصناف", "ITM", checks=("assigned",))
    build.section("الطلبات", "ORD", checks=("finished",))  # ORD-001
    rnd = build.round()
    build.result(rnd.id, "ORD-001", "pass")
    build.assign(rnd.id, person_id("owner"), node=other.id)
    build.ticket(title="t", node=section.id, steps="1. open")
    listed = {p.slug: len(p.checks) + len(p.tickets) + len(p.retests)
              for p in commands_views.my_tasks(proven("owner")).projects}
    with world() as ctx:
        waiting = {p.slug: p.waiting for p in commands_views.counts(ctx).my_projects}
    assert listed["alpha"] >= 2
    assert waiting["alpha"] == listed["alpha"]


def test_a_give_back_ends_a_part_with_one_row_never_one_a_check(build, world):
    # A member who leaves gives back by part. Mutation: write the old row a check
    # (`insert … from_select` over the held checks); this fails on the count.
    tester = build.person("tester", "tester")
    section = build.section(checks=("one", "two", "three"))
    rnd = build.round()
    build.assign(rnd.id, tester, node=section.id)
    with across_projects() as session:
        before = session.scalar(select(func.count()).select_from(RoundPart).where(RoundPart.round_id == rnd.id))
        assigned = session.scalar(select(RoundPart.id).where(RoundPart.round_id == rnd.id, RoundPart.act == "assign"))
    _remove(world, "tester")
    with across_projects() as session:
        new = session.execute(select(RoundPart.act, RoundPart.ends_part_id, RoundPart.node_id, RoundPart.check_id)
                              .where(RoundPart.round_id == rnd.id).order_by(RoundPart.id).offset(before)).all()
    assert new == [("left", assigned, None, None)]
    assert _holders(rnd.id) == {"USR-001": None, "USR-002": None, "USR-003": None}


def test_a_colleagues_part_inside_a_given_back_part_stays_theirs(build):
    # A loses the tester role; the branch B was assigned since stays B's, the other waits in the pool. Mutation:
    # drop `ended.id.is_(None)` from the member join in `held`; A's ended part still holds its checks and this fails.
    a, b = build.person("tester", "tester"), build.person("second", "tester")
    section = build.section()
    build.branch(section.id, "first", checks=("in the first",))  # USR-001
    second = build.branch(section.id, "second", checks=("in the second",))  # USR-002
    rnd = build.round()
    build.assign(rnd.id, a, node=section.id)
    build.assign(rnd.id, b, node=second.id)
    build.roles("tester", "developer")
    assert _holders(rnd.id) == {"USR-001": None, "USR-002": b}


def test_the_rule_is_the_same_for_a_check_a_branch_and_the_round(build):
    # `held` narrowed to a branch or a check gives the rows it gives over the whole round, after
    # an assignment of a section, a give-back of a branch and a take of one of its checks from the pool.
    tester, second = build.person("tester", "tester"), build.person("second", "tester")
    section = build.section()
    first = build.branch(section.id, "first", checks=("أ", "ب"))
    other = build.branch(section.id, "second", checks=("ج", "د"))
    rnd = build.round()
    build.assign(rnd.id, tester, node=section.id)
    build.give_back(rnd.id, node=other.id, reason="not mine", who="tester")
    build.take(rnd.id, "USR-003", who="second")
    whole = _rule_rows(rnd.id)
    assert {holder for _, holder, _ in whole} == {tester, second, None}
    by_branch = _rule_rows(rnd.id, [first.id]) | _rule_rows(rnd.id, [other.id])
    with across_projects() as session:
        nodes = dict(session.execute(select(Check.id, Check.node_id).where(Check.id.in_([c for c, _, _ in whole]))).all())
    by_check = set().union(*(_rule_rows(rnd.id, [nodes[c]], [c]) for c, _, _ in whole))
    assert whole == by_branch == by_check


def test_one_who_leaves_a_place_with_checks_in_the_pool_leaves_one_pool_balance(build, world):
    # The give-back merges the person's balance at a place into the pool's
    # balance there, never beside it. Mutation: in state.merge_holder, merge the person's rows alone (drop
    # `RoundProgress.holder_id.is_(None)`); the removal fails on the balances' unique key.
    tester = build.person("tester", "tester")
    build.section(checks=("assigned", "in the pool"))  # USR-001, USR-002
    rnd = build.round()
    build.assign(rnd.id, tester, "USR-001")
    _remove(world, "tester")
    assert _holders(rnd.id) == {"USR-001": None, "USR-002": None}


def _balances_of(round_id: int, holder_id: int) -> int:
    """Return how many balances of the round the holder keeps."""
    with across_projects() as session:
        return session.scalar(select(func.count()).select_from(RoundProgress).where(
            RoundProgress.round_id == round_id, RoundProgress.holder_id == holder_id))


def _three_taken(build) -> tuple[int, RoundOut]:
    """Make a tester, one section of 3 checks and a round; the tester takes the 3 checks one by one."""
    tester = build.person("tester", "tester")
    build.section(checks=("one", "two", "three"))  # USR-001 to USR-003
    rnd = build.round()
    for code in ("USR-001", "USR-002", "USR-003"):
        build.take(rnd.id, code, who="tester")
    return tester, rnd


def test_one_check_takes_at_one_place_keep_one_balance(build):
    # A holder's parts by one act are one class with one balance; an assignment by another is
    # another class. Mutation: `_act` writes `kept_part_id=None` always (3 balances).
    tester, rnd = _three_taken(build)
    assert _balances_of(rnd.id, tester) == 1
    build.assign(rnd.id, tester, "USR-003")
    assert _balances_of(rnd.id, tester) == 2  # an assignment is another class


def test_a_take_and_an_assignment_by_one_person_keep_two_balances(build):
    # One holder and `done_by`, two acts, two classes; My tasks tells "taken" from "assigned". Mutation:
    # `_class_head` without `RoundPart.act == act`; the assignment joins the take's class and this fails (1, not 2).
    owner = person_id("owner")
    build.section(checks=("taken", "assigned"))  # USR-001, USR-002
    rnd = build.round()
    build.take(rnd.id, "USR-001")
    build.assign(rnd.id, owner, "USR-002")
    assert _holders(rnd.id) == {"USR-001": owner, "USR-002": owner}
    assert _balances_of(rnd.id, owner) == 2


def test_a_class_of_parts_ends_together(build, world):
    # Leaving ends the class's first part, and every check its parts decide waits in the pool, the
    # same after the person joins again. Mutation: `held`'s `ended` joined by `deciding.id`; the 2nd and 3rd checks are
    # the tester's again once they join.
    _tester, rnd = _three_taken(build)
    _remove(world, "tester")
    assert _holders(rnd.id) == {"USR-001": None, "USR-002": None, "USR-003": None}
    build.person("tester", "tester")
    assert _holders(rnd.id) == {"USR-001": None, "USR-002": None, "USR-003": None}


def test_a_take_after_a_class_ended_starts_a_new_one(build, world):
    # Once a class is ended, the next take opens a new one. Mutation: `_class_head` without
    # `ended.id.is_(None)`; the take joins the ended class and its check waits in the pool.
    tester = build.person("tester", "tester")
    build.section(checks=("one", "two"))  # USR-001, USR-002
    rnd = build.round()
    build.take(rnd.id, "USR-001", who="tester")
    _remove(world, "tester")
    build.person("tester", "tester")
    build.take(rnd.id, "USR-002", who="tester")
    assert _holders(rnd.id) == {"USR-001": None, "USR-002": tester}


def test_a_member_whose_classes_ended_is_not_rebalanced_on_coming_back(build, world, monkeypatch):
    # `state.on_membership_changed` reads "not ended" by the class's first part, so a member whose every class was
    # given back holds nothing again. Positive twin: test_a_member_who_comes_back_holds_their_parts_again. Mutation:
    # the handler's `ended` joined by `RoundPart.id`; the second take is not ended by its own id and its round is
    # written again.
    build.person("tester", "tester")
    build.section(checks=("one", "two"))  # USR-001, USR-002
    rnd = build.round()
    for code in ("USR-001", "USR-002"):
        build.take(rnd.id, code, who="tester")
    _remove(world, "tester")
    calls = []
    monkeypatch.setattr(state, "rebalance", lambda *args, **kwargs: calls.append(args))
    build.person("tester", "tester")
    monkeypatch.undo()
    assert calls == []


def _acts(round_id: int) -> dict[tuple, tuple]:
    """Return {(holder, the part's `done_by`): (last act, its check's code, the `done_by`'s last act)} of a round's balances."""
    done_by = select(RoundPart.done_by).where(RoundPart.id == RoundProgress.part_id).scalar_subquery()
    with across_projects() as session:
        rows = session.execute(select(RoundProgress.holder_id, done_by, RoundProgress.last_act_at, Check.code,
                                      RoundProgress.done_by_last_act_at)
                               .outerjoin(Check, Check.id == RoundProgress.last_act_check_id)
                               .where(RoundProgress.round_id == round_id)).all()
    return {(holder, by): tuple(acts) for holder, by, *acts in rows}


def _tested(round_id: int, code: str):
    """Return when the newest result of a check in the round was recorded."""
    with across_projects() as session:
        return session.scalar(select(func.max(Result.tested_at)).join(Check, Check.id == Result.check_id)
                              .where(Result.round_id == round_id, Check.code == code))



def test_a_balances_last_acts_follow_each_act(build, world):
    # Each held balance keeps its holder's newest result there and its part's `done_by`'s apart, the history included;
    # the pool keeps none. The state check at the end of the test compares each balance with the rule as well.
    # Mutations: in `state.post_result`, skip `_acted`; the first assert fails. In `state.merge`, skip `_holder_acted`;
    # the assert after the section's take fails.
    tester = build.person("tester", "tester")
    agent = build.agent("tester", "tester")
    section = build.section(checks=("one", "two", "three"))  # USR-001 to USR-003
    rnd = build.round()
    build.result(rnd.id, "USR-001", who="tester")
    first = _tested(rnd.id, "USR-001")
    assert _acts(rnd.id) == {(tester, tester): (first, "USR-001", first), (None, None): NO_ACTS}
    build.give_back(rnd.id, "USR-001", who="tester")
    assert _acts(rnd.id) == {(None, None): NO_ACTS}
    build.take(rnd.id, node=section.id, who="tester")  # her result before the give-back is hers again
    assert _acts(rnd.id) == {(tester, tester): (first, "USR-001", first)}
    build.take(rnd.id, "USR-002", who=agent)  # the agent's part, in its owner's queue
    build.result(rnd.id, "USR-002", who=agent)
    agents = _tested(rnd.id, "USR-002")
    assert _acts(rnd.id) == {(tester, tester): (first, "USR-001", first), (tester, person_id(agent)): (None, None, agents)}
    build.result(rnd.id, "USR-002", "fail", who="tester", severity="minor")  # hers, in the agent's part
    mine = _tested(rnd.id, "USR-002")
    assert _acts(rnd.id) == {(tester, tester): (first, "USR-001", first),
                             (tester, person_id(agent)): (mine, "USR-002", agents)}
    _remove(world, "tester")
    assert _acts(rnd.id) == {(None, None): NO_ACTS}


def test_a_closed_rounds_balances_keep_no_last_act(build):
    build.person("tester", "tester")
    build.section(checks=("one",))  # USR-001
    rnd = build.round()
    build.result(rnd.id, "USR-001", who="tester")
    build.close(rnd.id)
    assert _acts(rnd.id) == {(None, None): NO_ACTS}


def test_a_language_added_keeps_the_balances_last_acts_reading_no_result(build, world, monkeypatch):
    # A language added moves no result, no holder and no count of a check, so each balance keeps its last acts and no
    # result is read. Mutation: in `state.language_added`, rebalance without `keep_acts`; `_last_acts` is called.
    tester = build.person("tester", "tester")
    build.product_language("العربية")
    build.section(checks=("one", "two"))  # USR-001, USR-002
    rnd = build.round()
    build.result(rnd.id, "USR-001", who="tester")
    first = _tested(rnd.id, "USR-001")
    english = build.product_language("English")
    read = []
    real = state._last_acts
    monkeypatch.setattr(state, "_last_acts", lambda *args: read.append(args) or real(*args))
    with world("owner") as ctx:
        commands_rounds.add_round_language(ctx, rnd.id, RoundLanguageIn(product_language_id=english))
    assert read == []
    assert _acts(rnd.id) == {(tester, tester): (first, "USR-001", first), (None, None): NO_ACTS}


def test_a_tie_of_last_acts_keeps_the_later_check_in_tree_order(build, monkeypatch):
    # Two results of the holder at one moment: the later check in tree order is the last act, whichever was saved last
    # (O93's rule, `_acted` as `_last_acts`). Mutation: in `state._acted`, let every result move it (`mine = true()` for
    # the holder); the earlier check, saved second, is kept and this fails, the state check with it.
    from app.rounds import results as results_engine

    tester = build.person("tester", "tester")
    build.section(checks=("one", "two"))  # USR-001, USR-002
    rnd = build.round()
    build.take(rnd.id, who="tester")
    at = results_engine.utcnow()
    monkeypatch.setattr(results_engine, "utcnow", lambda: at)
    build.result(rnd.id, "USR-002", who="tester")
    build.result(rnd.id, "USR-001", who="tester")
    assert _acts(rnd.id) == {(tester, tester): (at, "USR-002", at)}


def test_a_take_leaves_out_a_result_on_a_check_the_round_no_longer_counts(build):
    # The new holder's results are read on the checks the round counts alone, as `_last_acts` reads them. Mutation: in
    # `state._holder_acted`, drop the join on `CheckState.counted`; the take keeps USR-002's result and this fails.
    tester = build.person("tester", "tester")
    section = build.section(checks=("one", "two"))  # USR-001, USR-002
    rnd = build.round()
    build.result(rnd.id, "USR-001", who="tester")
    build.result(rnd.id, "USR-002", who="tester")
    build.give_back(rnd.id, node=section.id, who="tester")
    build.check_active("USR-002", False)
    build.take(rnd.id, node=section.id, who="tester")
    first = _tested(rnd.id, "USR-001")
    assert _acts(rnd.id) == {(tester, tester): (first, "USR-001", first)}
