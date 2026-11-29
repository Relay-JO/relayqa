"""Checks and results: a text edit is a new version, a result's history in a round, the latest counts, and the tickets a result opens."""
import threading

import pytest
from sqlalchemy.exc import IntegrityError

from app.views import commands as commands_views
from app.projects.world import in_project
from app.tickets import commands as commands_tickets
from app.rounds.shapes import ResultIn
from app.checks.shapes import StepIn
from tests.build import SECTION_TITLE, proven
from tests.commands.conftest import (read_check, read_counts, read_next, read_node_checks, read_rounds, read_ticket,
                                     refused)
from app.rounds import commands as commands_rounds
from app.workflows import record_result as workflows_record_result


@pytest.fixture
def screen(build):
    section = build.section(SECTION_TITLE, "USR")
    return build.branch(section.id, "مستخدمو المحطة")


def test_editing_check_text_creates_version_two_and_old_result_keeps_version_one(build, world, screen):
    build.check(screen.id, action="اكتب 3 أحرف")
    rnd = build.round()
    build.result(rnd.id, "USR-001", "pass")
    build.edit_check("USR-001", steps=[{"action": "اكتب 3 أحرف واللوحة إنجليزية", "expected": "رسالة إنجليزية"}],
                     change_reason="wrong_steps")
    detail = read_check(world, "USR-001")
    assert detail.current.version == 2
    assert [v.version for v in detail.versions] == [1, 2]
    assert detail.versions[0].steps[0].action == "اكتب 3 أحرف"
    assert detail.history[0].result.check_version == 1


def test_saving_the_same_text_again_is_not_a_new_version(build, world, screen):
    build.check(screen.id, action="اكتب 3 أحرف")
    build.edit_check("USR-001", steps=[{"action": "اكتب 3 أحرف واللوحة إنجليزية", "expected": "رسالة إنجليزية"}],
                     change_reason="wrong_steps")
    build.edit_check("USR-001", element="كلمة المرور")
    assert read_check(world, "USR-001").current.version == 2


# ── the reason for the change ──


def test_a_changed_check_type_is_a_text_change_with_its_own_reason(build, world, screen):
    # "wrong check type": the type is part of the text the server compares, so changing it
    # alone makes a new version and asks for a reason; this one says the type was the mistake
    build.check(screen.id)
    assert refused(build.edit_check, "USR-001", check_type="display").code == "CHANGE_REASON_REQUIRED"
    build.edit_check("USR-001", check_type="display", change_reason="wrong_type")
    current = read_check(world, "USR-001").current
    assert current.version == 2 and current.check_type == "display"
    assert current.change_reason == "wrong_type"


def test_a_text_change_saves_its_reason_and_the_check_page_returns_it(build, world, screen):
    build.check(screen.id)
    build.edit_check("USR-001", element="كلمة السر", change_reason="wrong_steps",
                     change_note="  الاسم في الشاشة تغيّر  ")
    first, second = read_check(world, "USR-001").versions
    assert (first.change_reason, first.change_note) == (None, None)
    assert (second.change_reason, second.change_note) == ("wrong_steps", "الاسم في الشاشة تغيّر")


def test_a_text_change_without_a_reason_is_refused_and_writes_no_version(build, world, screen):
    build.check(screen.id)
    assert refused(build.edit_check, "USR-001", element="كلمة السر").code == "CHANGE_REASON_REQUIRED"
    assert read_check(world, "USR-001").current.version == 1


def test_an_unknown_reason_is_refused(build, screen):
    build.check(screen.id)
    assert refused(build.edit_check, "USR-001", element="كلمة السر", change_reason="whim").code == "CHANGE_REASON_UNKNOWN"


def test_other_needs_a_note_and_is_saved_with_one(build, world, screen):
    build.check(screen.id)
    bare = {"element": "كلمة السر", "change_reason": "other", "change_note": "   "}
    assert refused(build.edit_check, "USR-001", **bare).code == "CHANGE_REASON_NOTE_REQUIRED"
    build.edit_check("USR-001", **{**bare, "change_note": "طلب العميل"})
    noted = read_check(world, "USR-001")
    assert (noted.current.version, noted.versions[1].change_note) == (2, "طلب العميل")


def test_a_change_of_no_text_writes_no_version_and_needs_no_reason(build, world, screen):
    build.check(screen.id)
    # the same text with no reason, then with one: neither is a version, and the reason is not kept anywhere
    build.edit_check("USR-001", element="كلمة المرور")
    build.edit_check("USR-001", element="كلمة المرور", change_reason="wording")
    assert [(v.version, v.change_reason) for v in read_check(world, "USR-001").versions] == [(1, None)]


def test_field_check_has_exactly_one_step(build, world, screen):
    two = (StepIn(action="أ", expected="ب"), StepIn(action="ج", expected="د"))
    assert refused(build.check, screen.id, "x", steps=two).code == "CHECK_FIELD_ONE_STEP"
    scenario = build.check(screen.id, "بيع كامل", check_kind="scenario", check_type="scenario", steps=two)
    assert len(read_check(world, scenario.code).current.steps) == 2


def test_an_unknown_check_type_is_refused(build, screen):
    one = (StepIn(action="أ", expected="ب"),)
    assert refused(build.check, screen.id, "x", check_type="nope", steps=one).code == "CHECK_TYPE_UNKNOWN"


def test_a_result_needs_a_running_round(build, screen):
    build.check(screen.id)
    closed = build.round()
    build.close(closed.id)
    assert refused(build.result, closed.id, "USR-001", "pass").code == "ROUND_NONE_RUNNING"


def test_fail_needs_a_severity(build, screen):
    build.check(screen.id)
    rnd = build.round()
    assert refused(build.result, rnd.id, "USR-001", "fail").code == "RESULT_SEVERITY_REQUIRED"


def test_an_unknown_result_is_refused(build, screen):
    build.check(screen.id)
    rnd = build.round()
    assert refused(build.result, rnd.id, "USR-001", "maybe").code == "RESULT_VALUE_UNKNOWN"


def test_a_pass_with_a_severity_is_refused(build, screen):
    build.check(screen.id)
    rnd = build.round()
    assert refused(build.result, rnd.id, "USR-001", "pass", severity="minor").code == "RESULT_SEVERITY_NOT_ASKED"
    build.result(rnd.id, "USR-001", "fail", severity="minor")


def test_a_note_takes_major_or_minor_and_never_blocker(build, screen):
    build.check(screen.id)
    rnd = build.round()
    r = refused(build.result, rnd.id, "USR-001", "note", severity="blocker", note="x", ticket_kind="enhancement")
    assert r.code == "RESULT_NOTE_SEVERITY_NOT_ALLOWED"
    build.result(rnd.id, "USR-001", "note", severity="major", note="x", ticket_kind="enhancement")


def test_a_pass_step_takes_no_severity(build, screen):
    steps = (StepIn(action="أ", expected="ب"), StepIn(action="ج", expected="د"))
    build.check(screen.id, "بيع", check_kind="scenario", check_type="scenario", steps=steps)
    rnd = build.round()
    r = refused(build.result, rnd.id, "USR-001", "pass", steps=[{"step_no": 1, "result": "pass", "severity": "minor"},
                                                                 {"step_no": 2, "result": "pass"}])
    assert r.code == "RESULT_SEVERITY_NOT_ASKED"


def test_a_note_step_takes_major_or_minor_and_never_blocker(build, screen):
    steps = (StepIn(action="أ", expected="ب"), StepIn(action="ج", expected="د"))
    build.check(screen.id, "بيع", check_kind="scenario", check_type="scenario", steps=steps)
    rnd = build.round()
    r = refused(build.result, rnd.id, "USR-001", "note", note="x", steps=[{"step_no": 1, "result": "note",
                                                                           "severity": "blocker",
                                                                           "ticket_kind": "enhancement"},
                                                                          {"step_no": 2, "result": "pass"}])
    assert r.code == "RESULT_NOTE_SEVERITY_NOT_ALLOWED"
    build.result(rnd.id, "USR-001", "fail", note="x", steps=[{"step_no": 1, "result": "fail", "severity": "blocker"},
                                                             {"step_no": 2, "result": "pass"}])


def test_the_lookups_say_which_results_take_a_severity_and_which_a_note_takes(world):
    with world("owner") as ctx:
        lookups = commands_views.bootstrap(ctx).lookups
    assert {r.code for r in lookups.results if r.takes_severity} == {"fail", "note"}
    assert {s.code: s.for_note for s in lookups.severities} == {"blocker": False, "major": True, "minor": True}


def test_a_resave_in_the_same_round_is_the_latest_and_the_history_shows_one_round(build, world, screen):
    build.check(screen.id)
    rnd = build.round()
    build.result(rnd.id, "USR-001", "pass", note="أول")
    build.result(rnd.id, "USR-001", "na", note="ثانٍ")
    detail = read_check(world, "USR-001")
    assert detail.current_result.result == "na" and detail.current_result.note == "ثانٍ"
    assert len([h for h in detail.history if h.result]) == 1


def test_fail_opens_one_ticket_and_resaving_does_not_duplicate(build, world, screen):
    build.check(screen.id)
    rnd = build.round()
    saved = build.result(rnd.id, "USR-001", "fail", severity="major", note="حُفظت كلمة مرور قصيرة")
    assert saved.model_dump()["ticket_changes"] == [{"code": "BUG-001", "change": "opened"}]
    again = build.result(rnd.id, "USR-001", "fail", severity="blocker", note="ما زال")
    assert again.ticket_changes == []
    ticket = read_ticket(world, "BUG-001")
    assert ticket.check_code == "USR-001" and ticket.severity == "major" and ticket.status == "new"
    assert ticket.opened_round.number == 1
    assert ticket.title.startswith("USR-001 · كلمة المرور: حُفظت")


def test_a_rounds_result_judges_no_ticket(build, world, screen):
    build.check(screen.id)
    build.check(screen.id, "آخر")
    rnd = build.round()
    build.result(rnd.id, "USR-001", "fail", severity="major")
    build.result(rnd.id, "USR-002", "fail", severity="minor")
    for code in ("BUG-001", "BUG-002"):
        _fixed(build, code)
    assert build.result(rnd.id, "USR-001", "pass").ticket_changes == []
    assert build.result(rnd.id, "USR-002", "fail", severity="minor",
                        note="لم يُصلح").ticket_changes == []  # covered: no new bug
    assert [read_ticket(world, code).status for code in ("BUG-001", "BUG-002")] == ["awaiting_retest"] * 2


def test_pass_does_not_close_ticket_that_is_not_awaiting_retest(build, world, screen):
    build.check(screen.id)
    rnd = build.round()
    build.result(rnd.id, "USR-001", "fail", severity="major")
    assert build.result(rnd.id, "USR-001", "pass").ticket_changes == []
    assert read_ticket(world, "BUG-001").status == "new"


def test_inactive_check_cannot_take_a_result_and_leaves_counts(build, world, screen):
    build.check(screen.id)
    build.check(screen.id, "ب")
    rnd = build.round()
    build.check_active("USR-002", False)
    assert refused(build.result, rnd.id, "USR-002", "pass").code == "CHECK_INACTIVE"
    assert read_counts(world, screen.id).total == 1


def test_a_check_under_a_disabled_branch_takes_no_result(build, world, screen):
    # A running round holds no check under a disabled section or branch, so it takes no result
    # there. Mutations: in services/results.check_save, delete the CHECK_PLACE_INACTIVE refusal (200 for 409); in
    # check_detail, `place_is_live=True` (True is False). This test fails on each.
    build.check(screen.id)  # USR-001
    rnd = build.round()
    build.node_active(screen.id, False)
    assert refused(build.result, rnd.id, "USR-001", "pass").code == "CHECK_PLACE_INACTIVE"
    assert read_check(world, "USR-001").place_is_live is False
    build.node_active(screen.id, True)
    build.result(rnd.id, "USR-001", "pass")
    assert read_check(world, "USR-001").place_is_live is True


def test_check_page_neighbours_and_position(build, world, screen):
    for name in ("أ", "ب", "ج"):
        build.check(screen.id, name)
    middle = read_check(world, "USR-002")
    assert (middle.prev_code, middle.next_code) == ("USR-001", "USR-003")
    assert (middle.position, middle.siblings_total) == (2, 3)


def test_scenario_step_results_are_saved(build, screen):
    steps = (StepIn(action="أ", expected="ب"), StepIn(action="ج", expected="د"))
    build.check(screen.id, "بيع", check_kind="scenario", check_type="scenario", steps=steps)
    rnd = build.round()
    body = {"steps": [{"step_no": 1, "result": "pass"}, {"step_no": 2, "result": "fail", "note": "x", "severity": "major"}]}
    saved = build.result(rnd.id, "USR-001", "fail", severity="major", **body)
    assert [s.result for s in saved.result.steps] == ["pass", "fail"]
    r = refused(build.result, rnd.id, "USR-001", "pass", steps=[{"step_no": 3, "result": "pass"}])
    assert r.code == "RESULT_STEP_OUT_OF_RANGE"


def test_search_by_code_and_text(build, world, screen):
    build.check(screen.id, "كلمة المرور", action="اكتب 3 أحرف")
    build.check(screen.id, "اسم المستخدم", action="اترك الحقل فارغاً")
    with world("owner") as ctx:
        by_code = commands_views.search(ctx, "usr-002")
        by_text = commands_views.search(ctx, "فارغاً")
        empty = commands_views.search(ctx, "")
    assert [h.code for h in by_code.checks] == ["USR-002"]
    assert [h.code for h in by_text.checks] == ["USR-002"]
    assert (empty.checks, empty.tickets) == ([], [])


def test_save_and_next_walks_untested_checks_then_the_next_branch_under_the_same_parent(build, world):
    section = build.section(SECTION_TITLE, "USR")
    first, second = build.branch(section.id, "مستخدمو المحطة"), build.branch(section.id, "حسابات اللوحة")
    other_section = build.section("الأصناف", "ITM")
    for _ in range(3):
        build.check(first.id)            # USR-001..003
    build.check(second.id)               # USR-004
    build.check(other_section.id)           # ITM-001 — another section: never a destination from USR
    assert read_check(world, "USR-001").next_target is None  # no running round: nothing to walk
    rnd = build.round()

    # starting at USR-002: the next untested case AFTER it comes first (USR-003, not the first in the branch)
    build.result(rnd.id, "USR-002", "pass")
    assert read_next(world, rnd.id, "USR-002").model_dump() == {
        "code": "USR-003", "node_id": first.id, "node_title": "مستخدمو المحطة", "same_node": True}
    # then the walk comes back to the skipped USR-001 before leaving the branch
    build.result(rnd.id, "USR-003", "pass")
    assert read_next(world, rnd.id, "USR-003").code == "USR-001"
    # the branch is done: the destination is the next branch under the same parent, and says so
    build.result(rnd.id, "USR-001", "pass")
    assert read_next(world, rnd.id, "USR-001").model_dump() == {
        "code": "USR-004", "node_id": second.id, "node_title": "حسابات اللوحة", "same_node": False}
    # nothing untested is left under the parent: save and exit
    build.result(rnd.id, "USR-004", "pass")
    assert read_next(world, rnd.id, "USR-004") is None
    assert read_check(world, "USR-001").next_target is None


def _unclear(world):
    """Return the "unclear" queue as the owner reads it."""
    with world("owner") as ctx:
        return commands_rounds.unclear_queue(ctx)


def _three_checks_in_a_round(build):
    """Write USR-001 to USR-003 in a section and start a round; return the section and the round."""
    section = build.section(SECTION_TITLE, "USR")
    for _ in range(3):
        build.check(section.id)
    return section, build.round()


def test_unclear_needs_a_note(build):
    _, rnd = _three_checks_in_a_round(build)
    assert refused(build.result, rnd.id, "USR-001", "unclear").code == "RESULT_UNCLEAR_NOTE_REQUIRED"


def test_unclear_takes_no_severity(build):
    _, rnd = _three_checks_in_a_round(build)
    # A severity with "unclear" is refused, no longer dropped
    r = refused(build.result, rnd.id, "USR-001", "unclear", severity="major", note="أين أجد زر التعطيل؟")
    assert r.code == "RESULT_SEVERITY_NOT_ASKED"


def test_unclear_is_a_question_about_the_check_text_not_a_test_result(build, world):
    section, rnd = _three_checks_in_a_round(build)
    saved = build.result(rnd.id, "USR-001", "unclear", note="أين أجد زر التعطيل؟")
    assert saved.ticket_changes == [] and saved.result.severity is None  # no ticket, no severity
    counts = read_counts(world, section.id)
    assert (counts.tested, counts.unclear) == (0, 1)  # not a test: progress does not move


def test_save_and_next_does_not_walk_back_to_an_unclear_check(build, world):
    _, rnd = _three_checks_in_a_round(build)
    build.result(rnd.id, "USR-001", "unclear", note="أين أجد زر التعطيل؟")
    build.result(rnd.id, "USR-002", "pass")
    assert read_next(world, rnd.id, "USR-002").code == "USR-003"
    build.result(rnd.id, "USR-003", "pass")
    assert read_next(world, rnd.id, "USR-003") is None


def test_the_unclear_queue_lists_the_question(build, world):
    _, rnd = _three_checks_in_a_round(build)
    build.result(rnd.id, "USR-001", "unclear", note="أين أجد زر التعطيل؟")
    assert [(q.code, q.question, q.version, q.rewritten_before) for q in _unclear(world)] == [
        ("USR-001", "أين أجد زر التعطيل؟", 1, False)]


def test_a_rewrite_settles_an_unclear_check(build, world):
    section, rnd = _three_checks_in_a_round(build)
    build.result(rnd.id, "USR-001", "unclear", note="أين أجد زر التعطيل؟")
    build.result(rnd.id, "USR-002", "pass")
    build.result(rnd.id, "USR-003", "pass")
    # the developer rewrites the text: a new version — the case leaves the queue, is flagged, and is walked again
    build.edit_check("USR-001", steps=[{"action": "من الرئيسية ← المستخدمون ← زر «تعطيل» في آخر الصف",
                                        "expected": "يصير الصف باهتاً"}], change_reason="unclear")
    assert _unclear(world) == []
    row = {row.code: row for row in read_node_checks(world, section.id)}["USR-001"]
    assert row.text_changed is True
    assert read_check(world, "USR-002").next_target.code == "USR-001"


def test_a_second_unclear_on_the_rewritten_text_says_it_is_the_second_time(build, world):
    _, rnd = _three_checks_in_a_round(build)
    build.result(rnd.id, "USR-001", "unclear", note="أين أجد زر التعطيل؟")
    build.edit_check("USR-001", steps=[{"action": "من الرئيسية ← المستخدمون ← زر «تعطيل» في آخر الصف",
                                        "expected": "يصير الصف باهتاً"}], change_reason="unclear")
    # still unclear on the rewritten text: the queue says this is the second time (ask, do not rewrite again)
    build.result(rnd.id, "USR-001", "unclear", note="ما زلت لا أرى الزر")
    assert _unclear(world)[0].rewritten_before is True


def _scenario(build, screen, n=3):
    """Write a scenario of n steps on the screen (USR-001 when it is the first check), and start a round; answer it."""
    build.check(screen.id, "بيع", check_kind="scenario", check_type="scenario",
                steps=tuple(StepIn(action=f"خطوة {i}", expected=f"متوقَّع {i}") for i in range(1, n + 1)))
    return build.round()


# what a step that opens a ticket names
BAD_STEP = {"fail": {"severity": "major"}, "note": {"severity": "minor", "ticket_kind": "enhancement"}}


def _steps(*results):
    """Return step results as the wire carries them: a bad step names the severity (and, for a note, the kind) of its ticket."""
    return [{"step_no": i, "result": r, **BAD_STEP.get(r, {})} for i, r in enumerate(results, start=1)]


@pytest.mark.parametrize("overall", ["pass", "note", "unclear"])
def test_a_scenario_is_never_better_than_its_worst_step(build, screen, overall):
    rnd = _scenario(build, screen)
    r = refused(build.result, rnd.id, "USR-001", overall, note="x", steps=_steps("pass", "fail", "pass"))
    assert (r.code, r.params) == ("RESULT_BETTER_THAN_STEP", {"step_no": 2, "step_result": "fail"})


def test_a_scenario_that_failed_at_a_step_opens_a_bug_named_after_it(build, world, screen):
    rnd = _scenario(build, screen)
    saved = build.result(rnd.id, "USR-001", "fail", severity="major", note="السعر لم يتحدّث",
                         steps=_steps("pass", "fail", "pass"))
    assert saved.model_dump()["ticket_changes"] == [{"code": "BUG-001", "change": "opened"}]
    assert read_ticket(world, "BUG-001").title == "USR-001 · بيع — step 2: السعر لم يتحدّث"  # names the step


def test_a_text_cut_in_the_middle_of_a_round_starts_its_steps_afresh(build, world, screen):
    # Step 5 failed, then the text lost steps 4 and 5: their results no longer count, and "pass" on the new text is saved
    # instead of being refused for a step that is gone. The earlier row keeps its five steps.
    rnd = _scenario(build, screen, n=5)
    build.result(rnd.id, "USR-001", "fail", severity="major", note="x",
                 steps=_steps("pass", "pass", "pass", "pass", "fail"))
    steps = [{"action": f"خطوة {i}", "expected": f"متوقَّع {i}"} for i in range(1, 4)]
    build.edit_check("USR-001", steps=steps, change_reason="screen_changed")
    saved = build.result(rnd.id, "USR-001", "pass", steps=_steps("pass", "pass", "pass"))
    assert saved.result.check_version == 2
    assert [s.step_no for s in saved.result.steps] == [1, 2, 3]
    (earlier,) = read_check(world, "USR-001").earlier_results
    assert earlier.check_version == 1 and [s.step_no for s in earlier.steps] == [1, 2, 3, 4, 5]


def test_an_unclear_step_means_the_scenario_could_not_pass(build, screen):
    rnd = _scenario(build, screen)
    r = refused(build.result, rnd.id, "USR-001", "pass", steps=_steps("pass", "unclear", "pass"))
    assert r.code == "RESULT_BETTER_THAN_STEP"
    assert build.result(rnd.id, "USR-001", "unclear", note="أين الخطوة 2؟",
                        steps=_steps("pass", "unclear", "pass")).ticket_changes == []


def test_pass_needs_every_step_and_na_steps_do_not_count(build, screen):
    rnd = _scenario(build, screen)
    r = refused(build.result, rnd.id, "USR-001", "pass", steps=_steps("pass", "pass"))
    assert r.code == "RESULT_STEPS_INCOMPLETE" and r.params == {"missing": [3]}
    build.result(rnd.id, "USR-001", "pass", steps=_steps("pass", "na", "pass"))


def test_a_scenario_may_be_worse_than_its_steps_with_a_reason(build, world, screen):
    rnd = _scenario(build, screen)
    r = refused(build.result, rnd.id, "USR-001", "note", ticket_kind="enhancement", steps=_steps("pass", "pass", "pass"),
                severity="minor")
    assert r.code == "RESULT_WORSE_NOTE_REQUIRED"
    saved = build.result(rnd.id, "USR-001", "note", ticket_kind="enhancement", note="المخزون في النهاية خاطئ",
                         steps=_steps("pass", "pass", "pass"), severity="minor")
    assert read_ticket(world, saved.ticket_changes[0].code).title == "USR-001 · بيع: المخزون في النهاية خاطئ"


@pytest.mark.parametrize("steps", [[], _steps("pass", "pass", "pass"), _steps("pass", "unclear", "note")],
                         ids=["none", "all_passed", "no_fail"])
def test_fail_needs_a_failed_step(build, screen, steps):
    rnd = _scenario(build, screen)
    # a reason does not replace the failed step: the owner records fail on the step that failed
    r = refused(build.result, rnd.id, "USR-001", "fail", severity="major", note="لم يحدث شيء", steps=steps)
    assert r.code == "RESULT_FAIL_NEEDS_FAILED_STEP"


def test_a_fail_with_its_failed_step_is_saved(build, screen):
    rnd = _scenario(build, screen)
    saved = build.result(rnd.id, "USR-001", "fail", severity="major", note="x",
                         steps=[{"step_no": 2, "result": "fail", "severity": "major"}])
    assert saved.result.result == "fail"


def test_pass_with_no_step_recorded_is_refused(build, screen):
    rnd = _scenario(build, screen)
    r = refused(build.result, rnd.id, "USR-001", "pass")
    assert r.code == "RESULT_STEPS_INCOMPLETE" and r.params == {"missing": [1, 2, 3]}


def test_the_rule_reads_the_steps_saved_earlier_in_the_round(build, screen):
    rnd = _scenario(build, screen)
    build.result(rnd.id, "USR-001", "fail", severity="major", note="x",
                 steps=[{"step_no": 1, "result": "fail", "severity": "major"}])
    # saving the other steps later cannot hide the step that failed before
    r = refused(build.result, rnd.id, "USR-001", "pass", steps=[{"step_no": 2, "result": "pass"},
                                                                 {"step_no": 3, "result": "pass"}])
    assert r.code == "RESULT_BETTER_THAN_STEP" and r.params["step_no"] == 1


def test_bootstrap_sends_how_bad_each_result_is(world):
    with world("owner") as ctx:
        ranks = {r.code: r.rank for r in commands_views.bootstrap(ctx).lookups.results}
    assert ranks == {"pass": 0, "fail": 3, "note": 1, "na": None, "unclear": 2, "blocked": None}


def test_a_saved_scenario_with_unrecorded_steps_stays_partial_until_they_are_recorded(build, world, screen):
    rnd = _scenario(build, screen)
    # step 1 is left before the failed step 2
    build.result(rnd.id, "USR-001", "fail", note="x", steps=[{"step_no": 2, "result": "fail", "severity": "major"}])
    row = read_node_checks(world, screen.id)[0]
    assert (row.partial, row.steps_recorded, row.steps_total) == (True, 1, 3)
    # the section sees it too
    assert read_counts(world, screen.id).partial == 1 and read_counts(world, screen.parent_id).partial == 1
    with world("owner") as ctx:
        assert commands_views.round_page(ctx).counts.partial == 1
    current = read_rounds(world)[0]
    assert current.partial_codes == ["USR-001"] and current.counts.partial == 1

    # "not applicable" counts as recorded: once every step up to the failed one has a result, the mark goes away on its own
    build.result(rnd.id, "USR-001", "fail", note="x", steps=[{"step_no": 1, "result": "na"}])
    assert read_counts(world, screen.id).partial == 0 and read_rounds(world)[0].partial_codes == []
    assert read_node_checks(world, screen.id)[0].partial is False


def test_every_running_round_lists_its_own_partial_checks(build, world, screen):
    older = _scenario(build, screen).id
    build.result(older, "USR-001", "note", note="x",
                 steps=[{"step_no": 1, "result": "note", "severity": "minor", "ticket_kind": "enhancement"}])
    # a second round beside it, on another build, with nothing recorded yet
    newer = build.round(build="2.4.1").id
    listed = {r.id: r.partial_codes for r in read_rounds(world)}
    assert listed == {older: ["USR-001"], newer: []}
    # the twin: the newest running round lists its own too, and the older one's list is not borrowed
    build.result(newer, "USR-001", "note", note="x",
                 steps=[{"step_no": 1, "result": "note", "severity": "minor", "ticket_kind": "enhancement"}])
    assert {r.id: r.partial_codes for r in read_rounds(world)} == {older: ["USR-001"], newer: ["USR-001"]}


def test_only_a_scenario_left_in_the_middle_on_its_current_text_is_partial(build, world, screen):
    build.check(screen.id, action="حقل")  # USR-001, a field check: never partial
    rnd = _scenario(build, screen)  # USR-002
    build.result(rnd.id, "USR-001", "fail", severity="major", note="x")
    build.result(rnd.id, "USR-002", "unclear", note="أين؟", steps=[{"step_no": 1, "result": "unclear"}])
    assert read_counts(world, screen.id).partial == 0
    build.result(rnd.id, "USR-002", "note", ticket_kind="enhancement", note="x",
                 steps=[{"step_no": 1, "result": "note", "severity": "minor", "ticket_kind": "enhancement"}],
                 severity="minor")
    assert read_counts(world, screen.id).partial == 1
    # rewritten text: the result belongs to the old text, and "text changed" is its mark, not "partial"
    steps = [{"action": f"خطوة {i}", "expected": f"متوقَّع {i}"} for i in range(1, 5)]
    build.edit_check("USR-002", steps=steps, change_reason="screen_changed")
    row = {row.code: row for row in read_node_checks(world, screen.id)}["USR-002"]
    assert (row.partial, row.text_changed) == (False, True)


def test_a_fail_that_stops_at_its_first_failed_step_is_not_partial(build, world, screen):
    rnd = _scenario(build, screen)  # USR-001, three steps
    build.result(rnd.id, "USR-001", "fail", note="x", steps=[{"step_no": 1, "result": "pass"},
                                                             {"step_no": 2, "result": "fail", "severity": "major"}])
    row = read_node_checks(world, screen.id)[0]
    assert (row.result, row.partial) == ("fail", False)
    assert read_rounds(world)[0].partial_codes == [] and read_counts(world, screen.id).partial == 0
    # the twin: a step before the failed one with no result is a scenario left in the middle
    code = _four_steps(build, screen.id)
    build.result(rnd.id, code, "fail", note="y", steps=[{"step_no": 3, "result": "fail", "severity": "major"}])
    assert read_rounds(world)[0].partial_codes == [code] and read_counts(world, screen.id).partial == 1


def test_save_and_next_does_not_walk_back_to_a_partial_check(build, world, screen):
    rnd = _scenario(build, screen)
    build.check(screen.id, action="حقل")  # USR-002
    build.result(rnd.id, "USR-001", "fail", note="x",
                 steps=[{"step_no": 2, "result": "fail", "severity": "major"}])  # step 1 left
    assert read_check(world, "USR-001").next_target.code == "USR-002"
    build.result(rnd.id, "USR-002", "pass")
    assert read_check(world, "USR-002").next_target is None


def _fixed(build, code):
    """Take the ticket through its fix as the developer: started, then ready for its retest."""
    build.act(code, "start_fix")
    build.act(code, "ready_for_retest", commit_ref="a1b2c3d")


def test_a_new_step_that_fails_opens_its_own_bug_beside_one_awaiting_retest(build, world, screen):
    rnd = _scenario(build, screen)
    build.result(rnd.id, "USR-001", "fail", severity="major", note="x", steps=_steps("pass", "fail"))
    assert read_ticket(world, "BUG-001").title.startswith("USR-001 · بيع — step 2")
    _fixed(build, "BUG-001")
    # step 2 now works, step 3 fails: step 3 gets its own bug, and BUG-001 still awaits its retest
    out = build.result(rnd.id, "USR-001", "fail", severity="major", note="الإجمالي خاطئ",
                       steps=_steps("pass", "pass", "fail"))
    assert out.model_dump()["ticket_changes"] == [{"code": "BUG-002", "change": "opened"}]
    assert read_ticket(world, "BUG-001").status == "awaiting_retest"
    assert read_ticket(world, "BUG-002").title == "USR-001 · بيع — step 3: الإجمالي خاطئ"


def _four_steps(build, node_id):
    """Write a scenario of four steps and answer its code."""
    return build.check(node_id, "بيع كامل", check_kind="scenario", check_type="scenario",
                       steps=tuple(StepIn(action=f"خطوة {i}", expected=f"متوقَّع {i}") for i in range(1, 5))).code


def test_a_scenario_opens_a_ticket_for_each_step_that_failed_or_got_a_note(build, world, screen):
    code = _four_steps(build, screen.id)
    rnd = build.round()
    saved = build.result(rnd.id, code, "fail", note="سقط", steps=[
        {"step_no": 1, "result": "pass"},
        {"step_no": 2, "result": "fail", "note": "زر معطّل", "severity": "major"},
        {"step_no": 3, "result": "note", "note": "النص طويل", "severity": "minor", "ticket_kind": "enhancement"},
        {"step_no": 4, "result": "fail", "note": "لا إيصال", "severity": "blocker"}])
    assert saved.model_dump()["ticket_changes"] == [{"code": "BUG-001", "change": "opened"},
                                                    {"code": "ENH-001", "change": "opened"},
                                                    {"code": "BUG-002", "change": "opened"}]
    opened = {c: read_ticket(world, c) for c in ("BUG-001", "ENH-001", "BUG-002")}
    assert [(i.severity, i.priority) for i in opened.values()] == [("major", "soon"), ("minor", "later"),
                                                                    ("blocker", "urgent")]
    assert "زر معطّل" in opened["BUG-001"].title and "لا إيصال" in opened["BUG-002"].title
    assert opened["ENH-001"].steps_to_reproduce is None
    # the result keeps the most severe of its steps
    assert saved.result.severity == "blocker"


def test_a_step_its_open_ticket_covers_opens_none(build, screen):
    code = _four_steps(build, screen.id)
    rnd = build.round()
    build.result(rnd.id, code, "fail", note="سقط", steps=[
        {"step_no": 1, "result": "pass"},
        {"step_no": 2, "result": "fail", "note": "زر معطّل", "severity": "major"},
        {"step_no": 3, "result": "note", "note": "النص طويل", "severity": "minor", "ticket_kind": "enhancement"},
        {"step_no": 4, "result": "fail", "note": "لا إيصال", "severity": "blocker"}])
    # a step its open ticket covers opens none: the same save again changes nothing
    again = build.result(rnd.id, code, "fail", note="سقط", steps=[
        {"step_no": 2, "result": "fail", "severity": "major"},
        {"step_no": 3, "result": "note", "severity": "minor", "ticket_kind": "enhancement"},
        {"step_no": 4, "result": "fail", "severity": "blocker"}])
    assert again.ticket_changes == []


def test_a_save_with_every_bad_step_covered_keeps_the_severity_of_the_open_tickets(build, screen):
    code = _four_steps(build, screen.id)
    rnd = build.round()
    build.result(rnd.id, code, "fail", steps=[{"step_no": 2, "result": "fail", "severity": "minor"},
                                              {"step_no": 4, "result": "fail", "severity": "major"}])
    # the check page sends no severity for a step an open ticket covers: the result takes the tickets'
    again = build.result(rnd.id, code, "fail", steps=[{"step_no": 2, "result": "fail"}, {"step_no": 4, "result": "fail"}])
    assert again.ticket_changes == [] and again.result.severity == "major"


def test_a_bad_step_names_its_severity(build, screen):
    code = _four_steps(build, screen.id)
    rnd = build.round()
    no_severity = refused(build.result, rnd.id, code, "fail", steps=[{"step_no": 1, "result": "fail"}])
    assert (no_severity.code, no_severity.params["step_no"]) == ("RESULT_STEP_SEVERITY_REQUIRED", 1)
    # the twin: named, it opens
    named = build.result(rnd.id, code, "fail", steps=[{"step_no": 1, "result": "fail", "severity": "major"}])
    assert named.model_dump()["ticket_changes"] == [{"code": "BUG-001", "change": "opened"}]


def test_a_note_step_names_its_ticket_kind(build, screen):
    code = _four_steps(build, screen.id)
    rnd = build.round()
    no_kind = refused(build.result, rnd.id, code, "note", note="x",
                      steps=[{"step_no": 1, "result": "note", "severity": "minor"}])
    assert (no_kind.code, no_kind.params["step_no"]) == ("RESULT_STEP_TICKET_KIND_REQUIRED", 1)


def test_a_fail_step_opens_a_bug_only(build, screen):
    code = _four_steps(build, screen.id)
    rnd = build.round()
    not_a_bug = refused(build.result, rnd.id, code, "fail", steps=[{"step_no": 1, "result": "fail", "severity": "major",
                                                                    "ticket_kind": "enhancement"}])
    assert not_a_bug.code == "RESULT_FAIL_IS_BUG"


def _failed(step_no):
    """Return a failed step as the wire carries it, with the severity of the bug it opens."""
    return {"step_no": step_no, "result": "fail", "severity": "major"}


def test_an_ticket_shows_the_other_tickets_of_its_check_in_the_same_environment_and_release(build, world, screen):
    code = _four_steps(build, screen.id)
    windows_10, windows_11 = (build.environment(n) for n in ("Windows 10", "Windows 11"))
    started = build.rounds(environments=(windows_10, windows_11))
    on_10, on_11 = started[0].id, started[1].id
    build.result(on_10, code, "fail", steps=[_failed(2), _failed(4)])  # BUG-001, BUG-002
    build.result(on_11, code, "fail", steps=[_failed(3)])  # BUG-003, another environment
    page = read_ticket(world, "BUG-001")
    assert [(i.code, i.step_no, i.round_number) for i in page.check_tickets] == [("BUG-002", 4, started[0].number)]
    assert [i.code for i in read_ticket(world, "BUG-003").check_tickets] == []


def test_an_ticket_opened_by_hand_shows_no_tickets_of_its_check(build, world, screen):
    build.check(screen.id)  # USR-001
    rnd = build.round()
    build.result(rnd.id, "USR-001", "fail", severity="major", note="x")  # BUG-001, from the round
    by_hand = build.ticket(title="y", check="USR-001", steps="1. x")
    assert read_ticket(world, by_hand).check_tickets == []
    # and it is in no other ticket's: the one from the round shows none
    assert read_ticket(world, "BUG-001").check_tickets == []


def test_the_tickets_of_one_check_keep_to_one_release_and_no_release_counts_as_one(build, world, screen):
    code = _four_steps(build, screen.id)
    windows_10 = build.environment("Windows 10")
    release = build.release("2.4")
    in_release = build.round(environments=(windows_10,), release=release, build="b1").id
    build.result(in_release, code, "fail", steps=[_failed(2)])  # BUG-001, in release 2.4
    with_none = build.round(environments=(windows_10,), build="b2").id
    build.result(with_none, code, "fail", steps=[_failed(3)])  # BUG-002, no release
    also_none = build.round(environments=(windows_10,), build="b3").id
    build.result(also_none, code, "fail", steps=[_failed(4)])  # BUG-003, no release
    shown = {c: [i.code for i in read_ticket(world, c).check_tickets] for c in ("BUG-001", "BUG-002", "BUG-003")}
    assert shown == {"BUG-001": [], "BUG-002": ["BUG-003"], "BUG-003": ["BUG-002"]}


def test_the_tickets_of_one_check_keep_to_one_environment_and_no_environment_counts_as_one(build, world, screen):
    code = _four_steps(build, screen.id)
    in_none = build.round(build="b1").id  # the project has no environment yet: the round has none
    build.result(in_none, code, "fail", steps=[_failed(2)])  # BUG-001, no environment
    also_none = build.round(build="b2").id
    build.result(also_none, code, "fail", steps=[_failed(3)])  # BUG-002, no environment
    windows_10 = build.environment("Windows 10")
    on_10 = build.round(environments=(windows_10,)).id
    build.result(on_10, code, "fail", steps=[_failed(4)])  # BUG-003, in an environment
    shown = {c: [i.code for i in read_ticket(world, c).check_tickets] for c in ("BUG-001", "BUG-002", "BUG-003")}
    assert shown == {"BUG-001": ["BUG-002"], "BUG-002": ["BUG-001"], "BUG-003": []}


def test_the_verdicts_build_is_the_latest_rounds_where_the_ticket_was_found(build, world, screen):
    # The environment it was found in; for a ticket found in none, or opened by hand, the latest round in the project
    build.check(screen.id)  # USR-001
    windows_10, windows_11 = build.environment("Windows 10"), build.environment("Windows 11")
    _, on_11 = (r.id for r in build.rounds(build="2.4.0", environments=(windows_10, windows_11)))
    build.result(on_11, "USR-001", "fail", severity="major", note="x")  # BUG-001, found on Windows 11
    by_hand = _open_bug(build, screen)
    for code in ("BUG-001", by_hand):
        _fixed(build, code)
    build.rounds(build="2.4.1", environments=(windows_11,))
    build.rounds(build="2.4.2", environments=(windows_10,))
    assert read_ticket(world, "BUG-001").retest_build == "2.4.1"
    assert read_ticket(world, by_hand).retest_build == "2.4.2"
    assert read_ticket(world, "BUG-001").status == "awaiting_retest"  # neither new round judged it


def test_with_no_round_the_verdicts_build_is_the_testers_to_type(build, world, screen):
    bug = _open_bug(build, screen)
    _fixed(build, bug)
    assert read_ticket(world, bug).retest_build is None


def test_a_scenario_bug_awaiting_retest_still_covers_its_step(build, world, screen):
    first = _scenario(build, screen)
    build.result(first.id, "USR-001", "fail", severity="major", note="x", steps=_steps("pass", "fail"))
    _fixed(build, "BUG-001")
    # a new round: its step not recorded yet ⇒ still waiting, whatever else failed
    build.close(first.id)
    second = build.round()
    out = build.result(second.id, "USR-001", "fail", severity="major", note="y",
                       steps=[{"step_no": 1, "result": "fail", "severity": "major"}])
    assert out.model_dump()["ticket_changes"] == [{"code": "BUG-002", "change": "opened"}]
    assert read_ticket(world, "BUG-001").status == "awaiting_retest"
    out = build.result(second.id, "USR-001", "fail", severity="major", note="z",
                       steps=[{"step_no": 2, "result": "fail", "severity": "major"}])
    assert out.ticket_changes == []  # its step: covered by BUG-001, which still awaits its retest
    assert read_ticket(world, "BUG-001").status == "awaiting_retest"


def test_each_step_keeps_its_own_note(build, screen):
    rnd = _scenario(build, screen)
    steps = [{"step_no": 1, "result": "pass", "note": "  بطيئة قليلاً \n"}, {"step_no": 2, "result": "pass", "note": "   "}]
    saved = build.result(rnd.id, "USR-001", "note", ticket_kind="enhancement", note="عامة", steps=steps, severity="minor")
    assert [(s.step_no, s.note) for s in saved.result.steps] == [(1, "بطيئة قليلاً"), (2, None)]
    assert saved.result.note == "عامة"


def test_an_ticket_from_a_step_carries_that_steps_note(build, world, screen):
    rnd = _scenario(build, screen)
    steps = [{"step_no": 1, "result": "pass", "note": "لا علاقة لها"},
             {"step_no": 2, "result": "fail", "note": "الإجمالي لا يتغير\nبعد الخصم", "severity": "major"}]
    build.result(rnd.id, "USR-001", "fail", severity="major", steps=steps)
    ticket = read_ticket(world, "BUG-001")
    # no overall note: the title takes the step note's first line, and the text is the step note alone
    assert ticket.title == "USR-001 · بيع — step 2: الإجمالي لا يتغير"
    assert ticket.events[0].body == "الإجمالي لا يتغير\nبعد الخصم"


def test_a_ticket_from_a_step_with_a_note_takes_that_note_alone(build, world, screen):
    rnd = _scenario(build, screen)
    steps = [{"step_no": 1, "result": "pass"}, {"step_no": 2, "result": "fail", "note": "الإجمالي خاطئ", "severity": "major"}]
    build.result(rnd.id, "USR-001", "fail", severity="major", note="جرّبت على نقطة البيع 2", steps=steps)
    ticket = read_ticket(world, "BUG-001")
    assert ticket.title == "USR-001 · بيع — step 2: الإجمالي خاطئ"
    assert ticket.events[0].body == "الإجمالي خاطئ"


def test_a_step_with_no_note_takes_the_overall_note(build, world, screen):
    rnd = _scenario(build, screen)
    steps = [{"step_no": 1, "result": "pass"}, {"step_no": 2, "result": "fail", "note": "الإجمالي خاطئ", "severity": "major"}]
    build.result(rnd.id, "USR-001", "fail", severity="major", note="جرّبت على نقطة البيع 2", steps=steps)
    # a step with no note of its own takes the overall note
    build.result(rnd.id, "USR-001", "fail", severity="major", note="جرّبت على نقطة البيع 2",
                 steps=[{"step_no": 3, "result": "fail", "severity": "major"}])
    assert read_ticket(world, "BUG-002").events[0].body == "جرّبت على نقطة البيع 2"


def _bad(step_no, result="fail", note=None, with_step=None, **ticket):
    """Return a bad step as the wire carries it: its own ticket's severity, or the step whose ticket it joins."""
    named = {"with_step": with_step} if with_step else ticket or {"severity": "major"}
    return {"step_no": step_no, "result": result, "note": note, **named}


def test_a_failed_step_joins_an_earlier_failed_steps_ticket(build, world, screen):
    code = _four_steps(build, screen.id)
    rnd = build.round()
    saved = build.result(rnd.id, code, "fail", note="عامة",
                         steps=[_bad(2, note="زر معطّل"), _bad(4, note="لا إيصال", with_step=2)])
    assert saved.model_dump()["ticket_changes"] == [{"code": "BUG-001", "change": "opened"}]
    ticket = read_ticket(world, "BUG-001")
    assert ticket.step_no == 2 and ticket.joined_steps == [4]
    assert ticket.title == f"{code} · بيع كامل — steps 2 and 4: زر معطّل"
    assert ticket.events[0].body == "Step 2: زر معطّل\n\nStep 4: لا إيصال"
    assert "4. خطوة 4" in ticket.steps_to_reproduce


def test_steps_that_are_not_next_to_each_other_join(build, world, screen):
    code = _four_steps(build, screen.id)
    rnd = build.round()
    saved = build.result(rnd.id, code, "fail", steps=[_bad(1), _bad(2), _bad(4, with_step=1)])
    assert saved.model_dump()["ticket_changes"] == [{"code": "BUG-001", "change": "opened"},
                                                    {"code": "BUG-002", "change": "opened"}]
    assert [read_ticket(world, c).joined_steps for c in ("BUG-001", "BUG-002")] == [[4], []]


def test_an_open_joined_ticket_covers_each_of_its_steps(build, screen):
    code = _four_steps(build, screen.id)
    rnd = build.round()
    build.result(rnd.id, code, "fail", steps=[_bad(2), _bad(4, with_step=2)])
    # the same save again: step 2 is covered, so step 4 has no ticket to join and is covered by itself
    assert build.result(rnd.id, code, "fail", steps=[_bad(2), _bad(4)]).ticket_changes == []
    assert build.result(rnd.id, code, "fail", steps=[_bad(4)]).ticket_changes == []


def test_a_step_joins_only_a_ticket_its_save_opens(build, screen):
    code = _four_steps(build, screen.id)
    rnd = build.round()
    build.result(rnd.id, code, "fail", steps=[_bad(2)])  # BUG-001
    refusal = refused(build.result, rnd.id, code, "fail", steps=[_bad(2), _bad(4, with_step=2)])
    assert (refusal.code, refusal.params) == ("RESULT_STEP_JOIN_INVALID", {"step_no": 4, "with_step": 2})
    saved = build.result(rnd.id, code, "fail", steps=[_bad(2), _bad(4)])
    assert saved.model_dump()["ticket_changes"] == [{"code": "BUG-002", "change": "opened"}]


@pytest.mark.parametrize(("steps", "step_no", "with_step"), [
    ([_bad(1), _bad(2, "note", note="x", with_step=1)], 2, 1),
    ([_bad(2, with_step=3), _bad(3)], 2, 3),
    ([_bad(1), _bad(2, with_step=1), _bad(3, with_step=2)], 3, 2),
    ([{"step_no": 1, "result": "pass"}, _bad(2, with_step=1)], 2, 1),
], ids=["a_note_joins_a_fail", "a_step_joins_a_later_step", "a_step_joins_a_joined_step",
        "a_step_joins_one_that_did_not_go_bad"])
def test_a_join_across_results_or_backwards_is_refused(build, screen, steps, step_no, with_step):
    code = _four_steps(build, screen.id)
    rnd = build.round()
    refusal = refused(build.result, rnd.id, code, "fail", steps=steps)
    assert (refusal.code, refusal.params) == ("RESULT_STEP_JOIN_INVALID", {"step_no": step_no, "with_step": with_step})


def test_a_note_joins_a_note(build, screen):
    code = _four_steps(build, screen.id)
    rnd = build.round()
    enhancement = {"severity": "minor", "ticket_kind": "enhancement"}
    joined = build.result(rnd.id, code, "note", steps=[_bad(1, "note", note="a", **enhancement),
                                                       _bad(3, "note", note="b", with_step=1)])
    assert joined.model_dump()["ticket_changes"] == [{"code": "ENH-001", "change": "opened"}]


def test_a_joined_step_names_no_severity_or_kind(build, screen):
    code = _four_steps(build, screen.id)
    rnd = build.round()
    named = dict(_bad(3, with_step=1), severity="major")
    refusal = refused(build.result, rnd.id, code, "fail", steps=[_bad(1), named])
    assert (refusal.code, refusal.params) == ("RESULT_STEP_JOINED_TAKES_ITS_TICKETS", {"step_no": 3, "with_step": 1})
    saved = build.result(rnd.id, code, "fail", steps=[_bad(1), _bad(3, with_step=1)])
    assert saved.model_dump()["ticket_changes"] == [{"code": "BUG-001", "change": "opened"}]


def test_a_note_on_another_step_asks_for_its_kind(build, screen):
    rnd = _scenario(build, screen)
    build.result(rnd.id, "USR-001", "note", ticket_kind="enhancement", note="x", steps=_steps("note"), severity="minor")
    # an open ticket on step 1 does not cover step 2: the new note opens its own ticket, so its step names the kind
    r = refused(build.result, rnd.id, "USR-001", "note", note="y",
                steps=[{"step_no": 1, "result": "pass"}, {"step_no": 2, "result": "note", "severity": "minor"}])
    assert (r.code, r.params["step_no"]) == ("RESULT_STEP_TICKET_KIND_REQUIRED", 2)
    saved = build.result(rnd.id, "USR-001", "note", note="y", steps=[{"step_no": 1, "result": "pass"}, {
        "step_no": 2, "result": "note", "severity": "minor", "ticket_kind": "bug"}])
    assert saved.model_dump()["ticket_changes"] == [{"code": "BUG-001", "change": "opened"}]


# ── a result's history in a round ──


def test_a_second_result_in_a_round_keeps_the_first_as_history(build, world, screen):
    build.check(screen.id)
    rnd = build.round()
    build.result(rnd.id, "USR-001", "pass", note="أول")
    build.result(rnd.id, "USR-001", "na", note="ثانٍ")
    detail = read_check(world, "USR-001")
    assert (detail.current_result.result, detail.current_result.note) == ("na", "ثانٍ")
    assert [(e.result, e.note) for e in detail.earlier_results] == [("pass", "أول")]


def test_the_latest_result_counts_in_progress_compare_and_the_tree(build, world, screen):
    build.check(screen.id)
    build.check(screen.id, "ب")
    first = build.round()
    build.result(first.id, "USR-001", "pass")
    build.close(first.id)
    second = build.round()
    build.result(second.id, "USR-001", "pass")
    build.result(second.id, "USR-001", "fail", severity="major", note="تراجع")
    counts = read_counts(world, screen.id)
    assert (counts.tested, counts.passed, counts.failed) == (1, 0, 1)  # one check, counted as its latest result
    listed = {r.id: r.counts for r in read_rounds(world)}
    assert (listed[second.id].tested, listed[second.id].failed) == (1, 1)
    with world("owner") as ctx:
        compared = commands_views.compare(ctx, first.id, second.id)
    assert [(r.code, r.result_a, r.result_b, r.change) for r in compared.rows] == [
        ("USR-001", "pass", "fail", "regression")]


def test_a_scenario_saved_step_by_step_carries_its_steps_forward(build, world, screen):
    rnd = _scenario(build, screen)
    build.result(rnd.id, "USR-001", "note", ticket_kind="enhancement", note="بدأت",
                 steps=[{"step_no": 1, "result": "pass"}], severity="minor")
    saved = build.result(rnd.id, "USR-001", "note", ticket_kind="enhancement", note="تابعت",
                         steps=[{"step_no": 2, "result": "pass"}], severity="minor")
    assert [(s.step_no, s.result) for s in saved.result.steps] == [(1, "pass"), (2, "pass")]
    assert [s.step_no for s in read_check(world, "USR-001").earlier_results[0].steps] == [1]


def test_a_save_carries_forward_the_earlier_attachments(build, world, screen):
    build.check(screen.id)
    rnd = build.round()
    shots = [build.attachment(f"{i}.png") for i in range(2)]
    build.result(rnd.id, "USR-001", "pass", attachment_ids=[shots[0]])
    saved = build.result(rnd.id, "USR-001", "pass", attachment_ids=[shots[1]])
    assert [a.id for a in saved.result.attachments] == shots
    (earlier,) = read_check(world, "USR-001").earlier_results
    assert [a.id for a in earlier.attachments] == shots[:1]


def test_an_attachment_named_twice_in_a_save_is_linked_once(build, screen):
    # Mutation: `results.write_result` hands `link_to_result` each id as named, a repeat included; the save fails.
    build.check(screen.id)
    rnd = build.round()
    shot = build.attachment("0.png")
    saved = build.result(rnd.id, "USR-001", "pass", attachment_ids=[shot, shot])
    assert [a.id for a in saved.result.attachments] == [shot]


def test_an_ticket_opened_by_an_earlier_result_keeps_pointing_at_it(build, world, screen):
    build.check(screen.id)
    rnd = build.round()
    build.result(rnd.id, "USR-001", "fail", severity="major", note="x")
    build.result(rnd.id, "USR-001", "fail", severity="blocker", note="ما زال")
    ticket = read_ticket(world, "BUG-001")
    assert ticket.check_code == "USR-001" and ticket.opened_round.number == 1
    assert [i.code for i in read_check(world, "USR-001").tickets] == ["BUG-001"]


def test_the_check_page_lists_the_earlier_results_of_the_round_in_view(build, world, screen):
    build.check(screen.id)
    assert read_check(world, "USR-001").earlier_results == []
    first = build.round()
    for note in ("أ", "ب", "ج"):
        build.result(first.id, "USR-001", "pass", note=note)
    build.close(first.id)
    second = build.round()
    assert read_check(world, "USR-001").earlier_results == []  # the new round in view has none
    build.result(second.id, "USR-001", "pass", note="د")
    build.result(second.id, "USR-001", "pass", note="هـ")
    detail = read_check(world, "USR-001")
    assert [e.note for e in detail.earlier_results] == ["د"]  # this round's earlier saves alone
    assert detail.current_result.note == "هـ"


# ── the open check's strip and prerequisites ──


def test_the_check_page_carries_the_rounds_strip(build, world, screen):
    other = build.section("المبيعات", "SAL")
    build.check(screen.id)
    build.check(screen.id, "اسم المستخدم")
    build.check(other.id, "السعر")
    rnd = build.round()
    build.result(rnd.id, "USR-001", "fail", severity="major")
    detail = read_check(world, "USR-001")
    assert [d.title for d in detail.strip] == ["المستخدمون", "المبيعات"]
    assert [r.total for d in detail.strip for r in d.rows] == [2, 1]
    tiles = {t.code: t for t in detail.strip_line.tiles}  # its own branch's alone
    assert set(tiles) == {"USR-001", "USR-002"}
    assert tiles["USR-001"].result == "fail" and tiles["USR-002"].result is None
    assert detail.round_counts.tested == 1 and detail.round_counts.total == 3


def test_the_check_page_carries_its_places_prerequisites_inherited(build, world, screen):
    build.check(screen.id)
    section_prerequisite = build.prerequisite(screen.parent_id, "حساب")
    build.prerequisite(screen.id, "بطاقة")
    rnd = build.round()
    build.tick(rnd.id, section_prerequisite)
    groups = read_check(world, "USR-001").prerequisites
    assert [(g.place.title, g.own) for g in groups] == [("مستخدمو المحطة", True), ("المستخدمون", False)]
    assert [(p.title, p.ticked) for g in groups for p in g.prerequisites] == [("بطاقة", False), ("حساب", True)]


def test_with_no_round_in_view_the_strip_is_empty(build, world, screen):
    build.check(screen.id)
    detail = read_check(world, "USR-001")
    assert detail.strip == [] and detail.round_counts is None
    build.round()  # the twin: with a round in view the same page carries its strip
    assert [d.title for d in read_check(world, "USR-001").strip] == ["المستخدمون"]


def test_the_check_carries_its_branch_window(build, world, screen):
    # The strip is the round's places without tiles, and a window of the open check's
    # branch in the scope, centred on it.
    for i in range(5):
        build.check(screen.id, f"حقل {i}")
    build.round()
    detail = read_check(world, "USR-003")
    line = detail.strip_line
    assert line.node_id == screen.id and line.offset == 0
    assert [t.code for t in line.tiles] == [f"USR-00{i}" for i in range(1, 6)]
    assert [row for section in detail.strip for row in section.rows if hasattr(row, "tiles")] == []
    assert read_check(world, "USR-003", "mine").strip_line.total == 0  # the owner holds none of them


def test_two_saves_at_the_same_moment_leave_one_latest_row(build, world, screen):
    # The project write lock precedes reading the latest row. The second save waits for the first commit, then
    # appends after it. Both valid saves keep their history and exactly one row stays latest.
    build.check(screen.id)
    rnd = build.round()
    build.result(rnd.id, "USR-001", "pass", note="أول")
    outcome = {}

    def second_save():
        try:
            with in_project(build.slug, proven("owner")) as ctx:
                workflows_record_result.record_result(ctx, rnd.id, "USR-001", ResultIn(result="na", note="ب"))
            outcome["second"] = "saved"
        except IntegrityError:
            outcome["second"] = "integrity error"

    with in_project(build.slug, proven("owner")) as ctx:
        workflows_record_result.record_result(ctx, rnd.id, "USR-001", ResultIn(result="na", note="أ"))
        thread = threading.Thread(target=second_save)
        thread.start()
        thread.join(timeout=1)
        assert thread.is_alive(), "the second save did not wait for the first"
    thread.join(timeout=10)
    assert not thread.is_alive()
    assert outcome == {"second": "saved"}
    page = read_check(world, "USR-001")
    # the earlier saves newest first, as the page lists them, and one latest: the second's
    assert ([e.note for e in page.earlier_results], page.current_result.note) == (["أ", "أول"], "ب")


def _open_bug(build, screen, title="الطابعة لا تعمل"):
    """Open a bug by hand on the screen as the owner; answer its code."""
    return build.ticket(title=title, node=screen.id)


@pytest.mark.parametrize("extra", [{}, {"note": "  "}], ids=["no_note", "a_blank_note"])
def test_a_blocked_result_needs_a_note_or_an_open_ticket(build, screen, extra):
    build.check(screen.id)
    rnd = build.round()
    assert refused(build.result, rnd.id, "USR-001", "blocked", **extra).code == "RESULT_BLOCKED_REASON_REQUIRED"


def test_a_block_by_a_note_is_saved_with_the_note(build, screen):
    build.check(screen.id)
    rnd = build.round()
    by_note = build.result(rnd.id, "USR-001", "blocked", note="الخادم متوقف").result
    assert (by_note.result, by_note.note, by_note.blocked_by) == ("blocked", "الخادم متوقف", None)


def test_a_block_by_a_ticket_is_saved_and_shown(build, world, screen):
    build.check(screen.id)
    rnd = build.round()
    bug = _open_bug(build, screen)
    by_ticket = build.result(rnd.id, "USR-001", "blocked", blocked_by=bug).result
    assert (by_ticket.result, by_ticket.note, by_ticket.blocked_by) == ("blocked", None, bug)
    row = read_node_checks(world, screen.id)[0]
    assert (row.result, row.blocked_by) == ("blocked", bug)
    assert read_check(world, "USR-001").current_result.blocked_by == bug


def test_a_pass_after_a_block_names_no_ticket(build, screen):
    build.check(screen.id)
    rnd = build.round()
    build.result(rnd.id, "USR-001", "blocked", blocked_by=_open_bug(build, screen))
    assert build.result(rnd.id, "USR-001", "pass").result.blocked_by is None


def test_blocked_is_refused_on_a_step(build, screen):
    rnd = _scenario(build, screen)
    refusal = refused(build.result, rnd.id, "USR-001", "blocked", note="x", steps=_steps("blocked"))
    assert refusal.code == "RESULT_BLOCKED_WHOLE_CHECK"


def test_blocked_by_is_refused_on_a_result_that_is_not_blocked(build, screen):
    rnd = _scenario(build, screen)
    bug = _open_bug(build, screen)
    assert refused(build.result, rnd.id, "USR-001", "pass", blocked_by=bug,
                   steps=_steps("pass", "pass", "pass")).code == "RESULT_BLOCKED_BY_ONLY_WHEN_BLOCKED"


def test_a_block_by_a_ticket_that_does_not_exist_is_refused(build, screen):
    rnd = _scenario(build, screen)
    assert refused(build.result, rnd.id, "USR-001", "blocked", blocked_by="BUG-099").code == "TICKET_NOT_FOUND"


def test_a_block_by_a_closed_ticket_is_refused(build, screen):
    rnd = _scenario(build, screen)
    bug = _open_bug(build, screen)
    build.act(bug, "close", close_reason="by_design", who="owner")
    closed = refused(build.result, rnd.id, "USR-001", "blocked", blocked_by=bug)
    assert closed.code == "RESULT_BLOCKED_TICKET_CLOSED" and closed.params["code"] == bug
    # the twin: the same request on an open ticket is saved
    saved = build.result(rnd.id, "USR-001", "blocked", blocked_by=_open_bug(build, screen, "آخر"))
    assert saved.result.result == "blocked"


def test_a_save_that_breaks_two_rules_is_refused_for_the_check_before_the_ticket(build, screen):
    # The refusals of a save keep their order: rounds checks the check before tickets looks at the ticket a "blocked"
    # waits for (its twin: an unknown ticket on an active check is TICKET_NOT_FOUND, above). Mutation: in
    # workflows/record_result, ask tickets for the blocking ticket before `check_save`; this test fails.
    build.check(screen.id)
    rnd = build.round()
    build.check_active("USR-001", False)
    assert refused(build.result, rnd.id, "USR-001", "blocked", blocked_by="BUG-099").code == "CHECK_INACTIVE"


def test_a_blocked_check_has_no_severity(build, world, screen):
    build.check(screen.id)
    build.check(screen.id, "ب")
    rnd = build.round()
    # A severity with "blocked" is refused, no longer dropped
    r = refused(build.result, rnd.id, "USR-001", "blocked", severity="major", note="الخادم متوقف")
    assert r.code == "RESULT_SEVERITY_NOT_ASKED"
    saved = build.result(rnd.id, "USR-001", "blocked", note="الخادم متوقف")
    assert saved.result.severity is None and saved.ticket_changes == []
    assert read_node_checks(world, screen.id)[0].severity is None


def test_a_blocked_check_is_not_counted_as_checked(build, world, screen):
    build.check(screen.id)
    build.check(screen.id, "ب")
    rnd = build.round()
    build.result(rnd.id, "USR-001", "blocked", note="الخادم متوقف")
    with world("owner") as ctx:
        round_page = commands_views.round_page(ctx)
    assert [(c.total, c.tested, c.blocked) for c in (read_counts(world, screen.id), round_page.counts,
                                                     read_rounds(world)[0].counts)] == [(2, 0, 1)] * 3
    # the twin: a pass moves the progress
    build.result(rnd.id, "USR-002", "pass")
    assert read_counts(world, screen.id).tested == 1


def test_a_blocked_scenario_keeps_the_steps_recorded_before_it(build, world, screen):
    rnd = _scenario(build, screen)
    build.result(rnd.id, "USR-001", "note", ticket_kind="enhancement", note="x", steps=_steps("pass", "note"),
                 severity="minor")
    saved = build.result(rnd.id, "USR-001", "blocked", note="الخادم متوقف").result
    assert [(s.step_no, s.result) for s in saved.steps] == [(1, "pass"), (2, "note")]
    assert [s.result for s in read_check(world, "USR-001").current_result.steps] == ["pass", "note"]


def test_a_blocked_result_opens_no_ticket_from_the_steps_before_it(build, world, screen):
    rnd = _scenario(build, screen, n=2)
    build.result(rnd.id, "USR-001", "fail", severity="major", note="x", steps=_steps("pass", "fail"))
    assert read_ticket(world, "BUG-001").title.startswith("USR-001 · بيع — step 2")
    build.act("BUG-001", "start_fix")
    build.result(rnd.id, "USR-001", "pass", steps=_steps("pass", "pass"))
    build.act("BUG-001", "ready_for_retest", commit_ref="a1b2c3d")
    # step 2 passed earlier in the round, and the ticket now awaits its retest: a block must not judge it
    blocked = build.result(rnd.id, "USR-001", "blocked", note="الخادم متوقف")
    assert blocked.ticket_changes == []
    assert read_ticket(world, "BUG-001").status == "awaiting_retest"
    with world("owner") as ctx:
        rows = commands_tickets.ticket_list(ctx, commands_tickets.TicketFilters()).rows
    assert [i.code for i in rows] == ["BUG-001"]
    # the twin went with judge_retests: no result judges a retest


def test_save_and_next_skips_a_blocked_check(build, world, screen):
    for name in ("أ", "ب", "ج"):
        build.check(screen.id, name)
    rnd = build.round()
    build.result(rnd.id, "USR-002", "blocked", note="x")
    assert read_next(world, rnd.id, "USR-002").code == "USR-003"
    build.result(rnd.id, "USR-003", "pass")
    assert read_next(world, rnd.id, "USR-003").code == "USR-001"
    build.result(rnd.id, "USR-001", "pass")
    assert read_next(world, rnd.id, "USR-001") is None


# ── the block lifts when its ticket closes ──


def test_closing_the_ticket_lifts_the_block_in_a_running_round(build, world, screen):
    build.check(screen.id)
    rnd = build.round()
    bug = _open_bug(build, screen)
    build.result(rnd.id, "USR-001", "blocked", blocked_by=bug)
    assert read_node_checks(world, screen.id)[0].block_lifted is False
    build.act(bug, "close", close_reason="by_design", who="owner")
    row = read_node_checks(world, screen.id)[0]
    assert (row.result, row.blocked_by, row.block_lifted) == (None, None, True)
    with world("owner") as ctx:
        round_page = commands_views.round_page(ctx)
    assert [(c.total, c.tested, c.blocked) for c in (read_counts(world, screen.id), round_page.counts,
                                                     read_rounds(world)[0].counts)] == [(1, 0, 0)] * 3
    detail = read_check(world, "USR-001")
    assert detail.current_result is None and detail.block_lifted.ticket == bug
    assert [e.result for e in detail.earlier_results] == ["blocked"]  # the block stays in the round's history


def test_a_lifted_block_counts_as_not_checked_and_save_and_next_goes_to_it(build, world, screen):
    for name in ("أ", "ب", "ج"):
        build.check(screen.id, name)
    rnd = build.round()
    bug = _open_bug(build, screen)
    build.result(rnd.id, "USR-002", "blocked", blocked_by=bug)
    build.result(rnd.id, "USR-001", "pass")
    assert read_next(world, rnd.id, "USR-001").code == "USR-003"  # blocked: skipped
    build.act(bug, "close", close_reason="by_design", who="owner")
    build.result(rnd.id, "USR-001", "pass")
    assert read_next(world, rnd.id, "USR-001").code == "USR-002"  # lifted: waiting again
    assert read_counts(world, screen.id).tested == 1


def test_a_fixed_verdict_lifts_the_block_too(build, world, screen):
    build.check(screen.id)
    build.check(screen.id, "ب")
    rnd = build.round()
    build.result(rnd.id, "USR-001", "fail", severity="major", note="x")
    _fixed(build, "BUG-001")
    build.result(rnd.id, "USR-002", "blocked", blocked_by="BUG-001")
    assert build.act("BUG-001", "fixed", who="owner", build="2.4.1").status == "closed"
    assert read_node_checks(world, screen.id)[1].block_lifted is True


def test_a_closed_round_keeps_its_blocked_count(build, world, screen):
    build.check(screen.id)
    first = build.round()
    bug = _open_bug(build, screen)
    build.result(first.id, "USR-001", "blocked", blocked_by=bug)
    build.close(first.id)
    build.act(bug, "close", close_reason="by_design", who="owner")
    kept = {r.id: r for r in read_rounds(world)}[first.id]
    assert kept.counts.blocked == 1
    # the twin: a running round of its own is lifted by the same close
    build.act(bug, "reopen", body="again", who="owner")
    second = build.round()
    build.result(second.id, "USR-001", "blocked", blocked_by=bug)
    build.act(bug, "close", close_reason="by_design", who="owner")
    assert read_rounds(world)[0].counts.blocked == 0


def test_deferring_the_ticket_does_not_lift_the_block(build, world, screen):
    build.check(screen.id)
    rnd = build.round()
    enhancement = build.ticket(kind="enhancement", title="تغيير", node=screen.id)
    build.result(rnd.id, "USR-001", "blocked", blocked_by=enhancement)
    build.act(enhancement, "defer", body="later", who="owner")
    assert read_node_checks(world, screen.id)[0].result == "blocked"
    # the twin: closing the deferred ticket lifts it
    build.act(enhancement, "close", close_reason="wont_do", who="owner")
    assert read_node_checks(world, screen.id)[0].block_lifted is True


def test_a_new_result_after_the_lift_counts_as_usual(build, world, screen):
    build.check(screen.id)
    rnd = build.round()
    bug = _open_bug(build, screen)
    build.result(rnd.id, "USR-001", "blocked", blocked_by=bug)
    build.act(bug, "close", close_reason="by_design", who="owner")
    assert build.result(rnd.id, "USR-001", "pass").result.result == "pass"
    row = read_node_checks(world, screen.id)[0]
    assert (row.result, row.block_lifted) == ("pass", False)
    assert read_counts(world, screen.id).tested == 1
    page = read_check(world, "USR-001")
    assert ([e.result for e in page.earlier_results], page.current_result.result) == (["blocked"], "pass")
    assert page.block_lifted is None


def test_a_scenario_saved_after_the_lift_still_sees_the_steps_recorded_before_the_block(build, screen):
    rnd = _scenario(build, screen)
    bug = _open_bug(build, screen)
    refused(build.result, rnd.id, "USR-001", "pass", steps=_steps("pass", "pass"))  # step 3 is missing
    build.result(rnd.id, "USR-001", "note", ticket_kind="enhancement", note="x", steps=_steps("pass", "pass"),
                 severity="minor")
    build.result(rnd.id, "USR-001", "blocked", blocked_by=bug)
    build.act(bug, "close", close_reason="by_design", who="owner")
    # steps 1 and 2 are carried onto the new row, so the request needs only step 3
    saved = build.result(rnd.id, "USR-001", "pass", note="x", steps=_steps("pass", "pass", "pass")[2:]).result
    assert [(s.step_no, s.result) for s in saved.steps] == [(1, "pass"), (2, "pass"), (3, "pass")]
