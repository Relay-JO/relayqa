"""The check log: each change of a check's activity or languages, who and when; nothing
else writes it. The lines are read as stored: no command shows them, and they are what these tests prove."""
from sqlalchemy import select

from app.infrastructure.sessions import across_projects
from app.workflows import settings as workflows_settings
from app.checks.models import Check, CheckEvent, CheckEventLanguage
from tests.build import person_id
from tests.commands.conftest import refused


def _log(code: str) -> list[tuple]:
    """Return [(kind, is_active, languages, [named ids], done_by)] of the check's lines, in id order."""
    with across_projects() as session:
        lines = session.execute(select(CheckEvent.id, CheckEvent.kind, CheckEvent.is_active, CheckEvent.languages,
                                       CheckEvent.done_by)
                                .join(Check, Check.id == CheckEvent.check_id).where(Check.code == code)
                                .order_by(CheckEvent.id)).all()
        named = session.execute(select(CheckEventLanguage.check_event_id, CheckEventLanguage.product_language_id)
                                .where(CheckEventLanguage.check_event_id.in_([line.id for line in lines]))
                                .order_by(CheckEventLanguage.product_language_id)).all()
    return [(line.kind, line.is_active, line.languages, [n for e, n in named if e == line.id], line.done_by)
            for line in lines]


def _times(code: str) -> list:
    """Return the moments of the check's lines, in id order."""
    with across_projects() as session:
        return list(session.scalars(select(CheckEvent.at).join(Check, Check.id == CheckEvent.check_id)
                                    .where(Check.code == code).order_by(CheckEvent.id)))


def test_each_change_of_a_checks_activity_or_languages_is_a_line_with_who_and_when(build):
    # Mutations: drop the `check_log.record` call in `create_check`, or let `record` write no CheckEventLanguage; this
    # test fails.
    section = build.section()
    build.check(section.id, languages="all")  # USR-001
    language = build.product_language("Deutsch")
    build.check_active("USR-001", False)
    build.check_active("USR-001", True)
    build.edit_check("USR-001", languages="some", product_language_ids=[language])
    dev = person_id("dev")
    assert _log("USR-001") == [("created", True, "all", [], dev), ("deactivated", False, "all", [], dev),
                               ("activated", True, "all", [], dev), ("languages", True, "some", [language], dev)]
    times = _times("USR-001")
    assert times == sorted(times)


def test_a_repeated_deactivation_writes_no_line(build):
    # Mutation: drop `if changed:` in `set_check_active`; the second deactivation writes a line and this test fails.
    build.section(checks=("أول",))  # USR-001
    build.check_active("USR-001", False)
    build.check_active("USR-001", False)
    assert [kind for kind, *_ in _log("USR-001")] == ["created", "deactivated"]


# The next three each have a mutation: a `check_log.record` after `_write_version` in `update_check` (a text edit writes
# a line); `!= before` as `== before` in `_update_languages` (languages set again write a line); a list in place of a set
# in the same comparison (another order writes a line).
def test_an_edit_of_the_text_alone_writes_no_line(build):
    build.section(checks=("أول",))  # USR-001
    build.edit_check("USR-001", element="نص آخر", change_reason="wrong_type")
    assert [kind for kind, *_ in _log("USR-001")] == ["created"]


def test_the_languages_a_check_already_has_write_no_line(build):
    build.section(checks=("أول",))  # USR-001, languages "none"
    build.edit_check("USR-001", languages="none")
    assert [kind for kind, *_ in _log("USR-001")] == ["created"]


def test_the_same_languages_named_in_another_order_write_no_line(build):
    first, second = build.product_language("Deutsch"), build.product_language("Español")
    build.check(build.section().id, languages="some", product_language_ids=[first, second])  # USR-001
    build.edit_check("USR-001", product_language_ids=[second, first])
    assert [kind for kind, *_ in _log("USR-001")] == ["created"]


def test_a_language_a_line_of_the_log_names_is_disabled_not_deleted(build, world):
    # Mutation: in settings_page.in_use_ids, drop the read of CheckEventLanguage; the delete reaches the database,
    # which refuses it with a server error, and this test fails.
    section = build.section()
    named, never = build.product_language("Deutsch"), build.product_language("Español")
    build.check(section.id, languages="some", product_language_ids=[named])  # USR-001
    build.edit_check("USR-001", languages="none")  # no check names it now; the log still does
    with world("owner") as ctx:
        refusal = refused(workflows_settings.delete_product_language, ctx, named)
    assert refusal.code == "PRODUCT_LANGUAGE_IN_USE"
    with world("owner") as ctx:  # the twin: a language no line names
        assert workflows_settings.delete_product_language(ctx, never) is None
