"""The check commands and reads: a result's answer, the next check, a check turned off, a batch, a rewrite of an unclear
check, the unclear queue, the search and a check's history."""
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app.views import commands as commands_views
from app.infrastructure import permissions
from app.tickets.models import Ticket
from app.checks.models import Check
from app.checks.shapes import CheckBatch
from app.tickets.shapes import TicketChange
from app.views.shapes import CheckDetail, ResultRecorded, ResultSaved, SearchHits
from app.rounds.shapes import ResultIn, RoundScopeIn
from app.checks.shapes import (CheckCreate, CheckOut, CheckUpdate,
                               StepIn)
from tests.build import AGENT_KEY
from tests.commands.conftest import read_check, read_next, read_tickets, refused
from app.rounds import commands as commands_rounds
from app.workflows import checks as workflows_checks
from app.workflows import record_result as workflows_record_result


@pytest.fixture
def two_checks(build):
    """Return a section of two checks and a running round the owner took: the first one's "next" is the second.

    The owner takes the round: a check is recorded on once it is taken.
    """
    section = build.section(checks=("أول", "ثان"))
    rnd = build.round()
    build.take(rnd.id)
    return SimpleNamespace(id=section.id, round_id=rnd.id)


def _codes(world):
    """Return the codes of every ticket of the project, as the owner lists them."""
    return [row.code for row in read_tickets(world, status="all").rows]


def test_recording_a_result_answers_the_result_and_its_ticket_changes(world, two_checks):
    with world("owner") as ctx:
        out = workflows_record_result.record_result(ctx, two_checks.round_id, "USR-001",
                                            ResultIn(result="fail", severity="major", note="لا يعمل"))
    assert isinstance(out, ResultRecorded) and not isinstance(out, ResultSaved)
    assert (out.result.result, out.result.severity, out.result.tested.by) == ("fail", "major", "ليث")
    assert out.ticket_changes == [TicketChange(code="BUG-001", change="opened")]
    assert "next_target" not in out.model_dump()


def test_the_next_check_is_a_read_of_its_own(world, two_checks):
    assert read_next(world, two_checks.round_id, "USR-001").code == "USR-002"
    with world("owner") as ctx:
        workflows_record_result.record_result(ctx, two_checks.round_id, "USR-001", ResultIn(result="pass"))
        # asked after the save, in the same transaction: it points past the check just saved
        after = commands_rounds.next_check(ctx, two_checks.round_id, "USR-001")
    assert after.code == "USR-002" and after.same_node is True
    assert after.model_dump() == read_check(world, "USR-001").next_target.model_dump()


def test_the_next_check_is_nowhere_once_every_check_is_recorded(build, world):
    build.section(checks=("أول", "ثان"))
    rnd = build.round()
    assert read_next(world, rnd.id, "USR-002").code == "USR-001"
    build.result(rnd.id, "USR-001", "pass")
    build.result(rnd.id, "USR-002", "pass")
    assert read_next(world, rnd.id, "USR-002") is None


def test_the_next_check_needs_a_round_that_exists(build, world):
    build.section(checks=("أول",))
    rnd = build.round()
    assert read_next(world, rnd.id, "USR-001") is None
    with world() as ctx:
        missing = refused(commands_rounds.next_check, ctx, rnd.id + 100, "USR-001")
    assert missing.code == "ROUND_NOT_FOUND"


def test_deactivating_a_check_with_a_person_is_accepted(world, two_checks):
    with world("dev") as ctx:
        off = workflows_checks.set_check_active(ctx, "USR-002", False)
    assert (off.code, off.is_active) == ("USR-002", False)
    assert read_check(world, "USR-002").is_active is False
    assert read_next(world, two_checks.round_id, "USR-001") is None
    with world("dev") as ctx:
        assert workflows_checks.set_check_active(ctx, "USR-002", True).is_active is True


def test_the_policy_is_asked_with_the_person_before_every_check_command(world, two_checks, monkeypatch):
    # Mutation: drop `permissions.require` from `workflows.checks.set_check_active`; this test fails.
    asked = []
    monkeypatch.setattr(permissions, "require", lambda person, roles, command: asked.append((person.key, command)))
    with world("dev") as ctx:
        workflows_checks.set_check_active(ctx, "USR-002", False)
        workflows_checks.create_check(ctx, CheckCreate(node_id=two_checks.id, check_type="boundary", element="ثالث",
                                                      steps=[StepIn(action="أ", expected="ب")]))
        workflows_checks.update_check(ctx, "USR-003", CheckUpdate(element="ثالث معدل", change_reason="wording"))
    with world("owner") as ctx:
        workflows_record_result.record_result(ctx, two_checks.round_id, "USR-001", ResultIn(result="pass"))
    assert asked == [("dev", "set_check_active"), ("dev", "create_check"), ("dev", "update_check"),
                     ("owner", "record_result")]


def test_a_refused_result_writes_nothing(world, two_checks):
    # The block exits cleanly after the refusal, so the commit lands: a row written before the rule refused would stay.
    with world("owner") as ctx:
        refusal = refused(workflows_record_result.record_result, ctx, two_checks.round_id, "USR-001",
                          ResultIn(result="fail", note="لا يعمل"))
    assert refusal.code == "RESULT_SEVERITY_REQUIRED"
    assert read_check(world, "USR-001").current_result is None
    assert _codes(world) == []


def test_the_same_result_with_a_severity_is_recorded(world, two_checks):
    with world("owner") as ctx:
        workflows_record_result.record_result(ctx, two_checks.round_id, "USR-001",
                                      ResultIn(result="fail", severity="major", note="لا يعمل"))
    assert read_check(world, "USR-001").current_result.result == "fail"
    assert _codes(world) == ["BUG-001"]


def _related_ticket_of(world, code):
    """Return the code of the ticket a check names as related, or None."""
    with world() as ctx:
        return ctx.session.scalar(select(Ticket.code).join(Check, Check.related_ticket_id == Ticket.id)
                                  .where(Check.code == code))


def test_a_check_is_made_with_a_related_ticket_named_by_its_code(build, world):
    # Mutation: in tickets.ids_by_code, return {}; the create is refused with TICKET_NOT_FOUND and this fails.
    section = build.section(checks=("أول",))
    bug = build.ticket(title="مرتبط", node=section.id)
    made = build.check(section.id, "ثان", related_ticket_code=bug)
    assert _related_ticket_of(world, made.code) == bug


def test_a_check_takes_a_related_ticket_when_edited_and_loses_it_when_cleared(build, world):
    # Mutation: in tickets.ids_by_code, return {}; the edit is refused with TICKET_NOT_FOUND and this fails.
    section = build.section(checks=("أول",))
    bug = build.ticket(title="مرتبط", node=section.id)
    build.edit_check("USR-001", related_ticket_code=bug)
    assert _related_ticket_of(world, "USR-001") == bug
    build.edit_check("USR-001", related_ticket_code=None)
    assert _related_ticket_of(world, "USR-001") is None


@pytest.mark.parametrize("write", [
    pytest.param(lambda build, node: build.check(node, "ثان", related_ticket_code="BUG-999"), id="create"),
    pytest.param(lambda build, node: build.edit_check("USR-001", related_ticket_code="BUG-999"), id="edit"),
])
def test_an_unknown_related_ticket_is_refused(build, write):
    section = build.section(checks=("أول",))
    assert refused(write, build, section.id).code == "TICKET_NOT_FOUND"


def test_creating_a_check_answers_the_check_not_the_page(build, world):
    section = build.section()
    with world("dev") as ctx:
        created = workflows_checks.create_check(ctx, CheckCreate(
            node_id=section.id, check_type="boundary", element="كلمة المرور", steps=[StepIn(action="أ", expected="ب")]))
    assert isinstance(created, CheckOut) and not isinstance(created, CheckDetail)
    assert created.model_dump() == {"code": "USR-001", "node_id": section.id, "check_kind": "field", "is_active": True,
                                    "current_version": 1, "joined": [], "draft_id": None}


def test_editing_a_check_answers_the_check_not_the_page(build, world):
    build.section(checks=("كلمة المرور",))
    with world("dev") as ctx:
        same = workflows_checks.update_check(ctx, "USR-001", CheckUpdate(check_type="boundary"))
        edited = workflows_checks.update_check(ctx, "USR-001", CheckUpdate(element="كلمة السر", change_reason="wording"))
    assert isinstance(edited, CheckOut) and not isinstance(edited, CheckDetail)
    assert (same.current_version, edited.current_version) == (1, 2)
    assert read_check(world, "usr-001").current.element == "كلمة السر"


def _batch(node_id, *types):
    """Return a batch of one check per type under the node, each with its own element."""
    return CheckBatch(checks=[CheckCreate(node_id=node_id, check_type=check_type, element=f"عنصر {number}",
                                          steps=[StepIn(action="أ", expected="ب")])
                              for number, check_type in enumerate(types, start=1)])


def test_a_batch_is_written_whole(build, world):
    branch = build.branch(build.section().id)
    with world("dev") as ctx:
        made = workflows_checks.create_checks(ctx, _batch(branch.id, "boundary", "boundary", "boundary"))
    assert [check.code for check in made] == ["USR-001", "USR-002", "USR-003"]
    assert [read_check(world, check.code).current.element for check in made] == ["عنصر 1", "عنصر 2", "عنصر 3"]


def test_a_refused_batch_writes_nothing(build, world):
    # Its twin is the batch written whole. Mutation: in create_checks, catch the refusal and `continue`; two checks are
    # written and this goes red.
    branch = build.branch(build.section().id)
    with world("dev") as ctx:
        refusal = refused(workflows_checks.create_checks, ctx, _batch(branch.id, "boundary", "nope", "boundary"))
    assert (refusal.code, refusal.params["number"], refusal.params["element"]) == ("CHECK_BATCH_REFUSED", 2, "عنصر 2")
    with world() as ctx:
        assert commands_views.library(ctx, branch.id, None).checks == []
    with world("dev") as ctx:
        # the codes were rolled back with the checks
        assert workflows_checks.create_check(ctx, _batch(branch.id, "boundary").checks[0]).code == "USR-001"


def test_a_rewrite_of_an_unclear_check_must_change_its_text(build, world, two_checks):
    build.result(two_checks.round_id, "USR-001", "unclear", note="أين؟")
    with world("dev") as ctx:
        refusal = refused(workflows_checks.rewrite_unclear_check, ctx, "USR-001",
                          CheckUpdate(element="أول", change_note="في الأعلى"))
    assert refusal.code == "CHECK_TEXT_UNCHANGED"
    # the twin: a new element is version 2, its reason "unclear" and its note the answer
    with world("dev") as ctx:
        assert workflows_checks.rewrite_unclear_check(
            ctx, "USR-001", CheckUpdate(element="الأول", change_note="في الأعلى")).current_version == 2
    current = read_check(world, "USR-001").current
    assert (current.change_reason, current.change_note) == ("unclear", "في الأعلى")


def test_the_unclear_queue_lists_a_check_marked_unclear(build, world, two_checks):
    build.result(two_checks.round_id, "USR-001", "unclear", note="ما المقصود؟")
    with world() as ctx:
        assert [q.code for q in commands_rounds.unclear_queue(ctx)] == ["USR-001"]


def test_a_blank_search_finds_nothing(world, two_checks):
    with world() as ctx:
        assert [hit.code for hit in commands_views.search(ctx, "ثان").checks] == ["USR-002"]
        assert commands_views.search(ctx, "  ") == SearchHits(checks=[], tickets=[])


def test_the_search_finds_checks_and_tickets(build, world):
    section = build.section(checks=("Card number",))
    build.ticket(title="Card refused", node=section.id, steps="1. Pay")
    build.ticket(kind="feature", title="Card wallet, after BUG-001", node=section.id, severity="minor")
    with world() as ctx:
        found = commands_views.search(ctx, "card")
        by_code = commands_views.search(ctx, "BUG-0")
    assert [hit.code for hit in found.checks] == ["USR-001"]
    assert sorted(t.code for t in found.tickets) == ["BUG-001", "FEA-001"]
    # the newer feature names the bug in its title; the ticket whose code matches comes first
    assert [t.code for t in by_code.tickets] == ["BUG-001", "FEA-001"]


@pytest.mark.parametrize(("who", "may"), [("owner", True), ("sara", False), ("dev", False), (AGENT_KEY, False)])
def test_the_frame_says_who_may_record_a_result(build, world, who, may):
    # the owner holds the tester role; a human developer is no tester, and neither is the agent, which holds the developer
    # role alone here
    build.person("sara", "developer")
    with world(who) as ctx:
        assert ("record_result" in commands_views.bootstrap(ctx).allowed_commands) is may


def test_the_unclear_queue_covers_every_running_round_once_per_check(build, world):
    build.section(checks=("أول", "ثان", "ثالث"))
    chrome, firefox = build.environment("Chrome"), build.environment("Firefox")
    one, two = build.rounds(environments=[chrome, firefox])
    build.result(one.id, "USR-001", "unclear", note="سؤال أقدم")
    build.result(two.id, "USR-001", "unclear", note="سؤال أحدث")
    build.result(one.id, "USR-002", "unclear", note="سؤال الأولى")
    # a check passed in one round and unclear in the other is still in the queue; a closed round's question is not
    build.result(two.id, "USR-002", "pass")
    only_third = RoundScopeIn(kind="list", check_codes=["USR-003"])
    old = build.round(environments=[chrome], build="old", scope=only_third)
    build.result(old.id, "USR-003", "unclear", note="جولة مغلقة")
    build.close(old.id)
    with world() as ctx:
        queue = commands_rounds.unclear_queue(ctx)
    assert [(q.code, q.question) for q in queue] == [("USR-001", "سؤال أحدث"), ("USR-002", "سؤال الأولى")]
    # the twin: the round that holds the closed round's question, while it runs, adds the check
    reopened = build.round(environments=[firefox], build="old", scope=only_third)
    build.result(reopened.id, "USR-003", "unclear", note="جولة جارية")
    with world() as ctx:
        assert [q.code for q in commands_rounds.unclear_queue(ctx)] == ["USR-001", "USR-002", "USR-003"]


def _twelve_rounds(build, section):
    """Run 12 rounds, each closed; the check passes in the first alone. Return the rounds, oldest first."""
    build.check(section.id, "أول")
    first = build.round()
    build.result(first.id, "USR-001", "pass")
    build.close(first.id)
    rounds = [first]
    for _ in range(11):
        rnd = build.round()
        build.close(rnd.id)
        rounds.append(rnd)
    return rounds


def test_the_check_page_carries_its_newest_ten_rounds(build, world):
    # The history held a row for every round of the project, oldest first. Mutation: the page
    # reads every round as before; the test fails, and the budget's bytes of the check page go over by name.
    rounds = _twelve_rounds(build, build.section())
    page = read_check(world, "USR-001")
    assert [row.round_number for row in page.history] == [r.number for r in rounds[:1:-1]]
    assert page.history_total == 12
    assert [row.result for row in page.history] == [None] * 10


def test_the_round_in_view_keeps_its_result(build, world):
    # the twin: the round in view is older than the history's page, and its result is still the page's
    rounds = _twelve_rounds(build, build.section())
    build.enter(rounds[0].id)
    page = read_check(world, "USR-001")
    assert page.current_result.result == "pass"
    assert rounds[0].id not in {row.round_id for row in page.history}


def test_the_history_reads_its_next_ten(build, world):
    rounds = _twelve_rounds(build, build.section())
    with world() as ctx:
        more = commands_views.check_history(ctx, "USR-001", offset=10)
    assert [(row.round_number, row.result and row.result.result) for row in more.rows] == [
        (rounds[1].number, None), (rounds[0].number, "pass")]
    assert (more.total, more.offset) == (12, 10)


def test_the_history_of_a_check_that_does_not_exist_is_refused(build, world):
    build.section(checks=("أول",))
    with world() as ctx:
        assert refused(commands_views.check_history, ctx, "USR-999").code == "CHECK_NOT_FOUND"
