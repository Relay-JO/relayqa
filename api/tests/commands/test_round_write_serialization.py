"""Concurrent round writes read the round, the check and the holder as they are once the project's lock is theirs."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event, current_thread
from time import monotonic

import pytest
from sqlalchemy import func, select, text

from app.rounds import commands as round_commands
from app.workflows import checks as workflows_checks
from app.workflows import record_result as workflows_record_result
from app.workflows import releases as workflows_releases
from app.workflows import rounds as workflows_rounds
from app.infrastructure.errors import DomainError
from app.rounds.models import (
    CheckState,
    Result,
    Round,
    RoundLanguage,
    RoundPart,
    RoundPrerequisite,
    RoundProgress,
    StepResult,
)
from app.tickets.models import Ticket, TimelineEvent
from app.infrastructure.models import Notification
from app.rounds.shapes import PartAssign, PartGiveBack, PartIn, ResultIn, RoundCreate, RoundLanguageIn, RoundUpdate
from app.checks.shapes import (CheckCreate, CheckUpdate,
                               StepIn)
from app.infrastructure import counters
from app.tickets import stability_patterns
from app.rounds import state
from app.checks.checks import get_check
from app.rounds.rounds import get_round
from app.projects.write_lock import hold_write_lock
from tests.build import person_id
from tests.commands.conftest import wait_for_contender, while_the_first_is_held

FAIL = ResultIn(result="fail", severity="major", note="Synthetic failure")


@pytest.fixture
def running(build):
    """A running round over two sections of one check each: {"round": id, "code": the first check, "other": its node}."""
    first = build.section("Synthetic first section", "FST")
    second = build.section("Synthetic second section", "SND")
    code = build.check(first.id).code
    build.check(second.id)
    return {"round": build.round().id, "code": code, "node": first.id, "other": second.id}


@pytest.fixture
def second_tester(build):
    """Return the key of a second tester of the project."""
    build.person("second-tester", "tester")
    return "second-tester"


def _effects(world, round_id):
    """Read every committed effect a round write can leave, so a refused write cannot hide one."""
    with world() as ctx:
        s = ctx.session
        rnd = s.get(Round, round_id)
        return {
            "round": (rnd.status, rnd.closed_at, rnd.checks_total, rnd.release_id, rnd.name),
            "results": [(r.check_id, r.result, r.check_version, r.is_latest) for r in s.scalars(
                select(Result).where(Result.round_id == round_id).order_by(Result.id))],
            "steps": s.scalar(select(func.count()).select_from(StepResult)),
            "tickets": [t.code for t in s.scalars(select(Ticket).order_by(Ticket.id))],
            "events": s.scalar(select(func.count()).select_from(TimelineEvent)),
            "notifications": s.scalar(select(func.count()).select_from(Notification)),
            "states": [tuple(row) for row in s.execute(
                select(CheckState.check_id, CheckState.outcome, CheckState.counted, CheckState.partial)
                .where(CheckState.round_id == round_id).order_by(CheckState.check_id))],
            "balances": sorted(tuple(row) for row in s.execute(
                select(RoundProgress.node_id, RoundProgress.holder_id, RoundProgress.total, RoundProgress.tested,
                       RoundProgress.passed, RoundProgress.failed, RoundProgress.waiting)
                .where(RoundProgress.round_id == round_id))),
            "parts": [(p.node_id, p.holder_id, p.act) for p in s.scalars(
                select(RoundPart).where(RoundPart.round_id == round_id).order_by(RoundPart.id))],
            "languages": sorted(s.scalars(select(RoundLanguage.product_language_id)
                                          .where(RoundLanguage.round_id == round_id))),
            "prerequisites": s.scalar(select(func.count()).select_from(RoundPrerequisite)
                                      .where(RoundPrerequisite.round_id == round_id)),
        }


def _while_the_winner_holds(world, winner, winner_act, contender, load, contender_act):
    """Run a contender that loaded its round and check first, while the winner holds the project lock and acts.

    The contender is released only once the winner holds the lock, and the winner acts only once the contender waits
    for it: it waits at its first protected read with the fix, after its checks without it. Return both outcomes.
    """
    loaded, start = Event(), Event()
    contender_pid = []

    def contend():
        try:
            with world(contender) as ctx:
                ctx.session.execute(text("SET LOCAL statement_timeout = '10s'"))
                contender_pid.append(ctx.session.scalar(text("SELECT pg_backend_pid()")))
                kept = load(ctx)  # the identity map holds weakly: the stale objects live while the contender acts
                loaded.set()
                assert start.wait(15), "the winner did not take the lock"
                answer = contender_act(ctx)
                assert kept is not None
                return answer
        except DomainError as refused:
            return refused

    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(contend)
        try:
            assert loaded.wait(15), "the contender did not load its round"
            with world(winner) as ctx:
                ctx.session.execute(text("SET LOCAL statement_timeout = '5s'"))
                hold_write_lock(ctx.session)
                start.set()
                wait_for_contender(contender_pid[0], future)
                won = winner_act(ctx)
        finally:
            start.set()
        return won, future.result(timeout=15)


def _load_round(running):
    """Return a loader that holds the running round in the contender's session."""
    def load(ctx):
        kept = [get_round(ctx.session, running["round"])]
        assert kept[0].status == "running"
        return kept
    return load


def _load_round_and_check(running):
    """Return a loader that holds the running round and its first check, active at version 1, in the session."""
    def load(ctx):
        kept = [get_round(ctx.session, running["round"]), get_check(ctx.session, running["code"])]
        assert kept[0].status == "running"
        assert kept[1].is_active and kept[1].current_version == 1
        return kept
    return load


def _close(running):
    return lambda ctx: workflows_rounds.close_round(ctx, running["round"])


def _save(build, running):
    """Arrange nothing; return a result's save and the refusal of a close that won."""
    return lambda ctx: workflows_record_result.record_result(ctx, running["round"], running["code"], FAIL), "ROUND_NONE_RUNNING"


def _add_language(build, running):
    """Add a product language; return its addition to the round and the refusal of a close that won."""
    french = build.product_language("Synthetic French")
    return (lambda ctx: round_commands.add_round_language(
        ctx, running["round"], RoundLanguageIn(product_language_id=french)), "ROUND_CLOSED")


def _take(build, running):
    """Arrange nothing; return a take of the first place and the refusal of a close that won."""
    return (lambda ctx: round_commands.take_part(ctx, running["round"], PartIn(node_id=running["node"])),
            "ROUND_NONE_RUNNING")


def _assign(build, running):
    """Arrange nothing; return an assignment of the first place to the owner and the refusal of a close that won."""
    return (lambda ctx: round_commands.assign_part(
        ctx, running["round"], PartAssign(node_id=running["node"], person_id=person_id("owner"))), "ROUND_NONE_RUNNING")


def _give_back(build, running):
    """Take the first place; return its giving back and the refusal of a close that won."""
    build.take(running["round"], node=running["node"])
    return (lambda ctx: round_commands.give_back_part(
        ctx, running["round"], PartGiveBack(node_id=running["node"], reason="Synthetic reason")), "ROUND_NONE_RUNNING")


def _update(build, running):
    """Arrange nothing; return the round's rename and the refusal of a close that won."""
    return (lambda ctx: round_commands.update_round(
        ctx, running["round"], RoundUpdate(release_id=None, name="Synthetic renamed", build=None)), "ROUND_CLOSED")


def _prerequisite(build, running):
    """Write a prerequisite; return its tick and the refusal of a close that won."""
    prerequisite = build.prerequisite(running["node"], "Synthetic account")
    return lambda ctx: round_commands.tick_prerequisite(ctx, running["round"], prerequisite, True), "ROUND_NONE_RUNNING"


@pytest.mark.parametrize("arrange", [_save, _add_language, _take, _assign, _give_back, _update, _prerequisite],
                         ids=lambda arrange: arrange.__name__.strip("_"))
def test_a_write_holding_a_running_round_is_refused_once_the_close_wins(world, build, running, arrange):
    act, refusal = arrange(build, running)
    parts_before = _effects(world, running["round"])["parts"]
    closed, refused = _while_the_winner_holds(world, "owner", _close(running), "owner", _load_round(running), act)
    assert closed.status == "closed"
    assert isinstance(refused, DomainError), "the write committed in a round closed before it"
    assert refused.code == refusal
    after = _effects(world, running["round"])
    assert after["results"] == [] and after["tickets"] == [] and after["parts"] == parts_before
    assert after["languages"] == [] and after["prerequisites"] == 0 and after["round"][4] is None


def test_a_save_that_wins_is_counted_by_the_close_waiting_for_it(build, world, running):
    build.take(running["round"], running["code"])  # a check is recorded on once it is taken
    saved, closed = _while_the_winner_holds(
        world, "owner", lambda ctx: workflows_record_result.record_result(ctx, running["round"], running["code"], FAIL),
        "owner", _load_round(running), _close(running))
    assert saved.result.result == "fail" and [c.change for c in saved.ticket_changes] == ["opened"]
    assert not isinstance(closed, DomainError), closed
    after = _effects(world, running["round"])
    assert after["round"][0] == "closed" and after["round"][2] == 2
    assert [(outcome, counted) for _check, outcome, counted, _partial in after["states"]] == [("fail", True)]
    assert sum(row[3] for row in after["balances"]) == 1 and sum(row[5] for row in after["balances"]) == 1
    assert [row[1] for row in after["balances"]] == [None] * len(after["balances"])  # no one holds a check of a closed round


def test_a_second_close_holding_a_running_round_is_refused(world, running):
    first, second = _while_the_winner_holds(world, "owner", _close(running), "owner", _load_round(running),
                                            _close(running))
    assert isinstance(second, DomainError), "two closes both acted as the close"
    assert second.code == "ROUND_CLOSED"
    with world() as ctx:
        assert get_round(ctx.session, running["round"]).closed_at == first.closed_at


def test_a_save_holding_an_old_check_reads_the_deactivation_that_won(world, running):
    deactivated, refused = _while_the_winner_holds(
        world, "dev", lambda ctx: workflows_checks.set_check_active(ctx, running["code"], False),
        "owner", _load_round_and_check(running),
        lambda ctx: workflows_record_result.record_result(ctx, running["round"], running["code"], ResultIn(result="pass")))
    assert deactivated.code == running["code"]
    assert isinstance(refused, DomainError), "a result was saved on a check deactivated before it"
    assert refused.code == "CHECK_INACTIVE"
    assert _effects(world, running["round"])["results"] == []


def test_a_save_holding_an_old_check_names_the_version_that_won(build, world, running):
    build.take(running["round"], running["code"])  # a check is recorded on once it is taken
    rewrite = CheckUpdate(element="Synthetic rewritten element", change_reason="other", change_note="Synthetic reason")
    _rewritten, saved = _while_the_winner_holds(
        world, "dev", lambda ctx: workflows_checks.update_check(ctx, running["code"], rewrite),
        "owner", _load_round_and_check(running),
        lambda ctx: workflows_record_result.record_result(ctx, running["round"], running["code"], ResultIn(result="pass")))
    assert not isinstance(saved, DomainError), saved
    with world() as ctx:
        assert get_check(ctx.session, running["code"]).current_version == 2
    assert _effects(world, running["round"])["results"][0][2] == 2, "the result names a version replaced before it"


def test_a_rewrite_waiting_for_a_save_leaves_the_result_on_its_own_version(build, world, running):
    build.take(running["round"], running["code"])  # a check is recorded on once it is taken
    rewrite = CheckUpdate(element="Synthetic rewritten element", change_reason="other", change_note="Synthetic reason")
    _saved, rewritten = _while_the_winner_holds(
        world, "owner", lambda ctx: workflows_record_result.record_result(ctx, running["round"], running["code"],
                                                                ResultIn(result="pass")),
        "dev", lambda ctx: [get_check(ctx.session, running["code"])],
        lambda ctx: workflows_checks.update_check(ctx, running["code"], rewrite))
    assert not isinstance(rewritten, DomainError), rewritten
    with world() as ctx:
        check_id = get_check(ctx.session, running["code"]).id
    assert _effects(world, running["round"])["results"] == [(check_id, "pass", 1, True)]


def test_a_take_holding_the_pool_is_refused_once_another_tester_took_the_part(world, running, second_tester):
    take = PartIn(node_id=running["node"])
    _taken, refused = _while_the_winner_holds(
        world, "owner", lambda ctx: round_commands.take_part(ctx, running["round"], take),
        second_tester, _load_round(running), lambda ctx: round_commands.take_part(ctx, running["round"], take))
    assert isinstance(refused, DomainError), "two testers both took one free part"
    assert refused.code == "HELD_BY_ANOTHER"
    assert _effects(world, running["round"])["parts"] == [(running["node"], person_id("owner"), "take")]


def test_two_testers_take_two_free_parts_at_once(world, running, second_tester):
    taken, other = _while_the_winner_holds(
        world, "owner", lambda ctx: round_commands.take_part(ctx, running["round"], PartIn(node_id=running["node"])),
        second_tester, _load_round(running),
        lambda ctx: round_commands.take_part(ctx, running["round"], PartIn(node_id=running["other"])))
    assert not isinstance(other, DomainError), other
    holders = {node: holder for node, holder, _act in _effects(world, running["round"])["parts"]}
    assert len(set(holders.values())) == 2 and set(holders) == {running["node"], running["other"]}


def test_a_second_identical_rewrite_of_an_unclear_check_is_refused(world, running):
    rewrite = CheckUpdate(element="Synthetic clearer element", change_note="Synthetic answer")
    first, second = _while_the_winner_holds(
        world, "dev", lambda ctx: workflows_checks.rewrite_unclear_check(ctx, running["code"], rewrite),
        "dev", lambda ctx: [get_check(ctx.session, running["code"])],
        lambda ctx: workflows_checks.rewrite_unclear_check(ctx, running["code"], rewrite))
    assert first.code == running["code"]
    assert isinstance(second, DomainError), "a rewrite that wrote no version reported success"
    assert second.code == "CHECK_TEXT_UNCHANGED"


def _new_check(section):
    """Return the creation of a second check at the section."""
    return lambda ctx: workflows_checks.create_check(ctx, CheckCreate(
        node_id=section, check_type="boundary", element="Synthetic second check",
        steps=[StepIn(action="Synthetic action", expected="Synthetic result")]))


def _total(world, round_id):
    """Return the checks a round counts, as the rounds page shows them."""
    with world() as ctx:
        return next(r for r in round_commands.round_list(ctx).rounds if r.id == round_id).counts.total


def test_a_check_created_as_a_round_starts_is_in_it(build, world, monkeypatch):
    # Mutation: `write_lock.hold_write_lock` returns at once; `wait_for_contender` fails: the second ended before it waited.
    section = build.section("Synthetic section", "SYN")
    build.check(section.id)
    started, created = while_the_first_is_held(
        world, monkeypatch, state, "_insert_balances",
        ("owner", lambda ctx: round_commands.start_rounds(ctx, RoundCreate())), ("dev", _new_check(section.id)))
    assert created.code == "SYN-002"
    assert _total(world, started[0].id) == 2


def test_a_check_deactivated_as_a_round_starts_is_out_of_its_count(build, world, monkeypatch):
    # Mutation: `write_lock.hold_write_lock` returns at once; `wait_for_contender` fails: the second ended before it waited.
    section = build.section("Synthetic section", "SYN")
    code = build.check(section.id).code
    started, deactivated = while_the_first_is_held(
        world, monkeypatch, state, "_insert_balances",
        ("owner", lambda ctx: round_commands.start_rounds(ctx, RoundCreate())),
        ("dev", lambda ctx: workflows_checks.set_check_active(ctx, code, False)))
    assert deactivated.is_active is False
    assert _total(world, started[0].id) == 0


def test_a_check_created_as_a_round_closes_is_not_in_it(build, world, monkeypatch):
    # The close's balances and the row locks it holds also make the second wait, so no mutation of the lock turns this
    # test red; it holds the outcome: the closed round counts one check, in its total and its balances.
    section = build.section("Synthetic section", "SYN")
    build.check(section.id)
    rnd = build.round().id
    closed, created = while_the_first_is_held(
        world, monkeypatch, stability_patterns, "round_closed",
        ("owner", lambda ctx: workflows_rounds.close_round(ctx, rnd)), ("dev", _new_check(section.id)))
    assert (closed.status, created.code) == ("closed", "SYN-002")
    with world() as ctx:
        balanced = ctx.session.scalar(select(func.sum(RoundProgress.total)).where(RoundProgress.round_id == rnd))
    assert (closed.counts.total, balanced) == (1, 1)


def test_a_release_is_not_marked_released_as_a_round_starts_in_it(build, world, monkeypatch):
    # Mutation: delete `hold_write_lock` from `workflows.releases.mark_released`; `wait_for_contender` fails: the second
    # ended before it waited, and the release is released with a round running.
    build.check(build.section("Synthetic section", "SYN").id)
    release = build.release("2.4")
    build.verdict(release)
    started, refusal = while_the_first_is_held(
        world, monkeypatch, counters, "take_many",
        ("owner", lambda ctx: round_commands.start_rounds(ctx, RoundCreate(release_id=release))),
        ("owner", lambda ctx: workflows_releases.mark_released(ctx, release)))
    assert (refusal.code, refusal.params) == ("RELEASE_ROUND_RUNNING", {"number": started[0].number})


# Mutation: take the numbers after `overlapping_rounds` in start_rounds, and let `hold_write_lock` return at once; this test
# fails: the second round starts beside the first. Each alone leaves the other protection standing (the project's write
# lock; the counter's row), and the test stays green.
def test_overlapping_rounds_started_at_once_give_one_round_and_the_other_is_refused(world, build, monkeypatch):
    build.section()
    start = ("owner", lambda ctx: round_commands.start_rounds(ctx, RoundCreate()))
    started, refusal = while_the_first_is_held(world, monkeypatch, counters, "take_many", start, start)
    assert [r.number for r in started] == [1]
    assert isinstance(refusal, DomainError), "the second round started beside the first"
    assert refusal.code == "ROUND_OVERLAPS"
    with world("owner") as ctx:
        assert [r.number for r in round_commands.round_list(ctx).rounds] == [1]
