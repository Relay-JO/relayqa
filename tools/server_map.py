"""Print the map of the server's modules and their tables, as the file `docs/server-map.md`.

The page is made from the code: the modules and their layers from `LAYERS` (`api/app/composition.py`), what a module
owns from the first sentence of its package's docstring, and its tables and foreign keys from the classes its
`models.py` maps. Nobody edits the page by hand. It needs the API's virtual environment, since it imports the app, and
no database:

Usage:
    cd api && .venv/Scripts/python ../tools/server_map.py > ../docs/server-map.md
"""
import importlib
import importlib.util
import re
import sys
from pathlib import Path

from sqlalchemy import Column, UniqueConstraint

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "api"))

from app.composition import LAYERS  # noqa: E402  (the path above must be set before the app can be imported)
from app.infrastructure.db import Base  # noqa: E402

HEAD = """# The server map

This page is for contributors: which module of `api/app` owns what, and how its tables join;
`tools/server_map.py` writes it from the code, so do not edit it by hand: run
`cd api && .venv/Scripts/python ../tools/server_map.py > ../docs/server-map.md`.
"""


def _modules() -> list[tuple[int, str]]:
    """Return each module with its layer, 1 the lowest, lowest first and by name inside a layer."""
    return [(layer, name) for layer, names in enumerate(LAYERS, 1) for name in sorted(names)]


def _tables() -> dict[str, list]:
    """Return each module's tables by name: the ones the classes of its `models.py` map, none for a module without one."""
    modules = [name for _layer, name in _modules()]
    for name in modules:
        if importlib.util.find_spec(f"app.{name}.models"):
            importlib.import_module(f"app.{name}.models")
    owned = {name: set() for name in modules}
    for mapper in Base.registry.mappers:
        owned[mapper.class_.__module__.split(".")[1]].add(mapper.local_table)
    return {name: sorted(tables, key=lambda table: table.name) for name, tables in owned.items()}


def _owns(module: str) -> str:
    """Return what a module owns: the first sentence of its package's docstring."""
    words = " ".join(importlib.import_module(f"app.{module}").__doc__.split())
    return re.split(r"(?<=\.)\s", words, maxsplit=1)[0]


def _box(table) -> str:
    """Return a table's box: its primary key and its foreign keys alone, each column with its type."""
    primary = list(table.primary_key.columns)
    foreign = {column.name for key in table.foreign_key_constraints for column in key.columns}
    lines = []
    for column in primary + [column for column in table.columns if column.name in foreign and column not in primary]:
        marks = [mark for mark, held in (("PK", column in primary), ("FK", column.name in foreign)) if held]
        lines.append(f"        {column.type.python_type.__name__} {column.name} {', '.join(marks)}")
    return "\n".join([f"    {table.name} {{", *lines, "    }"])


def _keys(table) -> list:
    """Return a table's foreign keys in a fixed order, by their columns: the mapped set has none."""
    return sorted(table.foreign_key_constraints, key=lambda key: [column.name for column in key.columns])


def _columns(key) -> str:
    """Return the columns a key is written by: `project_id` left out of a key that has another column.

    Every project table's keys carry it, so it tells two keys apart in none and only lengthens a label.
    """
    names = [column.name for column in key.columns if column.name != "project_id"]
    return ", ".join(names) or "project_id"


def _drawn(table, key, own: set[str]) -> bool:
    """Return whether a key has a line in the diagram: it names another table of the same module.

    A key to its own table has none: Mermaid puts such a line's label under a neighbouring box or line.
    """
    return key.referred_table.name in own and key.referred_table is not table


def _admits_one(table, key) -> bool:
    """Return whether the database admits one row alone for a key's value.

    It does when the key's columns hold the table's primary key, a unique constraint or a unique index of columns alone.
    A unique index with a condition or over an expression is not read: it holds for some rows or for another value.
    """
    uniques = [table.primary_key.columns]
    uniques += [held.columns for held in table.constraints if isinstance(held, UniqueConstraint)]
    uniques += [index.columns for index in table.indexes
                if index.unique and index.dialect_options["postgresql"]["where"] is None
                and all(isinstance(part, Column) for part in index.expressions)]
    columns = {column.name for column in key.columns}
    return any({column.name for column in unique} <= columns for unique in uniques)


def _lines(table, own: set[str]) -> list[str]:
    """Return a line for each drawn key of a table: many to one, or one to one, labelled by its columns.

    The "one" side is optional when a column of the key may be empty; the other side is one row at most when the
    database admits no second row for a key's value.
    """
    lines = []
    for key in _keys(table):
        if _drawn(table, key, own):
            one = "|o" if any(column.nullable for column in key.columns) else "||"
            many = "o|" if _admits_one(table, key) else "o{"
            lines.append(f'    {key.referred_table.name} {one}--{many} {table.name} : "{_columns(key)}"')
    return lines


def _diagram(tables: list) -> str:
    """Return a module's Mermaid diagram, left to right: its own tables and the keys between two of them."""
    own = {table.name for table in tables}
    parts = [*(_box(table) for table in tables), *(line for table in tables for line in _lines(table, own))]
    return "\n".join(["```mermaid", "erDiagram", "    direction LR", *parts, "```"])


def _undrawn(tables: list, owner: dict[str, str]) -> str:
    """Return the table under a diagram: each table named by a key the diagram draws no line for, with those keys.

    Those are the other modules' tables, and a table that names itself. A key is written by the table that holds it and
    its columns, in brackets when it is more than one. Empty when the diagram draws every key.
    """
    own = {table.name for table in tables}
    named = {}
    for table in tables:
        for key in _keys(table):
            if not _drawn(table, key, own):
                columns = _columns(key)
                written = f"({columns})" if ", " in columns else columns
                named.setdefault(key.referred_table.name, []).append(f"{table.name}.{written}")
    rows = []
    for target, keys in sorted(named.items()):
        every = keys == [f"{table.name}.project_id" for table in tables]
        names = "every table here, by `project_id`" if every else ", ".join(f"`{key}`" for key in keys)
        rows.append(f"| `{target}` ({owner[target]}) | {names} |")
    return "\n".join(["| Table named, with no line above | The keys that name it |", "|---|---|", *rows]) if rows else ""


def render() -> str:
    """Return the whole page: its head and modules' table, then per module that owns tables its diagram and other keys."""
    tables = _tables()
    owner = {table.name: name for name, held in tables.items() for table in held}
    rows = ["| Module | Layer (1 is the lowest) | What it owns | Tables |", "|---|---|---|---|"]
    sections = []
    for layer, module in _modules():
        owns = _owns(module)
        names = ", ".join(f"`{table.name}`" for table in tables[module]) or "none"
        rows.append(f"| `{module}` | {layer} | {owns} | {names} |")
        if tables[module]:
            parts = [f"## {module}", owns, _diagram(tables[module]), _undrawn(tables[module], owner)]
            sections.append("\n\n".join(part for part in parts if part))
    return "\n\n".join([HEAD.strip(), "## The modules", "\n".join(rows), *sections]) + "\n"


def main() -> None:
    """Write the page to stdout: UTF-8, LF line endings, one trailing newline."""
    sys.stdout.buffer.write(render().encode("utf-8"))


if __name__ == "__main__":
    main()
