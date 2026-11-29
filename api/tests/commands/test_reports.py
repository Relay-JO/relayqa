"""A round's report, read through the command.

The project has two environments and three rounds: A and C on Chrome, B on Firefox, started so that B sits between A
and C in time.
"""
import pytest
from sqlalchemy import event, select

from app.projects.world import in_project
from app.infrastructure.db import get_engine
from app.checks.models import Check
from app.checks.shapes import StepIn
from app.tickets.tickets import ticket_briefs_for_checks
from tests.build import SECTION_TITLE, person_id, proven
from tests.commands.conftest import refused
from app.reports import commands as commands_reports

OWNER_NAME, TESTER_NAME = "ليث", "ليلى"


@pytest.fixture
def report_section(build):
    return build.section(SECTION_TITLE, "USR", checks=("أول", "ثان", "ثالث"))


@pytest.fixture
def started(build, report_section):
    """Start A (Chrome) and B (Firefox) together; answer their ids and Chrome's."""
    chrome = build.environment("Chrome")
    firefox = build.environment("Firefox")
    a, b = build.rounds(environments=(chrome, firefox))
    return {"a": a.id, "b": b.id, "chrome": chrome}


def _then_c(build, started):
    """Close A, which takes no more results, then start C on Chrome; answer the three rounds' ids."""
    build.close(started["a"])
    return {"a": started["a"], "b": started["b"], "c": build.round(environments=(started["chrome"],)).id}


@pytest.fixture
def rounds(build, started):
    """Answer the ids of A (closed), B (running) and C (running)."""
    return _then_c(build, started)


def _report(world, round_id, who="owner", lang="en"):
    with world(who, lang=lang) as ctx:
        return commands_reports.round_report(ctx, round_id)


def _codes(rows):
    return [row.code for row in rows]


def test_the_report_lists_what_failed_and_what_was_blocked_with_who_recorded_it(build, world, report_section, rounds):
    build.person("tester", "tester", name=TESTER_NAME)
    stopper = build.ticket(node=report_section.id)
    for code in ("USR-002", "USR-003"):
        build.assign(rounds["c"], person_id("tester"), code)
    build.result(rounds["c"], "USR-001", "fail", severity="major", note="النص مقلوب")
    build.result(rounds["c"], "USR-002", "note", note="اللون باهت", ticket_kind="enhancement", who="tester",
                 severity="minor")
    build.result(rounds["c"], "USR-003", "blocked", blocked_by=stopper, who="tester")
    report = _report(world, rounds["c"])
    assert (report.round.id, report.round.counts.failed, report.round.counts.noted, report.round.counts.blocked) == (
        rounds["c"], 1, 1, 1)
    assert _codes(report.failed) == ["USR-001", "USR-002"]
    first, second = report.failed
    assert (first.element, first.result, first.severity, first.note) == ("أول", "fail", "major", "النص مقلوب")
    assert (first.tested.by, second.tested.by) == (OWNER_NAME, TESTER_NAME)
    assert [(i.kind, i.status) for i in first.tickets] == [("bug", "new")]
    assert [i.kind for i in second.tickets] == ["enhancement"]
    assert (first.product_language, first.blocked_by, first.block_lifted) == (None, None, False)
    (blocked,) = report.blocked
    assert (blocked.code, blocked.result, blocked.blocked_by, blocked.block_lifted) == ("USR-003", "blocked", stopper,
                                                                                       False)
    assert blocked.tested.by == TESTER_NAME
    assert report.round.environment.name == "Chrome"  # the page reads the round's own shape from the same answer


def test_the_report_lists_the_tickets_opened_from_the_round_even_by_an_earlier_result(build, world, report_section,
                                                                                      rounds):
    build.result(rounds["c"], "USR-001", "fail", severity="major", note="مقلوب")
    build.result(rounds["c"], "USR-002", "fail", severity="minor", note="مائل")
    build.result(rounds["c"], "USR-001", "pass")  # the failed row is history now, and its ticket is still open
    report = _report(world, rounds["c"])
    assert _codes(report.failed) == ["USR-002"]
    assert [(i.code, i.kind) for i in report.opened_tickets] == [("BUG-001", "bug"), ("BUG-002", "bug")]
    assert _report(world, rounds["b"]).opened_tickets == []  # another round opened none


def test_fixed_and_regressions_compare_with_the_round_before_on_the_same_environment(build, world, report_section,
                                                                                    started):
    # B runs on Firefox between A and C, and would give another answer if the environment did not count
    for code, result in (("USR-001", "fail"), ("USR-002", "pass"), ("USR-003", "pass")):
        _record(build, started["a"], code, result)
    _record(build, started["b"], "USR-003", "fail")
    rounds = _then_c(build, started)
    for code, result in (("USR-001", "pass"), ("USR-002", "fail"), ("USR-003", "pass")):
        _record(build, rounds["c"], code, result)
    report = _report(world, rounds["c"])
    assert (report.previous.id, report.previous.environment) == (rounds["a"], "Chrome")
    assert _codes(report.fixed) == ["USR-001"] and _codes(report.regressions) == ["USR-002"]
    assert (report.fixed[0].result_a, report.fixed[0].result_b) == ("fail", "pass")


def _record(build, round_id, code, result):
    """Record a result in a round, with a severity when it fails."""
    build.result(round_id, code, result, severity="major" if result == "fail" else None)


def _agent_fails(build, rounds):
    """Let the owner fail USR-001, and the tester's agent fail USR-002, which its owner holds, in C."""
    build.person("tester", "tester", name=TESTER_NAME)
    agent = build.agent("tester", "tester")
    build.assign(rounds["c"], person_id("tester"), "USR-002")
    _record(build, rounds["c"], "USR-001", "fail")
    build.result(rounds["c"], "USR-002", "fail", severity="major", who=agent)  # the check its owner holds


# Mutation: in `reports._rows`, write `agent=False`; this fails.
def test_a_report_marks_an_agents_result(build, world, report_section, rounds):
    _agent_fails(build, rounds)
    report = _report(world, rounds["c"])
    assert [(r.code, r.tested.agent) for r in report.failed] == [("USR-001", False), ("USR-002", True)]


# Mutation: in `reports._testers`, list the humans who recorded alone (`humans = set(counted) - set(agents)`); this
# fails, for the agent has no owner's row.
def test_an_agent_is_listed_under_its_owner_who_recorded_nothing(build, world, report_section, rounds):
    _agent_fails(build, rounds)
    report = _report(world, rounds["c"])
    # the tester recorded nothing, and is listed with 0 so that the agent sits under them
    assert [(t.results, t.agent, t.owner) for t in report.testers] == [(1, False, None), (0, False, None),
                                                                        (1, True, TESTER_NAME)]
    assert [t.name for t in report.testers][:2] == [OWNER_NAME, TESTER_NAME]


def test_a_first_round_on_an_environment_has_no_previous_and_no_fixed(build, world, report_section, rounds):
    _record(build, rounds["b"], "USR-001", "fail")
    report = _report(world, rounds["b"])
    assert report.previous is None
    assert (report.fixed, report.regressions) == ([], [])
    assert _codes(report.failed) == ["USR-001"]
    assert _report(world, rounds["a"]).previous is None  # A is the first on Chrome, though B started with it


def test_a_lifted_block_is_listed_as_lifted(build, world, report_section, rounds):
    stopper = build.ticket(node=report_section.id)
    build.result(rounds["c"], "USR-003", "blocked", blocked_by=stopper)
    build.act(stopper, "close", close_reason="by_design", who="owner")
    report = _report(world, rounds["c"])
    assert report.round.counts.blocked == 0  # a lifted block counts for nothing
    (blocked,) = report.blocked
    assert (blocked.code, blocked.blocked_by, blocked.block_lifted) == ("USR-003", stopper, True)


def test_the_testers_count_their_latest_results(build, world, report_section, rounds):
    build.person("tester", "tester", name=TESTER_NAME)
    _record(build, rounds["c"], "USR-001", "fail")
    _record(build, rounds["c"], "USR-001", "pass")  # replaced: the first save is history and counts for nobody
    _record(build, rounds["c"], "USR-002", "pass")
    build.assign(rounds["c"], person_id("tester"), "USR-003")
    build.result(rounds["c"], "USR-003", "pass", who="tester")
    report = _report(world, rounds["c"])
    assert [(t.name, t.results) for t in report.testers] == [(OWNER_NAME, 2), (TESTER_NAME, 1)]
    assert _report(world, rounds["b"]).testers == []


def _failed_in_languages(build, started) -> dict:
    """Fail USR-001 in both product languages and USR-002 in English alone, in C; answer the three rounds' ids."""
    arabic = build.product_language("العربية")
    english = build.product_language("English")
    for code in ("USR-001", "USR-002"):
        build.edit_check(code, languages="all", who="owner")
    rounds = _then_c(build, started)  # C starts after the languages, so it has them; B started before and has none
    for language in (english, arabic):  # saved out of order: the languages' order decides
        build.result(rounds["c"], "USR-001", "fail", severity="major", note="مقلوب", product_language_id=language)
    build.result(rounds["c"], "USR-002", "fail", severity="minor", note="مائل", product_language_id=english)
    return rounds


def test_the_report_lists_a_failure_in_each_product_language(build, world, report_section, started):
    rounds = _failed_in_languages(build, started)
    report = _report(world, rounds["c"])
    assert [(r.code, r.product_language) for r in report.failed] == [
        ("USR-001", "العربية"), ("USR-001", "English"), ("USR-002", "English")]


def test_a_check_waiting_for_a_language_is_partial_with_the_languages_left(build, world, report_section, started):
    rounds = _failed_in_languages(build, started)
    report = _report(world, rounds["c"])
    # USR-002 waits for Arabic, so it is partial; USR-001 has both
    assert _codes(report.partial) == ["USR-002"]
    assert report.languages_left == {"USR-002": ["العربية"]}
    assert _report(world, rounds["b"]).languages_left == {}


def test_a_check_partial_by_its_steps_alone_is_no_key_of_languages_left(build, world, report_section):
    steps = [StepIn(action="افتح", expected="تفتح"), StepIn(action="احفظ", expected="يحفظ")]
    build.check(report_section.id, "سيناريو", check_kind="scenario", steps=steps)
    rnd = build.round()
    build.result(rnd.id, "USR-004", "fail", severity="major", note="x",
                 steps=[{"step_no": 2, "result": "fail", "severity": "major"}])
    report = _report(world, rnd.id)
    assert _codes(report.partial) == ["USR-004"] and report.languages_left == {}
    # the row says how far the steps got: one of two recorded, and the text it was tested on names it
    assert [(r.element, r.steps_recorded, r.steps_total) for r in report.partial] == [("سيناريو", 1, 2)]


def _rename(build, code, element):
    """Give the check a new version with another text, as a developer edits it in the library."""
    build.edit_check(code, element=element, change_reason="wrong_type")


def test_a_closed_reports_failed_and_blocked_rows_keep_the_text_they_were_tested_on(build, world, report_section):
    stopper = build.ticket(node=report_section.id)
    rnd = build.round()
    build.result(rnd.id, "USR-001", "fail", severity="major", note="مقلوب")
    build.result(rnd.id, "USR-002", "blocked", blocked_by=stopper)
    build.close(rnd.id)
    _rename(build, "USR-001", "بديل الأول")
    _rename(build, "USR-002", "بديل الثاني")
    report = _report(world, rnd.id)
    assert [(row.element, row.note) for row in report.failed] == [("أول", "مقلوب")]
    assert [row.element for row in report.blocked] == ["ثان"]


def test_a_failure_saved_after_an_edit_shows_the_new_text(build, world, report_section):
    rnd = build.round()
    _rename(build, "USR-001", "بديل الأول")
    build.result(rnd.id, "USR-001", "fail", severity="major", note="مقلوب")
    assert [row.element for row in _report(world, rnd.id).failed] == ["بديل الأول"]  # the twin: version 2's text


def test_a_closed_reports_partial_row_keeps_the_text_it_was_tested_on(build, world, report_section):
    steps = [StepIn(action="افتح", expected="تفتح"), StepIn(action="احفظ", expected="يحفظ")]
    build.check(report_section.id, "سيناريو", check_kind="scenario", steps=steps)
    rnd = build.round()
    build.result(rnd.id, "USR-004", "fail", severity="major", note="x",
                 steps=[{"step_no": 2, "result": "fail", "severity": "major"}])
    build.close(rnd.id)
    _rename(build, "USR-004", "سيناريو جديد")
    report = _report(world, rnd.id)
    assert [(r.element, r.steps_recorded, r.steps_total) for r in report.partial] == [("سيناريو", 1, 2)]


# Mutation: in `reports._rows`, join `CheckVersion.version == Check.current_version` again; the first test goes red.


def test_the_tickets_of_the_rows_are_read_with_each_check_once(world, report_section):
    # A check failed in five languages is five rows of the report, and its tickets are read
    # with its id sent once (919 ids for 190 checks at a large project's size, 17ms). Mutation: `.in_(check_ids)` again in
    # rows.ticket_briefs_for_checks; this fails.
    sent = []

    def listener(_conn, _cursor, statement, parameters, *_args):
        if "FROM tickets" in statement:
            sent.append(sorted(v for k, v in parameters.items() if k.startswith("check_id")))

    with world() as ctx:
        one, two = (ctx.session.scalar(select(Check.id).where(Check.code == code)) for code in ("USR-001", "USR-002"))
        event.listen(get_engine(), "before_cursor_execute", listener)
        try:
            ticket_briefs_for_checks(ctx.session, [one, one, two, one])
        finally:
            event.remove(get_engine(), "before_cursor_execute", listener)
    assert sent == [sorted({one, two})]


def test_the_report_refuses_a_round_that_does_not_exist(world, rounds):
    assert refused(_report, world, rounds["c"] + 999).code == "ROUND_NOT_FOUND"


def _seed_for_counts(made, checks, languages):
    """Make a project with `checks` checks and `languages` product languages and two rounds on one environment.

    The first round passes the first check in every language and closes; the second fails the first check in every
    language but the last (with 2 languages or more, a partial check), blocks the second and notes the third, and fails
    the rest, so every list of the report has rows.
    """
    ids = [made.product_language(f"لغة {i}") for i in range(languages)]
    environment = made.environment("Chrome")
    section = made.section()
    for i in range(checks):
        made.check(section.id, f"فحص {i}", languages="all")
    codes = [f"USR-{i + 1:03d}" for i in range(checks)]
    first = made.round(environments=(environment,))
    for language in ids:
        made.result(first.id, codes[0], "pass", product_language_id=language)
    made.close(first.id)
    second = made.round(environments=(environment,))
    stopper = made.ticket(node=section.id)
    for n, code in enumerate(codes):
        for k, language in enumerate(ids):
            if languages > 1 and (n, k) == (0, languages - 1):
                continue  # the first check lacks its last language: it is partial
            if n == 1:
                made.result(second.id, code, "blocked", blocked_by=stopper, product_language_id=language)
            elif n == 2:
                made.result(second.id, code, "note", note="x", ticket_kind="enhancement", product_language_id=language,
                            severity="minor")
            else:
                made.result(second.id, code, "fail", severity="major", note="x", product_language_id=language)
    return second.id


def _report_statements(build, count_queries, checks, languages):
    """Build a project of `checks` checks in `languages` languages; answer its report and the statements it ran."""
    made = build.project(f"rep{checks}x{languages}")
    round_id = _seed_for_counts(made, checks, languages)
    with count_queries(made.slug) as statements, in_project(made.slug, proven("owner")) as ctx:
        report = commands_reports.round_report(ctx, round_id)
    return report, len(statements)


def _lists(report):
    """Return whether each list the seed fills has rows, and the regressions' codes."""
    return bool(report.failed), bool(report.blocked), bool(report.opened_tickets), _codes(report.regressions)


def test_the_reports_query_count_does_not_grow_with_checks(build, count_queries):
    few, few_statements = _report_statements(build, count_queries, 3, 1)
    many, many_statements = _report_statements(build, count_queries, 30, 1)
    assert [_lists(few), _lists(many)] == [(True, True, True, ["USR-001"])] * 2
    assert many_statements == few_statements


def test_the_reports_query_count_does_not_grow_with_languages(build, count_queries):
    one, one_statements = _report_statements(build, count_queries, 3, 1)
    three, three_statements = _report_statements(build, count_queries, 3, 3)
    assert [_lists(one), _lists(three)] == [(True, True, True, ["USR-001"])] * 2
    assert (_codes(three.partial), three.languages_left) == (["USR-001"], {"USR-001": ["لغة 2"]})
    assert three_statements == one_statements
