"""The schema's models read as values: every name fits PostgreSQL, and every link between project tables carries the project."""
from app.infrastructure.db import Base


def _names(metadata):
    """Yield (table, name) for every constraint and index of the metadata."""
    for table in metadata.tables.values():
        for constraint in table.constraints:
            yield table.name, constraint.name
        for index in table.indexes:
            yield table.name, index.name


def test_every_constraint_and_index_name_fits_postgres():
    names = list(_names(Base.metadata))
    assert len(names) > 80  # a metadata that registered nothing would pass for the wrong reason
    unnamed = [table for table, name in names if name is None]
    too_long = [str(name) for _, name in names if name is not None and len(str(name)) > 63]
    assert not unnamed and not too_long, (unnamed, too_long)


def test_every_link_between_project_tables_carries_the_project():
    project_tables = {t.name for t in Base.metadata.tables.values() if "project_id" in t.c}
    assert len(project_tables) >= 14
    checked, simple = 0, []
    for table in Base.metadata.tables.values():
        if table.name not in project_tables:
            continue
        for fk in table.foreign_key_constraints:
            if fk.referred_table.name not in project_tables:
                continue
            checked += 1
            if "project_id" not in fk.column_keys:
                simple.append(f"{table.name}.{','.join(fk.column_keys)} -> {fk.referred_table.name}")
    assert checked >= 20  # an empty scan cannot pass
    assert not simple, simple
