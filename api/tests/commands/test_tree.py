"""The tree's acts, answers and pages: a section's prefix and numbering, places and their order, the prerequisites a place
gives and inherits, the node page and its windows, and the closed tickets of a place."""
import pytest

from app.views import commands as commands_views
from app.infrastructure import permissions
from app.checks import commands as commands_checks
from app.tickets.shapes import ClosedCount
from app.views.shapes import NodeDetail
from app.checks.shapes import NodeCreate, NodeOut, NodeUpdate, PrerequisiteIn, PrerequisiteOut
from tests.commands.conftest import read_counts, read_node_checks, read_round_page, refused
from app.workflows import checks as workflows_checks


def _prerequisites(world, node_id):
    """Return every prerequisite of the node's page, group by group."""
    with world() as ctx:
        return [p for group in commands_views.node_page(ctx, node_id).prerequisites for p in group.prerequisites]


def _groups(world, node_id):
    """Return a node page's prerequisites as [(the place's title, own, [(title, ticked)])]; the project's place is None."""
    with world() as ctx:
        page = commands_views.node_page(ctx, node_id)
    return [(group.place and group.place.title, group.own, [(p.title, p.ticked) for p in group.prerequisites])
            for group in page.prerequisites]


def _open_window(page):
    """Return the place the page opened on and the codes of its first window."""
    return page.open.node_id, [row.code for row in page.open.rows]


# ── the commands: who may, and what they answer ──


def test_editing_a_prerequisite_with_a_person_is_accepted(build, world):
    section = build.section()
    prerequisite = build.prerequisite(section.id, "حساب تجريبي")
    with world("dev") as ctx:
        out = commands_checks.update_prerequisite(ctx, prerequisite, PrerequisiteIn(title=" حساب مدير ",
                                                                                  location="الإعدادات"))
    assert out == PrerequisiteOut(id=prerequisite, title="حساب مدير", location="الإعدادات", reason=None,
                                  is_active=True, ticked=False)
    assert _prerequisites(world, section.id) == [out]


def test_deactivating_a_prerequisite_with_a_person_is_accepted(build, world):
    section = build.section()
    prerequisite = build.prerequisite(section.id)
    with world("owner") as ctx:
        assert commands_checks.set_prerequisite_active(ctx, prerequisite, False) is None
    assert [p.is_active for p in _prerequisites(world, section.id)] == [False]


def test_the_policy_is_asked_with_the_person_before_every_tree_command(build, world, monkeypatch):
    # The prerequisites carry no "changed by" column, so the person reaches the policy and nothing else: this test is
    # what fails when a prerequisite command stops passing it. Mutation: drop `permissions.require` from
    # `checks.commands.update_prerequisite`; this test fails.
    section = build.section()
    prerequisite = build.prerequisite(section.id)
    asked = []
    monkeypatch.setattr(permissions, "require", lambda person, roles, command: asked.append((person.key, command)))
    with world("owner") as ctx:
        branch = commands_checks.create_node(ctx, NodeCreate(parent_id=section.id, title="شاشة"))
        commands_checks.update_node(ctx, branch.id, NodeUpdate(title="شاشة الدخول"))
        workflows_checks.set_node_active(ctx, branch.id, False)
    with world("dev") as ctx:
        commands_checks.add_prerequisite(ctx, section.id, PrerequisiteIn(title="متصفح نظيف"))
        commands_checks.update_prerequisite(ctx, prerequisite, PrerequisiteIn(title="حساب مدير"))
        commands_checks.set_prerequisite_active(ctx, prerequisite, False)
    assert asked == [("owner", "create_node"), ("owner", "update_node"), ("owner", "set_node_active"),
                     ("dev", "add_prerequisite"), ("dev", "update_prerequisite"),
                     ("dev", "set_prerequisite_active")]


def test_creating_a_node_answers_the_node_not_the_page(build, world):
    section = build.section()
    with world("dev") as ctx:
        top = commands_checks.create_node(ctx, NodeCreate(title="الفواتير", code_prefix="inv"))
        branch = commands_checks.create_node(ctx, NodeCreate(parent_id=section.id, title=" شاشة الدخول "))
    assert isinstance(top, NodeOut) and not isinstance(top, NodeDetail)
    assert top.model_dump() == {"id": top.id, "parent_id": None, "title": "الفواتير",
                                "is_active": True, "code_prefix": "INV", "joined": []}
    assert branch.model_dump() == {"id": branch.id, "parent_id": section.id, "title": "شاشة الدخول",
                                   "is_active": True, "code_prefix": "USR", "joined": []}


def test_a_section_and_a_branch_are_told_by_the_parent(build, world):
    section = build.section()
    branch = build.branch(section.id)
    with world() as ctx:
        section_page = commands_views.node_page(ctx, section.id)
        branch_page = commands_views.node_page(ctx, branch.id)
    assert section_page.parent_id is None and branch_page.parent_id == section.id
    assert "node_type" not in section_page.model_dump() and "node_type" not in branch_page.model_dump()


def test_editing_a_node_answers_the_node_after_it(build, world):
    section = build.section()
    with world("owner") as ctx:
        edited = commands_checks.update_node(ctx, section.id, NodeUpdate(title="الحسابات"))
    assert (edited.title, edited.is_active, edited.code_prefix) == ("الحسابات", True, "USR")


def test_deactivating_a_node_answers_the_node_after_it(build, world):
    section = build.section("الحسابات")
    with world("owner") as ctx:
        deactivated = workflows_checks.set_node_active(ctx, section.id, False)
    assert (deactivated.title, deactivated.is_active) == ("الحسابات", False)
    with world() as ctx:
        page = commands_views.node_page(ctx, section.id)
    assert (page.title, page.is_active, page.updated.by) == ("الحسابات", False, "ليث")


def test_adding_a_prerequisite_answers_it_unticked(build, world):
    section = build.section()
    build.round()
    with world("dev") as ctx:
        out = commands_checks.add_prerequisite(ctx, section.id, PrerequisiteIn(title="متصفح نظيف", reason="الذاكرة"))
    assert (out.title, out.reason, out.is_active, out.ticked) == ("متصفح نظيف", "الذاكرة", True, False)
    assert _prerequisites(world, section.id) == [out]


# ── a section's prefix and the numbering ──


def test_a_branch_inherits_its_sections_prefix_and_numbering_continues_across_branches(build, world):
    section = build.section("المستخدمون", "USR")
    first, second = build.branch(section.id, "مستخدمو المحطة"), build.branch(section.id, "حسابات اللوحة")
    deep = build.branch(second.id, "قسم الرتب")
    assert build.check(first.id).code == "USR-001"
    assert build.check(second.id).code == "USR-002"
    assert build.check(deep.id).code == "USR-003"
    assert deep.code_prefix == "USR"
    with world() as ctx:
        crumbs = commands_views.node_page(ctx, deep.id).crumbs
    assert [c.title for c in crumbs] == ["المستخدمون", "حسابات اللوحة", "قسم الرتب"]


def test_a_prefix_is_stored_upper_case(build):
    assert build.section("أ", "abc").code_prefix == "ABC"


@pytest.mark.parametrize(("code", "under_a_section", "title", "prefix"), [
    ("NODE_PREFIX_REQUIRED", False, "بلا بادئة", None),
    ("NODE_PREFIX_INVALID", False, "x", "u1"),
    ("NODE_PREFIX_TAKEN", False, "ب", "USR"),
    ("NODE_PREFIX_ON_CHILD", True, "فرع", "XYZ"),
])
def test_a_prefix_the_rules_refuse_is_refused(build, world, code, under_a_section, title, prefix):
    section = build.section("أ", "USR")
    data = NodeCreate(parent_id=section.id if under_a_section else None, title=title, code_prefix=prefix)
    with world("dev") as ctx:
        assert refused(commands_checks.create_node, ctx, data).code == code


def test_sibling_titles_are_unique_ignoring_capitalisation(build, world):
    section = build.section("Sections", "DOR")
    build.branch(section.id, "Screen")
    with world("dev") as ctx:
        taken = refused(commands_checks.create_node, ctx, NodeCreate(parent_id=section.id, title=" screen "))
    assert taken.code == "NODE_TITLE_TAKEN"


def test_a_branch_takes_its_place_first_last_or_after_a_sibling(build, world):
    section = build.section("باب", "POS")
    a = build.branch(section.id, "أ")
    build.branch(section.id, "ب")
    build.branch(section.id, "ج", position="first")
    build.branch(section.id, "د", position=a.id)
    with world() as ctx:
        page = commands_views.node_page(ctx, section.id)
    assert [child.title for child in page.children] == ["ج", "أ", "د", "ب"]


def test_a_branch_after_a_node_of_another_parent_is_refused(build, world):
    section = build.section("باب", "POS")
    sibling = build.branch(section.id, "ب")
    other = build.section("آخر", "OTH")
    with world("dev") as ctx:
        refusal = refused(commands_checks.create_node, ctx,
                          NodeCreate(parent_id=other.id, title="x", position=sibling.id))
    assert refusal.code == "NODE_AFTER_NOT_SIBLING"


def test_a_sub_branch_takes_no_branch_under_it(build, world):
    section = build.section("باب", "DEP")
    sub = build.branch(build.branch(section.id, "فرع").id, "فرع فرعي")
    with world("dev") as ctx:
        assert refused(commands_checks.create_node, ctx, NodeCreate(parent_id=sub.id, title="رابع")).code == "NODE_TOO_DEEP"


def test_a_branch_takes_a_sub_branch(build):
    section = build.section("باب", "DEQ")
    branch = build.branch(section.id, "فرع")
    assert build.branch(branch.id, "فرع فرعي").parent_id == branch.id


def test_a_deactivated_branch_leaves_its_parents_counts_but_keeps_its_own(build, world):
    section = build.section("باب", "CNT")
    build.branch(section.id, "يبقى", checks=("أ",))
    drop = build.branch(section.id, "يُعطَّل", checks=("ب", "آخر"))
    assert read_counts(world, section.id).total == 3
    build.node_active(drop.id, False)
    assert read_counts(world, section.id).total == 1
    assert read_counts(world, drop.id).total == 2
    build.node_active(drop.id, True)
    assert read_counts(world, section.id).total == 3


# ── the prerequisites a place gives and inherits ──


def test_a_prerequisite_is_ticked_per_round(build, world):
    section = build.section("باب", "PRE")
    prerequisite = build.prerequisite(section.id, "مفتاح مشتعل", location="الإعدادات")
    first = build.round()
    build.tick(first.id, prerequisite)
    assert _groups(world, section.id) == [("باب", True, [("مفتاح مشتعل", True)])]
    build.close(first.id)
    build.round()
    assert _groups(world, section.id) == [("باب", True, [("مفتاح مشتعل", False)])]


def test_a_closed_rounds_prerequisite_is_not_ticked_again(build):
    section = build.section("باب", "PRE")
    prerequisite = build.prerequisite(section.id)
    first = build.round()
    build.tick(first.id, prerequisite)
    build.close(first.id)
    assert refused(build.tick, first.id, prerequisite, False).code == "ROUND_NONE_RUNNING"


def test_a_branch_inherits_its_sections_prerequisites(build, world):
    section = build.section("المبيعات", "INH")
    branch = build.branch(section.id, "الدفع")
    build.prerequisite(section.id, "حساب تجريبي")
    build.prerequisite(branch.id, "بطاقة اختبار")
    assert _groups(world, branch.id) == [("الدفع", True, [("بطاقة اختبار", False)]),
                                         ("المبيعات", False, [("حساب تجريبي", False)])]


@pytest.mark.parametrize(("read", "expected"), [
    ("section", [("المبيعات", True)]),
    ("branch", [("الدفع", True), ("المبيعات", False)]),
    ("sub", [("البطاقة", True), ("الدفع", False), ("المبيعات", False)]),
])
def test_a_sub_branch_inherits_from_its_branch_and_its_section(build, world, read, expected):
    section = build.section("المبيعات", "SUB")
    branch = build.branch(section.id, "الدفع")
    sub = build.branch(branch.id, "البطاقة")
    for node, title in ((section, "أ"), (branch, "ب"), (sub, "ج")):
        build.prerequisite(node.id, title)
    places = {"section": section, "branch": branch, "sub": sub}
    assert [(place, own) for place, own, _ in _groups(world, places[read].id)] == expected


def test_an_inherited_prerequisite_ticked_on_the_section_reads_ticked_on_the_branch(build, world):
    section = build.section("المبيعات", "TCK")
    branch = build.branch(section.id, "الدفع")
    prerequisite = build.prerequisite(section.id, "حساب تجريبي")
    build.tick(build.round().id, prerequisite)
    assert _groups(world, section.id) == [("المبيعات", True, [("حساب تجريبي", True)])]
    assert _groups(world, branch.id) == [("المبيعات", False, [("حساب تجريبي", True)])]


def test_a_section_inherits_nothing(build, world):
    section = build.section("المبيعات", "NON")
    build.prerequisite(build.branch(section.id, "الدفع").id, "بطاقة اختبار")
    assert _groups(world, section.id) == []


def test_the_project_takes_prerequisites_of_its_own(build, world):
    section = build.section("المبيعات", "PRJ")
    with world("dev") as ctx:
        own = commands_checks.add_root_prerequisite(ctx, PrerequisiteIn(title="الخادم التجريبي يعمل", location="staging"))
    build.root_prerequisite("بيانات الاختبار محمّلة")
    assert (own.title, own.is_active, own.ticked) == ("الخادم التجريبي يعمل", True, False)
    build.prerequisite_active(own.id, False)
    with world() as ctx:
        groups = commands_views.library(ctx, section.id, None, True).panel.groups
    assert [(g.place, g.own, [(p.title, p.is_active) for p in g.prerequisites]) for g in groups] == [
        (None, False, [("الخادم التجريبي يعمل", False), ("بيانات الاختبار محمّلة", True)])]


def test_a_places_prerequisite_count_leaves_out_the_projects(build, world):
    build.section("المبيعات", "PRJ")
    build.root_prerequisite("الخادم التجريبي يعمل")
    with world() as ctx:
        marks = {n.title: n.prerequisites for n in commands_views.library(ctx, None, None).nodes}
    assert marks == {"المبيعات": 0}


def test_every_place_inherits_the_projects_prerequisites_last(build, world):
    section = build.section("المبيعات", "INP")
    branch = build.branch(section.id, "الدفع")
    build.root_prerequisite("الخادم يعمل")
    build.prerequisite(section.id, "حساب تجريبي")
    assert _groups(world, branch.id) == [("المبيعات", False, [("حساب تجريبي", False)]),
                                         (None, False, [("الخادم يعمل", False)])]
    assert _groups(world, section.id) == [("المبيعات", True, [("حساب تجريبي", False)]),
                                          (None, False, [("الخادم يعمل", False)])]


def test_the_roots_panel_holds_the_projects_prerequisites_alone(build, world):
    build.section("المبيعات", "INP")
    build.root_prerequisite("الخادم يعمل")
    with world() as ctx:
        root = commands_views.library(ctx, None, None, True).panel
    assert root.node is None and [(g.place, g.own) for g in root.groups] == [(None, True)]


def test_the_maps_mark_counts_the_projects_own_prerequisites(build, world):
    section = build.section("المبيعات", "MRK")
    build.root_prerequisite("الخادم يعمل")
    prerequisite = build.prerequisite(section.id, "حساب")
    build.section("الطلبات", "MRO")
    build.tick(build.round().id, prerequisite)
    marks = {s.title: (s.prerequisites.ticked, s.prerequisites.total) for s in read_round_page(world).sections}
    assert marks == {"المبيعات": (1, 2), "الطلبات": (0, 1)}


@pytest.mark.parametrize(("group", "place", "reaches"), [
    (0, "البطاقة", 1),
    (1, "الدفع", 2),
    (2, "المبيعات", 3),
    (3, None, 4),
])
def test_a_group_says_how_many_checks_it_reaches(build, world, group, place, reaches):
    section = build.section("المبيعات", "RCH")
    branch = build.branch(section.id, "الدفع")
    sub = build.branch(branch.id, "البطاقة")
    other = build.section("الطلبات", "RCO")
    for node in (section, branch, sub, other):
        build.check(node.id)
    build.check_active(build.check(sub.id, "معطل").code, False)
    for node in (section, branch, sub):
        build.prerequisite(node.id, f"لـ{node.title}")
    build.root_prerequisite("للمشروع")
    with world() as ctx:
        groups = commands_views.library(ctx, sub.id, None, True).panel.groups
    assert len(groups) == 4
    assert (groups[group].place and groups[group].place.title, groups[group].reaches) == (place, reaches)


def test_a_projects_prerequisite_is_ticked_once_per_round(build, world):
    section = build.section("المبيعات", "TKP")
    branch = build.branch(section.id, "الدفع")
    prerequisite = build.root_prerequisite("الخادم يعمل")
    build.tick(build.round().id, prerequisite)
    assert _groups(world, section.id) == [(None, False, [("الخادم يعمل", True)])]
    assert _groups(world, branch.id) == [(None, False, [("الخادم يعمل", True)])]


# ── the node page and its windows ──


def test_a_section_page_holds_the_places_below_it_and_their_checks(build, world):
    section = build.section("المبيعات", "PLC")
    branch = build.branch(section.id, "الدفع")
    sub = build.branch(branch.id, "البطاقة")
    for node in (section, branch, sub):
        build.check(node.id)
    build.result(build.round().id, "PLC-003", "pass")
    with world() as ctx:
        page = commands_views.node_page(ctx, section.id)
        leaf = commands_views.node_page(ctx, sub.id)
    assert [(c.title, c.depth) for c in page.children] == [("الدفع", 1), ("البطاقة", 2)]
    assert [row.code for row in read_node_checks(world, section.id)] == ["PLC-001", "PLC-002", "PLC-003"]
    # a place's own counters: the sub-branch's pass is not the branch's, and the section's total is the whole branch
    assert [(c.counts.total, c.counts.tested) for c in page.children] == [(1, 0), (1, 1)]
    assert (page.counts.total, page.counts.tested) == (3, 1)
    assert (leaf.children, [row.code for row in leaf.open.rows]) == ([], ["PLC-003"])


def test_the_node_page_shows_its_tickets(build, world):
    section = build.section()
    screen = build.branch(section.id, "شاشة الدخول")
    other = build.section("الفواتير", "INV")
    build.check(screen.id, "أول")
    build.result(build.round().id, "USR-001", "fail", severity="major")
    build.ticket(kind="enhancement", title="زر أكبر", node=section.id, severity="blocker")
    build.ticket(kind="feature", title="تصدير", node=other.id, severity="major")
    build.act("BUG-001", "close", who="owner", close_reason="cannot_reproduce")
    with world() as ctx:
        section_page = commands_views.node_page(ctx, section.id)
        screen_page = commands_views.node_page(ctx, screen.id)
    # the section shows its own open ticket and its screen's; the closed bug is counted, not sent; the other section's
    # feature shows nowhere here
    assert [(r.code, r.status) for r in section_page.tickets] == [("ENH-001", "new")]
    assert screen_page.tickets == []
    assert section_page.closed_counts == screen_page.closed_counts == [
        ClosedCount(kind="bug", priority="soon", severity="major", n=1)]
    assert {k: (c.open, c.urgent) for k, c in section_page.ticket_counts.items()} == {
        "bug": (0, 0), "enhancement": (1, 1), "feature": (0, 0)}


def test_the_node_pages_open_tickets_say_who_holds_them(build, world):
    section = build.section("المبيعات", "HLD")
    build.check(section.id)
    build.round()
    bug = build.ticket(title="مفتوح", check="HLD-001", steps="1. ادفع")
    with world() as ctx:
        rows = {r.code: r for r in commands_views.node_page(ctx, section.id).tickets}
    # a new bug waits in its pool: the row names whose, and a closed ticket names no one
    assert rows[bug].held_by.pool_of
    build.act(bug, "close", who="owner", close_reason="by_design", resolution="لا إجراء")
    with world() as ctx:
        closed = commands_views.place_closed_tickets(ctx, section.id, "bug", None, None, None).rows
    assert {r.code: r.held_by for r in closed}[bug] is None


def test_next_untested_follows_tree_order(build, world):
    section = build.section("باب", "NXT")
    build.check(build.branch(section.id, "أولى").id)
    build.check(build.branch(section.id, "ثانية").id)
    rnd = build.round()
    with world() as ctx:
        assert commands_views.node_page(ctx, section.id).next_untested_code == "NXT-001"
    build.result(rnd.id, "NXT-001", "pass")
    with world() as ctx:
        page = commands_views.node_page(ctx, section.id)
    assert (page.next_untested_code, page.next_check_code) == ("NXT-002", "NXT-003")


def test_a_sections_page_carries_no_check_but_its_open_window(build, world):
    # The page's answer carries the open place's first window alone; every other place's
    # checks are read by the act that opens it. With no check to test next, the first place with a check opens.
    section = build.section("المبيعات", "WIN")
    first, second = build.branch(section.id, "الدفع"), build.branch(section.id, "الشحن")
    build.checks(first.id, "أ", "ب")
    build.check(second.id)
    with world() as ctx:
        page = commands_views.node_page(ctx, section.id)
    assert "checks" not in page.model_dump()
    assert _open_window(page) == (first.id, ["WIN-001", "WIN-002"])
    assert (page.chips["all"], page.checks_total) == (3, 3)
    assert [(c.title, c.checks) for c in page.children] == [("الدفع", 2), ("الشحن", 1)]
    assert page.own.checks == 0


@pytest.fixture
def three_checks_of_a_branch(build):
    """Return a section and its branch holding three checks, with a round running and the second check failed."""
    section = build.section("المبيعات", "KEP")
    branch = build.branch(section.id, "الدفع")
    build.checks(branch.id, "أ", "ب", "ج")
    build.result(build.round().id, "KEP-002", "fail", severity="major", note="x")
    return section, branch


def _window(world, section, branch, chip="all", scope="all"):
    """Return the window of the branch's checks as the section's page asks for it: the chip, the scope, 200 rows."""
    with world() as ctx:
        return commands_views.place_checks(ctx, section.id, branch.id, chip, scope, 0, 200, None)


def test_a_place_window_keeps_the_chip(world, three_checks_of_a_branch):
    # The window keeps the checks the chip keeps, and says how many there are.
    failed = _window(world, *three_checks_of_a_branch, chip="fail")
    assert ([r.code for r in failed.rows], failed.total) == (["KEP-002"], 1)


def test_a_place_window_keeps_the_scope(world, three_checks_of_a_branch):
    # a check is recorded on once it is taken, so the failed check is the owner's
    mine = _window(world, *three_checks_of_a_branch, scope="mine")
    assert ([r.code for r in mine.rows], mine.total) == (["KEP-002"], 1)
    assert _window(world, *three_checks_of_a_branch, scope="pool").total == 2


def test_a_window_of_a_place_the_project_does_not_hold_is_refused(world, three_checks_of_a_branch):
    section, _branch = three_checks_of_a_branch
    with world() as ctx:
        refusal = refused(commands_views.place_checks, ctx, section.id, section.id + 999, "all", "all", 0, 200, None)
    assert refusal.code == "NODE_NOT_FOUND"


@pytest.fixture
def chip_checks(build):
    """Return a section and its branch of six checks: two passed (one rewritten since), a fail, an unclear, two untested."""
    section = build.section("المبيعات", "CHP")
    branch = build.branch(section.id, "الدفع")
    build.checks(branch.id, "أ", "ب", "ج", "د", "هـ", "و")
    rnd = build.round()
    build.result(rnd.id, "CHP-001", "pass")
    build.result(rnd.id, "CHP-002", "fail", severity="major", note="x")
    build.result(rnd.id, "CHP-003", "unclear", note="أين؟")
    build.result(rnd.id, "CHP-004", "pass")
    build.edit_check("CHP-004", steps=[{"action": "جديد", "expected": "جديد"}], change_reason="screen_changed")
    return section, branch


def test_the_cards_carry_the_facts_the_chips_count(world, chip_checks):
    # The cards' own fields, which the chips' rules read in SQL: a card that said `text_changed` wrong for CHP-004 would
    # fail here, where the chips' cases compare codes alone.
    section, _branch = chip_checks
    cards = [(c.code, c.result, c.text_changed) for c in read_node_checks(world, section.id)]
    assert cards == [("CHP-001", "pass", False), ("CHP-002", "fail", False), ("CHP-003", "unclear", False),
                     ("CHP-004", "pass", True), ("CHP-005", None, False), ("CHP-006", None, False)]


@pytest.mark.parametrize(("chip", "expected"), [
    ("all", ["CHP-001", "CHP-002", "CHP-003", "CHP-004", "CHP-005", "CHP-006"]),
    ("pass", ["CHP-001", "CHP-004"]),
    ("fail", ["CHP-002"]),
    ("note", []),
    ("unclear", ["CHP-003"]),
    ("blocked", []),
    ("untested", ["CHP-005", "CHP-006"]),
    ("retest", []),
    ("changed", ["CHP-004"]),
    ("partial", []),
])
def test_the_chips_count_as_the_cards_do(world, chip_checks, chip, expected):
    # The chips' counts come from one aggregated statement on the server; each equals the cards
    # that show under the chip (`test_the_cards_carry_the_facts_the_chips_count` holds the cards), and the window under
    # it answers those cards. Mutation: CHIP_RULES' `changed` with `<=`; the `changed` case fails.
    section, branch = chip_checks
    with world() as ctx:
        chips = commands_views.node_page(ctx, section.id).chips
    assert chips[chip] == len(expected)
    window = _window(world, section, branch, chip=chip)
    assert [r.code for r in window.rows] == expected


def test_the_page_opens_where_the_person_came_back_from(build, world):
    # Back from a check, its place opens on it, as the round's map opens the card it came from.
    section = build.section("المبيعات", "BAK")
    build.check(build.branch(section.id, "الدفع").id)
    second = build.branch(section.id, "الشحن")
    build.check(second.id)
    with world() as ctx:
        page = commands_views.node_page(ctx, section.id, "BAK-002")
    assert _open_window(page) == (second.id, ["BAK-002"])


def test_the_open_window_keeps_the_persons_scope(build, world):
    # The page's one read sends the person's scope, and the open window keeps it, as the page
    # draws it: under Mine, with none held, no place opens; under Pool, the pool's checks of the first place.
    section = build.section("المبيعات", "SCO")
    branch = build.branch(section.id, "الدفع")
    build.check(branch.id)
    build.round()
    with world() as ctx:
        assert commands_views.node_page(ctx, section.id, None, "mine").open is None
        pool = commands_views.node_page(ctx, section.id, None, "pool")
    assert _open_window(pool) == (branch.id, ["SCO-001"])


def test_under_mine_the_page_opens_a_place_that_holds_one_of_the_persons(build, world):
    # The next check to test may sit in the pool, in a place that holds none of the
    # person's; under Mine that place is not drawn, so the page opens the first place that holds one of theirs.
    section = build.section("المبيعات", "MIN")
    first, second = build.branch(section.id, "الدفع"), build.branch(section.id, "الشحن")
    build.check(first.id)
    build.check(second.id)
    build.take(build.round().id, "MIN-002")
    with world() as ctx:
        page = commands_views.node_page(ctx, section.id, None, "mine")
    assert page.next_untested_code == "MIN-001"
    assert _open_window(page) == (second.id, ["MIN-002"])


# ── the closed tickets of a place ──


def test_a_places_closed_tickets_come_newest_closed_first_a_page_at_a_time(build, world, monkeypatch):
    # The page's read holds no closed ticket; a read of its own sends them, of one kind, from the node
    # and the places under it, newest closed first. Mutation: `moment.desc()` becomes `moment.asc()` in
    # tickets/tickets._closed_page; the first assert fails.
    section = build.section()
    screen = build.branch(section.id, "شاشة الدخول")
    other = build.section("الفواتير", "INV")
    first = build.ticket(title="أول", node=section.id)
    second = build.ticket(title="ثان", node=screen.id)
    third = build.ticket(title="ثالث", node=section.id, severity="minor")
    elsewhere = build.ticket(title="هناك", node=other.id)
    for code in (first, second, third, elsewhere):
        build.act(code, "close", who="owner", close_reason="fixed")

    def closed(before=None):
        with world() as ctx:
            return commands_views.place_closed_tickets(ctx, section.id, "bug", None, None, before)

    everything = closed()
    assert ([r.code for r in everything.rows], everything.next_before_id) == ([third, second, first], None)
    monkeypatch.setattr("app.tickets.tickets.CLOSED_PAGE_SIZE", 2)
    page = closed()
    assert ([r.code for r in page.rows], page.next_before_id is not None) == ([third, second], True)
    last = closed(page.next_before_id)
    assert ([r.code for r in last.rows], last.next_before_id) == ([first], None)


@pytest.mark.parametrize(("kind", "priority", "severity", "expected"), [
    ("bug", None, "minor", ("minor",)),
    ("bug", None, "major", ("major",)),
    ("enhancement", None, None, ("change",)),
    ("bug", "later", None, ("minor",)),
    ("bug", "urgent", None, ()),
])
def test_a_places_closed_tickets_are_narrowed_by_kind_priority_and_severity(build, world, kind, priority, severity,
                                                                            expected):
    section = build.section()
    codes = {"major": build.ticket(title="كبير", node=section.id),
             "minor": build.ticket(title="صغير", node=section.id, severity="minor"),
             "change": build.ticket(kind="enhancement", title="تعديل", node=section.id)}
    build.act(codes["major"], "close", who="owner", close_reason="fixed")
    build.act(codes["minor"], "close", who="owner", close_reason="fixed")
    build.act(codes["change"], "close", who="owner", close_reason="done")
    with world() as ctx:
        rows = commands_views.place_closed_tickets(ctx, section.id, kind, priority, severity, None).rows
    assert [r.code for r in rows] == [codes[name] for name in expected]


def test_the_node_pages_closed_counts_group_by_kind_priority_and_severity(build, world):
    # The page's read holds no closed ticket, only their counts, and its open list holds the open ones.
    section = build.section()
    screen = build.branch(section.id, "شاشة الدخول")
    other = build.section("الفواتير", "INV")
    first = build.ticket(title="أول", node=section.id)
    second = build.ticket(title="ثان", node=screen.id)
    third = build.ticket(title="ثالث", node=section.id, severity="minor")
    elsewhere = build.ticket(title="هناك", node=other.id)
    change = build.ticket(kind="enhancement", title="تعديل", node=section.id)
    still_open = build.ticket(title="مفتوح", node=section.id)
    for code in (first, second, third, elsewhere):
        build.act(code, "close", who="owner", close_reason="fixed")
    build.act(change, "close", who="owner", close_reason="done")
    with world() as ctx:
        page = commands_views.node_page(ctx, section.id)
    assert [r.code for r in page.tickets] == [still_open]
    assert page.closed_counts == [ClosedCount(kind="bug", priority="later", severity="minor", n=1),
                                  ClosedCount(kind="bug", priority="soon", severity="major", n=2),
                                  ClosedCount(kind="enhancement", priority="soon", severity="major", n=1)]


def test_an_open_child_names_its_closed_parent(build, world):
    section = build.section()
    parent = build.ticket(title="Parent", node=section.id, steps="1. Open the screen")
    child = build.ticket(title="Child", node=section.id, steps="1. Open the screen", parent_code=parent)
    build.act(parent, "close", who="owner", close_reason="fixed")
    with world() as ctx:
        page = commands_views.node_page(ctx, section.id)
    assert [(r.code, r.depth, r.parent_code) for r in page.tickets] == [(child, 0, parent)]


def test_a_places_closed_tickets_keep_their_close_order(build, world):
    # Mutation: in `tickets.node_closed_tickets`, answer `list(rows.values())` for `[rows[ticket.id] for ticket in
    # shown]`; the row builder's parent-first order comes back and this fails.
    section = build.section()
    parent = build.ticket(title="Parent", node=section.id, steps="1. Open the screen")
    child = build.ticket(title="Child", node=section.id, steps="1. Open the screen", parent_code=parent)
    build.act(parent, "close", who="owner", close_reason="fixed")
    build.act(child, "close", who="owner", close_reason="fixed")
    with world() as ctx:
        closed = commands_views.place_closed_tickets(ctx, section.id, "bug", None, None, None)
    # The row builder's usual parent-first ordering must not override the closed page's chronological order.
    assert [r.code for r in closed.rows] == [child, parent]
