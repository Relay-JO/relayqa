"""Tickets: the commands' answers, the world's member and the policy asked first; who may move which status, the reply
that hands the ball back, parent and child tickets, the board and its lanes, read through the commands."""
from datetime import timedelta

import pytest

from app.infrastructure import permissions
from app.tickets import commands as commands_tickets
from app.infrastructure.db import utcnow
from app.infrastructure.errors import DomainError
from app.tickets.shapes import TicketAction, TicketCreate, TicketDetail, TicketList, TicketOut
from app.checks.shapes import StepIn
from app.tickets import tickets as engine
from tests.build import CHECK_ELEMENT
from tests.commands.conftest import read_board, read_round_page, read_ticket, read_tickets, refused


@pytest.fixture
def checked_bug(build):
    """Open a bug on the check USR-001 as the owner; return its code."""
    build.section(checks=(CHECK_ELEMENT,))
    return build.ticket(check="USR-001")


def _new_bug(node, title="x"):
    """Return the request that opens a bug on the section."""
    return TicketCreate(kind="bug", steps_to_reproduce="1. افتح الشاشة", title=title, node_id=node, severity="major")


def _codes(world):
    """Return the codes of every bug, as the owner reads the bugs' tab."""
    return [row.code for row in read_tickets(world, status="all").rows]


def _closed(world, before=None):
    """Return a page of the closed tickets as the owner reads it: the first, or the one after the ticket `before`."""
    with world("owner") as ctx:
        return commands_tickets.closed_tickets(ctx, before)


def _cards(board):
    """Return the board's cards by their code."""
    return {card.code: card for card in board.cards}


def _mine(world, code, who):
    """Return whether the board's card of the ticket is `mine` and `pool` for the person."""
    card = _cards(read_board(world, who))[code]
    return card.mine, card.pool


def _lane(page, status):
    """Return the codes of one lane of a ticket page's strip."""
    return [t.code for lane in page.lanes if lane.status == status for t in lane.tickets]


def _lane_mine(world, code, who):
    """Return whether each ticket of the lanes on the ticket's page is in the person's My tasks, by its code."""
    return {t.code: t.mine for lane in read_ticket(world, code, who).lanes for t in lane.tickets}


def _board_codes(board):
    """Return the codes of the board's cards, in the board's order."""
    return [card.code for card in board.cards]


def test_creating_an_ticket_answers_the_ticket_not_the_page(world, items_section):
    with world("owner") as ctx:
        out = commands_tickets.create_ticket(ctx, _new_bug(items_section.id))
        out_owner = ctx.person.id
    assert isinstance(out, TicketOut) and not isinstance(out, TicketDetail)
    assert out.model_dump() == {"code": "BUG-001", "kind": "bug", "status": "new",
                                "ball": {"people": [out_owner], "owners": False}, "assignee_id": None, "priority": "soon", "severity": "major", "close_reason": None}


def test_an_action_answers_the_ticket_after_it(world, items_section):
    with world("owner") as ctx:
        code = commands_tickets.create_ticket(ctx, _new_bug(items_section.id)).code
        out = commands_tickets.act_on_ticket(ctx, code, TicketAction(action="request_info", body="أي متصفح؟"))
        owner_id = ctx.person.id
    assert (out.status, out.ball.model_dump()) == ("needs_info", {"people": [owner_id], "owners": False})
    with world("owner") as ctx:
        closed = commands_tickets.act_on_ticket(ctx, code, TicketAction(action="close", close_reason="fixed"))
    assert (closed.status, closed.ball.model_dump(), closed.close_reason) == (
        "closed", {"people": [], "owners": False}, "fixed")


def test_a_world_without_a_member_is_refused(build, world):
    with pytest.raises(DomainError) as refused:
        with world(None):
            pytest.fail("the world opened with no person")
    assert refused.value.code == "PROJECT_NOT_FOUND"
    build.person("sara", name="سارة")
    with pytest.raises(DomainError) as stranger:
        with world("sara"):
            pytest.fail("the world opened for a person who is no member")
    assert (stranger.value.code, stranger.value.params) == ("PROJECT_NOT_FOUND", {"slug": "alpha"})


def test_a_write_with_a_person_is_accepted(world, items_section):
    with world("owner") as ctx:
        assert ctx.person.key == "owner"
        commands_tickets.create_ticket(ctx, _new_bug(items_section.id))
    assert _codes(world) == ["BUG-001"]


def test_a_read_needs_a_member_too(world, items_section):
    with world("owner") as ctx:
        commands_tickets.create_ticket(ctx, _new_bug(items_section.id))
    with pytest.raises(DomainError) as refused:
        with world(None):
            pytest.fail("the world opened for a read with no person")
    assert refused.value.code == "PROJECT_NOT_FOUND"
    with world("owner") as ctx:
        assert commands_tickets.ticket_page(ctx, "BUG-001").code == "BUG-001"
        assert isinstance(commands_tickets.ticket_list(ctx, commands_tickets.TicketFilters()), TicketList)


def test_a_failed_command_writes_nothing(world, items_section):
    # the only thing that keeps the first ticket out is that a failed block does not commit
    with world("owner") as ctx:
        commands_tickets.create_ticket(ctx, _new_bug(items_section.id, "stays"))
    with pytest.raises(DomainError) as missing:
        with world("owner") as ctx:
            commands_tickets.create_ticket(ctx, _new_bug(items_section.id, "goes"))
            commands_tickets.act_on_ticket(ctx, "BUG-099", TicketAction(action="comment", body="x"))
    assert missing.value.code == "TICKET_NOT_FOUND"
    assert _codes(world) == ["BUG-001"]


def _refuse_everything(person, roles, command):
    """Stand in for the policy: refuse every command."""
    raise DomainError("PERMISSION_DENIED", command=command, roles=[])


def _engine_must_not_be_reached(*args, **kwargs):
    """Stand in for the engine: fail the test when it is reached."""
    raise AssertionError("the engine ran before the policy was asked")


def test_the_policy_is_asked_before_every_command(world, items_section, monkeypatch):
    with world("owner") as ctx:
        commands_tickets.create_ticket(ctx, _new_bug(items_section.id))
    with monkeypatch.context() as patched:
        patched.setattr(permissions, "require", _refuse_everything)
        # the runner rolls a refusal back too, so "nothing was written" alone would not prove the order: the engine
        # itself must never be reached
        patched.setattr(engine, "create_ticket", _engine_must_not_be_reached)
        patched.setattr(engine, "apply_action", _engine_must_not_be_reached)
        with pytest.raises(DomainError) as create:
            with world("owner") as ctx:
                commands_tickets.create_ticket(ctx, _new_bug(items_section.id, "second"))
        assert create.value.params == {"command": "create_ticket", "roles": []}
        with pytest.raises(DomainError) as act:
            with world("developer") as ctx:
                commands_tickets.act_on_ticket(ctx, "BUG-001", TicketAction(action="comment", body="x"))
        assert act.value.params == {"command": "act_on_ticket", "roles": []}
    assert _codes(world) == ["BUG-001"]
    assert [e.event_type for e in read_ticket(world, "BUG-001").events] == ["opened"]


def test_with_todays_policy_both_commands_are_accepted(world, items_section):
    with world("owner") as ctx:
        commands_tickets.create_ticket(ctx, _new_bug(items_section.id))
        commands_tickets.act_on_ticket(ctx, "BUG-001", TicketAction(action="comment", body="x"))
    assert [e.event_type for e in read_ticket(world, "BUG-001").events] == ["opened", "comment"]


def test_the_page_and_the_list_answer_todays_shapes(world, items_section):
    with world("owner") as ctx:
        commands_tickets.create_ticket(ctx, _new_bug(items_section.id))
        owner_id = ctx.person.id
    page = read_ticket(world, "bug-001")
    tab = read_tickets(world, kind="bug")
    assert isinstance(page, TicketDetail) and page.ball.model_dump() == {"people": [owner_id], "owners": False}
    assert [r.code for r in tab.rows] == ["BUG-001"] and tab.total == 1


def test_an_ticket_names_the_build_and_environment_of_its_round(build, world):
    section = build.section(checks=(CHECK_ELEMENT,))
    environment = build.environment("Windows 11")
    started = build.round(environments=(environment,), build="2.4.1", name="Receipt hotfix")
    build.result(started.id, "USR-001", "fail", severity="major", note="x")
    build.ticket(node=section.id)
    opened = read_ticket(world, "BUG-001").opened_round
    plain = read_ticket(world, "BUG-002").opened_round
    assert (opened.id, opened.number, opened.title, opened.build, opened.environment) == (
        started.id, started.number, "Receipt hotfix · Windows 11", "2.4.1", "Windows 11")
    assert plain is None


def test_a_ticket_opened_by_a_fail_keeps_its_round(build, world):
    # The round is the ticket's own column, held equal to its result's round by the database.
    # Mutation: `create_ticket` writes `result.round_id - 1`; the save is refused by fk_tickets_found_round_is_the_results.
    section = build.section(checks=(CHECK_ELEMENT,))
    environments = [build.environment(name) for name in ("Windows", "macOS")]
    first, second = build.rounds(environments=environments)
    build.result(second.id, "USR-001", "fail", severity="major", note="x")
    build.ticket(node=section.id)
    assert read_ticket(world, "BUG-001").opened_round.id == second.id
    assert read_ticket(world, "BUG-002").opened_round is None  # the twin: a bug opened by hand has none
    assert first.id != second.id


def test_each_kind_numbers_with_its_own_prefix(build, items_section):
    codes = [build.ticket(kind=k, node=items_section.id) for k in ("bug", "enhancement", "feature", "enhancement")]
    assert codes == ["BUG-001", "ENH-001", "FEA-001", "ENH-002"]


def test_the_owner_cannot_start_a_fix(build, checked_bug):
    assert refused(build.act, checked_bug, "start_fix", who="owner").code == "PERMISSION_DENIED"


def test_a_developer_cannot_close(build, checked_bug):
    assert refused(build.act, checked_bug, "close", who="dev", close_reason="fixed").code == "PERMISSION_DENIED"


def test_status_must_allow_the_action(build, checked_bug):
    assert refused(build.act, checked_bug, "ready_for_retest").code == "TICKET_ACTION_NOT_ALLOWED"
    assert refused(build.act, checked_bug, "reopen", who="owner", body="x").code == "TICKET_ACTION_NOT_ALLOWED"


def test_ready_for_retest_needs_the_commit_and_keeps_it(build, world, checked_bug):
    build.act(checked_bug, "start_fix")
    assert refused(build.act, checked_bug, "ready_for_retest", body="أُصلح").code == "TICKET_COMMIT_REQUIRED"
    assert refused(build.act, checked_bug, "ready_for_retest", commit_ref="  ").code == "TICKET_COMMIT_REQUIRED"
    # the twin: with the commit it moves, the ticket keeps it, and the event carries it before the text
    build.act(checked_bug, "ready_for_retest", commit_ref="a1b2c3d", body="أُصلح")
    page = read_ticket(world, checked_bug)
    assert (page.status, page.commit_ref) == ("awaiting_retest", "a1b2c3d")
    assert page.events[-1].body == "a1b2c3d\n\nأُصلح"


def _verdict(world, code, fixed, **fields):
    """Give the retest verdict on the ticket as the owner, who holds the tester role; answer the ticket."""
    with world("owner") as ctx:
        return commands_tickets.retest_verdict(ctx, code, fixed, "2.4.1", **fields)


def _awaiting_retest(build, kind):
    """Open a ticket of this kind as the owner, fix it as the developer, and answer its code."""
    code = build.ticket(kind=kind, node=build.section().id)
    build.act(code, "start_fix")
    build.act(code, "ready_for_retest", commit_ref="a1b2c3d", body="أُصلح")
    return code


# Mutation: in `transitions.verdict_action`, take the row of the other kind; both asserts fail.
@pytest.mark.parametrize(("kind", "closed_as"), [("bug", "fixed"), ("feature", "done")])
def test_the_retest_verdict_closes_a_bug_as_fixed_and_a_feature_as_done(build, world, kind, closed_as):
    code = _awaiting_retest(build, kind)
    answer = _verdict(world, code, True)
    assert (answer.status, answer.close_reason) == ("closed", closed_as)
    assert read_ticket(world, code).events[-1].event_type == closed_as


# Mutation: in `transitions.verdict_action`, take the row of the other kind; the event types differ and this fails.
@pytest.mark.parametrize(("kind", "event"), [("bug", "not_fixed"), ("enhancement", "not_done")])
def test_a_negative_retest_verdict_reopens_the_ticket_and_needs_what_was_seen(build, world, kind, event):
    code = _awaiting_retest(build, kind)
    assert refused(_verdict, world, code, False).code == "TICKET_BODY_REQUIRED"
    answer = _verdict(world, code, False, note="الزر ما زال رمادياً")
    assert answer.status == "reopened"
    assert read_ticket(world, code).events[-1].event_type == event


def test_a_retest_verdict_is_refused_to_who_holds_no_tester_role(build, world):
    code = _awaiting_retest(build, "bug")
    with world("dev") as ctx:
        assert refused(commands_tickets.retest_verdict, ctx, code, True, "2.4.1").code == "PERMISSION_DENIED"


def test_close_needs_a_reason(build, checked_bug):
    assert refused(build.act, checked_bug, "close", who="owner").code == "CLOSE_REASON_REQUIRED"


def test_owner_reply_to_info_request_returns_previous_status(build, world, checked_bug):
    build.act(checked_bug, "start_fix")
    after = build.act(checked_bug, "request_info", body="هل في سجل التدقيق سطر؟")
    assert after.status == "needs_info" and after.ball.owners is False and len(after.ball.people) == 1
    reply = build.act(checked_bug, "comment", who="owner", body="لا يوجد")
    assert reply.status == "in_progress" and reply.ball.owners is False
    assert [e.event_type for e in read_ticket(world, checked_bug).events] == [
        "opened", "start_fix", "request_info", "reply"]


def test_developer_comment_does_not_move_status(build, checked_bug):
    build.act(checked_bug, "request_info", body="سؤال")
    after = build.act(checked_bug, "comment", body="ملاحظة إضافية")
    assert after.status == "needs_info"


def test_full_lifecycle_and_allowed_actions(build, world, checked_bug):
    code = checked_bug
    assert "start_fix" in read_ticket(world, code, "dev").allowed_actions
    assert "start_fix" not in read_ticket(world, code).allowed_actions
    build.act(code, "start_fix")
    build.act(code, "ready_for_retest", commit_ref="a1b2c3d", body="أُصلح")
    closed = build.act(code, "close", who="owner", close_reason="by_design", resolution="لا إجراء")
    assert closed.status == "closed" and read_ticket(world, code).allowed_actions == [
        "comment", "reopen", "set_severity", "set_priority"]
    reopened = build.act(code, "reopen", who="owner", body="عاد")
    assert reopened.status == "reopened"


def test_child_ticket_shows_under_parent_in_list(build, world, checked_bug):
    node = read_ticket(world, checked_bug).node_id
    child = build.ticket(parent_code=checked_bug, check="USR-001")
    build.ticket(node=node)
    rows = read_tickets(world).rows
    assert [(r.code, r.depth) for r in rows] == [("BUG-001", 0), ("BUG-002", 1), ("BUG-003", 0)]
    parent = read_ticket(world, checked_bug)
    assert [c.code for c in parent.children] == [child]
    assert parent.events[-1].event_type == "child_opened"


def test_list_filters_and_status_counts_in_one_response(build, world, checked_bug):
    build.person("tester", "tester")
    build.ticket(severity="minor", node=read_ticket(world, checked_bug).node_id, who="tester")
    build.act("BUG-002", "close", who="owner", close_reason="fixed")
    data = read_tickets(world)
    assert data.open_count == 1 and data.total == 2
    assert data.status_counts == {"new": 1, "closed": 1}
    assert [r.code for r in read_tickets(world, status="closed").rows] == ["BUG-002"]
    assert [r.code for r in read_tickets(world, status="all", opened_by="tester").rows] == ["BUG-002"]
    assert [r.code for r in read_tickets(world, status="all", severity="minor").rows] == ["BUG-002"]


def test_the_tickets_waiting_for_me_answer_the_person_who_asks(build, world, checked_bug):
    build.act(checked_bug, "request_info", body="سؤال")
    mine = read_tickets(world, "owner", status="all", scope="mine")
    assert [w.code for w in mine.rows] == [checked_bug]
    # the tickets page answers the person who asks: the question waits for an owner, not for the developer
    assert read_tickets(world, "dev", status="all", scope="mine").rows == []


def test_the_round_page_counts_the_open_tickets_by_severity(build, world, checked_bug):
    build.act(checked_bug, "request_info", body="سؤال")
    assert read_round_page(world).open_by_severity == {"major": 1}


def test_a_bug_written_directly_needs_its_steps(build, world, items_section):
    assert refused(build.ticket, node=items_section.id, steps=None).code == "TICKET_STEPS_TO_REPRODUCE_REQUIRED"
    assert refused(build.ticket, node=items_section.id, steps="  ").code == "TICKET_STEPS_TO_REPRODUCE_REQUIRED"
    # the twin: a bug with its steps keeps them
    bug = build.ticket(node=items_section.id, steps="1. افتح الشاشة")
    assert read_ticket(world, bug).steps_to_reproduce == "1. افتح الشاشة"


def test_no_kind_but_a_bug_has_steps(build, items_section):
    assert refused(build.ticket, kind="feature", node=items_section.id,
                   steps_to_reproduce="1. x").code == "TICKET_STEPS_TO_REPRODUCE_BUG_ONLY"
    # the twin: a feature with none opens
    assert build.ticket(kind="feature", node=items_section.id) == "FEA-001"


def test_a_bug_keeps_the_release_it_was_found_in(build, world, items_section):
    release = build.release("2.4")
    bug = build.ticket(node=items_section.id, found_in_release_id=release)
    assert read_ticket(world, bug).found_in_release == "2.4"
    # the twin: a bug that names none says none
    other = build.ticket(node=items_section.id)
    assert read_ticket(world, other).found_in_release is None


def test_only_a_bug_names_a_release(build, items_section):
    release = build.release("2.4")
    assert refused(build.ticket, kind="feature", node=items_section.id,
                   found_in_release_id=release).code == "TICKET_FOUND_IN_RELEASE_BUG_ONLY"
    assert build.ticket(kind="feature", node=items_section.id) == "FEA-001"


def test_a_ticket_names_only_a_release_of_its_project(build, items_section):
    beta = build.project("beta")
    beta_release = beta.release("9.9")
    assert refused(build.ticket, node=items_section.id,
                   found_in_release_id=beta_release).code == "RELEASE_NOT_FOUND"
    own = build.release("2.4")
    assert build.ticket(node=items_section.id, found_in_release_id=own) == "BUG-001"


def test_a_bug_from_a_scenario_takes_its_steps_up_to_the_failed_one(build, world):
    section = build.section("البيع", "SAL")
    build.check(section.id, "بيع كامل", check_type="scenario", check_kind="scenario",
                steps=[StepIn(action=f"خطوة {i}", expected=f"متوقَّع {i}") for i in range(1, 5)])
    rnd = build.round()
    saved = build.result(rnd.id, "SAL-001", "fail", severity="major", note="سقط",
                         steps=[{"step_no": 1, "result": "pass"}, {"step_no": 2, "result": "fail", "note": "زر معطّل", "severity": "major"}])
    bug = read_ticket(world, saved.ticket_changes[0].code)
    assert bug.steps_to_reproduce == ("1. خطوة 1\n   Expected: متوقَّع 1\n"
                                      "2. خطوة 2\n   Expected: متوقَّع 2\n"
                                      "Seen: زر معطّل")


def test_a_bug_from_a_field_check_takes_its_one_step(build, world):
    section = build.section("الدخول", "LOG")
    build.check(section.id)
    rnd = build.round()
    saved = build.result(rnd.id, "LOG-001", "fail", severity="major", note="قُبلت")
    bug = read_ticket(world, saved.ticket_changes[0].code)
    assert bug.steps_to_reproduce == "1. اكتب 3 أحرف\n   Expected: رسالة رفض\nSeen: قُبلت"


def test_the_ticket_page_carries_the_boards_lanes(build, world, items_section, monkeypatch):
    waiting, closed, parked = (build.ticket(kind=kind, node=items_section.id) for kind in ("bug", "bug", "enhancement"))
    build.act(closed, "close", who="owner", close_reason="cannot_reproduce")
    build.act(parked, "defer", who="owner", body="لاحقاً")
    page = read_ticket(world, waiting)
    # a reopened lane waits for a ticket in it; the closed lane and the deferred ticket stand after the open ones
    assert [lane.status for lane in page.lanes] == ["new", "needs_info", "in_progress", "awaiting_retest", "closed", "deferred"]
    assert (_lane(page, "new"), _lane(page, "closed"), _lane(page, "deferred")) == ([waiting], [closed], [parked])
    build.act(closed, "reopen", who="owner", body="عاد")
    assert [lane.status for lane in read_ticket(world, waiting).lanes][3] == "reopened"
    # the twin: 31 days on, a ticket closed that long ago is in no lane, and the deferred one of any age stays
    build.act(waiting, "start_fix")
    build.act(waiting, "ready_for_retest", commit_ref="a1b2c3d")
    build.act(waiting, "fixed", who="owner", build="1")
    later = utcnow() + timedelta(days=31)
    monkeypatch.setattr("app.tickets.tickets.utcnow", lambda: later)
    page = read_ticket(world, parked)
    assert _lane(page, "closed") == [] and _lane(page, "deferred") == [parked]
    # a closed ticket older than 30 days is in no lane: its strip shows the lanes with none ringed
    old = read_ticket(world, waiting)
    assert waiting not in [t.code for lane in old.lanes for t in lane.tickets]


def test_a_lanes_ticket_says_whether_it_is_in_the_persons_my_tasks(build, world, items_section):
    first, second = (build.ticket(node=items_section.id) for _ in range(2))
    build.act(first, "take")
    mine = _lane_mine(world, second, "dev")
    assert (mine[first], mine[second]) == (True, False)


def test_a_closed_lane_ticket_is_mine_for_who_worked_on_it(build, world, items_section):
    shut, other = (build.ticket(node=items_section.id) for _ in range(2))
    build.act(shut, "close", who="owner", close_reason="cannot_reproduce")
    # the owner opened and closed the closed one; the developer did neither
    assert (_lane_mine(world, other, "owner")[shut], _lane_mine(world, other, "dev")[shut]) == (True, False)


def test_the_board_holds_the_open_the_closed_of_30_days_and_the_deferred(build, world, items_section, monkeypatch):
    waiting, closed, parked, old = (build.ticket(kind=kind, node=items_section.id)
                                    for kind in ("bug", "bug", "enhancement", "bug"))
    build.act(closed, "close", who="owner", close_reason="cannot_reproduce")
    build.act(parked, "defer", who="owner", body="لاحقاً")
    build.act(old, "close", who="owner", close_reason="cannot_reproduce")
    assert sorted(_board_codes(read_board(world))) == sorted([waiting, closed, parked, old])
    # the twin: 31 days on, the closed ones leave the board, and the deferred one of any age stays
    later = utcnow() + timedelta(days=31)
    monkeypatch.setattr("app.tickets.tickets.utcnow", lambda: later)
    assert sorted(_board_codes(read_board(world))) == sorted([waiting, parked])


def test_a_closed_card_carries_its_close_and_its_place(build, world, items_section):
    waiting, closed = (build.ticket(node=items_section.id) for _ in range(2))
    build.act(closed, "close", who="owner", close_reason="cannot_reproduce")
    cards = _cards(read_board(world))
    card = cards[closed]
    assert (card.status, card.close_reason, card.kind) == ("closed", "cannot_reproduce", "bug")
    assert card.closed_at is not None and cards[waiting].closed_at is None
    assert (card.crumbs[0].title, card.check_code, card.parent_code, card.reopen_count) == (
        "الأصناف", None, None, 0)


def test_the_board_marks_each_card_mine_or_pool(build, world, items_section):
    asked, fresh = build.ticket(node=items_section.id), build.ticket(node=items_section.id)
    build.act(asked, "request_info", body="سؤال")  # waits for the owner who opened it
    flags = {c.code: (c.mine, c.pool) for c in read_board(world, "owner").cards}
    # the owner is the pool's owner too, so the new ticket waits for the owner as well as in the pool
    assert flags == {asked: (True, False), fresh: (True, True)}
    # the twin: for the developer the question is nobody's of his, and the new ticket is still in the pool
    assert {c.code: (c.mine, c.pool) for c in read_board(world, "dev").cards} == {
        asked: (False, False), fresh: (False, True)}


def test_the_board_counts_all_mine_and_the_pool(build, world, items_section):
    asked = build.ticket(node=items_section.id)
    build.ticket(node=items_section.id)
    build.act(asked, "request_info", body="سؤال")  # waits for the owner who opened it
    counts = read_board(world, "owner").scope_counts
    assert (counts.all, counts.mine, counts.pool) == (2, 2, 1)


def test_a_closed_ticket_is_mine_for_who_opened_fixed_or_gave_the_verdict(build, world, items_section):
    build.person("tester", "tester")
    code = build.ticket(node=items_section.id, who="tester")
    build.act(code, "start_fix")
    build.act(code, "ready_for_retest", commit_ref="a1b2c3d")
    build.act(code, "fixed", who="tester", build="1")  # the retest waits in its opener's queue while they are a tester
    assert read_ticket(world, code).status == "closed"
    # the tester opened it and gave the verdict, the developer marked the fix ready; the owner did none of these
    assert [_mine(world, code, who) for who in ("owner", "dev", "tester")] == [(False, False), (True, False), (True, False)]


@pytest.mark.parametrize(("kind", "verdict"), [("bug", "fixed"), ("enhancement", "done")])
def test_a_verdict_alone_makes_a_closed_ticket_mine(build, world, items_section, kind, verdict):
    # the developer opens it and marks the fix ready, so the owner's only act on it is the verdict (the pool owner holds
    # the retest of a ticket a developer opened)
    code = build.ticket(kind=kind, node=items_section.id, who="dev")
    build.act(code, "start_fix")
    build.act(code, "ready_for_retest", commit_ref="a1b2c3d")
    build.act(code, verdict, who="owner", build="1")
    assert read_ticket(world, code).status == "closed" and _mine(world, code, "owner") == (True, False)


def test_a_comment_alone_does_not_make_a_closed_ticket_mine(build, world, items_section):
    commented = build.ticket(node=items_section.id)
    build.act(commented, "comment", body="رأيته")
    build.act(commented, "close", who="owner", close_reason="cannot_reproduce")
    assert (_mine(world, commented, "owner"), _mine(world, commented, "dev")) == ((True, False), (False, False))
    # the twin: a bug the developer opens and the owner closes is the developer's too
    opened = build.ticket(node=items_section.id, who="dev")
    build.act(opened, "close", who="owner", close_reason="cannot_reproduce")
    assert (_mine(world, opened, "owner"), _mine(world, opened, "dev")) == ((True, False), (True, False))


def test_a_deferred_ticket_is_mine_for_who_deferred_it(build, world, items_section):
    build.person("tester", "tester")
    code = build.ticket(kind="enhancement", node=items_section.id, who="dev")
    build.act(code, "defer", who="owner", body="لاحقاً")
    assert [_mine(world, code, who) for who in ("owner", "dev", "tester")] == [(True, False), (True, False), (False, False)]


def test_the_mine_count_counts_the_open_tickets_alone(build, world, items_section):
    build.ticket(node=items_section.id)
    shut = build.ticket(node=items_section.id)
    build.act(shut, "close", who="owner", close_reason="cannot_reproduce")
    board = read_board(world)
    # the card of the closed ticket is `mine`, the count beside Mine is not
    assert [c.mine for c in board.cards] == [True, True] and board.scope_counts.mine == 1


def test_the_board_carries_the_monitor(build, world, items_section):
    build.ticket(node=items_section.id)
    board = read_board(world)
    assert set(board.monitor) == {"bug", "enhancement", "feature"}
    assert board.monitor["bug"].open == 1 == board.kind_counts["bug"].open


def test_the_closed_page_pages_newest_first(build, world, items_section, monkeypatch):
    monkeypatch.setattr("app.tickets.tickets.CLOSED_PAGE_SIZE", 2)
    codes = [build.ticket(node=items_section.id) for _ in range(3)]
    for code in codes:
        build.act(code, "close", who="owner", close_reason="cannot_reproduce")
    build.ticket(node=items_section.id)  # an open ticket is never on the closed page
    first = _closed(world)
    assert [c.code for c in first.cards] == codes[:0:-1] and first.next_before_id is not None
    # the twin: the page after it holds the one left, and it says there is no more
    last = _closed(world, first.next_before_id)
    assert [c.code for c in last.cards] == [codes[0]] and last.next_before_id is None


def test_a_paused_tickets_page_and_card_carry_the_pause(build, world, checked_bug):
    # the page and the board's card tell the pause; an unpaused ticket tells none
    code = checked_bug
    build.act(code, "start_fix")
    assert read_ticket(world, code).pause is None
    assert _cards(read_board(world))[code].paused_at is None
    build.act(code, "pause", body="أنتظر الجواب", reached="الخطوة 2")
    page = read_ticket(world, code)
    assert (page.status, page.pause.by, page.pause.by_kind, page.pause.reason,
            page.pause.reached) == ("in_progress", "المبرمج", "human", "أنتظر الجواب", "الخطوة 2")
    assert _cards(read_board(world))[code].paused_at == page.pause.at
    build.act(code, "resume")
    assert read_ticket(world, code).pause is None


def test_the_tickets_read_of_every_kind_lists_each_kind_and_a_kind_alone_lists_its_own(build, world):
    # Mutation: in `tickets.list_tickets`, drop the `ALL_KINDS` test; the read of "all" lists no ticket.
    build.ticket(kind="bug")
    build.ticket(kind="enhancement")
    build.ticket(kind="feature")
    with world() as ctx:
        everything = commands_tickets.ticket_list(ctx, commands_tickets.TicketFilters(kind="all"))
        enhancements = commands_tickets.ticket_list(ctx, commands_tickets.TicketFilters(kind="enhancement"))
    assert sorted(row.kind for row in everything.rows) == ["bug", "enhancement", "feature"]
    assert [row.kind for row in enhancements.rows] == ["enhancement"]
