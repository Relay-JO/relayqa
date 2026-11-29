"""The project's product languages, called in-process: no HTTP between the test and the command.

A check's languages, and what a language added later does to them, are read through the check's page and the settings.
"""
import pytest

from app.projects.world import in_project, project_snapshot
from app.infrastructure.db import new_session
from app.projects.shapes import ProductLanguageIn, ProductLanguageMove
from app.views.shapes import ProductLanguageOut
from app.checks.shapes import CheckUpdate
from app.transfer import transfer
from tests.build import proven
from tests.commands.conftest import read_check, refused
from app.views import commands as commands_views
from app.workflows import checks as workflows_checks
from app.workflows import settings as workflows_settings


def _listed(world, who="owner"):
    """Return the project's product languages as the person reads them in the settings."""
    with world(who) as ctx:
        return commands_views.project_settings(ctx).product_languages


def _names(listed):
    """Return the names of the product languages, in order."""
    return [p.name for p in listed]


def _counts(world):
    """Return how many active checks are checked in each language, by name."""
    return {p.name: p.check_count for p in _listed(world)}


def _add(world, name):
    """Add a product language as the owner through the command, and answer what the command answers."""
    with world("owner") as ctx:
        return workflows_settings.add_product_language(ctx, ProductLanguageIn(name=name))


# What a product-language write a tester and a developer may not send leaves behind (the permission table proves the
# refusal of each, `pure/test_permissions.py`).
_WRITES = {
    "add": lambda ctx, arabic: workflows_settings.add_product_language(ctx, ProductLanguageIn(name="Français")),
    "rename": lambda ctx, arabic: workflows_settings.rename_product_language(ctx, arabic, ProductLanguageIn(name="x")),
    "move": lambda ctx, arabic: workflows_settings.move_product_language(ctx, arabic, ProductLanguageMove(before_id=None)),
    "deactivate": lambda ctx, arabic: workflows_settings.set_product_language_active(ctx, arabic, False),
    "delete": lambda ctx, arabic: workflows_settings.delete_product_language(ctx, arabic),
}


@pytest.mark.parametrize("write", _WRITES.values(), ids=_WRITES)
def test_a_refused_product_language_write_changes_nothing(world, build, write):
    build.person("tester", "tester")
    arabic = build.product_language("العربية")
    build.product_language("English")
    before = _listed(world)
    codes = []
    for who in ("tester", "dev"):
        with world(who) as ctx:
            codes.append(refused(write, ctx, arabic).code)
    assert (codes, _listed(world)) == (["PERMISSION_DENIED"] * 2, before)


@pytest.mark.parametrize("who", ["owner", "tester", "dev"])
def test_every_member_reads_the_product_languages(world, build, who):
    build.person("tester", "tester")
    build.product_language("العربية")
    assert _names(_listed(world, who)) == ["العربية"]


def test_an_owner_adds_a_product_language(world):
    added = _add(world, "العربية")
    assert added == ProductLanguageOut(id=added.id, name="العربية", is_active=True, in_use=False, check_count=0)
    assert _listed(world) == [added]


def test_an_owner_renames_a_product_language(world, build):
    arabic = build.product_language("العربية")
    with world("owner") as ctx:
        renamed = workflows_settings.rename_product_language(ctx, arabic, ProductLanguageIn(name="العربية الفصحى"))
    assert renamed == ProductLanguageOut(id=arabic, name="العربية الفصحى", is_active=True, in_use=False, check_count=0)
    assert _listed(world) == [renamed]


def test_an_owner_moves_a_product_language_before_another_or_last(world, build):
    arabic, _english, french = (build.product_language(name) for name in ("العربية", "English", "Français"))
    with world("owner") as ctx:
        before = workflows_settings.move_product_language(ctx, french, ProductLanguageMove(before_id=arabic))
        assert _names(before) == ["Français", "العربية", "English"]
        assert commands_views.project_settings(ctx).product_languages == before
        last = workflows_settings.move_product_language(ctx, french, ProductLanguageMove(before_id=None))
    assert _names(last) == ["العربية", "English", "Français"]
    assert _listed(world) == last


def test_a_move_before_an_unknown_language_is_refused(world, build):
    french = build.product_language("Français")
    with world("owner") as ctx:
        refusal = refused(workflows_settings.move_product_language, ctx, french,
                          ProductLanguageMove(before_id=french + 999))
    assert refusal.code == "PRODUCT_LANGUAGE_NOT_FOUND"


def test_a_disabled_product_language_stays_in_the_list(world, build):
    arabic = build.product_language("العربية")
    with world("owner") as ctx:
        disabled = workflows_settings.set_product_language_active(ctx, arabic, False)
    assert disabled.is_active is False
    assert _listed(world) == [disabled]
    with world("owner") as ctx:
        enabled = workflows_settings.set_product_language_active(ctx, arabic, True)
    assert enabled.is_active is True
    assert _listed(world) == [enabled]


def test_a_deleted_product_language_is_not_found(world, build):
    arabic, english = build.product_language("العربية"), build.product_language("English")
    with world("owner") as ctx:
        assert workflows_settings.delete_product_language(ctx, arabic) is None
        gone = refused(workflows_settings.rename_product_language, ctx, arabic, ProductLanguageIn(name="x"))
    assert (gone.code, gone.params) == ("PRODUCT_LANGUAGE_NOT_FOUND", {"product_language_id": arabic})
    assert [p.id for p in _listed(world)] == [english]


# ── the name: trimmed, required, and unique in any letter case ──


def test_a_product_language_name_is_trimmed(world):
    assert _add(world, "  English \n").name == "English"


@pytest.mark.parametrize("blank", ["", "   ", "\t\n"])
def test_a_blank_name_is_refused_when_a_language_is_added(world, blank):
    with world("owner") as ctx:
        refusal = refused(workflows_settings.add_product_language, ctx, ProductLanguageIn(name=blank))
    assert refusal.code == "PRODUCT_LANGUAGE_NAME_REQUIRED"
    assert _listed(world) == []


@pytest.mark.parametrize("blank", ["", "   ", "\t\n"])
def test_a_blank_name_is_refused_when_a_language_is_renamed(world, build, blank):
    english = build.product_language("English")
    with world("owner") as ctx:
        refusal = refused(workflows_settings.rename_product_language, ctx, english, ProductLanguageIn(name=blank))
    assert refusal.code == "PRODUCT_LANGUAGE_NAME_REQUIRED"
    assert _names(_listed(world)) == ["English"]


@pytest.mark.parametrize("same", ["english", "ENGLISH", " English "])
def test_a_name_another_language_has_is_refused_in_any_case_when_a_language_is_added(world, build, same):
    build.product_language("English")
    with world("owner") as ctx:
        taken = refused(workflows_settings.add_product_language, ctx, ProductLanguageIn(name=same))
    assert (taken.code, taken.params) == ("PRODUCT_LANGUAGE_NAME_TAKEN", {"name": same.strip()})
    assert _names(_listed(world)) == ["English"]


def test_a_name_another_language_has_is_refused_in_any_case_when_a_language_is_renamed(world, build):
    build.product_language("English")
    french = build.product_language("Français")
    with world("owner") as ctx:
        taken = refused(workflows_settings.rename_product_language, ctx, french, ProductLanguageIn(name="eNgLiSh"))
    assert taken.code == "PRODUCT_LANGUAGE_NAME_TAKEN"
    assert _names(_listed(world)) == ["English", "Français"]


def test_a_language_keeps_its_own_name_whatever_its_case(world, build):
    english = build.product_language("English")
    with world("owner") as ctx:
        renamed = workflows_settings.rename_product_language(ctx, english, ProductLanguageIn(name="ENGLISH"))
    assert renamed.name == "ENGLISH"


# ── what a check names, and what a language added later does to it ──


def test_a_language_a_check_names_is_disabled_not_deleted(world, build):
    arabic, english = build.product_language("العربية"), build.product_language("English")
    section = build.section()
    build.check(section.id, languages="some", product_language_ids=[arabic])
    build.check(section.id, "ثان", languages="all")  # "all" names no language, so it keeps none from being deleted
    with world("owner") as ctx:
        refusal = refused(workflows_settings.delete_product_language, ctx, arabic)
        workflows_settings.delete_product_language(ctx, english)  # the twin: a language no check names is deleted
    assert refusal.code == "PRODUCT_LANGUAGE_IN_USE"
    assert [(p.name, p.in_use) for p in _listed(world)] == [("العربية", True)]


def test_a_language_a_result_names_outside_its_round_is_kept(build):
    build.section(checks=("A check",))
    rnd = build.round()
    build.result(rnd.id, "USR-001", "pass")
    language_id = build.product_language("Legacy")
    with project_snapshot(build.slug) as session:
        archive, _paths = transfer.export_project(session, build.slug)
    # A round older than the rule could keep a result in a language its round did not take.
    (result,) = archive["tables"]["results"]
    result["product_language_id"] = language_id
    with new_session() as session, session.begin():
        transfer.import_project(session, archive, lambda _name: b"", "imported")

    with in_project("imported", proven("owner")) as ctx:
        (language,) = commands_views.project_settings(ctx).product_languages
        assert not language.in_use
        refusal = refused(workflows_settings.delete_product_language, ctx, language.id)
        assert refusal.code == "PRODUCT_LANGUAGE_IN_USE"
        assert commands_views.project_settings(ctx).product_languages == [language]


def test_the_settings_count_a_check_in_each_language_it_takes(world, build):
    arabic, _english, french = (build.product_language(name) for name in ("العربية", "English", "Français"))
    section = build.section()
    build.check(section.id, "كل اللغات", languages="all")
    build.check(section.id, "عربي فقط", languages="some", product_language_ids=[arabic])
    build.check(section.id, "اثنتان", languages="some", product_language_ids=[french, arabic])
    build.product_language_active(french, False)
    # "all" counts once for every active language and for none disabled; "some" counts in each language it names
    assert _counts(world) == {"العربية": 3, "English": 1, "Français": 1}


def test_a_disabled_check_counts_in_no_language(world, build):
    build.product_language("العربية")
    section = build.section()
    build.check(section.id, "كل اللغات", languages="all")
    code = build.check(section.id, "معطّل", languages="all").code
    assert _counts(world) == {"العربية": 2}
    build.check_active(code, False)
    assert _counts(world) == {"العربية": 1}


def test_a_check_with_all_languages_takes_a_new_language_with_it(world, build):
    build.product_language("العربية")
    code = build.check(build.section().id, languages="all").code
    page = read_check(world, code)
    assert (page.languages, page.product_language_ids) == ("all", [])
    _add(world, "English")
    # "all" is a rule, not a list: the language added later is in it, and no row names a language for the check
    assert [(p.name, p.in_use, p.check_count) for p in _listed(world)] == [("العربية", False, 1), ("English", False, 1)]
    assert read_check(world, code).product_language_ids == []


def test_a_check_with_some_languages_lists_them_in_the_languages_order_without_duplicates(world, build):
    arabic, english = build.product_language("العربية"), build.product_language("English")
    code = build.check(build.section().id, languages="some", product_language_ids=[english, arabic, english]).code
    page = read_check(world, code)
    assert page.languages == "some"
    assert page.product_language_ids == [arabic, english]


def test_a_language_added_later_does_not_join_a_check_with_some_languages(world, build):
    arabic, english = build.product_language("العربية"), build.product_language("English")
    code = build.check(build.section().id, languages="some", product_language_ids=[english, arabic]).code
    _add(world, "Français")
    assert read_check(world, code).product_language_ids == [arabic, english]
    assert _counts(world) == {"العربية": 1, "English": 1, "Français": 0}


def test_a_check_changes_the_languages_it_names(world, build):
    arabic, english = build.product_language("العربية"), build.product_language("English")
    french = build.product_language("Français")
    code = build.check(build.section().id, languages="some", product_language_ids=[arabic, english]).code
    build.edit_check(code, product_language_ids=[french, arabic])
    assert read_check(world, code).product_language_ids == [arabic, french]


def test_a_check_back_to_all_languages_names_none(world, build):
    arabic = build.product_language("العربية")
    code = build.check(build.section().id, languages="some", product_language_ids=[arabic]).code
    build.edit_check(code, languages="all")
    page = read_check(world, code)
    assert (page.languages, page.product_language_ids) == ("all", [])  # the list is gone, so no stale list is read


def test_a_language_a_check_once_named_stays_in_use(world, build):
    arabic, english = build.product_language("العربية"), build.product_language("English")
    french = build.product_language("Français")
    code = build.check(build.section().id, languages="some", product_language_ids=[english, arabic]).code
    build.edit_check(code, product_language_ids=[french, arabic])
    build.edit_check(code, languages="all")
    # the check names none now, but its log names each one it once named
    assert [p.in_use for p in _listed(world)] == [True, True, True]


@pytest.mark.parametrize("asks", [
    pytest.param(lambda arabic, english: ([], "CHECK_LANGUAGES_EMPTY", {}), id="none"),
    pytest.param(lambda arabic, english: ([english], "PRODUCT_LANGUAGE_INACTIVE", {"name": "English"}), id="disabled"),
    pytest.param(lambda arabic, english: ([arabic + 999], "PRODUCT_LANGUAGE_NOT_FOUND",
                                          {"product_language_id": arabic + 999}), id="unknown"),
])
def test_a_check_of_some_languages_names_active_languages_of_the_project(build, asks):
    arabic, english = build.product_language("العربية"), build.product_language("English")
    build.product_language_active(english, False)
    named, code, params = asks(arabic, english)
    refusal = refused(build.check, build.section().id, languages="some", product_language_ids=named)
    assert (refusal.code, refusal.params) == (code, params)


@pytest.mark.parametrize("asks", [
    pytest.param(lambda arabic, english: ([], "CHECK_LANGUAGES_EMPTY"), id="none"),
    pytest.param(lambda arabic, english: ([english], "PRODUCT_LANGUAGE_INACTIVE"), id="disabled"),
])
def test_a_refused_change_of_a_checks_languages_leaves_its_list_as_it_was(world, build, asks):
    arabic, english = build.product_language("العربية"), build.product_language("English")
    check = build.check(build.section().id, languages="some", product_language_ids=[arabic]).code
    build.product_language_active(english, False)
    named, code = asks(arabic, english)
    with world("owner") as ctx:
        refusal = refused(workflows_checks.update_check, ctx, check, CheckUpdate(product_language_ids=named))
    assert refusal.code == code
    assert read_check(world, check).product_language_ids == [arabic]


def test_changing_a_checks_languages_writes_no_new_version(world, build):
    arabic, english = build.product_language("العربية"), build.product_language("English")
    code = build.check(build.section().id).code
    build.edit_check(code, languages="some", product_language_ids=[english])
    build.edit_check(code, product_language_ids=[arabic, english])
    page = read_check(world, code)
    assert page.product_language_ids == [arabic, english]
    assert [v.version for v in page.versions] == [1]  # no new version, and no reason was asked


def test_changing_a_checks_wording_writes_a_new_version_and_keeps_its_languages(world, build):
    arabic = build.product_language("العربية")
    code = build.check(build.section().id, languages="some", product_language_ids=[arabic]).code
    edited = build.edit_check(code, element="كلمة السر", change_reason="wording")
    assert edited.current_version == 2
    assert read_check(world, code).product_language_ids == [arabic]
