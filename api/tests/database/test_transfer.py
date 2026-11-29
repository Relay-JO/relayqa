"""What an export and an import leave in the database: the rows of the copy, and none where the import fails."""
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.infrastructure import counters
from app.transfer import transfer
from tests.rich_project import export_file, import_file


def _row_counts(raw_db) -> dict[str, int]:
    """Return the number of rows of every table that holds project data."""
    names = [m.__tablename__ for m in transfer.TABLES] + ["project_counters", "projects"]
    return {n: raw_db.execute(text(f"SELECT count(*) FROM {n}")).scalar() for n in names}


def test_an_export_and_an_import_carry_the_picked_nodes_and_checks_of_a_rounds_scope(rich, tmp_path, raw_db):
    assert import_file(export_file(tmp_path), "copy") == 0
    picked = text("SELECT (SELECT count(*) FROM round_scope_nodes n JOIN projects p ON p.id = n.project_id "
                  "WHERE p.slug = :s), (SELECT count(*) FROM round_scope_checks c JOIN projects p ON p.id = c.project_id "
                  "WHERE p.slug = :s)")
    assert tuple(raw_db.execute(picked, {"s": "copy"}).one()) == tuple(raw_db.execute(picked, {"s": "alpha"}).one()) == (1, 2)


def test_paths_are_rebuilt_from_the_new_ids(rich, tmp_path, raw_db):
    assert import_file(export_file(tmp_path), "copy") == 0
    rows = raw_db.execute(text("SELECT n.id, n.path, n.parent_id FROM nodes n JOIN projects p ON p.id = n.project_id "
                               "WHERE p.slug = 'copy'")).all()
    assert len(rows) == 3
    own_ids = {r.id for r in rows}
    path_of = {r.id: [int(i) for i in r.path.strip("/").split("/")] for r in rows}
    ends_at_the_node = [n.path for n in rows if path_of[n.id][-1] != n.id or not set(path_of[n.id]) <= own_ids]
    under_its_parent = [n.path for n in rows
                        if path_of[n.id][:-1] != ([] if n.parent_id is None else path_of[n.parent_id])]
    assert (ends_at_the_node, under_its_parent) == ([], [])


def test_a_clean_import_adds_the_rows_the_failed_ones_leave_out(rich, tmp_path, raw_db):
    # The positive twin of the failures below: the same counts move when the import succeeds.
    before = _row_counts(raw_db)
    assert import_file(export_file(tmp_path), "copy") == 0
    after = _row_counts(raw_db)
    assert after["projects"] == before["projects"] + 1 and after["nodes"] == before["nodes"] * 2


def test_a_failure_late_in_the_import_leaves_no_row(rich, tmp_path, raw_db, monkeypatch):
    zip_path = export_file(tmp_path)
    before = _row_counts(raw_db)

    def boom(_session):
        raise RuntimeError("the counters failed")

    # counters.rebuild runs after every row is inserted: the worst moment to fail.
    monkeypatch.setattr(counters, "rebuild", boom)
    assert import_file(zip_path, "late") == 1
    assert _row_counts(raw_db) == before


def test_a_failed_commit_leaves_no_row(rich, tmp_path, raw_db, monkeypatch):
    zip_path = export_file(tmp_path)
    before = _row_counts(raw_db)

    def refuse_commit(_self):
        raise RuntimeError("the commit failed")

    with monkeypatch.context() as patch:
        patch.setattr(Session, "commit", refuse_commit)
        assert import_file(zip_path, "unsaved") == 1
    assert _row_counts(raw_db) == before


def test_an_export_changes_no_row(rich, tmp_path, raw_db):
    before = _row_counts(raw_db)
    export_file(tmp_path)
    assert _row_counts(raw_db) == before


def test_an_imported_bug_keeps_the_round_it_was_found_in(rich, tmp_path, raw_db):
    # `found_round_id` is renumbered as a round, not as a result by its agreement key.
    # Mutation: in transfer.export_project, write a ticket's `found_round_id` as 2; the import is refused by
    # `fk_tickets_found_round_is_the_results` and this fails. Not a mutation: `_links` mapping every element of a key
    # (the old comment's) leaves this green, as it left the old test green.
    assert import_file(export_file(tmp_path), "copy") == 0
    found = text("""SELECT r.number FROM tickets t JOIN projects p ON p.id = t.project_id JOIN rounds r
                    ON r.id = t.found_round_id WHERE p.slug = :slug AND t.code = 'BUG-001'""")
    source = raw_db.execute(found, {"slug": "alpha"}).scalar_one()
    assert raw_db.execute(found, {"slug": "copy"}).scalar_one() == source
