"""A project with every kind of data, built through `build`, for the tests that move or copy a whole project."""
from datetime import date
from pathlib import Path
from types import SimpleNamespace

from app import cli
from app.rounds.shapes import RoundScopeIn
from app.checks.shapes import StepIn
from tests.build import Build, new_project


def build_rich_project(slug: str, name: str) -> SimpleNamespace:
    """Create the project and return its `Build` with the facts a test asserts on.

    It holds a tree of depth 3, a field check edited once (two versions), a scenario of two steps, a closed round over
    two picked checks and a running one over a branch, named, with a build, a release and an environment, a failed
    result whose two bad steps join one ticket, a child ticket, a ticket closed as a duplicate of a LATER one, a bug
    that names the release it was found in, a comment and a result each with an attachment, a check linked to a
    ticket, two environments, the second disabled, two releases, the first with a target date, and three product
    languages, the third disabled, the linked check checked in the first two, and a result of the second round in the
    first.
    """
    new_project(slug, name)
    build = Build(slug)
    section = build.section("المستخدمون", "USR")
    screen = build.branch(section.id, "شاشة الدخول")
    sub_branch = build.branch(screen.id, "قسم كلمة المرور")
    prerequisite = build.prerequisite(section.id, "حساب تجريبي")
    build.check(sub_branch.id, element="كلمة المرور", languages="all")
    build.edit_check("USR-001", steps=[StepIn(action="اكتب 3 أحرف والصق نصاً", expected="رسالة رفض")],
                     change_reason="wrong_steps")
    build.check(sub_branch.id, "بيع كامل", check_kind="scenario",
                steps=[StepIn(action="افتح السلة", expected="تظهر السلة"),
                       StepIn(action="ادفع", expected="يظهر الإيصال")])

    chrome = build.environment("Chrome")
    firefox = build.environment("Firefox")
    build.environment_active(firefox, False)
    release = build.release("2.4", target_date=date(2026, 12, 1))
    named_release = build.release("2.5")

    first = build.round(note="الجولة الأولى", build="1.0", environments=[chrome],
                        scope=RoundScopeIn(kind="list", check_codes=["USR-001", "USR-002"]))
    build.tick(first.id, prerequisite)
    build.result(first.id, "USR-001", "pass")
    build.result(first.id, "USR-002", "fail", severity="major", note="فشل الدفع",
                 steps=[{"step_no": 1, "result": "fail", "note": "السلة فارغة", "severity": "major"},
                        {"step_no": 2, "result": "fail", "note": "الزر لا يعمل", "with_step": 1}])
    build.close(first.id)

    # A ticket closed as a duplicate of one created after it: the id it points to is larger than its own.
    early = build.ticket(title="نسخة مبكرة", node=sub_branch.id)
    original = build.ticket(title="الأصل", node=sub_branch.id, found_in_release_id=named_release)
    build.act(early, "close", who="owner", close_reason="duplicate", duplicate_of=original)
    child = build.ticket(title="فرع", parent_code="BUG-001", check="USR-002")
    linked = build.check(sub_branch.id, "مرتبط", action="أ", expected="ب", related_ticket_code=original)

    arabic = build.product_language("العربية")
    english = build.product_language("English")
    german = build.product_language("Deutsch")
    build.product_language_active(german, False)
    build.edit_check(linked.code, languages="some", product_language_ids=[english, arabic])

    second = build.round(note="الجولة الثانية", name="قبل العرض", build="2.4.1", release=release,
                         environments=[chrome], scope=RoundScopeIn(kind="nodes", node_ids=[sub_branch.id]))
    shot = build.attachment("shot.png")
    build.result(second.id, "USR-001", "pass", attachment_ids=[shot], product_language_id=arabic)
    build.act("BUG-001", "comment", body="تعليق مع صورة", attachment_ids=[shot])
    return SimpleNamespace(build=build, section=section, screen=screen, sub_branch=sub_branch, early=early,
                           original=original, child=child, linked=linked.code, attachment=shot)


def export_file(tmp_path: Path, slug: str = "alpha") -> Path:
    """Export a project through the command and return the zip's path."""
    out = tmp_path / f"{slug}.zip"
    assert cli.main(["export", slug, str(out)]) == 0
    return out


def import_file(zip_path: Path, slug: str) -> int:
    """Import a zip through the command and return its exit code."""
    return cli.main(["import", str(zip_path), "--slug", slug])
