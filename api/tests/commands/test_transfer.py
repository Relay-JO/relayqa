"""Export and import of one project: the file is a contract, and a file one export wrote is read by any later import."""
import copy
import json
import zipfile
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import and_, event, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.infrastructure import config
from app.infrastructure.sessions import across_projects
from app.projects.world import in_project, project_snapshot
from app.projects import commands as commands_projects
from app.views import commands as commands_views
from app.reports import commands as commands_reports
from app.rounds import commands as commands_rounds
from app.tickets import commands as commands_tickets
from app.infrastructure.db import new_session
from app.infrastructure.errors import DomainError
from app.infrastructure.models import Attachment
from app.rounds.models import CheckState, Result, Round
from app.checks.models import Check, DraftBatch, DraftCheck, Node
from app.projects.models import ProductLanguage, Project
from app.tickets.shapes import FixerDoesNotJudge
from app.releases.shapes import ReleaseIn
from app.infrastructure import counters
from app.transfer import transfer
from tests.build import AGENT_KEY, PNG, Build, person_id, proven
from tests.commands.conftest import refused
from tests.rich_project import export_file, import_file
from app.workflows import releases as workflows_releases


def _file_data(zip_path) -> dict:
    """Return the dictionary an export wrote in its zip's project.json."""
    with zipfile.ZipFile(zip_path) as archive:
        return json.loads(archive.read("project.json"))


def _slugs() -> list[str]:
    """Return the slugs of every project in the tool, members or not, as the session that sees them all reads them."""
    with across_projects() as session:
        return sorted(session.scalars(select(Project.slug)))


def _normalize(value):
    """Remove what is expected to differ between a project and its import: internal numbers, urls and the slug."""
    if isinstance(value, dict):
        return {k: _normalize(v) for k, v in value.items()
                if not (k in ("id", "url", "slug") or k.endswith(("_id", "_ids")))}
    if isinstance(value, list):
        return [_normalize(v) for v in value]
    return value


def _codes(slug: str, prefix: str, read) -> list[str]:
    """Return PREFIX-001, PREFIX-002… for as long as `read(ctx, code)` finds them, each read in its own world."""
    codes = []
    while True:
        code = f"{prefix}-{len(codes) + 1:03d}"
        try:
            with in_project(slug, proven("owner")) as ctx:
                read(ctx, code)
        except DomainError:
            return codes
        codes.append(code)


def _look(slug: str) -> dict:
    """Return everything a person can see of a project, as the commands answer it, keyed by what was asked."""
    checks = _codes(slug, "USR", lambda ctx, code: commands_views.check_page(ctx, code, "all"))
    bugs = _codes(slug, "BUG", commands_tickets.ticket_page)
    with in_project(slug, proven("owner")) as ctx:
        counts = commands_views.counts(ctx).model_dump(mode="json")
        # the person's projects are the person's, not the project's
        seen = {"/bootstrap": commands_views.bootstrap(ctx), "/counts": {k: v for k, v in counts.items() if k != "my_projects"},
                "/rounds": commands_rounds.round_list(ctx), "/round": commands_views.round_page(ctx),
                "/settings": commands_views.project_settings(ctx), "/releases": commands_views.release_list(ctx)}
        for kind in ("bug", "enhancement", "feature"):
            seen[f"/tickets?kind={kind}"] = commands_tickets.ticket_list(
                ctx, commands_tickets.TicketFilters(kind=kind, status="all"))
        seen.update({f"/checks/{code}": commands_views.check_page(ctx, code, "all") for code in checks})
        seen.update({f"/tickets/{code}": commands_tickets.ticket_page(ctx, code) for code in bugs})
        seen.update({f"/nodes/{node['title']}": commands_views.node_page(ctx, node["id"]) for node in counts["tree"]})
    return {asked: read if isinstance(read, dict) else read.model_dump(mode="json") for asked, read in seen.items()}


def _releases(slug: str) -> dict:
    """Return the project's releases as its owner reads them, by name."""
    with in_project(slug, proven("owner")) as ctx:
        return {release.name: release for release in commands_views.release_list(ctx).releases}


def _settings(slug: str):
    """Return the project's settings page as its owner reads it."""
    with in_project(slug, proven("owner")) as ctx:
        return commands_views.project_settings(ctx)


def _ticket(slug: str, code: str):
    """Return the ticket's page as its owner reads it."""
    with in_project(slug, proven("owner")) as ctx:
        return commands_tickets.ticket_page(ctx, code)


def _check(slug: str, code: str):
    """Return the check's page as its owner reads it."""
    with in_project(slug, proven("owner")) as ctx:
        return commands_views.check_page(ctx, code, "all")


def _rounds(slug: str) -> list:
    """Return the project's rounds, newest first, as its owner reads them."""
    with in_project(slug, proven("owner")) as ctx:
        return commands_rounds.round_list(ctx).rounds


def test_an_imported_project_looks_exactly_like_its_source(rich, tmp_path):
    # Mutation: the import skips the check versions of the rich project; the check pages differ, and the read fails by name.
    assert import_file(export_file(tmp_path), "copy") == 0
    source, imported = _look("alpha"), _look("copy")
    assert len(source) > 15, "the comparison saw almost nothing of the project"
    assert set(source) == set(imported)
    differing = {asked: (_normalize(source[asked]), _normalize(imported[asked])) for asked in source
                 if _normalize(imported[asked]) != _normalize(source[asked])}
    assert differing == {}


@pytest.fixture
def drafts_file(build, tmp_path):
    """Return the export of a project whose agent wrote two waiting drafts: the zip, its data and the ids it names."""
    node = build.section("Synthetic", "DFT").id
    language = build.product_language("Synthetic language")
    ticket = build.ticket(kind="enhancement", severity="minor", title="Synthetic", node=node)
    build.drafts_on()
    build.checks(node, "Synthetic 0", "Synthetic 1", action="Open", expected="Visible", who=AGENT_KEY,
                 languages="some", product_language_ids=[language], related_ticket_code=ticket)
    exported = export_file(tmp_path)
    return SimpleNamespace(zip=exported, data=_file_data(exported), node=node, language=language)


def _try_import(data, files, slug):
    """Import in a new session; return the refusal's reasons, or None when the import was committed."""
    session = new_session()
    try:
        transfer.import_project(session, data, files, slug)
        session.commit()
        return None
    except transfer.ImportRefusedError as refused_import:
        session.rollback()
        return refused_import.errors
    finally:
        session.close()


def test_a_projects_drafts_file_survive_the_round_trip(drafts_file):
    assert import_file(drafts_file.zip, "draft-copy") == 0
    with in_project("draft-copy", proven("owner")) as ctx:
        batches = list(ctx.session.scalars(select(DraftBatch)))
        drafts = list(ctx.session.scalars(select(DraftCheck).order_by(DraftCheck.sort_order)))
        new_language = ctx.session.scalar(select(ProductLanguage.id).where(
            ProductLanguage.name == "Synthetic language"))
        new_node = ctx.session.scalar(select(Node.id).where(Node.title == "Synthetic"))
    assert len(batches) == 1 and len(drafts) == 2
    assert batches[0].agent_id == person_id(AGENT_KEY) and batches[0].node_id == new_node != drafts_file.node
    assert [d.element for d in drafts] == ["Synthetic 0", "Synthetic 1"]
    assert [(d.batch_id, d.product_language_ids, d.steps) for d in drafts] == [
        (batches[0].id, [new_language], [{"action": "Open", "expected": "Visible"}])] * 2
    assert new_language != drafts_file.language


@pytest.mark.parametrize("invalid", [[-1], "not a list", [{}]], ids=["a negative id", "not a list", "not an id"])
def test_an_import_refuses_a_drafts_bad_language_list(drafts_file, invalid):
    corrupt = copy.deepcopy(drafts_file.data)
    corrupt["tables"]["draft_checks"][0]["product_language_ids"] = invalid
    errors = _try_import(corrupt, lambda name: PNG, "bad-draft-copy")
    assert errors and [error for error in errors if "product_language_ids" in error]


def test_an_import_refuses_a_file_of_the_version_before_the_drafts(drafts_file):
    previous = copy.deepcopy(drafts_file.data)
    previous["format_version"] = 29
    assert [error for error in _try_import(previous, lambda name: PNG, "old-draft-copy") if "format_version" in error]


def test_an_imported_project_keeps_its_checks_patterns(build, tmp_path):
    # The patterns are not exported; the import writes them from the closed rounds' states.
    check = build.check(build.section("Synthetic", "STB").id, "Synthetic").code
    environment = build.environment("Synthetic")
    for _ in range(3):
        round_id = build.round(environments=[environment]).id
        build.result(round_id, check, "fail", severity="major")
        build.close(round_id)
    assert import_file(export_file(tmp_path), "pattern-copy") == 0
    with in_project("pattern-copy", proven("owner")) as ctx:
        report = commands_reports.report_stability(ctx, None, None)
    assert [(c.code, c.pattern) for c in report.checks] == [(check, "chronic_failure")]


def test_an_export_and_an_import_carry_a_projects_environments(rich, tmp_path):
    exported_rows = _file_data(export_file(tmp_path))["tables"]["environments"]
    assert [(row["name"], row["is_active"], row["sort_order"]) for row in exported_rows] == [
        ("Chrome", True, 1), ("Firefox", False, 2)]
    assert import_file(export_file(tmp_path), "copy") == 0
    assert [(e.name, e.is_active) for e in _settings("copy").environments] == [("Chrome", True), ("Firefox", False)]
    # the copy's list is its own: a name the source holds is free in the copy's own numbering and order
    Build("copy").environment("Safari")
    assert [e.name for e in _settings("copy").environments] == ["Chrome", "Firefox", "Safari"]
    assert [e.name for e in _settings("alpha").environments] == ["Chrome", "Firefox"]


def test_an_export_and_an_import_carry_the_product_languages_and_a_checks_list(rich, tmp_path):
    tables = _file_data(export_file(tmp_path))["tables"]
    assert [(r["name"], r["is_active"], r["sort_order"]) for r in tables["product_languages"]] == [
        ("العربية", True, 1), ("English", True, 2), ("Deutsch", False, 3)]
    assert len(tables["check_languages"]) == 2
    assert [c["languages"] for c in tables["checks"]].count("some") == 1
    assert import_file(export_file(tmp_path), "copy") == 0
    copied = _settings("copy").product_languages
    assert [(p.name, p.is_active, p.in_use, p.check_count) for p in copied] == [
        ("العربية", True, True, 2), ("English", True, True, 2), ("Deutsch", False, False, 0)]
    page = _check("copy", rich.linked)
    # the list points at the copy's own languages, in the languages' order
    assert page.languages == "some" and page.product_language_ids == [copied[0].id, copied[1].id]
    assert _check("copy", "USR-001").languages == "all"
    assert [p.name for p in _settings("alpha").product_languages] == ["العربية", "English", "Deutsch"]


def test_an_export_and_an_import_carry_a_projects_releases(rich, tmp_path):
    released = _releases("alpha")["2.5"]
    rich.build.verdict(released.id, "ready")
    rich.build.mark_released(released.id)
    exported_rows = _file_data(export_file(tmp_path))["tables"]["releases"]
    assert [(row["name"], row["target_date"], row["status"]) for row in exported_rows] == [
        ("2.4", "2026-12-01", "open"), ("2.5", None, "released")]
    assert import_file(export_file(tmp_path), "copy") == 0
    source, copied = _releases("alpha"), _releases("copy")
    assert [(r.name, r.target_date, r.status) for r in copied.values()] == [
        ("2.4", date(2026, 12, 1), "open"), ("2.5", None, "released")]
    assert copied["2.5"].released_at == source["2.5"].released_at is not None and copied["2.4"].released_at is None
    # the copy's released release changes no more, and the source's list is untouched by the copy
    with in_project("copy", proven("owner")) as ctx:
        assert refused(workflows_releases.update_release, ctx, copied["2.5"].id,
                       ReleaseIn(name="2.6")).code == "RELEASE_RELEASED"
    assert list(_releases("alpha")) == ["2.4", "2.5"]


def test_an_export_and_an_import_carry_a_tickets_joined_steps(rich, tmp_path):
    # alpha's first bug came from a scenario's save whose second bad step joined the first's ticket
    assert import_file(export_file(tmp_path), "copy") == 0
    assert _ticket("copy", "BUG-001").joined_steps == _ticket("alpha", "BUG-001").joined_steps == [2]


def test_an_export_and_an_import_carry_the_retest_setting_and_who_marked_ready(rich, tmp_path):
    with in_project("alpha", proven("owner")) as ctx:
        commands_tickets.set_fixer_does_not_judge(ctx, FixerDoesNotJudge(on=True))
    rich.build.act(rich.child, "start_fix", who="dev")
    rich.build.mark_ready(rich.child, who="dev")
    assert import_file(export_file(tmp_path), "copy") == 0
    assert {p.slug: p.fixer_does_not_judge for p in commands_views.project_list(proven("owner"))} == {
        "alpha": True, "copy": True}
    # the retest bars who marked it ready: the setting and who marked ready both reached the copy
    assert _ticket("copy", rich.child).barred_from_judging == person_id("dev")


def test_an_export_carries_the_release_a_bug_names(rich, tmp_path):
    # alpha's second bug was opened by hand, naming the release 2.5
    assert import_file(export_file(tmp_path), "copy") == 0
    assert _ticket("copy", rich.original).found_in_release == "2.5"


def test_an_export_and_an_import_carry_a_releases_verdict(rich, tmp_path):
    rich.build.verdict(_releases("alpha")["2.5"].id, "not_ready", "الدفع ينهار")
    assert import_file(export_file(tmp_path), "copy") == 0
    copied = _releases("copy")
    assert (copied["2.5"].verdict.verdict, copied["2.5"].verdict.reason) == ("not_ready", "الدفع ينهار")
    assert copied["2.5"].verdict.given.by and copied["2.4"].verdict is None


def test_an_export_and_an_import_carry_a_rounds_shape_and_scope(rich, tmp_path):
    def shapes(slug):
        return [(r.number, r.name, r.title, r.build, r.release and r.release.name,
                 r.environment and r.environment.name, r.scope) for r in _rounds(slug)]

    assert import_file(export_file(tmp_path), "copy") == 0
    assert shapes("copy") == shapes("alpha") == [
        (2, "قبل العرض", "قبل العرض · Chrome", "2.4.1", "2.4", "Chrome", "nodes"),
        (1, None, "Chrome · Picked checks (2)", "1.0", None, "Chrome", "list")]
    # the copy's release and environment are its own, so the project that owns them is the one that counts them
    assert {name: release.round_count for name, release in _releases("copy").items()} == {"2.4": 1, "2.5": 0}


def test_the_timeline_keeps_its_order_and_its_attachments(rich, tmp_path):
    assert import_file(export_file(tmp_path), "copy") == 0
    codes = _codes("alpha", "BUG", commands_tickets.ticket_page)
    assert len(codes) >= 4

    def events(slug):
        return {code: [(e.event_type, e.body, e.created_at, e.to_status) for e in _ticket(slug, code).events]
                for code in codes}

    assert events("copy") == events("alpha")
    commented = [e for e in _ticket("copy", "BUG-001").events if e.attachments]
    assert commented, "the comment with a picture was lost"
    with in_project("copy", proven("owner")) as ctx:
        path, _mime = commands_projects.attachment_file(ctx, commented[0].attachments[0].id)
    assert path.read_bytes() == PNG


def test_numbering_continues_after_import(rich, tmp_path):
    assert import_file(export_file(tmp_path), "copy") == 0
    copied = Build("copy")
    bugs = _codes("copy", "BUG", commands_tickets.ticket_page)
    checks = _codes("copy", "USR", lambda ctx, code: commands_views.check_page(ctx, code, "all"))
    assert len(bugs) >= 4 and len(checks) >= 3
    with in_project("copy", proven("owner")) as ctx:
        counts = commands_views.counts(ctx)
    node = {n.title: n.id for n in counts.tree}["قسم كلمة المرور"]
    assert copied.ticket(node=node) == f"BUG-{len(bugs) + 1:03d}"
    assert copied.check(node).code == f"USR-{len(checks) + 1:03d}"
    copied.close(_rounds("copy")[0].id)
    assert copied.round(environments=[_settings("copy").environments[0].id]).number == 3


def test_the_exported_file_follows_the_format(rich, tmp_path):
    out = export_file(tmp_path)
    with zipfile.ZipFile(out) as archive:
        raw = archive.read("project.json").decode("utf-8")
        names = archive.namelist()
    data = json.loads(raw)
    assert "المستخدمون" in raw and raw.startswith('{\n "format"'), "Arabic must stay readable, with indent=1"
    assert (data["format"], data["format_version"]) == ("relayqa-project", 35)
    assert set(data["tables"]) == {m.__tablename__ for m in transfer.TABLES}
    assert [p["key"] for p in data["people"]] == ["owner", "dev", "developer"]
    assert set(data["people"][0]) == {"id", "key", "name"}
    tables = data["tables"]
    assert [name for name, rows in tables.items() if [row for row in rows if "project_id" in row]] == []
    assert [name for name, rows in tables.items()
            if [r["id"] for r in rows] != sorted(r["id"] for r in rows)] == []
    assert len([rows for rows in tables.values() if rows]) >= 13, "the rich project must fill nearly every table"
    assert len(tables["nodes"]) == 3 and len(tables["check_versions"]) == 4
    assert tables["nodes"][0]["created_at"].endswith("+00:00")
    stored = tables["attachments"][0]["stored_name"]
    assert f"attachments/{stored}" in names and "project.json" in names


@pytest.fixture
def exported(rich):
    """Return alpha's dictionary as export_project gives it."""
    with project_snapshot("alpha") as session:
        data, _paths = transfer.export_project(session, "alpha")
    return data


def _corrupt_version(data):
    data["format_version"] = 99


def _corrupt_previous_version(data):
    data["format_version"] = 3


def _corrupt_person(data):
    data["people"][0]["key"] = "stranger"


def _corrupt_lookup(data):
    data["tables"]["results"][0]["result"] = "great"


def _corrupt_link(data):
    data["tables"]["results"][0]["check_id"] = 99999


def _corrupt_missing_table(data):
    del data["tables"]["steps"]


def _corrupt_date(data):
    data["tables"]["nodes"][0]["created_at"] = "2026-10-06T02:15:00"


def _corrupt_day(data):
    data["tables"]["releases"][0]["target_date"] = "next Thursday"


def _corrupt_column(data):
    data["tables"]["nodes"][0]["project_id"] = 1


def _corrupt_file_name(data):
    data["tables"]["attachments"][0]["stored_name"] = "../escape.png"


REFUSALS = [
    ("format_version", _corrupt_version, "format_version"),
    ("a file of version 3, before the nodes lost their type", _corrupt_previous_version, "format_version"),
    ("unknown person", _corrupt_person, "stranger"),
    ("unknown lookup code", _corrupt_lookup, "great"),
    ("dangling link", _corrupt_link, "99999"),
    ("missing table", _corrupt_missing_table, "missing \"steps\""),
    ("date without a time zone", _corrupt_date, "no time zone"),
    ("a target date that is no day", _corrupt_day, "is not a day"),
    ("an extra column", _corrupt_column, "columns differ"),
    ("a file name that leaves the folder", _corrupt_file_name, "plain file name"),
]


def _nothing_written(slug, data_dir):
    """Assert that no project has the slug and no folder was made for it."""
    assert slug not in _slugs()
    assert not (data_dir / "projects" / slug).exists()


@pytest.mark.parametrize(("corrupt", "reason"), [(r[1], r[2]) for r in REFUSALS], ids=[r[0] for r in REFUSALS])
def test_import_refuses_and_writes_nothing(exported, isolated_data_dir, corrupt, reason):
    data = copy.deepcopy(exported)
    corrupt(data)
    errors = _try_import(data, lambda name: PNG, "refused")
    assert errors and [error for error in errors if reason in error], errors
    _nothing_written("refused", isolated_data_dir)


def test_import_refuses_an_attachment_with_no_file(exported, isolated_data_dir):
    def no_file(name):
        raise KeyError(name)

    errors = _try_import(copy.deepcopy(exported), no_file, "refused")
    assert errors and "is missing" in errors[0], errors
    _nothing_written("refused", isolated_data_dir)


def test_import_refuses_a_taken_slug_and_a_slug_with_files(exported, isolated_data_dir):
    assert [e for e in _try_import(copy.deepcopy(exported), lambda name: PNG, "alpha") if "already exists" in e]
    folder = isolated_data_dir / "projects" / "occupied" / "attachments"
    folder.mkdir(parents=True)
    (folder / "stray.png").write_bytes(PNG)
    assert [e for e in _try_import(copy.deepcopy(exported), lambda name: PNG, "occupied") if "already holds files" in e]
    assert (folder / "stray.png").read_bytes() == PNG, "a refused import must not touch a folder that is not its own"
    assert "occupied" not in _slugs()


def test_import_reports_every_reason_not_the_first(exported):
    data = copy.deepcopy(exported)
    _corrupt_version(data)
    _corrupt_person(data)
    _corrupt_lookup(data)
    assert len(_try_import(data, lambda name: PNG, "refused")) == 3


def test_the_clean_file_imports_where_the_corrupt_ones_are_refused(exported, isolated_data_dir):
    # The positive twin of the refusals above: the same call, with an intact file, writes the project.
    assert _try_import(copy.deepcopy(exported), lambda name: PNG, "clean") is None
    assert "clean" in _slugs()
    assert len(list((isolated_data_dir / "projects" / "clean" / "attachments").iterdir())) == 1


def test_a_failure_late_in_the_import_leaves_nothing(rich, tmp_path, isolated_data_dir, monkeypatch, capsys):
    zip_path = export_file(tmp_path)

    def boom(_session):
        raise RuntimeError("the counters failed")

    # counters.rebuild runs after every row is inserted: the worst moment to fail.
    monkeypatch.setattr(counters, "rebuild", boom)
    assert import_file(zip_path, "late") == 1
    assert "the counters failed" in capsys.readouterr().err
    _nothing_written("late", isolated_data_dir)


def test_a_failed_commit_removes_the_attachments_it_wrote(rich, tmp_path, isolated_data_dir, monkeypatch):
    zip_path = export_file(tmp_path)
    seen = {}
    real_write = transfer._write_files

    def write_and_remember(data, files, slug):
        seen["written"] = real_write(data, files, slug)
        seen["folder_existed"] = (isolated_data_dir / "projects" / slug / "attachments").exists()
        return seen["written"]

    def refuse_commit(_self):
        raise RuntimeError("the commit failed")

    with monkeypatch.context() as patch:
        patch.setattr(transfer, "_write_files", write_and_remember)
        patch.setattr(Session, "commit", refuse_commit)
        assert import_file(zip_path, "unsaved") == 1
    assert seen == {"written": 1, "folder_existed": True}, "the files must have been written before the commit failed"
    _nothing_written("unsaved", isolated_data_dir)


def test_an_import_reads_its_statistics_before_its_rebuild(exported, isolated_data_dir):
    # The rebuild of the state is planned on the rows the import wrote, not on none. Mutation:
    # delete `_analyze(session)` in transfer.import_project; this test fails on its first assertion.
    seen = []

    def record(conn, cursor, statement, *_):
        seen.append(statement.lstrip()[:30].upper())

    event.listen(Engine, "before_cursor_execute", record)
    try:
        assert _try_import(copy.deepcopy(exported), lambda name: PNG, "analyzed") is None
    finally:
        event.remove(Engine, "before_cursor_execute", record)
    analyzed = next((i for i, s in enumerate(seen) if s.startswith("ANALYZE")), None)
    rebuilt = next((i for i, s in enumerate(seen) if s.startswith("INSERT INTO CHECK_STATES")), None)
    assert rebuilt is not None, "the import wrote no check state: this test no longer sees the rebuild"
    assert analyzed is not None and analyzed < rebuilt, "the import's rebuild ran before its ANALYZE"


def test_an_imported_closed_round_counts_what_it_counted_at_its_close(build, tmp_path):
    # The import writes a closed round's state again, by its check log at its close,
    # so a check deactivated after the close stays counted and a check made after it is not. Today the copy swaps one
    # for the other, the same total: the codes are compared, by the rule (`progress.counted_in_round`: the source's
    # round keeps a row for its result alone). Mutation: in check_log.line_at, drop `at.at <= moment`; the
    # deactivated check is read by its newest line, is not counted, and this fails.
    from app.rounds.progress import counted_in_round
    from app.rounds.state import balance_differences

    section = build.section(checks=("one", "two", "three"))
    rnd = build.round()
    build.result(rnd.id, "USR-001", "pass")
    build.close(rnd.id)
    build.check_active("USR-002", False)
    build.check(section.id, element="made after the close")
    assert import_file(export_file(tmp_path), "copy") == 0
    with across_projects() as session:
        counted = []
        for closed, slug in session.execute(select(Round, Project.slug).join(Project, Project.id == Round.project_id)
                                            .order_by(Project.slug)).all():
            counted += [(slug, code) for code in session.scalars(
                select(Check.code).outerjoin(CheckState, and_(CheckState.check_id == Check.id,
                                                              CheckState.round_id == closed.id))
                .where(Check.project_id == closed.project_id, counted_in_round(closed)).order_by(Check.code))]
        assert balance_differences(session) == []
    assert [tuple(row) for row in counted] == [(slug, code) for slug in ("alpha", "copy")
                                               for code in ("USR-001", "USR-002", "USR-003")]


def test_an_imported_closed_rounds_activity_is_its_results_past_its_checks_never_tested(build, tmp_path):
    # The import writes a row for each check a closed round counted, tested or not; the untested ones have no time.
    # Mutation: in counted.result_in, drop `CheckState.tested_at.is_not(None)`; the untested rows come first and the
    # activity is empty.
    build.section(checks=("one", "two", "three", "four", "five"))  # more untested checks than the page's 3 lines
    rnd = build.round()
    build.result(rnd.id, "USR-001", "pass")
    build.close(rnd.id)
    assert import_file(export_file(tmp_path), "copy") == 0
    with in_project("copy", proven("owner")) as ctx:
        commands_rounds.enter_round(ctx, ctx.session.scalar(select(Round.id)))
        activity = commands_views.round_page(ctx).activity
    assert [(a.kind, a.check_code) for a in activity] == [("result", "USR-001")]


def _export_while(tmp_path, monkeypatch, table, write) -> dict:
    """Export alpha through the command, committing `write` in its own sessions as the export reads `table`.

    Return the file's dictionary. The write runs once, between the export's reads of the tables before `table` and its
    read of `table`, like a colleague saving while the export runs.
    """
    original = Session.scalars
    written = []

    def scalars(self, statement, *args, **kwargs):
        if not written and [c for c in getattr(statement, "column_descriptions", ()) if c.get("entity") is table]:
            written.append(True)
            write()
        return original(self, statement, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Session, "scalars", scalars)
        out = export_file(tmp_path, "alpha")
    assert written, f"the export never read {table.__tablename__}: the write did not run inside it"
    return _file_data(out)


def _elements(data) -> set[str]:
    """Return the elements of the checks a file holds, as their latest versions name them."""
    return {v["element"] for v in data["tables"]["check_versions"]}


def _linked_rows_point_inside(data) -> None:
    """Assert every check points to a node of the file, and every result to a check of the file."""
    nodes = {n["id"] for n in data["tables"]["nodes"]}
    checks = {c["id"] for c in data["tables"]["checks"]}
    assert data["tables"]["checks"]
    assert [c["id"] for c in data["tables"]["checks"] if c["node_id"] not in nodes] == []
    assert [r["id"] for r in data["tables"]["results"] if r["check_id"] not in checks] == []


def test_an_export_keeps_out_a_node_and_check_saved_while_it_reads(build, tmp_path, monkeypatch):
    # Read table by table under READ COMMITTED, the export held the new check and not its node. Mutations:
    # drop project_snapshot's execution options and this fails on ExportSnapshotMissingError; drop _require_snapshot too
    # and the export refuses (exit 1); drop the refusal too and it fails on the dangling node_id.
    build.check(build.section().id, element="saved before")
    other = build.project("beta", "Synthetic other project")
    other.check(other.section().id, element="another project's")

    def write():
        build.check(build.section(title="Synthetic new place", prefix="NEW").id, element="saved during")

    data = _export_while(tmp_path, monkeypatch, Check, write)
    _linked_rows_point_inside(data)
    assert _elements(data) == {"saved before"}
    assert [n["code_prefix"] for n in data["tables"]["nodes"]] == ["USR"]
    assert import_file(tmp_path / "alpha.zip", "copy") == 0
    assert _elements(_export_while(tmp_path, monkeypatch, Check, lambda: None)) == {"saved before", "saved during"}


def test_an_export_keeps_out_a_check_and_result_saved_while_it_reads(build, tmp_path, monkeypatch):
    section = build.section()
    build.check(section.id, element="saved before")
    rnd = build.round()
    build.result(rnd.id, "USR-001", "pass")

    def write():
        build.check(section.id, element="saved during")
        build.result(rnd.id, "USR-002", "pass")

    data = _export_while(tmp_path, monkeypatch, Result, write)
    _linked_rows_point_inside(data)
    assert _elements(data) == {"saved before"}
    assert len(data["tables"]["results"]) == 1


def test_an_export_reads_in_its_snapshot_alone(project):
    with in_project("alpha", proven("owner")) as ctx, pytest.raises(transfer.ExportSnapshotMissingError):
        transfer.export_project(ctx.session, "alpha")
    with project_snapshot("alpha") as session:
        data, _paths = transfer.export_project(session, "alpha")
    assert data["project"]["slug"] == "alpha"


def test_an_attachment_saved_while_the_export_reads_waits_for_the_next(rich, tmp_path, monkeypatch):
    (before,) = list(config.project_attachments_dir("alpha").iterdir())
    data = _export_while(tmp_path, monkeypatch, Attachment, lambda: rich.build.attachment("shot.png"))
    assert [a["stored_name"] for a in data["tables"]["attachments"]] == [before.name]
    with zipfile.ZipFile(tmp_path / "alpha.zip") as archive:
        assert [n for n in archive.namelist() if n.startswith("attachments/")] == [f"attachments/{before.name}"]
    assert len(list(config.project_attachments_dir("alpha").iterdir())) == 2


def test_an_export_leaves_its_connection_writable(rich, tmp_path):
    export_file(tmp_path)
    # The snapshot's session is read-only; the pooled connection it used must not stay so for the next command.
    section = rich.build.section(title="Synthetic after export", prefix="AFT")
    rich.build.check(section.id, element="written after the export")
