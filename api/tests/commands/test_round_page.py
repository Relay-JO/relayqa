"""The round's page: the round in view as a map, read in one call. Each test names what the owner sees."""
from datetime import timedelta
from typing import NamedTuple

import pytest

from app.views import commands as commands_views
from app.infrastructure.db import utcnow
from app.rounds.shapes import RoundScopeIn
from app.checks.shapes import NodeOut, StepIn
from tests.build import person_id
from tests.commands.conftest import read_card, read_check, read_round_page, read_window, refused


class SalesTree(NamedTuple):
    """The map's tree: a section, its branch, and the branch's sub-branch."""
    section: NodeOut
    branch: NodeOut
    sub: NodeOut


class TwoBranches(NamedTuple):
    """A section and its two branches."""
    section: NodeOut
    first: NodeOut
    second: NodeOut


@pytest.fixture
def map_tree(build):
    """A section with one check of its own, a branch with two checks and a sub-branch with one: SAL-001 to SAL-004."""
    section = build.section("المبيعات", "SAL")
    branch = build.branch(section.id, "الدفع")
    sub = build.branch(branch.id, "البطاقة")
    build.check(section.id, "الباب")
    build.check(branch.id, "الدفع نقداً")
    build.check(branch.id, "الدفع بقسيمة")
    build.check(sub.id, "رفض البطاقة")
    return SalesTree(section, branch, sub)


def test_the_map_holds_each_section_its_rows_and_each_check_as_a_tile(build, world, map_tree):
    rnd = build.round()
    build.result(rnd.id, "SAL-001", "pass")
    build.result(rnd.id, "SAL-004", "fail", severity="major")
    (section,) = read_round_page(world).sections
    assert [(r.title, r.depth, r.own) for r in section.rows] == [
        ("المبيعات", 1, True), ("الدفع", 1, False), ("البطاقة", 2, False)]
    assert [{t.code: t.result for t in read_window(world, r.id, limit=200).tiles} for r in section.rows] == [
        {"SAL-001": "pass"}, {"SAL-002": None, "SAL-003": None}, {"SAL-004": "fail"}]
    assert (section.branch_count, section.total, section.in_round, section.open_bugs) == (1, 4, 4, 1)
    assert (section.counts.total, section.counts.tested, section.counts.passed) == (4, 2, 1)


def test_a_round_over_part_of_the_tree_marks_what_it_leaves_out(build, world, map_tree):
    build.round(scope=RoundScopeIn(kind="nodes", node_ids=[map_tree.sub.id]))
    (section,) = read_round_page(world).sections
    in_round = {t.code: t.in_round for row in section.rows for t in read_window(world, row.id, limit=200).tiles}
    assert in_round == {"SAL-001": False, "SAL-002": False, "SAL-003": False, "SAL-004": True}
    assert (section.in_round, section.total, section.counts.total) == (1, 4, 1)
    assert read_round_page(world).counts.total == 1


def test_a_disabled_branch_is_out_of_the_counts(build, world, map_tree):
    build.round()
    assert read_round_page(world).counts.total == 4
    build.node_active(map_tree.branch.id, False)
    page = read_round_page(world)
    (section,) = page.sections
    assert page.counts.total == 1
    assert [r.is_active for r in section.rows] == [True, False, True]
    disabled = {t.code: t.in_round for r in section.rows[1:] for t in read_window(world, r.id, limit=200).tiles}
    assert disabled == {"SAL-002": False, "SAL-003": False, "SAL-004": False}


def test_a_checked_check_under_a_disabled_branch_is_out_of_the_round(build, world, map_tree):
    # A check's result does not keep it in a running round once its place is disabled; the strip and
    # the map count the same as the round. Mutation: in round_page._in_round, delete `.where(place_is_live(Node))` with
    # its join; this test fails.
    rnd = build.round()
    build.result(rnd.id, "SAL-002", "pass")
    build.node_active(map_tree.branch.id, False)
    page = read_round_page(world)
    (section,) = page.sections
    in_round = {t.code: t.in_round for row in section.rows for t in read_window(world, row.id, limit=200).tiles}
    assert in_round == {"SAL-001": True, "SAL-002": False, "SAL-003": False, "SAL-004": False}
    assert section.in_round == page.counts.total == 1
    strip = read_check(world, "SAL-001").strip
    assert sum(r.in_round for s in strip for r in s.rows) == 1


def test_a_disabled_place_is_in_the_rounds_scope_only_when_chosen(build, world, map_tree):
    # A round started while a section and a branch are disabled showed both, though it chose only
    # the branch's section; the disabled section vanished once enabled. `in_scope` says what the round chose, live or
    # not. Mutation: in round_page._in_round, return the held set for both; this test fails on the branch's row.
    other = build.section("الإعدادات", "SET")
    build.check(other.id, "اللغة")  # SET-001
    build.node_active(other.id, False)
    build.node_active(map_tree.branch.id, False)
    build.round(scope=RoundScopeIn(kind="nodes", node_ids=[map_tree.section.id]))
    sales, settings = read_round_page(world).sections
    assert (settings.in_round, settings.in_scope, settings.total) == (0, 0, 1)
    assert [(r.in_round, r.in_scope) for r in sales.rows] == [(1, 1), (0, 2), (0, 1)]
    assert (sales.in_round, sales.in_scope) == (1, 4)
    build.node_active(map_tree.branch.id, True)
    sales, _ = read_round_page(world).sections
    assert [(r.in_round, r.in_scope) for r in sales.rows] == [(1, 1), (2, 2), (1, 1)]


def test_a_check_added_after_the_close_is_out_of_the_closed_round(build, world, map_tree):
    # A closed round holds what its close fixed. Mutation: in round_page._in_round, read `counted_check(rnd)`
    # again; this test fails on SAL-005.
    rnd = build.round()
    build.result(rnd.id, "SAL-001", "pass")
    build.close(rnd.id)
    build.check(map_tree.section.id, "added after the close")  # SAL-005
    build.enter(rnd.id)
    (section,) = read_round_page(world).sections
    in_round = {t.code: t.in_round for row in section.rows for t in read_window(world, row.id, limit=200).tiles}
    assert in_round["SAL-001"] is True and in_round["SAL-005"] is False


def test_mine_and_pool_follow_the_holders(build, world, map_tree):
    rnd = build.round()
    build.take(rnd.id)
    page = read_round_page(world)
    assert (page.mine, page.pool) == (4, 0)  # the starter holds the whole round
    assert [(t.mine, t.pool) for r in page.sections[0].rows
            for t in read_window(world, r.id, limit=200).tiles] == [(True, False)] * 4
    build.give_back(rnd.id, node=map_tree.sub.id)
    page = read_round_page(world)
    assert (page.mine, page.pool) == (3, 1)
    sub_tile = read_window(world, page.sections[0].rows[2].id, limit=200).tiles[0]
    assert (sub_tile.pool, sub_tile.mine, read_card(world, sub_tile.code).holder) == (True, False, None)


def test_the_pass_rate_counts_passed_of_passed_and_failed(build, world, map_tree):
    rnd = build.round()
    assert read_round_page(world).pass_rate is None  # none decided
    build.result(rnd.id, "SAL-001", "pass")
    build.result(rnd.id, "SAL-002", "pass")
    build.result(rnd.id, "SAL-003", "fail", severity="major")
    assert read_round_page(world).pass_rate == 67
    build.result(rnd.id, "SAL-004", "note", severity="minor", ticket_kind="enhancement",
                 note="بطيء")  # a note is not decided
    assert read_round_page(world).pass_rate == 67


def test_needs_attention_holds_the_rounds_blocked_unclear_and_urgent_bugs(build, world, map_tree):
    rnd = build.round()
    build.result(rnd.id, "SAL-004", "fail", severity="major")  # opens BUG-001
    assert build.act("BUG-001", "set_priority", who="owner", priority="urgent").priority == "urgent"
    build.result(rnd.id, "SAL-001", "fail", severity="major")  # opens BUG-002, which is not urgent: it needs no attention
    build.result(rnd.id, "SAL-002", "unclear", note="أي بطاقة تُرفض؟")
    build.result(rnd.id, "SAL-003", "blocked", note="لا قسائم في البيانات")
    rows = read_round_page(world).attention
    assert [(r.kind, r.code, r.reason) for r in rows][:2] == [
        ("blocked", "SAL-003", "لا قسائم في البيانات"), ("unclear", "SAL-002", "أي بطاقة تُرفض؟")]
    urgent = rows[2]
    assert (urgent.kind, urgent.code, urgent.priority, urgent.severity) == ("urgent", "BUG-001", "urgent", "major")
    assert len(rows) == 3
    build.result(rnd.id, "SAL-003", "pass")  # the twin: a check that passes leaves the list
    assert [r.code for r in read_round_page(world).attention] == ["SAL-002", "BUG-001"]


def test_with_no_round_in_view_the_map_has_no_results(build, world, map_tree):
    page = read_round_page(world)
    assert page.round is None and page.pass_rate is None and page.attention == [] and page.activity == []
    assert (page.mine, page.pool, page.next_code) == (0, 0, None)
    tiles = [t for r in page.sections[0].rows for t in read_window(world, r.id, limit=200).tiles]
    assert [(t.result, t.mine, t.pool) for t in tiles] == [(None, False, False)] * 4
    assert [read_card(world, t.code).holder for t in tiles] == [None] * 4
    build.round()  # the twin: with a round in view the same page carries it
    assert read_round_page(world).round.number == 1


def test_a_tile_carries_its_hover_cards_facts(build, world, map_tree):
    rnd = build.round()
    build.take(rnd.id)
    build.result(rnd.id, "SAL-004", "fail", severity="major", note="رُفضت بطاقة سليمة")  # opens BUG-001
    tile = read_window(world, read_round_page(world).sections[0].rows[2].id, limit=200).tiles[0]
    card = read_card(world, tile.code)
    assert (tile.code, tile.title, card.check_type, tile.result) == ("SAL-004", "رفض البطاقة", "boundary", "fail")
    assert card.note == "رُفضت بطاقة سليمة" and card.tested.by and card.tested.at
    assert card.holder and tile.mine and tile.dot == "open"
    assert [(t.code, t.kind, t.status, t.parent_code) for t in card.tickets] == [("BUG-001", "bug", "new", None)]
    untouched = read_window(world, read_round_page(world).sections[0].rows[0].id, limit=200).tiles[0]
    card = read_card(world, untouched.code)
    assert (card.tested, card.note, untouched.dot, card.tickets) == (None, None, None, [])


def test_a_tiles_card_is_read_when_it_opens(build, world):
    # The round's read carries no card; the card's read carries its facts.
    section = build.section()
    build.check(section.id, "a field")
    rnd = build.round()
    build.result(rnd.id, "USR-001", "fail", severity="major", note="it broke")
    tile = read_window(world, read_round_page(world).sections[0].rows[0].id, limit=200).tiles[0]
    assert set(tile.model_dump()) == {"code", "title", "result", "partial", "in_round", "mine", "pool", "dot"}
    card = read_card(world, "USR-001")
    assert (card.note, card.tested.by, [t.code for t in card.tickets]) == ("it broke", "ليث", ["BUG-001"])


def test_a_tiles_card_says_what_the_person_may_do_with_it(build, world, two_branches):
    # The map's menu of a tile offers the server's list. Mutation: `held_check_actions` admits every lock; this fails.
    build.person("tester", "tester")
    rnd = build.round()
    actions = read_card(world, "TWO-001", who="tester").allowed_actions
    assert "take_part" in actions and "give_back_part" not in actions and "assign_part" not in actions
    build.take(rnd.id, "TWO-001", who="tester")
    actions = read_card(world, "TWO-001", who="tester").allowed_actions
    assert "give_back_part" in actions and "take_part" not in actions
    assert "assign_part" in read_card(world, "TWO-001").allowed_actions


def test_a_tiles_card_offers_nothing_out_of_a_running_round(build, world, two_branches):
    rnd = build.round()
    assert read_card(world, "TWO-001").allowed_actions  # the twin: a running round offers its acts
    build.close(rnd.id)
    build.enter(rnd.id)
    assert read_card(world, "TWO-001").allowed_actions == []


def test_the_round_page_names_its_starter(build, world, two_branches):
    assert read_round_page(world).started_by_id is None
    build.round()
    assert read_round_page(world).started_by_id == person_id("owner")


def test_the_recent_activity_is_the_rounds_three_newest_lines(build, world, map_tree):
    rnd = build.round()
    for code in ("SAL-001", "SAL-002", "SAL-003", "SAL-004"):
        build.result(rnd.id, code, "pass")
    activity = read_round_page(world).activity
    assert [(a.kind, a.check_code) for a in activity] == [
        ("result", "SAL-004"), ("result", "SAL-003"), ("result", "SAL-002")]


def test_a_round_with_no_ticket_reads_no_event(build, world, map_tree, count_queries):
    # The page walked every event of the project to answer none.
    # Mutation: in dashboard._round_events, drop `if not found: return []`; this fails.
    rnd = build.round()
    build.result(rnd.id, "SAL-001", "pass")
    with count_queries(build.slug) as statements:
        read_round_page(world)
    read = " ".join(statements)
    # "FROM results": the guard read the page's statements
    assert ("FROM results" in read, "FROM timeline_events" in read) == (True, False)


def test_the_recent_activity_names_an_event_of_a_ticket_the_round_found(build, world, map_tree):
    # The positive twin of the test above. Mutation: in dashboard._round_events, return [] always; this fails.
    rnd = build.round()
    build.result(rnd.id, "SAL-004", "fail", severity="major")  # opens BUG-001
    activity = read_round_page(world).activity
    assert [a.ticket_code for a in activity if a.kind == "event"] == ["BUG-001"]


def test_the_recent_activity_leaves_out_a_ticket_of_another_round(build, world, map_tree):
    # Mutation: in dashboard._round_events, drop the `found_round() == round_id` condition; this fails.
    first = build.round()
    build.result(first.id, "SAL-004", "fail", severity="major")  # opens BUG-001
    build.close(first.id)
    build.round()
    assert [a for a in read_round_page(world).activity if a.kind == "event"] == []


def test_an_urgent_bug_is_pooled_until_someone_takes_it(build, world, map_tree):
    rnd = build.round()
    build.result(rnd.id, "SAL-004", "fail", severity="major")  # opens BUG-001
    build.act("BUG-001", "set_priority", who="owner", priority="urgent")
    assert [(r.code, r.pooled) for r in read_round_page(world).attention] == [("BUG-001", True)]
    build.act("BUG-001", "take")  # the twin: held by a person, it is no longer the pool's
    assert [(r.code, r.pooled) for r in read_round_page(world).attention] == [("BUG-001", False)]


def test_needs_attention_lists_the_newest_result_first_not_the_newest_row(build, world, map_tree, monkeypatch):
    rnd = build.round()
    build.result(rnd.id, "SAL-002", "blocked", note="الأحدث")
    # a result whose time is an hour before the row written ahead of it
    earlier = utcnow() - timedelta(hours=1)
    monkeypatch.setattr("app.rounds.results.utcnow", lambda: earlier)
    build.result(rnd.id, "SAL-003", "blocked", note="الأقدم")
    assert [r.code for r in read_round_page(world).attention] == ["SAL-002", "SAL-003"]


def test_a_block_that_names_a_ticket_says_which(build, world, map_tree):
    rnd = build.round()
    build.result(rnd.id, "SAL-004", "fail", severity="major")  # opens BUG-001
    build.result(rnd.id, "SAL-001", "blocked", blocked_by="BUG-001")
    (row,) = read_round_page(world).attention
    assert (row.code, row.reason) == ("SAL-001", "BUG-001 · SAL-004 · رفض البطاقة")


def test_needs_attention_keeps_eight_lines(build, world, map_tree):
    for n in range(6):
        build.check(map_tree.section.id, f"فحص {n}")
    rnd = build.round()
    for n in range(1, 11):
        build.result(rnd.id, f"SAL-{n:03}", "blocked", note="x")
    assert len(read_round_page(world).attention) == 8


def test_a_tile_dot_says_what_waits_on_its_ticket(build, world, map_tree):
    rnd = build.round()
    build.result(rnd.id, "SAL-001", "fail", severity="major")  # BUG-001 stays open
    build.result(rnd.id, "SAL-002", "fail", severity="major")  # BUG-002 waits for its retest
    build.act("BUG-002", "start_fix")
    build.act("BUG-002", "ready_for_retest", commit_ref="a1b2c3d")
    build.result(rnd.id, "SAL-003", "fail", severity="major")  # BUG-003 asks for information
    build.act("BUG-003", "request_info", body="أي بطاقة؟")
    build.result(rnd.id, "SAL-004", "fail", severity="major")  # BUG-004, closed: a closed ticket marks nothing
    build.act("BUG-004", "close", close_reason="by_design", who="owner")
    dots = {t.code: t.dot for row in read_round_page(world).sections[0].rows
            for t in read_window(world, row.id, limit=200).tiles}
    assert dots == {"SAL-001": "open", "SAL-002": "retest", "SAL-003": "info", "SAL-004": None}


def test_the_maps_mark_counts_the_inherited_prerequisites(build, world, map_tree):
    section_prerequisite = build.prerequisite(map_tree.section.id, "حساب")
    build.prerequisite(map_tree.branch.id, "بطاقة")
    rnd = build.round()
    build.tick(rnd.id, section_prerequisite)
    (section,) = read_round_page(world).sections
    marks = {row.title: row.prerequisites.model_dump() for row in section.rows}
    assert marks["الدفع"] == {"ticked": 1, "total": 2}
    assert marks["المبيعات"] == {"ticked": 1, "total": 1}


# ── a section's branches as cards, the open card's tiles a window at a time ──


@pytest.fixture
def two_branches(build):
    """A section with two branches of 3 checks each: TWO-001 to TWO-003, then TWO-004 to TWO-006."""
    section = build.section("بابان", "TWO")
    first = build.branch(section.id, "الأول")
    second = build.branch(section.id, "الثاني")
    for branch in (first, second):
        for i in range(3):
            build.check(branch.id, f"حقل {i}")
    return TwoBranches(section, first, second)


def test_the_round_carries_no_tile_but_the_open_cards(build, world, two_branches):
    # Mutation: give each row of the map its tiles again; this fails.
    build.round()
    page = read_round_page(world)
    rows = page.sections[0].rows
    assert [hasattr(row, "tiles") for row in rows] == [False, False]
    assert [row.total for row in rows] == [3, 3]
    assert page.open.node_id == two_branches.first.id
    assert [t.code for t in page.open.tiles] == ["TWO-001", "TWO-002", "TWO-003"]


def test_the_round_opens_where_it_is_asked(build, world, two_branches):
    build.round()
    page = read_round_page(world, open_node=two_branches.second.id, at="TWO-005")
    assert (page.open.node_id, page.open.offset) == (two_branches.second.id, 0)  # centred on a short place


def test_a_card_counts_the_persons_checks_and_the_pools(build, world, two_branches):
    rnd = build.round()
    build.take(rnd.id, "TWO-002")
    (section,) = read_round_page(world).sections
    assert [(row.mine, row.pool) for row in section.rows] == [(1, 2), (0, 3)]
    assert (section.mine, section.pool) == (1, 5)
    build.close(rnd.id)
    build.enter(rnd.id)
    (section,) = read_round_page(world).sections
    assert [row.pool for row in section.rows] == [0, 0]


def test_a_branch_tiles_come_a_window_at_a_time(build, world):
    # Mutation: `tile_page` ignores `at`; this fails.
    section = build.section("نوافذ", "WIN")
    branch = build.branch(section.id, "فرع")
    for i in range(5):
        build.check(branch.id, f"حقل {i}")
    build.round()

    def codes(page):
        return [t.code for t in page.tiles]

    page = read_window(world, branch.id, limit=2)
    assert (codes(page), page.total, page.offset) == (["WIN-001", "WIN-002"], 5, 0)
    assert codes(read_window(world, branch.id, offset=4, limit=2)) == ["WIN-005"]
    page = read_window(world, branch.id, at="WIN-004", limit=2)
    assert (page.offset, codes(page)) == (2, ["WIN-003", "WIN-004"])


def test_a_window_of_an_unknown_node_is_refused(build, world):
    build.round()
    with world("owner") as ctx:
        assert refused(commands_views.tile_page, ctx, 999999, "all", 0, 104, None).code == "NODE_NOT_FOUND"


def test_a_branch_tiles_in_mine_and_pool(build, world, two_branches):
    rnd = build.round()
    build.take(rnd.id, "TWO-002")
    mine = read_window(world, two_branches.first.id, scope="mine")
    assert (mine.total, [t.code for t in mine.tiles]) == (1, ["TWO-002"])
    pool = read_window(world, two_branches.first.id, scope="pool")
    assert (pool.total, [t.code for t in pool.tiles]) == (2, ["TWO-001", "TWO-003"])


def test_a_check_the_scope_leaves_out_learns_where_it_stands_among_the_scopes(build, world, two_branches):
    # Under Mine, an open check the person does not hold moves to the
    # person's checks around it, so the window says how many of the scope's checks stand before it.
    # Mutation: `before` left None for a code outside the scope; this fails.
    rnd = build.round()
    build.take(rnd.id, "TWO-002")
    first = two_branches.first.id
    assert [read_window(world, first, scope="mine", at=code).before
            for code in ("TWO-001", "TWO-002", "TWO-003")] == [0, None, 1]
    assert read_window(world, first, scope="pool", at="TWO-002").before == 1
    assert read_window(world, first, scope="mine").before is None
    # the window is the page that holds the place it would take
    page = read_window(world, first, scope="pool", at="TWO-002", limit=1)
    assert (page.offset, [t.code for t in page.tiles]) == (1, ["TWO-003"])


def test_next_node_names_the_next_checks_place(build, world, two_branches):
    build.round()
    page = read_round_page(world)
    assert (page.next_code, page.next_node_id) == ("TWO-001", two_branches.first.id)


def test_the_next_check_passes_a_place_whose_checks_are_walked(build, world, two_branches):
    rnd = build.round()
    for code in ("TWO-001", "TWO-002", "TWO-003"):
        build.result(rnd.id, code, "pass")
    page = read_round_page(world)
    assert (page.next_code, page.next_node_id) == ("TWO-004", two_branches.second.id)
    assert page.open.node_id == two_branches.second.id


def test_the_next_check_passes_another_holders_checks(build, world, two_branches):
    tester = build.person("tester", "tester")
    rnd = build.round()
    build.assign(rnd.id, tester, node=two_branches.first.id)
    assert read_round_page(world).next_code == "TWO-004"
    assert read_round_page(world, "tester").next_code == "TWO-001"


def test_mine_and_pool_leave_out_a_disabled_place(build, world, two_branches):
    # Mutation: sum `mine` without `place_is_live`; this fails.
    third = build.branch(two_branches.section.id, "الثالث")
    build.check(third.id, "وحيد")  # TWO-007
    rnd = build.round()
    build.take(rnd.id, "TWO-007")
    assert read_round_page(world).mine == 1
    build.node_active(third.id, False)
    page = read_round_page(world)
    (section,) = page.sections
    assert (section.rows[2].mine, section.mine, page.mine) == (0, 0, 0)
    mine = read_window(world, third.id, scope="mine")
    assert (mine.total, mine.tiles) == (0, [])


def test_the_rounds_scope_reads_the_checks_the_round_holds_alone(build, world, two_branches):
    # Under All a read held the checks the round leaves out, so the strip's move to a branch's first
    # check could open one the line does not draw. Mutation: read every active check under `round`; this fails.
    build.round(scope=RoundScopeIn(kind="list", check_codes=["TWO-002", "TWO-003", "TWO-005", "TWO-006"]))
    first = read_window(world, two_branches.second.id, scope="round", offset=0, limit=1)
    assert (first.total, [t.code for t in first.tiles]) == (2, ["TWO-005"])
    last = read_window(world, two_branches.first.id, scope="round", offset=1, limit=1)
    assert [t.code for t in last.tiles] == ["TWO-003"]
    every = read_window(world, two_branches.second.id, scope="all", offset=0, limit=1)
    assert (every.total, every.tiles[0].code) == (3, "TWO-004")


def test_the_rounds_scope_keeps_a_closed_rounds_checks_at_a_place_disabled_since(build, world, two_branches):
    # A closed round holds what its close fixed, so the map listed the place and the line
    # drew its checks, but the round's read answered none and the strip's move did nothing. A running round's disabled
    # place still holds none. Mutation: refuse a place not live under `round` whatever the round; this fails.
    rnd = build.round()
    second = two_branches.second.id
    build.node_active(second, False)
    running = read_window(world, second, scope="round", offset=0, limit=1)
    assert (running.total, running.tiles) == (0, [])
    build.node_active(second, True)
    build.close(rnd.id)
    build.enter(rnd.id)
    build.node_active(second, False)
    held = read_window(world, second, scope="round", offset=0, limit=1)
    assert (held.total, [t.code for t in held.tiles]) == (3, ["TWO-004"])


def test_a_place_page_counts_a_closed_rounds_checks_at_a_place_disabled_since(build, world, map_tree):
    # a closed round counts every place (the glossary's Round progress), as the round's page does;
    # the place's page hid a disabled place for every round. Mutation: in `round_counts_place`, count a closed round's
    # disabled place no more; this test fails.
    rnd = build.round()
    for code in ("SAL-001", "SAL-002", "SAL-003", "SAL-004"):
        build.result(rnd.id, code)
    build.close(rnd.id)
    build.node_active(map_tree.branch.id, False)
    build.enter(rnd.id)
    with world("owner") as ctx:
        page = commands_views.node_page(ctx, map_tree.section.id)
    assert (page.in_round, page.checks_total) == (4, 4)
    assert [(row.id, row.in_scope) for row in page.children] == [(map_tree.branch.id, 2), (map_tree.sub.id, 1)]


def test_the_card_open_on_arrival_is_one_the_map_draws(build, world):
    # with no next check, the first row of the first section was opened, though the round left that
    # section out and the map did not draw it. Mutation: in round_page, list every row as `rows`; this test fails.
    left_out = build.section("خارج", "OUT")
    build.check(left_out.id, "خارج الجولة")
    held = build.section("داخل", "INN")
    build.check(held.id, "في الجولة")  # INN-001
    rnd = build.round(scope=RoundScopeIn(kind="nodes", node_ids=[held.id]))
    build.result(rnd.id, "INN-001", "pass")
    page = read_round_page(world)
    assert (page.next_code, page.open.node_id) == (None, held.id)


def test_the_card_open_on_arrival_under_mine_holds_the_persons_checks(build, world, two_branches):
    # under Mine the next check's place was opened though it held none of the person's. Mutation: in
    # round_page, drop the scope's clause from `rows`; this test fails.
    rnd = build.round()
    build.take(rnd.id, node=two_branches.second.id)
    page = read_round_page(world, scope="mine")
    assert page.next_code == "TWO-001"  # the pool's, free for the owner
    assert (page.open.node_id, [t.code for t in page.open.tiles]) == (
        two_branches.second.id, ["TWO-004", "TWO-005", "TWO-006"])


def test_a_reload_leaves_the_open_cards_tiles_out(build, world, two_branches):
    # a reload after a write read the open card's window again, which the pane ignores. Mutation: in
    # round_page, drop `with_window and`; this test fails.
    build.round()
    page = read_round_page(world, with_window=False)
    assert page.open is None and page.next_code == "TWO-001"
    assert [row.total for row in page.sections[0].rows] == [3, 3]


def test_a_partial_check_is_partial_in_its_window(build, world):
    section = build.section()
    build.check(section.id, "بيع", check_kind="scenario", check_type="scenario",
                steps=tuple(StepIn(action=f"خطوة {i}", expected=f"متوقَّع {i}") for i in range(1, 4)))
    rnd = build.round()
    # step 1 is left before the failed step 2
    build.result(rnd.id, "USR-001", "fail", note="x", steps=[{"step_no": 2, "result": "fail", "severity": "major"}])
    (tile,) = read_window(world, section.id).tiles
    assert (tile.code, tile.result, tile.partial) == ("USR-001", "fail", True)


def test_a_tile_at_a_disabled_place_is_no_ones(build, world, map_tree):
    rnd = build.round()
    build.take(rnd.id)
    build.node_active(map_tree.branch.id, False)
    tiles = read_window(world, map_tree.branch.id).tiles
    assert [(t.in_round, t.mine, t.pool) for t in tiles] == [(False, False, False)] * 2
