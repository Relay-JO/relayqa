"""The library: the tree, a place's checks, the coverage and a check's text, in one read."""
from app.views import commands as commands_views
from app.checks.shapes import StepIn

# The two steps of a scenario check.
SCENARIO_STEPS = (StepIn(action="افتح", expected="تفتح"), StepIn(action="أغلق", expected="تُغلق"))


def _library(world, place=None, check=None, panel=False):
    """Return the library as the owner reads it, with the place and the check chosen and the panel when asked for."""
    with world() as ctx:
        return commands_views.library(ctx, place, check, panel)


def test_the_library_holds_the_tree_in_order_with_counts(build, world):
    section = build.section("المستخدمون", "USR")
    branch = build.branch(section.id, "الدخول", checks=("كلمة المرور", "البريد"))
    build.branch(branch.id, "كلمة المرور")
    build.section("الطلبات", "ORD")
    build.prerequisite(section.id, "حساب جاهز")
    library = _library(world)
    assert [(n.title, n.depth, n.checks, n.prerequisites, n.code_prefix) for n in library.nodes] == [
        ("المستخدمون", 0, 0, 1, "USR"), ("الدخول", 1, 2, 0, None), ("كلمة المرور", 2, 0, 0, None),
        ("الطلبات", 0, 0, 0, "ORD")]
    assert library.nodes[1].parent_id == section.id


def test_a_place_lists_its_direct_checks_with_their_type_and_steps(build, world):
    section = build.section("المستخدمون", "USR")
    branch = build.branch(section.id, "الدخول")
    below = build.branch(branch.id, "تحت")
    first = build.check(branch.id)
    second = build.check(branch.id, "سيناريو", check_kind="scenario", check_type="scenario", steps=SCENARIO_STEPS)
    build.check(below.id, "في الفرع الفرعي")
    library = _library(world, branch.id)
    assert [(c.code, c.check_type, c.check_kind, c.steps) for c in library.checks] == [
        (first.code, "boundary", "field", 1), (second.code, "scenario", "scenario", 2)]
    assert library.place == branch.id
    assert library.check.code == first.code  # the place's first, when none is asked for
    assert _library(world, branch.id, second.code).check.code == second.code


def test_the_coverage_counts_each_places_checks_by_type(build, world):
    section = build.section("المستخدمون", "USR")
    branch = build.branch(section.id, "الدخول", checks=("كلمة المرور", "آخر"))
    build.check(branch.id, "سيناريو", check_kind="scenario", check_type="scenario", steps=SCENARIO_STEPS)
    off = build.check(section.id, "معطل")
    build.check_active(off.code, False)
    assert _library(world).coverage == {branch.id: {"boundary": 2, "scenario": 1}}


def test_a_check_line_marks_a_question_an_edit_a_never_checked_and_a_disabled(build, world):
    section = build.section("المستخدمون", "USR")
    branch = build.branch(section.id, "الدخول")
    asked, edited, fresh, off = (build.check(branch.id, element) for element in ("سؤال", "معدّل", "جديد", "معطّل"))
    rnd = build.round()
    build.result(rnd.id, asked.code, "unclear", note="ماذا يعني؟")
    build.result(rnd.id, edited.code, "pass")
    build.result(rnd.id, off.code, "pass")
    build.check_active(off.code, False)
    build.edit_check(edited.code, element="معدّل جداً", change_reason="wrong_steps")
    marks = {c.code: c.marks for c in _library(world, branch.id).checks}
    assert marks[asked.code] == ["question"]
    assert marks[edited.code] == ["edited"]
    assert marks[fresh.code] == ["never"]
    assert marks[off.code] == ["disabled"]


def test_a_rewrite_takes_the_question_mark_off_a_check_line(build, world):
    # The mark and the "unclear" queue read one rule. Mutation: in `counted.unclear_waiting`, drop the check's current
    # text from the condition; this test and `test_a_rewrite_settles_an_unclear_check` fail.
    section = build.section("المستخدمون", "USR")
    branch = build.branch(section.id, "الدخول")
    asked = build.check(branch.id, "سؤال")
    rnd = build.round()
    build.result(rnd.id, asked.code, "unclear", note="ماذا يعني؟")
    assert [c.marks for c in _library(world, branch.id).checks] == [["question"]]
    build.edit_check(asked.code, element="سؤال أوضح", change_reason="unclear")
    assert [c.marks for c in _library(world, branch.id).checks] == [["edited"]]


def test_the_root_has_no_checks(build, world):
    build.section("المستخدمون", "USR", checks=("كلمة المرور",))
    library = _library(world)
    assert library.place is None and library.checks == [] and library.check is None


def test_the_library_peeks_the_next_code_of_the_places_section(build, world):
    section = build.section("المستخدمون", "USR")
    branch = build.branch(section.id, "الدخول")
    assert _library(world).next_code is None  # the root takes no check
    first = _library(world, branch.id).next_code
    assert first == "USR-001" and _library(world, branch.id).next_code == first  # peeked, not taken
    build.check(branch.id)
    assert _library(world, branch.id).next_code == "USR-002"
    assert _library(world, section.id).next_code == "USR-002"  # a branch shares its section's counter


def test_the_library_opens_a_places_panel_with_its_own_and_inherited(build, world):
    section = build.section("المستخدمون", "USR")
    branch = build.branch(section.id, "الدخول", description="شاشة الدخول", checks=("كلمة المرور",))
    build.branch(branch.id, "كلمة المرور", checks=("البريد",))
    build.prerequisite(section.id, "حساب جاهز")
    build.prerequisite(branch.id, "بريد مفعّل")
    build.root_prerequisite("الخادم يعمل")
    assert _library(world, branch.id).panel is None  # read only when asked for
    library = _library(world, branch.id, panel=True)
    panel = library.panel
    assert (panel.node.id, panel.description, panel.checks, panel.branches) == (branch.id, "شاشة الدخول", 2, 1)
    assert [c.title for c in panel.crumbs] == ["المستخدمون", "الدخول"]
    assert [(g.place and g.place.title, g.own, g.reaches) for g in panel.groups] == [
        ("الدخول", True, 2), ("المستخدمون", False, 2), (None, False, 2)]
    assert library.root_prerequisites == 1
    root = _library(world, panel=True).panel
    assert (root.node, root.checks, root.branches) == (None, 2, 1)
