"""The rounds' commands and reads, called in-process: no HTTP between the test and the command."""
import pytest

from app.views import commands as commands_views
from app.infrastructure import permissions
from app.rounds import commands as commands_rounds
from app.infrastructure.errors import DomainError
from app.rounds.shapes import ResultIn, RoundBrief, RoundCreate, RoundReleaseIn, RoundScopeIn, RoundUpdate
from app.projects.shapes import Ref
from tests.build import CHECK_ELEMENT
from app.reports import commands as commands_reports
from app.workflows import record_result as workflows_record_result
from app.workflows import rounds as workflows_rounds

# The texts the old file wrote, each copied byte for byte from its old line.
TESTER = "الفاحص"       # the tester's name (old line 61)
OTHER = "فاحص آخر"      # the other tester's name (old line 63)
LOGIN = "شاشة الدخول"   # the branch's title (old lines 438, 528)
SALES = "المبيعات"      # the second section's title (old lines 423, 439, 530)
THIRD = "ثالث"          # the branch's check's element (old line 529)
SALE = "بيع"            # the second section's check's element (old line 531)


@pytest.fixture
def prerequisite(build, section):
    return build.prerequisite(section.id)


def _ticked(world, section):
    """Return whether each prerequisite of the section's page is ticked, in the round in view."""
    with world("owner") as ctx:
        return [p.ticked for group in commands_views.node_page(ctx, section.id).prerequisites
                for p in group.prerequisites]


def test_closing_a_round_needs_a_person(world, section):
    with world("owner") as ctx:
        (started,) = commands_rounds.start_rounds(ctx, RoundCreate())
    with pytest.raises(DomainError) as refused:
        with world(None):
            pytest.fail("the world opened for a write with no person")
    assert refused.value.code == "PROJECT_NOT_FOUND"
    with world() as ctx:
        assert commands_rounds.round_list(ctx).rounds[0].status == "running"
    assert started.status == "running"


def test_closing_a_round_with_a_person_is_accepted(world, section):
    with world("owner") as ctx:
        (started,) = commands_rounds.start_rounds(ctx, RoundCreate())
    with world("owner") as ctx:
        closed = workflows_rounds.close_round(ctx, started.id)
    assert (closed.id, closed.status, closed.counts.total) == (started.id, "closed", 2)
    with world() as ctx:
        assert commands_rounds.round_list(ctx).rounds[0].status == "closed"


@pytest.fixture
def two_testers(build):
    build.person("tester", "tester", name=TESTER)
    build.person("other", "tester", name=OTHER)


def test_a_tester_closes_the_round_they_started_and_not_another(world, section, two_testers):
    with world("tester") as ctx:
        (mine,) = commands_rounds.start_rounds(ctx, RoundCreate())
    with world("other") as ctx:
        with pytest.raises(DomainError) as refused:
            workflows_rounds.close_round(ctx, mine.id)
        assert "close_round" not in commands_rounds.round_list(ctx).rounds[0].allowed_actions
    assert refused.value.code == "PERMISSION_DENIED_RELATION"
    with world("tester") as ctx:  # the twin: its starter
        assert "close_round" in commands_rounds.round_list(ctx).rounds[0].allowed_actions
        assert workflows_rounds.close_round(ctx, mine.id).status == "closed"


def test_an_owner_closes_a_round_a_tester_started(world, section, two_testers):
    with world("tester") as ctx:
        (theirs,) = commands_rounds.start_rounds(ctx, RoundCreate())
    with world("owner") as ctx:
        assert commands_rounds.round_list(ctx).rounds[0].allowed_actions == ["assign_part", "add_round_language",
                                                                        "set_round_release", "update_round", "close_round"]
        closed = workflows_rounds.close_round(ctx, theirs.id)
    assert (closed.status, closed.allowed_actions, closed.started_by) == ("closed", [], "الفاحص")


def test_the_policy_is_asked_with_the_person_before_every_round_command(world, section, prerequisite, monkeypatch):
    asked = []
    monkeypatch.setattr(permissions, "require",
                        lambda person, roles, command, relations=frozenset(): asked.append((person.key, command)))
    with world("owner") as ctx:
        (started,) = commands_rounds.start_rounds(ctx, RoundCreate())
    with world("developer") as ctx:
        commands_rounds.tick_prerequisite(ctx, started.id, prerequisite, True)
        workflows_rounds.close_round(ctx, started.id)
    assert asked == [("owner", "start_rounds"), ("developer", "tick_prerequisite"), ("developer", "close_round")]


def test_a_started_round_answers_its_own_counts(world, section):
    with world("owner") as ctx:
        started = commands_rounds.start_rounds(ctx, RoundCreate())
    with world() as ctx:
        listed = commands_rounds.round_list(ctx).rounds
    assert listed == started
    assert (started[0].counts.total, started[0].partial_codes) == (2, [])


def test_a_closed_round_answers_as_the_list_shows_it(build, world, section):
    first = build.round()
    build.result(first.id, "USR-001", "pass")
    build.close(first.id)
    second = build.round()
    build.result(second.id, "USR-002", "fail", severity="major")
    with world("owner") as ctx:
        closed = workflows_rounds.close_round(ctx, second.id)
    with world() as ctx:
        listed = commands_rounds.round_list(ctx).rounds
    assert listed[0] == closed
    assert (closed.counts.tested, closed.counts.failed) == (1, 1)
    assert listed[1].counts.passed == 1


def test_a_closed_rounds_report_counts_a_row_in_a_language_its_check_took_at_the_close(build, world, section):
    # The report reads the choice the close kept, not the check as it is now.
    language = build.product_language()
    build.check(section.id, THIRD, languages="all")  # USR-003
    rnd = build.round()
    build.result(rnd.id, "USR-003", "fail", severity="major", product_language_id=language)
    build.close(rnd.id)
    build.edit_check("USR-003", languages="none")
    with world("owner") as ctx:
        report = commands_reports.round_report(ctx, rnd.id)
    assert [tester.results for tester in report.testers] == [1]
    assert [row.code for row in report.failed] == ["USR-003"]


def test_a_closed_rounds_report_leaves_out_a_row_in_a_language_its_check_no_longer_took_at_the_close(
        build, world, section):
    # The pass with no language keeps the check's state row, so the choice the close kept is
    # the one mechanism that leaves the fail out. Mutation: in counted.took_at_close, the `_by_choice(...)` argument
    # replaced by `true()`; this fails and its twin above passes.
    language = build.product_language()
    build.check(section.id, THIRD, languages="all")  # USR-003
    rnd = build.round()
    build.result(rnd.id, "USR-003", "fail", severity="major", product_language_id=language)
    build.edit_check("USR-003", languages="none")
    build.result(rnd.id, "USR-003", "pass")
    build.close(rnd.id)
    with world("owner") as ctx:
        report = commands_reports.round_report(ctx, rnd.id)
    assert ([tester.results for tester in report.testers], report.failed) == ([1], [])


def test_ticking_needs_a_running_round(build, world, section, prerequisite):
    started = build.round()
    build.close(started.id)
    with world("owner") as ctx:
        with pytest.raises(DomainError) as refused:
            commands_rounds.tick_prerequisite(ctx, started.id, prerequisite, True)
    assert refused.value.code == "ROUND_NONE_RUNNING"
    assert _ticked(world, section) == [False]


def test_ticking_in_a_running_round_is_accepted(build, world, section, prerequisite):
    started = build.round()
    with world("owner") as ctx:
        assert commands_rounds.tick_prerequisite(ctx, started.id, prerequisite, True) is None
    assert _ticked(world, section) == [True]


def test_recording_a_result_needs_a_running_round_too(build, world, section):
    # The same "running round, or refuse" as the ticks: one rule, two callers.
    started = build.round()
    build.close(started.id)
    with world("owner") as ctx:
        with pytest.raises(DomainError) as refused:
            workflows_record_result.record_result(ctx, started.id, "USR-001", ResultIn(result="pass"))
    assert refused.value.code == "ROUND_NONE_RUNNING"


def test_comparing_two_rounds_flags_the_fix(build, world, section):
    first = build.round()
    build.result(first.id, "USR-001", "fail", severity="major")
    build.close(first.id)
    second = build.round()
    build.result(second.id, "USR-001", "pass")
    with world() as ctx:
        out = commands_views.compare(ctx, first.id, second.id)
    assert (out.round_a.number, out.round_b.number) == (1, 2)
    assert [(r.code, r.change) for r in out.rows] == [("USR-001", "fixed")]


def _two_rounds_with_a_fix_and_a_regression(build):
    """Close a round where USR-001 fails and USR-002 passes, then start one where it is the other way round."""
    first = build.round()
    build.result(first.id, "USR-001", "fail", severity="major")
    build.result(first.id, "USR-002", "pass")
    build.close(first.id)
    second = build.round()
    build.result(second.id, "USR-001", "pass")
    build.result(second.id, "USR-002", "fail", severity="major")
    return first, second


def test_the_comparison_puts_the_regression_first_with_its_ticket(build, world, section):
    first, second = _two_rounds_with_a_fix_and_a_regression(build)
    with world() as ctx:
        out = commands_views.compare(ctx, first.id, second.id)
    assert [(r.code, r.change) for r in out.rows] == [("USR-002", "regression"), ("USR-001", "fixed")]
    regression, fixed = out.rows
    assert regression.ticket is not None and regression.ticket.kind == "bug"
    assert fixed.ticket is None  # only a regression carries the ticket the later round opened


def test_all_adds_the_unchanged_checks(build, world, section):
    first = build.round()
    build.result(first.id, "USR-001", "pass")
    build.result(first.id, "USR-002", "fail", severity="major")
    build.close(first.id)
    second = build.round()
    build.result(second.id, "USR-001", "pass")
    build.result(second.id, "USR-002", "pass")
    with world() as ctx:
        changed = commands_views.compare(ctx, first.id, second.id)
        everything = commands_views.compare(ctx, first.id, second.id, include_same=True)
    assert [(r.code, r.change) for r in changed.rows] == [("USR-002", "fixed")]
    assert [(r.code, r.change) for r in everything.rows] == [("USR-002", "fixed"), ("USR-001", "same")]


def test_a_check_one_round_alone_recorded_is_new_or_gone(build, world, section):
    first = build.round()
    build.result(first.id, "USR-001", "pass")
    build.close(first.id)
    second = build.round()
    build.result(second.id, "USR-002", "pass")
    with world() as ctx:
        changed = commands_views.compare(ctx, first.id, second.id)
        everything = commands_views.compare(ctx, first.id, second.id, include_same=True)
    assert changed.rows == []  # a check one round alone recorded is no change: it shows in the full view only
    assert [(r.code, r.change, r.result_a, r.result_b) for r in everything.rows] == [
        ("USR-002", "new", None, "pass"), ("USR-001", "gone", "pass", None)]


def test_a_move_that_is_neither_a_fix_nor_a_regression_is_listed_as_changed(build, world, section):
    # The default view reads the checks whose result moved between the two rounds. A move that
    # is neither a fix nor a regression (pass to unclear) is one of them; a check that kept its result is not.
    first = build.round()
    build.result(first.id, "USR-001", "pass")
    build.result(first.id, "USR-002", "pass")
    build.close(first.id)
    second = build.round()
    build.result(second.id, "USR-001", "unclear", note="أين؟")
    build.result(second.id, "USR-002", "pass")
    with world() as ctx:
        out = commands_views.compare(ctx, first.id, second.id)
    assert [(r.code, r.change) for r in out.rows] == [("USR-001", "changed")]


def test_a_pass_that_becomes_a_note_is_a_regression(build, world, section):
    first = build.round()
    build.result(first.id, "USR-001", "pass")
    build.close(first.id)
    second = build.round()
    build.result(second.id, "USR-001", "note", ticket_kind="enhancement", severity="minor")
    with world() as ctx:
        out = commands_views.compare(ctx, first.id, second.id)
    assert [(r.code, r.result_a, r.result_b, r.change) for r in out.rows] == [("USR-001", "pass", "note", "regression")]


def test_a_comparison_with_no_rounds_given_compares_the_round_in_view_with_the_one_before(build, world, section):
    first, second = _two_rounds_with_a_fix_and_a_regression(build)
    with world() as ctx:
        out = commands_views.compare(ctx, None, None)
        named = commands_views.compare(ctx, None, first.id)
    assert (out.round_a.id, out.round_b.id) == (first.id, second.id)
    assert (named.round_a.id, named.round_b.id) == (first.id, first.id)  # the first round has none before it
    assert [r.id for r in out.rounds] == [second.id, first.id]  # every round, newest first, for the two selects


def _compared(world, first, second, lang="en"):
    with world(lang=lang) as ctx:
        return commands_views.compare(ctx, first.id, second.id)


def test_comparing_rounds_of_two_environments_says_so(build, world, section):
    windows_10, windows_11 = build.environment("Windows 10"), build.environment("Windows 11")
    first, second = _start_all(world, environment_ids=[windows_10, windows_11])
    out = _compared(world, first, second)
    assert (out.environment_a, out.environment_b, out.same_environment) == ("Windows 10", "Windows 11", False)
    assert (out.round_a, out.round_b) == (
        RoundBrief(id=first.id, number=1, title="Windows 10 · Whole tree", build=None, environment="Windows 10"),
        RoundBrief(id=second.id, number=2, title="Windows 11 · Whole tree", build=None, environment="Windows 11"))


def test_comparing_rounds_of_one_environment_says_it_is_the_same(build, world, section):
    environment = build.environment("Windows 11")
    first = _start(world, environment_ids=[environment])
    with world("owner") as ctx:
        workflows_rounds.close_round(ctx, first.id)
    second = _start(world, environment_ids=[environment])
    out = _compared(world, first, second)
    assert (out.environment_a, out.environment_b, out.same_environment) == ("Windows 11", "Windows 11", True)


def test_a_round_with_no_environment_differs_from_one_with_an_environment_and_equals_another_with_none(build, world,
                                                                                                       section):
    # Rounds with no environment are those of a project that had none; once it has some, every round names one.
    bare = _start(world)
    with world("owner") as ctx:
        workflows_rounds.close_round(ctx, bare.id)
    other_bare = _start(world)
    with world("owner") as ctx:
        workflows_rounds.close_round(ctx, other_bare.id)
    placed = _start(world, environment_ids=[build.environment("Windows 11")])
    mixed = _compared(world, bare, placed)
    assert (mixed.environment_a, mixed.environment_b, mixed.same_environment) == (None, "Windows 11", False)
    both_bare = _compared(world, bare, other_bare)
    assert (both_bare.environment_a, both_bare.environment_b, both_bare.same_environment) == (None, None, True)


def test_a_comparison_titles_its_rounds_in_the_callers_language(world, section):
    first = _start(world)
    with world("owner") as ctx:
        workflows_rounds.close_round(ctx, first.id)
    second = _start(world)
    out = _compared(world, first, second, lang="ar")
    assert (out.round_a.title, out.round_b.title) == ("الجولة 1", "الجولة 2")


# ── a round's shape ──


def _start_all(world, lang="en", **fields):
    with world("owner", lang=lang) as ctx:
        return commands_rounds.start_rounds(ctx, RoundCreate(**fields))


def _start(world, lang="en", **fields):
    (started,) = _start_all(world, lang, **fields)
    return started


def _refused(world, lang="en", **fields):
    # The refusal leaves the world as a request does, so the transaction rolls back and takes the numbers with it.
    with pytest.raises(DomainError) as refused:
        with world("owner", lang=lang) as ctx:
            commands_rounds.start_rounds(ctx, RoundCreate(**fields))
    return refused.value


def _listed(world, round_id):
    """Return the round as the rounds page lists it."""
    with world() as ctx:
        return {r.id: r for r in commands_rounds.round_list(ctx).rounds}[round_id]


def test_a_round_keeps_its_name_build_release_environment_and_scope(build, world, section):
    release, environment = build.release(), build.environment("Windows 11")
    started = _start(world, name="  Before the demo ", build="2.4.1", note="n", release_id=release,
                     environment_ids=[environment], scope=RoundScopeIn(kind="nodes", node_ids=[section.id]))
    assert (started.name, started.build, started.note, started.scope) == ("Before the demo", "2.4.1", "n", "nodes")
    assert started.release == Ref(id=release, name="2.4")
    assert started.environment == Ref(id=environment, name="Windows 11")
    with world() as ctx:
        assert commands_rounds.round_list(ctx).rounds == [started]
    assert _listed(world, started.id).scope_node_ids == [section.id]


def test_a_round_with_nothing_chosen_is_the_whole_tree_with_no_release_or_environment(world, section):
    started = _start(world, name="   ")
    assert (started.name, started.build, started.release, started.environment, started.scope) == (
        None, None, None, None, "tree")
    listed = _listed(world, started.id)
    assert (listed.scope_node_ids, listed.scope_check_codes) == ([], [])


def test_a_round_in_an_environment_with_no_name_is_titled_by_it(build, world, section):
    environment = build.environment("Windows 11")
    plain = _start(world, environment_ids=[environment])
    assert plain.title == "Windows 11 · Whole tree"


@pytest.mark.parametrize(("in_release", "scope", "lang", "title"), [
    (True, None, "en", "2.4 · Windows 11 · Whole tree"),
    (True, "section", "ar", "2.4 · Windows 11 · أبواب وفروع (1)"),
    (False, RoundScopeIn(kind="list", check_codes=["usr-001", "USR-002"]), "en", "Windows 11 · Picked checks (2)"),
    (False, RoundScopeIn(kind="list", check_codes=["USR-001"]), "ar", "Windows 11 · فحوص مختارة (1)"),
], ids=["release", "release_and_section", "two_picked", "one_picked_ar"])
def test_a_round_with_no_name_is_titled_by_its_release_environment_and_scope(build, world, section, in_release, scope,
                                                                             lang, title):
    scope = RoundScopeIn(kind="nodes", node_ids=[section.id]) if scope == "section" else scope
    environment = build.environment("Windows 11")
    release = in_release and build.release("2.4")
    started = _start(world, lang=lang, environment_ids=[environment], release_id=release or None,
                     scope=scope or RoundScopeIn())
    assert started.title == title
    with world(lang=lang) as ctx:
        assert [r.title for r in commands_rounds.round_list(ctx).rounds if r.id == started.id] == [title]


def test_a_round_with_nothing_to_tell_it_apart_is_titled_by_its_number(build, world, section):
    first = _start(world)
    assert first.title == "Round 1"
    build.close(first.id)
    assert _start(world, lang="ar").title == "الجولة 2"


def test_a_named_round_is_titled_by_its_name_and_its_environment(build, world, section):
    environment, release = build.environment("Windows 11"), build.release()
    started = _start(world, name="Before the demo", environment_ids=[environment], release_id=release)
    assert started.title == "Before the demo · Windows 11"
    with world("owner") as ctx:
        workflows_rounds.close_round(ctx, started.id)
    # with no environment in the project, the name stands alone
    build.environment_active(environment, False)
    assert _start(world, name="Before the demo").title == "Before the demo"


def test_a_project_with_environments_needs_one_for_a_round(build, world, section):
    build.environment("Chrome")
    assert _refused(world).code == "ROUND_ENVIRONMENT_REQUIRED"


def test_a_project_with_none_starts_a_round_without(build, world, section):
    assert _start(world).environment is None
    with world("owner") as ctx:
        workflows_rounds.close_round(ctx, commands_rounds.round_list(ctx).rounds[0].id)
    # a project whose environments are all stopped has none to ask for
    build.environment_active(build.environment("Chrome"), False)
    assert _start(world).environment is None


def test_a_stopped_environment_is_refused(build, world, section):
    stopped = build.environment("Chrome")
    build.environment_active(stopped, False)
    build.environment("Firefox")  # an active one beside it
    refused = _refused(world, environment_ids=[stopped])
    assert (refused.code, refused.params) == ("ROUND_ENVIRONMENT_INACTIVE", {"name": "Chrome"})


def test_an_unknown_environment_is_refused(build, world, section):
    active = build.environment("Firefox")
    assert _refused(world, environment_ids=[active + 100]).code == "ENVIRONMENT_NOT_FOUND"


def test_a_released_release_is_refused(build, world, section):
    active = build.environment("Firefox")
    release = build.release()
    build.verdict(release)
    build.mark_released(release)
    assert _refused(world, environment_ids=[active], release_id=release).code == "RELEASE_RELEASED"
    # the twin: the same request in an open release and an active environment starts
    fresh = build.release("2.5")
    assert _start(world, environment_ids=[active], release_id=fresh).status == "running"


def test_an_unknown_release_is_refused(build, world, section):
    active = build.environment("Firefox")
    release = build.release()
    assert _refused(world, environment_ids=[active], release_id=release + 100).code == "RELEASE_NOT_FOUND"


def test_a_round_carries_the_sections_and_the_checks_its_scope_picked(build, world, section):
    other = build.section(SALES, "SAL")
    by_sections = _start(world, build="a", scope=RoundScopeIn(kind="nodes", node_ids=[other.id, section.id]))
    by_checks = _start(world, build="b", scope=RoundScopeIn(kind="list", check_codes=["USR-002", "USR-001"]))
    whole = _start(world, build="c")
    # the sections by id and the checks by code, sorted, so "the same round on a new build" starts where the first did
    assert (by_sections.scope_node_ids, by_sections.scope_check_codes) == (sorted([section.id, other.id]), [])
    assert (by_checks.scope_node_ids, by_checks.scope_check_codes) == ([], ["USR-001", "USR-002"])
    # the twin: the whole tree picks nothing
    assert (whole.scope_node_ids, whole.scope_check_codes) == ([], [])
    with world() as ctx:
        listed = {r.id: r for r in commands_rounds.round_list(ctx).rounds}
    assert listed[by_sections.id].scope_node_ids == by_sections.scope_node_ids and listed[by_checks.id].scope_check_codes == ["USR-001", "USR-002"]


def test_a_scope_of_sections_drops_a_branch_under_a_chosen_section(build, world, section):
    branch = build.branch(section.id, LOGIN)
    other = build.section(SALES, "SAL")
    started = _start(world, scope=RoundScopeIn(
        kind="nodes", node_ids=[branch.id, other.id, section.id, section.id]))
    assert _listed(world, started.id).scope_node_ids == sorted([section.id, other.id])
    # the twin: a branch whose section is not chosen stays
    with world("owner") as ctx:
        workflows_rounds.close_round(ctx, started.id)
    second = _start(world, scope=RoundScopeIn(kind="nodes", node_ids=[branch.id, other.id]))
    assert _listed(world, second.id).scope_node_ids == sorted([branch.id, other.id])


@pytest.mark.parametrize("scope", [RoundScopeIn(kind="nodes"), RoundScopeIn(kind="list"),
                                   RoundScopeIn(kind="list", check_codes=[])],
                         ids=["no_sections", "no_list", "an_empty_list"])
def test_an_empty_scope_is_refused(world, section, scope):
    assert _refused(world, scope=scope).code == "ROUND_SCOPE_EMPTY"


def test_an_unknown_check_in_a_scope_is_refused(world, section):
    unknown = _refused(world, scope=RoundScopeIn(kind="list", check_codes=["USR-001", " nop-009 "]))
    assert (unknown.code, unknown.params) == ("CHECK_NOT_FOUND", {"code": "NOP-009"})
    with world() as ctx:
        assert commands_rounds.round_list(ctx).rounds == []  # nothing was started
    # the twin: a real check, written in lower case and twice, is picked once
    started = _start(world, scope=RoundScopeIn(kind="list", check_codes=["usr-001", "USR-001"]))
    assert _listed(world, started.id).scope_check_codes == ["USR-001"]


def test_an_unknown_section_in_a_scope_is_refused(world, section):
    assert _refused(world, scope=RoundScopeIn(kind="nodes", node_ids=[section.id + 100])).code == "NODE_NOT_FOUND"


def test_a_running_rounds_release_is_corrected(build, world, section):
    first, second = build.release(), build.release("2.5")
    started = _start(world, release_id=first)
    with world("owner") as ctx:
        moved = commands_rounds.set_round_release(ctx, started.id, RoundReleaseIn(release_id=second))
        assert moved.release == Ref(id=second, name="2.5") and moved.title == "2.5 · Whole tree"
        cleared = commands_rounds.set_round_release(ctx, started.id, RoundReleaseIn(release_id=None))
        assert cleared.release is None and cleared.title == "Round 1"


def test_a_correction_to_an_unknown_release_is_refused(build, world, section):
    release = build.release("2.5")
    started = _start(world)
    with world("owner") as ctx:
        with pytest.raises(DomainError) as missing:
            commands_rounds.set_round_release(ctx, started.id, RoundReleaseIn(release_id=release + 100))
    assert missing.value.code == "RELEASE_NOT_FOUND"


def test_a_closed_rounds_release_is_not_corrected(build, world, section):
    first = build.release()
    started = _start(world, release_id=first)
    with world("owner") as ctx:
        commands_rounds.set_round_release(ctx, started.id, RoundReleaseIn(release_id=None))
        workflows_rounds.close_round(ctx, started.id)
        with pytest.raises(DomainError) as closed:
            commands_rounds.set_round_release(ctx, started.id, RoundReleaseIn(release_id=first))
    assert closed.value.code == "ROUND_CLOSED"
    with world() as ctx:
        assert commands_rounds.round_list(ctx).rounds[0].release is None


def test_the_round_list_costs_the_same_queries_for_one_round_and_for_five(build, world, project, count_queries,
                                                                          section):
    release, environment = build.release(), build.environment("Windows 11")

    def list_queries():
        with count_queries(project) as statements:
            with world() as ctx:
                commands_rounds.round_list(ctx).rounds
        return len(statements)

    def finished(**fields):
        started = _start(world, environment_ids=[environment], **fields)
        with world("owner") as ctx:
            workflows_rounds.close_round(ctx, started.id)

    finished(release_id=release, scope=RoundScopeIn(kind="nodes", node_ids=[section.id]))
    one = list_queries()
    finished(name="Before the demo")
    finished(scope=RoundScopeIn(kind="list", check_codes=["USR-001", "USR-002"]))
    finished(release_id=release)
    finished(release_id=release, scope=RoundScopeIn(kind="nodes", node_ids=[section.id]))
    assert one > 0 and list_queries() == one


def test_a_running_round_is_not_moved_into_a_released_release(build, world, section):
    released, other = build.release("2.4"), build.release("2.5")
    build.verdict(released)
    build.mark_released(released)
    started = build.round(release=other)
    with world("owner") as ctx:
        with pytest.raises(DomainError) as refused:
            commands_rounds.set_round_release(ctx, started.id, RoundReleaseIn(release_id=released))
    assert refused.value.code == "RELEASE_RELEASED"


# ── rounds side by side ──


@pytest.fixture
def tree(build, section):
    """The section USR (USR-001, USR-002) with a branch holding USR-003, and the section SAL holding SAL-001."""
    branch = build.branch(section.id, LOGIN, checks=(THIRD,))
    sales = build.section(SALES, "SAL", checks=(SALE,))
    return {"section": section.id, "branch": branch.id, "sales": sales.id}


def _nodes(*node_ids):
    return RoundScopeIn(kind="nodes", node_ids=list(node_ids))


def _checks(*codes):
    return RoundScopeIn(kind="list", check_codes=list(codes))


def _running(world):
    with world() as ctx:
        return [r.number for r in commands_rounds.round_list(ctx).rounds if r.status == "running"]


def test_two_rounds_in_two_environments_run_side_by_side(build, world, section):
    chrome, firefox = build.environment("Chrome"), build.environment("Firefox")
    started = _start_all(world, environment_ids=[chrome, firefox])
    assert [(r.number, r.status, r.environment.name) for r in started] == [
        (1, "running", "Chrome"), (2, "running", "Firefox")]
    assert [r.title for r in started] == ["Chrome · Whole tree", "Firefox · Whole tree"]
    # one at a time is the same: a later request in another environment starts beside them
    edge = build.environment("Edge")
    assert _start(world, environment_ids=[edge]).number == 3
    assert _running(world) == [3, 2, 1]


def test_a_hotfix_round_on_another_build_runs_beside_the_full_round(world, section):
    full = _start(world, build="2.4.0")
    hotfix = _start(world, build="2.4.1")
    assert (full.build, hotfix.build, _running(world)) == ("2.4.0", "2.4.1", [2, 1])
    # the twin: the same build again overlaps, however the build is typed
    assert _refused(world, build=" 2.4.1 ").code == "ROUND_OVERLAPS"
    assert _refused(world, build="2.4.0").params["number"] == 1


OVERLAPS = {
    "tree and tree": (None, None),
    "tree and a section": (None, lambda t: _nodes(t["sales"])),
    "a section and tree": (lambda t: _nodes(t["sales"]), None),
    "tree and a list": (None, lambda t: _checks("SAL-001")),
    "a list and tree": (lambda t: _checks("SAL-001"), None),
    "a section and a branch under it": (lambda t: _nodes(t["section"]), lambda t: _nodes(t["branch"])),
    "a branch and its section": (lambda t: _nodes(t["branch"]), lambda t: _nodes(t["section"])),
    "a section and a check picked under it": (lambda t: _nodes(t["section"]), lambda t: _checks("USR-003")),
    "a check picked and the section above it": (lambda t: _checks("USR-001"), lambda t: _nodes(t["section"])),
    "a branch and a check picked under it": (lambda t: _nodes(t["branch"]), lambda t: _checks("USR-003")),
    "two lists sharing a check": (lambda t: _checks("USR-001", "USR-002"), lambda t: _checks("USR-002", "SAL-001")),
    "two lists of sections sharing one": (lambda t: _nodes(t["section"]), lambda t: _nodes(t["section"], t["sales"])),
}


@pytest.mark.parametrize("kind", OVERLAPS)
def test_a_round_on_the_same_build_and_environment_with_an_overlapping_scope_is_refused(world, tree, kind):
    running, new = (make(tree) if make else RoundScopeIn() for make in OVERLAPS[kind])
    first = _start(world, build="2.4", scope=running)
    refused = _refused(world, build="2.4", scope=new)
    assert (refused.code, refused.params["number"], refused.params["round_id"]) == (
        "ROUND_OVERLAPS", first.number, first.id)
    assert _running(world) == [1]  # nothing of the request was written
    # the twin: on another build the same request starts
    assert _start(world, build="2.5", scope=new).number == 2


def test_the_refusal_names_the_running_round_its_build_and_its_environment(build, world, section):
    chrome = build.environment("Chrome")
    _start(world, build="2.4", environment_ids=[chrome])
    refused = _refused(world, build="2.4", environment_ids=[chrome])
    assert refused.message("en") == ('Round 1 already checks build "2.4" in Chrome with checks of this scope: '
                                     'enter it')
    assert refused.message("ar") == 'الجولة 1 تفحص البناء "2.4" في Chrome وفيها فحوصات من هذا النطاق: ادخل إليها'
    # a round with no environment says so, in the language of the request
    build.environment_active(chrome, False)
    _start(world, build="3.0")
    assert "in no environment with" in _refused(world, build="3.0").message("en")
    assert "في بلا بيئة وفيها" in _refused(world, "ar", build="3.0").message("ar")


def test_rounds_over_two_sections_on_the_same_build_and_environment_run_side_by_side(world, tree):
    sales = _start(world, build="2.4", scope=_nodes(tree["sales"]))
    login = _start(world, build="2.4", scope=_nodes(tree["section"]))
    assert (sales.number, login.number, _running(world)) == (1, 2, [2, 1])
    # the twins: a list of the other section's checks, and the same section again, overlap
    assert _refused(world, build="2.4", scope=_checks("SAL-001", "USR-003")).code == "ROUND_OVERLAPS"
    assert _refused(world, build="2.4", scope=_nodes(tree["sales"])).params["number"] == 1


def test_starting_rounds_in_three_environments_makes_three_or_none(build, world, section):
    chrome, firefox, edge = (build.environment(name) for name in ("Chrome", "Firefox", "Edge"))
    _start(world, environment_ids=[edge])
    # the third overlaps the round in Edge: none of the three is written
    assert _refused(world, environment_ids=[chrome, firefox, edge]).params["number"] == 1
    assert _running(world) == [1]
    # and the numbers it took went back with it: the next start takes them again
    assert [r.number for r in _start_all(world, environment_ids=[chrome, firefox])] == [2, 3]
    # the twin: three environments with no round running in them start three
    assert [r.number for r in _start_all(world, build="2.5", environment_ids=[chrome, firefox, edge])] == [4, 5, 6]


def test_a_result_names_its_round(build, world, section):
    chrome, firefox = build.environment("Chrome"), build.environment("Firefox")
    older, newer = _start_all(world, environment_ids=[chrome, firefox])
    build.result(older.id, "USR-001", "pass")
    build.result(newer.id, "USR-002", "fail", severity="major")
    build.result(newer.id, "USR-001", "pass")
    with world() as ctx:
        counts = {r.id: r.counts for r in commands_rounds.round_list(ctx).rounds}
    assert (counts[older.id].tested, counts[older.id].passed) == (1, 1)
    assert (counts[newer.id].tested, counts[newer.id].passed, counts[newer.id].failed) == (2, 1, 1)


def test_a_tick_names_its_round(build, world, section, prerequisite):
    chrome, firefox = build.environment("Chrome"), build.environment("Firefox")
    older, newer = _start_all(world, environment_ids=[chrome, firefox])
    build.tick(older.id, prerequisite)
    # the node page reads the round in view: none while two run and none was entered, then the one entered
    assert _ticked(world, section) == [False]
    _enter(world, "owner", older.id)
    assert _ticked(world, section) == [True]
    _enter(world, "owner", newer.id)
    assert _ticked(world, section) == [False]
    with world("owner") as ctx:
        commands_rounds.tick_prerequisite(ctx, newer.id, prerequisite, True)
    assert _ticked(world, section) == [True]


def test_a_closed_round_takes_no_result(build, world, section):
    chrome, firefox = build.environment("Chrome"), build.environment("Firefox")
    closed, running = _start_all(world, environment_ids=[chrome, firefox])
    with world("owner") as ctx:
        workflows_rounds.close_round(ctx, closed.id)
    with world("owner") as ctx:
        with pytest.raises(DomainError) as no_result:
            workflows_record_result.record_result(ctx, closed.id, "USR-001", ResultIn(result="pass"))
        assert no_result.value.code == "ROUND_NONE_RUNNING"
    with world() as ctx:
        assert {r.id: r.counts.tested for r in commands_rounds.round_list(ctx).rounds} == {closed.id: 0, running.id: 0}
    # the twin: the round still running takes it
    build.result(running.id, "USR-001", "pass")


def test_a_closed_round_takes_no_tick(build, world, section, prerequisite):
    chrome, firefox = build.environment("Chrome"), build.environment("Firefox")
    closed, running = _start_all(world, environment_ids=[chrome, firefox])
    with world("owner") as ctx:
        workflows_rounds.close_round(ctx, closed.id)
    with world("owner") as ctx:
        with pytest.raises(DomainError) as no_tick:
            commands_rounds.tick_prerequisite(ctx, closed.id, prerequisite, True)
        assert no_tick.value.code == "ROUND_NONE_RUNNING"
    # the twin: the round still running takes it
    build.tick(running.id, prerequisite)
    assert _ticked(world, section) == [True]


# ── the round in view ──


@pytest.fixture
def two_running(build, section):
    """Two rounds running at once, on two builds so they do not overlap; returns their ids."""
    return build.round(build="1.0").id, build.round(build="2.0").id


def _in_view(world, person):
    with world(person) as ctx:
        frame = commands_views.counts(ctx)
    return None if frame.round_in_view is None else frame.round_in_view.id


def _enter(world, person, round_id):
    with world(person) as ctx:
        return commands_rounds.enter_round(ctx, round_id)


def test_a_person_sees_the_round_they_entered_until_they_leave_it(build, world, two_running):
    first, second = two_running
    build.result(first, "USR-001", "pass")
    assert _enter(world, "owner", first).id == first
    assert _in_view(world, "owner") == first
    with world("owner") as ctx:
        assert commands_views.round_page(ctx).counts.tested == 1
        assert commands_views.check_page(ctx, "USR-001").current_result.result == "pass"
    assert _enter(world, "owner", second).id == second
    assert _in_view(world, "owner") == second
    with world("owner") as ctx:
        assert commands_views.round_page(ctx).counts.tested == 0
        assert commands_views.check_page(ctx, "USR-001").current_result is None
        commands_rounds.leave_round(ctx)
    assert _in_view(world, "owner") is None


def test_leaving_with_none_entered_is_nothing_not_an_error(world):
    with world("owner") as ctx:
        assert commands_rounds.leave_round(ctx) is None


def test_two_people_see_two_rounds(world, two_running):
    first, second = two_running
    _enter(world, "owner", first)
    _enter(world, "developer", second)
    assert (_in_view(world, "owner"), _in_view(world, "developer")) == (first, second)
    with world("developer") as ctx:
        commands_rounds.leave_round(ctx)
    assert (_in_view(world, "owner"), _in_view(world, "developer")) == (first, None)


def test_with_none_entered_the_one_running_round_is_in_view(build, world, section):
    only = build.round()
    assert _in_view(world, "owner") == only.id


def test_with_none_entered_and_two_running_no_round_is_in_view(world, two_running):
    assert _in_view(world, "owner") is None
    assert _in_view(world, "developer") is None


def test_a_closed_round_in_view_shows_its_results(build, world, section):
    closed = build.round()
    build.result(closed.id, "USR-001", "pass")
    build.close(closed.id)
    build.round()
    _enter(world, "owner", closed.id)
    assert _in_view(world, "owner") == closed.id
    with world("owner") as ctx:
        assert commands_views.counts(ctx).round_in_view.status == "closed"
        assert commands_views.check_page(ctx, "USR-001").current_result.result == "pass"


def test_a_closed_round_in_view_takes_no_result(build, world, section):
    # one mechanism refuses the write: the round named in its address is closed (`require_running`)
    closed = build.round()
    build.close(closed.id)
    running = build.round()
    _enter(world, "owner", closed.id)
    with world("owner") as ctx:
        with pytest.raises(DomainError) as refused:
            workflows_record_result.record_result(ctx, closed.id, "USR-002", ResultIn(result="pass"))
    assert refused.value.code == "ROUND_NONE_RUNNING"
    build.take(running.id, "USR-002")  # a check is recorded on once it is taken
    with world("owner") as ctx:  # the positive twin: the running round takes the same result
        workflows_record_result.record_result(ctx, running.id, "USR-002", ResultIn(result="pass"))


def test_entering_an_unknown_round_is_refused_and_changes_nothing(build, world, section):
    only = build.round()
    with world("owner") as ctx:
        with pytest.raises(DomainError) as refused:
            commands_rounds.enter_round(ctx, only.id + 100)
    assert refused.value.code == "ROUND_NOT_FOUND"
    assert _in_view(world, "owner") == only.id


def test_the_frame_lists_the_running_rounds_with_their_titles(build, world, section):
    environment = build.environment("Windows 11")
    first = build.round(build="1.0", environments=(environment,), name="Receipt hotfix")
    closed = build.round(build="2.0", environments=(environment,))
    build.close(closed.id)
    second = build.round(build="3.0", environments=(environment,))
    with world("owner") as ctx:
        frame = commands_views.counts(ctx)
    assert [(r.id, r.number, r.title, r.build, r.environment) for r in frame.round_menu.running] == [
        (first.id, first.number, "Receipt hotfix · Windows 11", "1.0", "Windows 11"),
        (second.id, second.number, second.title, "3.0", "Windows 11")]


def test_a_running_round_is_corrected_in_its_release_name_and_build(build, world, section):
    first, second = build.release("2.4"), build.release("2.5")
    started = _start(world, release_id=first, build="a", name="old")
    with world("owner") as ctx:
        edited = commands_rounds.update_round(ctx, started.id, RoundUpdate(release_id=second, name="  new ", build=" b "))
        # its own build is no overlap, and the same values change nothing
        same = commands_rounds.update_round(ctx, started.id, RoundUpdate(release_id=second, name="new", build="b"))
        cleared = commands_rounds.update_round(ctx, started.id, RoundUpdate(release_id=None, name=" ", build=None))
    assert (edited.release, edited.name, edited.build) == (Ref(id=second, name="2.5"), "new", "b")
    assert (same.release, same.name, same.build) == (edited.release, "new", "b")
    assert (cleared.release, cleared.name, cleared.build) == (None, None, None)


def test_a_build_that_another_running_round_checks_is_refused_on_a_correction(build, world, section):
    environment = build.environment("Windows 11")
    _start(world, build="1.0", environment_ids=[environment])
    other = _start(world, build="2.0", environment_ids=[environment])
    with pytest.raises(DomainError) as refused:
        with world("owner") as ctx:
            commands_rounds.update_round(ctx, other.id, RoundUpdate(release_id=None, name=None, build="1.0"))
    assert refused.value.code == "ROUND_OVERLAPS"
    # the twin: a build no other round checks is accepted
    with world("owner") as ctx:
        assert commands_rounds.update_round(ctx, other.id, RoundUpdate(release_id=None, name=None, build="3.0")).build == "3.0"


def test_a_closed_round_is_not_corrected(world, section):
    started = _start(world)
    with world("owner") as ctx:
        workflows_rounds.close_round(ctx, started.id)
    with pytest.raises(DomainError) as refused:
        with world("owner") as ctx:
            commands_rounds.update_round(ctx, started.id, RoundUpdate(release_id=None, name="x", build=None))
    assert refused.value.code == "ROUND_CLOSED"


def test_the_comparisons_selects_offer_the_newest_twenty_and_the_two_compared(build, world):
    # The selects listed every round of the project. Mutation: `compare_rounds`
    # lists every round as before; this test fails, and the budget's bytes of the comparison go over by name.
    build.section(checks=(CHECK_ELEMENT,))
    rounds = []
    for _ in range(22):
        rnd = build.round()
        build.close(rnd.id)
        rounds.append(rnd)
    with world() as ctx:
        compared = commands_views.compare(ctx, rounds[0].id, rounds[-1].id)
    newest = [r.number for r in rounds[:1:-1]]
    assert [r.number for r in compared.rounds] == [*newest, rounds[0].number]
