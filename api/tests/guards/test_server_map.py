# The server map (docs/server-map.md) is generated from the code: the modules, their layers, their tables and keys. One
# tool, tools/server_map.py, writes the page; a change to a model or a module is told to regenerate it.
import importlib.util
import re
from pathlib import Path

from app.infrastructure.db import Base

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("server_map", ROOT / "tools" / "server_map.py")
server_map = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server_map)

PAGE = ROOT / "docs" / "server-map.md"
VERSIONS = ROOT / "api" / "alembic" / "versions"


def _tables_the_migrations_build() -> int:
    """Return how many tables the migrations' upgrades create, less those they drop; read from their files, no database."""
    upgrades = [path.read_text(encoding="utf-8").split("def downgrade")[0]
                for path in VERSIONS.iterdir() if path.suffix in {".py", ".sql"}]
    return sum(len(re.findall(r"CREATE TABLE |op\.create_table\(", text))
               - len(re.findall(r"DROP TABLE |op\.drop_table\(", text)) for text in upgrades)


def _tables_in_the_modules_rows(page: str) -> list[str]:
    """Return every table the modules' table names, in its last column, a name once for each row that shows it."""
    modules = page.split("## The modules")[1].split("\n## ")[0]
    rows = [line for line in modules.splitlines() if line.startswith("| `")]
    return [name for row in rows for name in re.findall(r"`(\w+)`", row.rstrip(" |").rsplit("|", 1)[1])]


def test_the_committed_server_map_matches_the_code():
    # read as text, so a checkout that turned the page's LF into CRLF (git's autocrlf on Windows) does not fail it
    committed = PAGE.read_text(encoding="utf-8")
    assert committed == server_map.render(), (
        "docs/server-map.md differs from the code: regenerate it with "
        "`cd api && .venv/Scripts/python ../tools/server_map.py > ../docs/server-map.md`")


def test_every_table_shows_in_one_modules_row():
    shown = _tables_in_the_modules_rows(server_map.render())
    built = _tables_the_migrations_build()
    # a read that came back empty would pass for nothing
    assert built >= 60, "the guard read too few of the migrations' tables"
    mapped = set(Base.metadata.tables)
    assert sorted(mapped - set(shown)) == [], "tables in no module's row"
    assert sorted(shown) == sorted(mapped), "a table shown twice, or one the models do not map"
    assert len(shown) >= built
