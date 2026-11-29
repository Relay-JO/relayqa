"""Round progress: one module counts a round, so every page shows the same numbers for it."""
# A running round leaves out an inactive check and an inactive
# node; a closed round keeps its results and the total it closed with; "unclear" is not checked.
from typing import NamedTuple

import pytest

from app.views import commands as commands_views
from app.projects.world import in_project
from app.rounds import commands as commands_rounds
from app.rounds.shapes import RoundScopeIn
from app.checks.shapes import NodeOut, StepIn
from tests.build import PEOPLE, proven
from tests.commands.conftest import (read_check, read_counts, read_next, read_node_checks, read_round_page, read_rounds,
                                     refused)
from tests.database.conftest import codes_counted_at_close


class Tree(NamedTuple):
    """The section and its two branches."""
    top: NodeOut
    first: NodeOut
    second: NodeOut


class Two(NamedTuple):
    """The two sections and A's branch."""
    a: NodeOut
    a1: NodeOut
    b: NodeOut


@pytest.fixture
def branched_section(build):
    """A section with two branches, three checks on the first and two on the second: USR-001..003 and USR-004..005."""
    top = build.section("باب", "USR")
    first = build.branch(top.id, "أولى")
    second = build.branch(top.id, "ثانية")
    for name in ("أ", "ب", "ج"):
        build.check(first.id, name)
    for name in ("د", "ه"):
        build.check(second.id, name)
    return Tree(top, first, second)


def _numbers(counts):
    """Reduce counters to the two numbers a progress bar needs."""
    return counts.total, counts.tested


def _round_counts(world):
    """Return the newest round's counters as the Rounds page shows them."""
    return read_rounds(world)[0].counts


def _frame(world):
    """Return what the frame shows that a save changes: the round in view and the tree's counts."""
    with world("owner") as ctx:
        return commands_views.counts(ctx)


def _tree_counts(world, section_id):
    """Return the section's counters as the tree shows them."""
    return {node.id: node.counts for node in _frame(world).tree}[section_id]


def _node_page(world, node_id):
    """Return a section's or branch's page as the owner reads it."""
    with world("owner") as ctx:
        return commands_views.node_page(ctx, node_id)


def test_a_check_deactivated_in_a_running_round_leaves_its_numbers(build, world, branched_section):
    rnd = build.round()
    build.result(rnd.id, "USR-001", "pass")
    build.result(rnd.id, "USR-002", "fail", severity="major")
    assert _numbers(_round_counts(world)) == (5, 2)
    build.check_active("USR-002", False)
    counts = _round_counts(world)
    assert (counts.total, counts.tested, counts.passed, counts.failed) == (4, 1, 1, 0)


def test_a_check_deactivated_after_a_round_closed_stays_counted_in_it(build, world, branched_section):
    first = build.round()
    build.result(first.id, "USR-001", "pass")
    build.result(first.id, "USR-002", "fail", severity="major")
    build.close(first.id)
    build.check_active("USR-002", False)
    closed = {r.id: r for r in read_rounds(world)}[first.id].counts
    assert (closed.total, closed.tested, closed.passed, closed.failed) == (5, 2, 1, 1)


def test_a_deactivated_node_is_out_of_every_page_numbers(build, world, branched_section):
    rnd = build.round()
    for code in ("USR-001", "USR-004", "USR-005"):
        build.result(rnd.id, code, "pass")
    assert _numbers(read_round_page(world).counts) == (5, 3)
    build.node_active(branched_section.second.id, False)
    assert _numbers(read_round_page(world).counts) == (3, 1)
    assert _numbers(_tree_counts(world, branched_section.top.id)) == (3, 1)
    assert _numbers(_round_counts(world)) == (3, 1)


def test_a_node_under_a_deactivated_one_is_out_too(build, world, branched_section):
    inner = build.branch(branched_section.second.id, "داخلية")
    build.check(inner.id, "و")
    rnd = build.round()
    build.result(rnd.id, "USR-006", "pass")
    assert _numbers(_round_counts(world)) == (6, 1)
    build.node_active(branched_section.second.id, False)
    assert _numbers(_round_counts(world)) == (3, 0)


def test_a_node_deactivated_and_then_its_check_leaves_the_numbers_once(build, world, branched_section):
    rnd = build.round()
    build.result(rnd.id, "USR-004", "pass")
    build.node_active(branched_section.second.id, False)
    build.check_active("USR-004", False)
    assert _numbers(_round_counts(world)) == (3, 0)


def test_the_rounds_page_the_tree_and_the_round_page_agree(build, world, branched_section):
    rnd = build.round()
    build.result(rnd.id, "USR-001", "pass")
    build.result(rnd.id, "USR-002", "fail", severity="major")
    build.result(rnd.id, "USR-004", "note", ticket_kind="enhancement", severity="minor")
    build.result(rnd.id, "USR-005", "unclear", note="؟")
    build.check_active("USR-002", False)
    build.node_active(branched_section.second.id, False)
    page = _round_counts(world)
    assert _numbers(page) == (2, 1)
    assert _frame(world).round_in_view.counts == page
    fields = ("total", "tested", "passed", "failed", "noted", "na", "unclear", "partial")
    wanted = {k: getattr(page, k) for k in fields}
    assert {k: getattr(_tree_counts(world, branched_section.top.id), k) for k in fields} == wanted
    assert {k: getattr(read_round_page(world).counts, k) for k in fields} == wanted


def test_a_closed_round_keeps_the_total_it_closed_with(build, world, branched_section):
    first = build.round()
    build.result(first.id, "USR-001", "pass")
    closed = build.close(first.id)
    assert _numbers(closed.counts) == (5, 1)
    build.check_active("USR-003", False)
    build.check_active("USR-004", False)
    build.round()
    after = {r.id: r for r in read_rounds(world)}[first.id].counts
    assert _numbers(after) == (5, 1)


def test_unclear_is_not_counted_as_checked(build, world, branched_section):
    rnd = build.round()
    build.result(rnd.id, "USR-001", "unclear", note="أين الزر؟")
    build.result(rnd.id, "USR-002", "pass")
    counts = _round_counts(world)
    assert (counts.tested, counts.unclear, counts.passed) == (1, 1, 1)
    assert _numbers(_tree_counts(world, branched_section.top.id)) == (5, 1)


# ── a round counts the checks of its scope alone ──


@pytest.fixture
def two_sections(build):
    """Two sections: A with a check of its own and a branch A1 holding two (AAA-001..003), and B with two (BBB-001..002)."""
    a = build.section("أ", "AAA")
    build.check(a.id, "أ١")
    a1 = build.branch(a.id, "فرع")
    for name in ("أ٢", "أ٣"):
        build.check(a1.id, name)
    b = build.section("ب", "BBB")
    for name in ("ب١", "ب٢"):
        build.check(b.id, name)
    return Two(a, a1, b)


def _over_nodes(*nodes):
    """Return the scope of a round over these sections or branches."""
    return RoundScopeIn(kind="nodes", node_ids=[n.id for n in nodes])


def _over_list(*codes):
    """Return the scope of a round over these checks."""
    return RoundScopeIn(kind="list", check_codes=list(codes))


def test_a_round_over_a_section_counts_its_checks_and_its_branches(build, world, two_sections):
    rnd = build.round(scope=_over_nodes(two_sections.a))
    build.result(rnd.id, "AAA-002", "pass")
    assert _numbers(_round_counts(world)) == (3, 1)
    assert _numbers(read_round_page(world).counts) == (3, 1)
    assert _numbers(_tree_counts(world, two_sections.a.id)) == (3, 1)
    assert _numbers(_tree_counts(world, two_sections.b.id)) == (0, 0)
    assert _numbers(read_counts(world, two_sections.a.id)) == (3, 1)
    assert _numbers(read_counts(world, two_sections.b.id)) == (0, 0)
    assert _frame(world).round_in_view.counts.total == 3


def test_a_round_over_a_branch_counts_the_branch_alone(build, world, two_sections):
    build.round(scope=_over_nodes(two_sections.a1))
    assert _numbers(_round_counts(world)) == (2, 0)


def test_a_round_over_a_list_counts_the_checks_picked(build, world, two_sections):
    rnd = build.round(scope=_over_list("AAA-003", "BBB-001"))
    build.result(rnd.id, "BBB-001", "pass")
    assert _numbers(_round_counts(world)) == (2, 1)
    assert _numbers(_tree_counts(world, two_sections.a.id)) == (1, 0)
    assert _numbers(_tree_counts(world, two_sections.b.id)) == (1, 1)


def test_a_check_added_under_a_chosen_section_joins_the_running_round(build, world, two_sections):
    build.round(scope=_over_nodes(two_sections.a))
    build.check(two_sections.a1.id, "جديد")
    build.check(two_sections.a.id, "جديد آخر")
    assert _numbers(_round_counts(world)) == (5, 0)


def test_a_check_added_elsewhere_does_not_join_a_round_over_a_section_or_a_list(build, world, two_sections):
    first = build.round(scope=_over_nodes(two_sections.a))
    build.check(two_sections.b.id, "جديد")
    assert _numbers(_round_counts(world)) == (3, 0)
    build.close(first.id)
    build.round(scope=_over_list("AAA-001"))
    build.check(two_sections.a.id, "جديد في الباب نفسه")
    assert _numbers(_round_counts(world)) == (1, 0)


def test_two_running_rounds_of_different_scopes_have_their_own_totals(build, world, two_sections):
    first = build.round(scope=_over_nodes(two_sections.a))
    second = build.round(scope=_over_list("BBB-001", "BBB-002"))
    totals = {r.id: r.counts.total for r in read_rounds(world)}
    assert totals == {first.id: 3, second.id: 2}


def test_a_closed_round_keeps_the_total_of_its_scope(build, world, two_sections):
    first = build.round(scope=_over_nodes(two_sections.a))
    build.result(first.id, "AAA-001", "pass")
    closed = build.close(first.id)
    assert _numbers(closed.counts) == (3, 1)
    build.check(two_sections.a.id, "بعد الإغلاق")
    build.check(two_sections.b.id, "في باب آخر")
    after = {r.id: r for r in read_rounds(world)}[first.id].counts
    assert _numbers(after) == (3, 1)


def test_save_and_next_stays_in_the_scope(build, world, two_sections):
    rnd = build.round(scope=_over_nodes(two_sections.a))
    build.result(rnd.id, "AAA-001", "pass")
    assert read_next(world, rnd.id, "AAA-001").code == "AAA-002"
    build.result(rnd.id, "AAA-002", "pass")
    assert read_next(world, rnd.id, "AAA-002").code == "AAA-003"
    # BBB-001 and BBB-002 are not checked, and out of the scope: nowhere to go.
    build.result(rnd.id, "AAA-003", "pass")
    assert read_next(world, rnd.id, "AAA-003") is None
    assert _node_page(world, two_sections.b.id).next_untested_code is None
    assert read_check(world, "AAA-001").next_target is None


def test_the_node_page_walks_to_the_first_check_in_the_scope(build, world, two_sections):
    build.round(scope=_over_list("AAA-003", "BBB-002"))
    assert _node_page(world, two_sections.a.id).next_untested_code == "AAA-003"
    assert _node_page(world, two_sections.b.id).next_untested_code == "BBB-002"


def test_a_check_out_of_the_scope_is_not_recorded(build, world, two_sections):
    rnd = build.round(scope=_over_nodes(two_sections.a))
    refusal = refused(build.result, rnd.id, "BBB-001", "pass")
    assert refusal.code == "ROUND_CHECK_OUT_OF_SCOPE"
    assert read_check(world, "BBB-001").current_result is None
    assert build.result(rnd.id, "AAA-001", "pass").result.result == "pass"  # the positive twin


def test_the_node_page_marks_a_check_out_of_the_scope(build, world, two_sections):
    build.round(scope=_over_list("AAA-002", "BBB-001"))
    marks = {row.code: row.in_scope for node in two_sections for row in read_node_checks(world, node.id)}
    assert marks == {"AAA-001": False, "AAA-002": True, "AAA-003": False, "BBB-001": True, "BBB-002": False}
    assert read_check(world, "AAA-002").in_scope is True
    assert read_check(world, "AAA-001").in_scope is False


def test_with_no_round_every_check_is_in_scope(world, two_sections):
    assert read_check(world, "AAA-001").in_scope is None
    assert [row.in_scope for row in read_node_checks(world, two_sections.b.id)] == [True, True]


def test_a_deactivated_chosen_section_leaves_the_count_and_keeps_its_scope_row(build, world, two_sections):
    build.round(scope=_over_nodes(two_sections.a, two_sections.b))
    assert _numbers(_round_counts(world)) == (5, 0)
    build.node_active(two_sections.b.id, False)
    assert _numbers(_round_counts(world)) == (3, 0)


def _page_queries(build, count_queries, slug, sections_in_scope):
    """Return the statements of five reads, in a project of five sections whose running round is over the first few."""
    project = build.project(slug)
    sections = [project.section(f"باب {i}", f"DR{chr(65 + i)}", checks=("فحص",)) for i in range(5)]
    project.round(scope=_over_nodes(*sections[:sections_in_scope]))
    reads = {"bootstrap": commands_views.bootstrap, "counts": commands_views.counts,
             "node page": lambda ctx: commands_views.node_page(ctx, sections[0].id),
             "round list": commands_rounds.round_list,
             "check page": lambda ctx: commands_views.check_page(ctx, "DRA-001")}
    out = {}
    for name, read in reads.items():
        with count_queries(slug) as statements, in_project(slug, proven("owner")) as ctx:
            read(ctx)
        out[name] = len(statements)
    return out


def test_the_query_counts_do_not_grow_with_the_sections_of_a_scope(build, count_queries):
    one = _page_queries(build, count_queries, "one", 1)
    five = _page_queries(build, count_queries, "five", 5)
    assert one == five


def test_a_section_is_not_a_section_whose_id_starts_with_its_id(build, world):
    # The path match is a prefix that ends with "/": /1/ is a prefix of /1/2/ and not of /10/.
    first = build.section("أول", "AAA")
    build.check(first.id, "في الأول")
    others = [build.section(f"باب {i}", f"B{chr(65 + i)}B") for i in range(9)]
    tenth = others[-1]
    assert tenth.id == 10 and first.id == 1
    build.check(tenth.id, "في العاشر")
    build.round(scope=_over_nodes(first))
    assert _numbers(_round_counts(world)) == (1, 0)


def _recorded_tiles(build):
    """Record a field check passed, a scenario at "note" with 2 of 3 steps, and a check in two languages recorded in one.

    Return the section USR, which holds the first two, and the section LNG, which holds the third.
    """
    arabic = build.product_language("العربية")
    build.product_language("English")
    section = build.section("باب", "USR", checks=("حقل",))  # USR-001
    build.check(section.id, "سيناريو", check_kind="scenario", check_type="scenario",
                steps=tuple(StepIn(action=a, expected="ب") for a in ("أ", "ج", "د")))  # USR-002
    build.check(section.id, "بلا نتيجة")  # USR-003, never recorded
    languages = build.section("Languages", "LNG")
    build.check(languages.id, "لغتان", languages="all")  # LNG-001
    rnd = build.round()
    build.take(rnd.id)
    build.result(rnd.id, "USR-001", "pass")
    build.result(rnd.id, "USR-002", "note", severity="minor", note="بطيء", ticket_kind="enhancement",
                 steps=[{"step_no": 1, "result": "note", "severity": "minor", "ticket_kind": "enhancement"},
                        {"step_no": 2, "result": "pass"}])
    build.result(rnd.id, "LNG-001", "pass", product_language_id=arabic)
    return section, languages


# My tasks names a section's first partial check, so USR-001 passed whole.
# Mutation: in progress.tiles_of, answer `languages_left=()`; this fails on LNG-001.
def test_my_tasks_names_a_sections_first_partial_check(build):
    section, languages = _recorded_tiles(build)
    (project,) = commands_views.my_tasks(proven("owner")).projects
    partial = {row.section.id: row.partial for row in project.checks}
    assert (partial[section.id].code, partial[section.id].steps_recorded, partial[section.id].steps_total) == (
        "USR-002", 2, 3)
    assert (partial[languages.id].code, partial[languages.id].languages_left) == ("LNG-001", ["English"])


def test_a_tiles_card_names_who_recorded_it(build, world):
    _recorded_tiles(build)
    with world("owner") as ctx:
        recorded, never = commands_views.tile_card(ctx, "USR-001"), commands_views.tile_card(ctx, "USR-003")
    assert (recorded.tested.by, never.tested) == (PEOPLE[0][1], None)


def test_a_closed_round_counts_by_its_log_at_its_close(build):
    # A closed round counts each check as its log line at the close says. Mutations: in
    # check_log.line_at, drop `at.at <= moment` (USR-001 is read as deactivated); in counted_at_close's `takes`, drop
    # `line.languages != "some"` (USR-001 and USR-003 are out); this fails either way.
    build.product_language("Arabic")
    section = build.section()
    build.check(section.id, "one", languages="all")  # USR-001
    build.check(section.id, "two", languages="all")  # USR-002
    build.check(section.id, "three", languages="none")  # USR-003
    closed = build.close(build.round().id)
    build.check_active("USR-001", False)
    french = build.product_language("French")
    build.edit_check("USR-002", languages="some", product_language_ids=[french])
    build.check(section.id, "made after the close")  # USR-004
    assert codes_counted_at_close(closed.id, closed.closed_at) == ["USR-001", "USR-002", "USR-003"]
