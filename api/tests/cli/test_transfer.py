"""The transfer's CLI, `export` and `import`, as a person types it: what a project carries to its copy."""
import io
import json
import zipfile

from sqlalchemy.orm import Session

from app.infrastructure import config
from app.projects.world import in_project
from app.views import commands as commands_views
from app.checks.models import Node
from tests.build import Build, proven


def _people(slug: str) -> list[tuple[str, list[str]]]:
    """Return the project's members as (key, roles), as its owner's frame names them."""
    with in_project(slug, proven("owner")) as ctx:
        return sorted((p.key, p.roles) for p in commands_views.bootstrap(ctx).people)


def test_transfer_keeps_memberships(build, run_cli, tmp_path):
    build.ticket(node=build.section().id)
    build.person("sara", "owner")
    exported = tmp_path / "alpha.zip"
    assert run_cli("export", "alpha", exported)[0] == 0
    with zipfile.ZipFile(exported) as archive:
        data = json.loads(io.TextIOWrapper(archive.open("project.json"), encoding="utf-8").read())
    assert {p["key"] for p in data["people"]} == {"owner", "dev", "developer", "sara"}
    assert (len(data["tables"]["memberships"]), len(data["tables"]["membership_roles"])) == (4, 5)
    assert run_cli("import", exported, "--slug", "copy")[0] == 0
    assert _people("copy") == _people("alpha") == [
        ("dev", ["developer"]), ("developer", ["developer"]), ("owner", ["owner", "tester"]), ("sara", ["owner"])]
    # the roles work in the copy: Sara, an owner of alpha, is an owner of its copy
    assert Build("copy").act("BUG-001", "set_priority", who="sara", priority="urgent").priority == "urgent"


def test_cli_export_then_import(rich, run_cli, tmp_path):
    zip_path = tmp_path / "out.zip"
    code, printed = run_cli("export", "alpha", zip_path)
    assert code == 0 and "attachment files: 1" in printed
    code, printed = run_cli("import", zip_path, "--slug", "beta")
    assert code == 0 and "imported beta" in printed
    counts = {p.slug: p.check_count for p in commands_views.project_list(proven("owner"))}
    assert counts["beta"] == counts["alpha"] > 0


def test_cli_import_without_a_slug_takes_the_files_and_is_refused_when_it_is_taken(rich, run_cli, tmp_path):
    exported = tmp_path / "alpha.zip"
    assert run_cli("export", "alpha", exported)[0] == 0
    code, printed = run_cli("import", exported)
    assert code == 1 and "already exists" in printed


def test_cli_refuses_what_it_cannot_do(project, run_cli, tmp_path):
    code, printed = run_cli("export", "nobody", tmp_path / "x.zip")
    assert code == 1 and "does not exist" in printed
    assert not (tmp_path / "x.zip").exists()
    (tmp_path / "bad.zip").write_bytes(b"not a zip")
    code, printed = run_cli("import", tmp_path / "bad.zip")
    assert code == 1 and "cannot read" in printed


def test_cli_schema_names_the_head(run_cli):
    code, printed = run_cli("schema")
    assert code == 0, printed
    answer = json.loads(printed)
    assert answer["current"] == answer["head"] == "0001"
    assert answer["known"] == ["0001"]


def test_an_export_whose_rows_point_outside_it_writes_no_file(build, run_cli, tmp_path, monkeypatch):
    build.check(build.section().id)
    original = Session.scalars

    def scalars(self, statement, *args, **kwargs):
        rows = original(self, statement, *args, **kwargs)
        if [c for c in getattr(statement, "column_descriptions", ()) if c.get("entity") is Node]:
            return iter(())
        return rows

    monkeypatch.setattr(Session, "scalars", scalars)
    code, printed = run_cli("export", "alpha", tmp_path / "x.zip")
    assert code == 1 and "node_id 1 does not exist in nodes" in printed
    assert not (tmp_path / "x.zip").exists()


def test_an_export_missing_an_attachment_file_writes_no_file(rich, run_cli, tmp_path):
    (stored,) = list(config.project_attachments_dir("alpha").iterdir())
    stored.unlink()
    code, printed = run_cli("export", "alpha", tmp_path / "x.zip")
    assert code == 1 and "export failed" in printed
    assert not (tmp_path / "x.zip").exists()
