"""A round keeps its product languages: it takes the project's active ones when it starts, as it
takes its environment, and a change of the project's settings afterwards changes no round, running or closed.

The two tests that prove the rule's two forms agree read the stored state and the rule in a session: no command shows
them, as `test_check_state.py` reads the state it proves. A check written as a round starts or closes is in
`test_round_write_serialization.py`.
"""
from typing import NamedTuple

import pytest
from sqlalchemy import select

from app.infrastructure.sessions import across_projects
from app.rounds import commands as commands_rounds
from app.rounds.models import CheckState, Round, RoundLanguage
from app.checks.models import Check
from app.projects.models import ProductLanguage
from app.rounds.shapes import RoundLanguageIn
from app.projects.shapes import Ref
from app.rounds.counted import languages_taken, takes_a_language, takes_in_round
from tests.commands.conftest import read_check, read_counts, read_node_checks, read_rounds, refused
from app.views import commands as commands_views
from app.reports import commands as commands_reports
from app.workflows import settings as workflows_settings

A, X = "USR-001", "USR-002"


class OpenRound(NamedTuple):
    """A running round of Arabic, English and a language it does not take, and the project's other languages."""
    arabic: int
    english: int
    french: int
    german: int
    round: int


def _round(world, round_id):
    """Return the round as the rounds page lists it."""
    return next(r for r in read_rounds(world) if r.id == round_id)


def _row(world, section, code):
    """Return the check's row on its section's page."""
    return next(r for r in read_node_checks(world, section) if r.code == code)


def _settings(world):
    """Return the project's product languages as the owner reads them in the settings."""
    with world("owner") as ctx:
        return commands_views.project_settings(ctx).product_languages


def _add_to_round(world, round_id, language, who="owner"):
    """Add the language to the running round through the command, as the person, and answer the round."""
    with world(who) as ctx:
        return commands_rounds.add_round_language(ctx, round_id, RoundLanguageIn(product_language_id=language))


def _preview(world, round_id, language):
    """Read the round's counts now and with the language added, as the person who adds it would."""
    with world("owner") as ctx:
        return commands_rounds.preview_round_language(ctx, round_id, language)


def _figures(world, round_id):
    """Return a round's counts, its report's failures and the first check's history row for it."""
    with world("owner") as ctx:
        failed = commands_reports.round_report(ctx, round_id).failed
    history = next(h for h in read_check(world, A).history if h.round_id == round_id)
    return _round(world, round_id).counts, failed, history


@pytest.fixture
def open_round(build, world):
    """Arabic in a running round, English added to it, French disabled in the project and German not in the round."""
    arabic = build.product_language("العربية")
    rnd = build.round()
    english, french, german = (build.product_language(name) for name in ("English", "Français", "Deutsch"))
    _add_to_round(world, rnd.id, english)
    build.product_language_active(french, False)
    return OpenRound(arabic, english, french, german, rnd.id)


@pytest.fixture
def late_english(build):
    """A check A in a round of Arabic, then English joins the project and a check X names English alone.

    Answer the section, the round and the language.
    """
    build.product_language("العربية")
    section = build.section()
    build.check(section.id, "الاسم")
    first = build.round()
    english = build.product_language("English")
    build.check(section.id, "الاتجاه", languages="some", product_language_ids=[english])
    return section.id, first.id, english


def test_a_round_takes_the_projects_active_languages_when_it_starts(build, world):
    arabic, english = build.product_language("العربية"), build.product_language("English")
    build.product_language_active(english, False)
    started = build.round()
    assert _round(world, started.id).product_languages == [Ref(id=arabic, name="العربية")]


def test_a_check_that_names_only_a_language_the_round_lacks_is_outside_its_count(world, late_english):
    section, first, _english = late_english
    row = _row(world, section, X)
    assert (row.in_scope, row.languages_taken) == (False, 0)
    assert _round(world, first).counts.total == 1
    assert read_check(world, X).not_in_round_languages is True


def test_a_result_in_a_check_outside_the_rounds_languages_is_refused(build, late_english):
    _section, first, english = late_english
    refusal = refused(build.result, first, X, "pass", product_language_id=english)
    assert (refusal.code, refusal.params) == ("ROUND_CHECK_NOT_IN_ITS_LANGUAGES", {"code": X, "number": 1})


def test_a_round_started_after_the_language_counts_the_check_and_takes_its_result(build, world, late_english):
    _section, first, english = late_english
    second = build.round(build="2")
    assert _round(world, second.id).counts.total == 2
    assert read_check(world, X).not_in_round_languages is False
    assert build.result(second.id, X, "pass", product_language_id=english).result.product_language.id == english
    assert _round(world, first).counts.total == 1


def test_a_closed_round_keeps_its_figures_whatever_changes_after(build, world):
    arabic, english = build.product_language("العربية"), build.product_language("English")
    section = build.section()
    build.check(section.id, "الاسم", languages="all")
    build.check(section.id, "الاتجاه", languages="some", product_language_ids=[arabic])
    started = build.round()
    build.result(started.id, A, "pass", product_language_id=arabic)
    build.result(started.id, A, "fail", severity="major", note="مقلوب", product_language_id=english)
    build.result(started.id, X, "pass", product_language_id=arabic)
    build.close(started.id)
    before = _figures(world, started.id)
    assert before[0].failed == 1 and len(before[1]) == 1, "the round found nothing to keep"
    build.product_language("Français")
    build.edit_check(A, languages="some", product_language_ids=[arabic])
    build.product_language_active(english, False)
    assert _figures(world, started.id) == before


def test_a_result_is_saved_in_a_language_its_round_takes(build):
    # The languages in use read the rounds alone, since a result's language is one its round takes
    arabic = build.product_language("العربية")
    build.check(build.section().id, languages="all")
    rnd = build.round()
    assert build.result(rnd.id, A, "pass", product_language_id=arabic).result.product_language.id == arabic


def test_a_result_is_refused_in_a_language_added_to_the_project_after_the_round_started(build):
    # Mutation: `_result_language` accepts a language the round does not take; this test fails and its twin above passes.
    build.product_language("العربية")
    build.check(build.section().id, languages="all")
    rnd = build.round()
    english = build.product_language("English")
    assert refused(build.result, rnd.id, A, "pass",
                   product_language_id=english).code == "RESULT_PRODUCT_LANGUAGE_NOT_OF_CHECK"


def test_a_language_a_round_has_is_disabled_not_deleted(world, build):
    # no check names it: only the round has it
    arabic = build.product_language("العربية")
    build.round()
    french = build.product_language("Français")  # the twin: a language no round has is deleted
    with world("owner") as ctx:
        refusal = refused(workflows_settings.delete_product_language, ctx, arabic)
        workflows_settings.delete_product_language(ctx, french)
    assert refusal.code == "PRODUCT_LANGUAGE_IN_USE"
    assert [(p.name, p.in_use) for p in _settings(world)] == [("العربية", True)]


def test_a_language_a_round_has_can_be_disabled(world, build):
    arabic = build.product_language("العربية")
    build.round()
    with world("owner") as ctx:
        disabled = workflows_settings.set_product_language_active(ctx, arabic, False)
    assert (disabled.is_active, disabled.in_use) == (False, True)


def test_a_check_with_no_specific_language_takes_one_result_with_none_in_a_round(build, world):
    build.product_language("العربية")
    build.product_language("English")
    section = build.section()
    build.check(section.id)
    build.round()
    page = read_check(world, A)
    assert (page.languages, page.product_languages) == ("none", [])
    row = _row(world, section.id, A)
    assert (row.in_scope, row.languages_taken) == (True, 1)


def test_a_check_with_no_specific_language_is_counted_by_its_one_result(build, world):
    build.product_language("العربية")
    build.check(build.section().id)
    rnd = build.round()
    assert build.result(rnd.id, A, "pass").result.product_language is None
    assert _round(world, rnd.id).counts.tested == 1


def test_a_check_with_no_specific_language_takes_no_result_in_a_language(build):
    arabic = build.product_language("العربية")
    build.check(build.section().id)
    rnd = build.round()
    assert refused(build.result, rnd.id, A, "pass",
                   product_language_id=arabic).code == "RESULT_PRODUCT_LANGUAGE_NOT_OF_CHECK"


def test_naming_languages_without_a_choice_means_some(build, world):
    arabic = build.product_language("العربية")
    build.check(build.section().id)
    build.edit_check(A, product_language_ids=[arabic])
    page = read_check(world, A)
    assert (page.languages, page.product_language_ids) == ("some", [arabic])


# ── a language added to a running round ──


@pytest.fixture
def one_recorded(build, world):
    """Two checks with all languages, a round of Arabic with a pass in each, and English joined to the project."""
    arabic = build.product_language("العربية")
    section = build.section()
    build.check(section.id, "الاسم", languages="all")
    build.check(section.id, "الاتجاه", languages="all")
    rnd = build.round()
    build.result(rnd.id, A, "pass", product_language_id=arabic)
    build.result(rnd.id, X, "pass", product_language_id=arabic)
    return arabic, build.product_language("English"), rnd.id


def test_the_preview_of_a_language_tells_what_adding_it_would_make_partial_and_adds_nothing(world, one_recorded):
    _arabic, english, rnd = one_recorded
    seen = _round(world, rnd)
    preview = _preview(world, rnd, english)
    assert (preview.before.tested, preview.before.partial) == (2, 0)
    assert (preview.after.tested, preview.after.partial) == (2, 2)
    assert _round(world, rnd) == seen, "the preview left something behind"


def test_adding_a_language_to_a_round_keeps_what_was_recorded_and_makes_it_partial(world, one_recorded):
    arabic, english, rnd = one_recorded
    preview = _preview(world, rnd, english)
    added = _add_to_round(world, rnd, english)
    assert added.product_languages == [Ref(id=arabic, name="العربية"), Ref(id=english, name="English")]
    assert added.counts == preview.after
    assert _round(world, rnd).counts == preview.after


def test_a_tester_adds_a_language_to_a_running_round(world, build, open_round):
    build.person("tester", "tester", name="الفاحص")
    added = _add_to_round(world, open_round.round, open_round.german, who="tester")
    assert added.product_languages[-1].id == open_round.german


@pytest.mark.parametrize(("which", "code"), [
    pytest.param("arabic", "ROUND_LANGUAGE_PRESENT", id="took-it-at-the-start"),
    pytest.param("english", "ROUND_LANGUAGE_PRESENT", id="added-to-it-before"),
    pytest.param("french", "PRODUCT_LANGUAGE_INACTIVE", id="disabled"),
])
def test_a_language_is_added_to_a_running_round_once_and_only_while_it_is_enabled(world, open_round, which, code):
    with world("owner") as ctx:
        refusal = refused(commands_rounds.add_round_language, ctx, open_round.round,
                          RoundLanguageIn(product_language_id=getattr(open_round, which)))
    assert refusal.code == code


@pytest.mark.parametrize("act", [
    pytest.param(lambda ctx, rnd, language: commands_rounds.add_round_language(
        ctx, rnd, RoundLanguageIn(product_language_id=language)), id="add"),
    pytest.param(commands_rounds.preview_round_language, id="preview"),
])
def test_a_closed_round_takes_no_language(world, build, open_round, act):
    build.close(open_round.round)
    with world("owner") as ctx:
        refusal = refused(act, ctx, open_round.round, open_round.german)
    assert refusal.code == "ROUND_CLOSED"


def test_a_check_naming_a_language_added_to_the_round_joins_its_count(build, world):
    build.product_language("العربية")
    section = build.section()
    build.check(section.id)
    started = build.round()
    english = build.product_language("English")
    build.check(section.id, "الاتجاه", languages="some", product_language_ids=[english])
    assert _row(world, section.id, X).in_scope is False
    assert _round(world, started.id).counts.total == 1
    _add_to_round(world, started.id, english)
    assert _row(world, section.id, X).in_scope is True
    assert _round(world, started.id).counts.total == 2
    assert build.result(started.id, X, "pass", product_language_id=english).result.product_language.id == english


def test_a_round_with_no_language_gives_its_all_checks_the_language_added(build, world):
    section = build.section()
    build.check(section.id, "الاسم", languages="all")
    build.check(section.id, "الاتجاه", languages="none")
    started = build.round()
    build.result(started.id, A, "pass")
    build.result(started.id, X, "pass")
    arabic = build.product_language("العربية")
    preview = _preview(world, started.id, arabic)
    assert (preview.before.tested, preview.after.tested) == (2, 1)
    _add_to_round(world, started.id, arabic)
    assert _round(world, started.id).counts.tested == 1
    assert read_check(world, X).history[0].result.result == "pass"


def _state(code: str) -> tuple:
    """Return a check's row in the running round: (partial, finished, walked, counted, outcome)."""
    with across_projects() as session:
        return tuple(session.execute(
            select(CheckState.partial, CheckState.finished, CheckState.walked, CheckState.counted, CheckState.outcome)
            .join(Check, Check.id == CheckState.check_id).join(Round, Round.id == CheckState.round_id)
            .where(Check.code == code, Round.status == "running")).one())


def _kept(status: str) -> dict[tuple[str, str], set[str | None]]:
    """Return the languages each check takes in the rounds in this status, by the rule (`counted.takes_in_round`), as
    {(build, code): {language names}}: each language of the round, and None for "no language"."""
    pairs = (select(Round.build, Check.code, Round.id.label("round_id"), Check.id.label("check_id")).select_from(Round)
             .join(Check, Check.project_id == Round.project_id).where(Round.status == status).subquery())
    with across_projects() as session:
        rows = session.execute(
            select(pairs.c.build, pairs.c.code, ProductLanguage.name)
            .join(RoundLanguage, RoundLanguage.round_id == pairs.c.round_id)
            .join(ProductLanguage, ProductLanguage.id == RoundLanguage.product_language_id)
            .where(takes_in_round(pairs.c.round_id, pairs.c.check_id, RoundLanguage.product_language_id))
            .union_all(select(pairs.c.build, pairs.c.code, None)
                       .where(takes_in_round(pairs.c.round_id, pairs.c.check_id, None)))).all()
    kept: dict[tuple[str, str], set[str | None]] = {}
    for build, code, name in rows:
        kept.setdefault((build, code), set()).add(name)
    return kept


def test_a_language_added_moves_its_pairs_as_the_rule_does(build, world):
    # A round with a language of its own takes another by one UPDATE of the pairs that take it;
    # the state check at the test's end works every row and balance out by the rules again. Mutation: drop `partial=…`
    # from the UPDATE in state.language_added; the end of the test fails on USR-001.
    arabic = build.product_language("العربية")
    section = build.section()
    build.check(section.id, "الاسم", languages="all")
    started = build.round()
    english = build.product_language("English")
    build.check(section.id, "الاتجاه", languages="some", product_language_ids=[english])
    build.check(section.id, "الشعار", languages="none")
    build.result(started.id, A, "pass", product_language_id=arabic)
    build.result(started.id, "USR-003", "pass")
    before = _state("USR-003")
    _add_to_round(world, started.id, english)
    kept = {code: names for (_, code), names in _kept("running").items()}
    assert (kept[A], kept[X]) == ({"العربية", "English"}, {"English"})
    assert _state(A)[:2] == (True, False), "a check with a language left is partial, not finished"
    assert _state("USR-003") == before
    assert _round(world, started.id).counts.total == 3


# ── every case of the rule, built through the changes that move a running round's rows ──


class EveryChange(NamedTuple):
    """The languages and the closed round that `every_change` made."""
    arabic: int
    english: int
    french: int
    closed: int


@pytest.fixture
def every_change(build, world) -> EveryChange:
    """Build every case of the rule through the changes that move a running round's rows, and answer the languages.

    Checks with no language, all, some in one language, one the round lacks, and two; a running round with no language
    of its own and one with two; a language added to a round with two, and to one with none; a check's choice changed;
    a round closed with one result.
    """
    section = build.section()
    build.check(section.id, "no language", languages="none")  # USR-001
    build.check(section.id, "all languages", languages="all")  # USR-002
    build.round(build="1")  # the project has no language yet: the round has none of its own
    ar, en, fr = (build.product_language(name) for name in ("Arabic", "English", "French"))
    build.check(section.id, "in Arabic", languages="some", product_language_ids=[ar])  # USR-003
    build.check(section.id, "in French", languages="some", product_language_ids=[fr])  # USR-004
    build.check(section.id, "in two", languages="some", product_language_ids=[ar, en])  # USR-005
    build.product_language_active(fr, False)
    two = build.round(build="2")  # Arabic and English
    build.product_language_active(fr, True)
    _add_to_round(world, two.id, fr)
    build.edit_check("USR-001", languages="some", product_language_ids=[en])
    closing = build.round(build="3")  # Arabic, English and French
    build.result(closing.id, "USR-002", "pass", product_language_id=ar)
    build.close(closing.id)
    for each in (ar, en, fr):
        build.product_language_active(each, False)
    first = build.round(build="4")  # no language of its own, then Arabic: its first takes "no language" away
    build.product_language_active(ar, True)
    _add_to_round(world, first.id, ar)
    return EveryChange(ar, en, fr, closing.id)


def test_each_change_takes_the_languages_a_check_takes_by_the_rule_in_a_running_round(every_change):
    # A running round's languages are the rule, counted.takes_in_round, over the
    # check's choice and the round's languages. Mutation: in counted._by_choice, drop `~has_own`; this fails on build 1.
    every = {"Arabic", "English", "French"}
    assert _kept("running") == {
        # build 1 has no language of its own: every check takes "no language", whatever its choice
        **{("1", f"USR-00{n}"): {None} for n in range(1, 6)},
        ("2", "USR-001"): {"English"}, ("2", "USR-002"): every, ("2", "USR-003"): {"Arabic"},
        ("2", "USR-004"): {"French"}, ("2", "USR-005"): {"Arabic", "English"},
        # build 4 took Arabic as its first language: the checks that name only another take none of its languages
        ("4", "USR-002"): {"Arabic"}, ("4", "USR-003"): {"Arabic"}, ("4", "USR-005"): {"Arabic"},
    }


def test_a_closed_round_takes_the_languages_its_check_log_says_at_its_close(world, every_change):
    # a closed round's languages are its check log at its close. Build 3 closed after USR-001 chose English: its log
    # says so, and a change since changes nothing; the five checks take a language of the round, so the total it closed
    # with counts them all, recorded or not
    every = {"Arabic", "English", "French"}
    assert _round(world, every_change.closed).counts.total == 5
    assert _kept("closed") == {("3", "USR-001"): {"English"}, ("3", "USR-002"): every, ("3", "USR-003"): {"Arabic"},
                               ("3", "USR-004"): {"French"}, ("3", "USR-005"): {"Arabic", "English"}}


def test_a_check_takes_a_language_by_either_form_alike(every_change):
    # For every pair of a running round, the count (`languages_taken`, by the check's choice) is
    # the rule's count (`_kept`, by `takes_in_round`), and the grouped form (`takes_a_language`, read by the balances
    # and the pages) is that count above 0. Mutations: in counted.takes_a_language, drop `Check.languages != "some"`; in
    # counted.languages_taken, drop `owned == 0`; this test fails.
    kept = _kept("running")
    with across_projects() as session:
        rows = session.execute(
            select(Round.build, Check.code, takes_a_language(Round.id), languages_taken(Round.id, Check.id))
            .select_from(Round).join(Check, Check.project_id == Round.project_id)
            .where(Round.status == "running")).all()
    assert len(rows) == 15, "the rounds' pairs: the test would compare nothing"
    assert [(build, code) for build, code, grouped, counted in rows
            if counted != len(kept.get((build, code), ())) or grouped != (counted > 0)] == []
