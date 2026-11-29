"""A result per product language: each language of a check takes its own result in a round, and
the check counts by them. The project has Arabic and English; the field check A (USR-001) and the scenario S (USR-002)
take both, and the field check B (USR-003) takes Arabic alone.
"""
from typing import NamedTuple

import pytest

from app.views import commands as commands_views
from app.projects.world import in_project
from app.rounds import commands as commands_rounds
from app.rounds.shapes import ResultIn
from app.checks.shapes import StepIn
from tests.build import proven
from tests.commands.conftest import (read_check, read_counts, read_next, read_node_checks, read_rounds, read_ticket,
                                     refused)
from app.workflows import record_result as workflows_record_result

A, S, B = "USR-001", "USR-002", "USR-003"
TWO_STEPS = [StepIn(action="افتح", expected="تفتح"), StepIn(action="احفظ", expected="يحفظ")]

# what a step that opens a ticket names
BAD_STEP = {"fail": {"severity": "major"}, "note": {"severity": "minor", "ticket_kind": "enhancement"}}


class Langs(NamedTuple):
    """The project's two languages, its section and its running round."""
    arabic: int
    english: int
    section: int
    round: int


@pytest.fixture
def langs(build):
    """The project's two languages and the three checks A, S and B, in a running round that takes both languages."""
    arabic, english = build.product_language(), build.product_language("English")
    section = build.section()
    build.check(section.id, "الاسم", languages="all")
    build.check(section.id, "الحفظ", check_kind="scenario", check_type="scenario", steps=TWO_STEPS, languages="all")
    build.check(section.id, "الاتجاه", languages="some", product_language_ids=[arabic])
    return Langs(arabic, english, section.id, build.round().id)


@pytest.fixture
def no_language(build):
    """Five checks of a project with no language, in a running round: USR-005 is a scenario. Answer the section and round."""
    section = build.section()
    for element in ("الاسم", "البريد", "الهاتف", "العنوان"):
        build.check(section.id, element)
    build.check(section.id, "الحفظ", check_kind="scenario", check_type="scenario", steps=TWO_STEPS)
    return section.id, build.round().id


def _row(world, section, code):
    """Return the check's row on its section's page."""
    return next(r for r in read_node_checks(world, section) if r.code == code)


def _round(world, round_id):
    """Return the round as the rounds page lists it."""
    return next(r for r in read_rounds(world) if r.id == round_id)


def _steps(*results):
    """Return step results: a bad step names the severity (and, for a note, the kind) of its ticket."""
    return [{"step_no": n, "result": r, **BAD_STEP.get(r, {})} for n, r in enumerate(results, start=1)]


def _language_of(saved):
    """Return the id and the name of the language a saved result is for."""
    return saved.result.product_language.id, saved.result.product_language.name


def test_each_language_of_a_check_takes_its_own_result(build, world, langs):
    saved = build.result(langs.round, A, "pass", product_language_id=langs.arabic)
    assert _language_of(saved) == (langs.arabic, "العربية")
    build.result(langs.round, A, "fail", severity="major", note="النص مقلوب", product_language_id=langs.english)
    page = read_check(world, A)
    assert [(p.product_language.name, p.result.result) for p in page.product_languages] == [
        ("العربية", "pass"), ("English", "fail")]
    assert page.earlier_results == []  # the latest row of each language is not history


def test_a_later_result_in_a_language_is_its_latest_and_the_first_is_history(build, world, langs):
    build.result(langs.round, A, "pass", product_language_id=langs.arabic)
    build.result(langs.round, A, "fail", severity="major", note="النص مقلوب", product_language_id=langs.english)
    build.result(langs.round, A, "note", note="لون باهت", ticket_kind="enhancement", severity="minor",
                 product_language_id=langs.arabic)
    page = read_check(world, A)
    assert [p.result.result for p in page.product_languages] == ["note", "fail"]
    assert [(r.result, r.product_language.id) for r in page.earlier_results] == [("pass", langs.arabic)]


def test_a_check_of_one_language_lists_that_language_alone(world, langs):
    assert [p.product_language.name for p in read_check(world, B).product_languages] == ["العربية"]


def test_a_pass_in_one_language_is_partial_until_every_language_is_recorded(build, world, langs):
    build.result(langs.round, A, "pass", product_language_id=langs.arabic)
    row, counts = _row(world, langs.section, A), read_counts(world, langs.section)
    assert (row.result, row.partial, row.languages_taken, row.languages_recorded) == ("pass", True, 2, 1)
    assert (counts.tested, counts.passed, counts.partial) == (1, 1, 1)
    assert read_check(world, A).current_result.result == "pass"
    build.result(langs.round, A, "pass", product_language_id=langs.english)
    row, counts = _row(world, langs.section, A), read_counts(world, langs.section)
    assert (row.result, row.partial, row.languages_recorded) == ("pass", False, 2)
    assert (counts.tested, counts.passed, counts.partial) == (1, 1, 0)
    assert _round(world, langs.round).counts.passed == 1


def test_a_not_applicable_in_one_language_is_partial_too(build, world, langs):
    build.result(langs.round, A, "na", note="لا ينطبق", product_language_id=langs.arabic)
    row, counts = _row(world, langs.section, A), read_counts(world, langs.section)
    assert (row.result, row.partial) == ("na", True)
    assert (counts.tested, counts.partial) == (1, 1)
    build.result(langs.round, A, "na", note="لا ينطبق", product_language_id=langs.english)
    row, counts = _row(world, langs.section, A), read_counts(world, langs.section)
    assert (row.result, row.partial) == ("na", False)
    assert (counts.tested, counts.partial) == (1, 0)


def test_unclear_or_blocked_with_a_language_left_is_neither_checked_nor_partial(build, world, langs):
    build.result(langs.round, A, "blocked", note="الخادم متوقف", product_language_id=langs.arabic)
    counts = read_counts(world, langs.section)
    assert (counts.tested, counts.partial) == (0, 0)


def test_a_failure_in_one_language_is_the_checks_result_and_partial_while_a_language_is_left(build, world, langs):
    build.result(langs.round, A, "fail", severity="major", note="مقلوب", product_language_id=langs.english)
    row, counts = _row(world, langs.section, A), read_counts(world, langs.section)
    assert (row.result, row.partial) == ("fail", True)
    assert (counts.failed, counts.partial) == (1, 1)
    assert _round(world, langs.round).partial_codes == [A]
    build.result(langs.round, A, "pass", product_language_id=langs.arabic)
    row = _row(world, langs.section, A)
    assert (row.result, row.partial) == ("fail", False)
    assert _round(world, langs.round).partial_codes == []


def test_the_worst_result_of_the_languages_is_the_checks_in_the_outcomes_order(build, world, langs):
    # a block in one language is the check's over a note in the other
    build.result(langs.round, S, "note", note="بطء", ticket_kind="enhancement", steps=_steps("note", "pass"),
                 product_language_id=langs.arabic, severity="minor")
    build.result(langs.round, S, "blocked", note="الخادم متوقف", product_language_id=langs.english)
    assert _row(world, langs.section, S).result == "blocked"


def test_a_check_with_one_language_counts_as_today(build, world, langs):
    build.result(langs.round, B, "pass", product_language_id=langs.arabic)
    row = _row(world, langs.section, B)
    assert (row.result, row.languages_taken, row.languages_recorded, row.partial) == ("pass", 1, 1, False)
    build.result(langs.round, B, "fail", severity="minor", note="مقلوب", product_language_id=langs.arabic)
    row = _row(world, langs.section, B)
    assert (row.result, row.partial) == ("fail", False)


def test_save_and_next_goes_to_a_check_with_a_language_left(build, world, langs):
    build.result(langs.round, B, "pass", product_language_id=langs.arabic)
    # A has an outcome, "fail", and still a language to record: it is not walked
    build.result(langs.round, A, "fail", severity="major", note="مقلوب", product_language_id=langs.arabic)
    build.result(langs.round, S, "pass", steps=_steps("pass", "pass"), product_language_id=langs.arabic)
    assert read_next(world, langs.round, S).code == A


def test_save_and_next_ends_once_every_language_of_every_check_is_recorded(build, world, langs):
    build.result(langs.round, B, "pass", product_language_id=langs.arabic)
    for language in (langs.arabic, langs.english):
        build.result(langs.round, A, "pass", product_language_id=language)
        build.result(langs.round, S, "pass", steps=_steps("pass", "pass"), product_language_id=language)
    assert read_next(world, langs.round, S) is None


def test_a_language_added_to_the_project_changes_no_running_round(build, world, langs):
    build.result(langs.round, A, "pass", product_language_id=langs.arabic)
    build.result(langs.round, A, "pass", product_language_id=langs.english)
    build.result(langs.round, B, "pass", product_language_id=langs.arabic)
    assert read_counts(world, langs.section).tested == 2
    build.product_language("Français")
    # the round started with two languages and keeps them: A stays checked, and so does B
    row = _row(world, langs.section, A)
    assert (row.result, row.languages_taken, row.languages_recorded) == ("pass", 2, 2)
    assert _row(world, langs.section, B).result == "pass"
    assert (read_counts(world, langs.section).tested, _round(world, langs.round).counts.tested) == (2, 2)


def test_a_language_disabled_in_the_project_changes_no_running_round(build, world, langs):
    build.result(langs.round, A, "pass", product_language_id=langs.arabic)
    build.result(langs.round, A, "fail", severity="major", note="مقلوب", product_language_id=langs.english)
    assert _row(world, langs.section, A).result == "fail"
    build.product_language_active(langs.english, False)
    # the round started with both languages and keeps them
    row = _row(world, langs.section, A)
    assert (row.result, row.languages_taken) == ("fail", 2)
    page = read_check(world, A)
    assert [p.product_language.id for p in page.product_languages] == [langs.arabic, langs.english]


def test_a_result_is_still_recorded_in_a_language_disabled_after_the_round_started(build, langs):
    build.product_language_active(langs.english, False)
    saved = build.result(langs.round, A, "pass", product_language_id=langs.english)
    assert _language_of(saved) == (langs.english, "English")


def test_a_round_started_with_no_language_takes_a_result_with_none(build, world):
    build.check(build.section().id, languages="all")
    rnd = build.round()
    assert build.result(rnd.id, A).result.product_language is None
    assert _round(world, rnd.id).counts.tested == 1


def test_a_result_naming_a_language_that_does_not_exist_is_refused_in_a_round_with_no_language(build):
    build.check(build.section().id, languages="all")
    rnd = build.round()
    assert refused(build.result, rnd.id, A, "pass", product_language_id=999999).code == "PRODUCT_LANGUAGE_NOT_FOUND"


def test_a_result_naming_a_language_that_does_not_exist_is_refused_in_a_round_with_languages(build, langs):
    assert refused(build.result, langs.round, A, "pass", product_language_id=999999).code == "PRODUCT_LANGUAGE_NOT_FOUND"


def test_a_result_needs_a_language_when_the_check_takes_languages_in_the_round(build, langs):
    assert refused(build.result, langs.round, A, "pass").code == "RESULT_PRODUCT_LANGUAGE_REQUIRED"


def test_a_result_needs_a_language_the_check_takes(build, langs):
    refusal = refused(build.result, langs.round, B, "pass", product_language_id=langs.english)
    assert (refusal.code, refusal.params) == ("RESULT_PRODUCT_LANGUAGE_NOT_OF_CHECK",
                                              {"code": B, "name": "English", "number": 1})


def test_a_result_in_a_language_the_check_takes_is_saved(build, langs):
    saved = build.result(langs.round, B, "pass", product_language_id=langs.arabic)
    assert saved.result.result == "pass"


def test_a_ticket_keeps_the_language_it_failed_in(build, world, langs):
    saved = build.result(langs.round, A, "fail", severity="major", note="مقلوب", product_language_id=langs.arabic)
    assert [(c.code, c.change) for c in saved.ticket_changes] == [("BUG-001", "opened")]
    ticket = read_ticket(world, "BUG-001")
    assert (ticket.product_language.id, ticket.product_language.name) == (langs.arabic, "العربية")


def test_a_failure_in_another_language_opens_a_ticket_of_its_own(build, world, langs):
    build.result(langs.round, A, "fail", severity="major", note="مقلوب", product_language_id=langs.arabic)
    saved = build.result(langs.round, A, "fail", severity="major", note="مقلوب", product_language_id=langs.english)
    assert [(c.code, c.change) for c in saved.ticket_changes] == [("BUG-002", "opened")]
    assert read_ticket(world, "BUG-002").product_language.name == "English"


def test_no_result_closes_a_ticket_awaiting_its_retest(build, world, langs):
    build.result(langs.round, A, "fail", severity="major", note="مقلوب", product_language_id=langs.arabic)
    build.act("BUG-001", "start_fix")
    build.act("BUG-001", "ready_for_retest", commit_ref="a1b2c3d")
    assert build.result(langs.round, A, "pass", product_language_id=langs.english).ticket_changes == []
    assert read_ticket(world, "BUG-001").status == "awaiting_retest"
    assert build.result(langs.round, A, "pass", product_language_id=langs.arabic).ticket_changes == []
    assert read_ticket(world, "BUG-001").status == "awaiting_retest"


def test_the_check_page_says_where_a_note_opens_a_ticket_in_each_language(build, world, langs):
    # a note with no bad step in Arabic opens an enhancement: it covers the whole check in Arabic alone
    build.result(langs.round, A, "note", note="مقلوب", ticket_kind="enhancement", severity="minor",
                 product_language_id=langs.arabic)
    table = {row.product_language_id: row for row in read_check(world, A).new_ticket_at}
    assert (table[langs.arabic].without_step, table[langs.arabic].steps) == (False, [])  # no step: covers all
    assert (table[langs.english].without_step, table[langs.english].steps) == (True, [1])


def test_a_note_in_a_language_where_it_opens_a_ticket_needs_the_tickets_kind(build, langs):
    build.result(langs.round, A, "note", note="مقلوب", ticket_kind="enhancement", severity="minor",
                 product_language_id=langs.arabic)
    refusal = refused(build.result, langs.round, A, "note", note="x", product_language_id=langs.english)
    assert refusal.code == "RESULT_TICKET_KIND_REQUIRED"


def test_a_note_in_a_language_where_it_opens_no_ticket_needs_no_kind(build, langs):
    build.result(langs.round, A, "note", note="مقلوب", ticket_kind="enhancement", severity="minor",
                 product_language_id=langs.arabic)
    assert build.result(langs.round, A, "note", note="x", product_language_id=langs.arabic).result.result == "note"


def test_a_scenario_says_which_steps_open_a_ticket(build, world, langs):
    build.result(langs.round, S, "fail", severity="major", note="الخطوة 2", steps=_steps("pass", "fail"),
                 product_language_id=langs.arabic)
    row = next(r for r in read_check(world, S).new_ticket_at if r.product_language_id == langs.arabic)
    # the bug of step 2 covers step 2; step 1, and a note with no bad step, still open one
    assert (row.without_step, row.steps) == (True, [1])


def _results_of_a_project_with_no_language(build, round_id):
    """Record the five results the figures below are read from."""
    build.result(round_id, "USR-001", "pass")
    build.result(round_id, "USR-002", "fail", severity="major", note="مقلوب")
    build.result(round_id, "USR-003", "pass")
    build.result(round_id, "USR-003", "note", note="باهت", ticket_kind="enhancement", severity="minor")
    build.result(round_id, "USR-004", "blocked", note="الخادم متوقف")
    build.result(round_id, "USR-005", "fail", severity="minor", note="لم يحفظ",
                 steps=[{"step_no": 2, "result": "fail", "severity": "major"}])


def test_a_project_with_no_language_counts_its_checks_as_before(build, world, no_language):
    # The same figures the round and the tree gave before the languages, for the same results
    section, round_id = no_language
    _results_of_a_project_with_no_language(build, round_id)
    counts = read_counts(world, section)
    assert (counts.total, counts.tested, counts.passed, counts.failed, counts.noted, counts.blocked,
            counts.partial) == (5, 4, 1, 2, 1, 1, 1)
    rounds = _round(world, round_id)
    assert (rounds.counts.tested, rounds.counts.partial) == (counts.tested, counts.partial)
    assert rounds.partial_codes == ["USR-005"]


def test_a_project_with_no_language_gives_each_check_its_result_as_before(build, world, no_language):
    section, round_id = no_language
    _results_of_a_project_with_no_language(build, round_id)
    rows = {r.code: r for r in read_node_checks(world, section)}
    assert [rows[c].result for c in sorted(rows)] == ["pass", "fail", "note", "blocked", "fail"]
    assert [(rows[c].languages_taken, rows[c].languages_recorded) for c in sorted(rows)] == [(1, 1)] * 5


def test_a_project_with_no_language_shows_a_result_and_its_ticket_with_no_language(build, world, no_language):
    _section, round_id = no_language
    _results_of_a_project_with_no_language(build, round_id)
    page = read_check(world, "USR-003")
    assert (page.current_result.result, [r.result for r in page.earlier_results]) == ("note", ["pass"])
    assert page.product_languages == []
    assert read_ticket(world, "ENH-001").product_language is None


def _statements(build, count_queries, slug, languages):
    """Return the statements each read and the save take in a project of `languages` product languages, all recorded."""
    other = build.project(slug)
    ids = [other.product_language(f"لغة {n}") for n in range(languages)]
    section = other.section("باب", "QRY")
    for element in ("أ", "ب"):
        other.check(section.id, element, languages="all")
    round_id = other.round().id
    for language in ids:
        other.result(round_id, "QRY-001", "fail", severity="major", note="x", product_language_id=language)
        other.result(round_id, "QRY-002", "pass", product_language_id=language)
    other.enter(round_id)
    reads = {
        "record_result": lambda ctx: workflows_record_result.record_result(
            ctx, round_id, "QRY-002", ResultIn(result="pass", product_language_id=ids[-1])),
        "check_page": lambda ctx: commands_views.check_page(ctx, "QRY-001"),
        "node_page": lambda ctx: commands_views.node_page(ctx, section.id),
        "round_list": lambda ctx: commands_rounds.round_list(ctx).rounds,
        "bootstrap": lambda ctx: commands_views.bootstrap(ctx),
        "counts": lambda ctx: commands_views.counts(ctx),
    }
    counted = {}
    for name, read in reads.items():
        with count_queries(slug) as statements, in_project(slug, proven("owner")) as ctx:
            read(ctx)
        counted[name] = len(statements)
    return counted


def test_the_reads_and_the_save_cost_the_same_with_one_language_or_three(build, count_queries):
    one = _statements(build, count_queries, "one-language", 1)
    three = _statements(build, count_queries, "three-languages", 3)
    assert 0 not in one.values(), "the test counted no statement"
    assert one == three, {c: (one[c], three[c]) for c in one}


@pytest.fixture
def results_before_the_languages(build):
    """Two checks, a round closed with a result on each, and a running round with one result, all before any language."""
    section = build.section()
    build.check(section.id, "الاسم")
    build.check(section.id, "البريد")
    first = build.round()
    build.result(first.id, A, "pass")
    build.result(first.id, "USR-002", "fail", severity="major", note="x")
    build.close(first.id)
    running = build.round()
    build.result(running.id, A, "pass")
    build.product_language("العربية")
    build.product_language("English")
    return first.id, running.id


def test_a_closed_round_keeps_the_results_saved_before_the_languages(world, results_before_the_languages):
    # A closed round keeps what it found: its results with no language stand for every language added after it
    first, _running = results_before_the_languages
    counts = _round(world, first).counts
    assert (counts.tested, counts.passed, counts.failed, counts.partial) == (2, 1, 1, 0)
    assert {h.round_id: h.result.result for h in read_check(world, A).history}[first] == "pass"


def test_a_running_round_started_before_the_languages_counts_its_result_with_none(world, results_before_the_languages):
    _first, running = results_before_the_languages
    assert {h.round_id: h.result.result for h in read_check(world, A).history}[running] == "pass"
    assert _round(world, running).counts.tested == 1
