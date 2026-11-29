"""The server's links to the UI's pages: each names a row of `web/src/lib/pages.ts`, and none is by hand."""
import ast
import re
from pathlib import Path

from app.infrastructure import addresses
from tests.app_source import route_files

ROOT = Path(__file__).resolve().parents[3]
APP = ROOT / "api" / "app"
# A row of PAGES in pages.ts: its name, its `where` and its `path`, on one line or several.
_ROW = re.compile(r"^\s{2}(\w+): \{\s*where: '(\w+)',[^}]*?path: '([^']*)'", re.MULTILINE)
# Every row of pages.ts: its name, its `where` and its `path`.
_ROWS = _ROW.findall((ROOT / "web" / "src" / "lib" / "pages.ts").read_text(encoding="utf-8"))
# The first segment of every page's path, written as the start of an address: after nothing or a `}`, never after a
# word (`/api/email-off/` is a route of the server), and followed by `/` or the text's end. Every page, not only the
# server's: a link by hand to any page of the UI is caught.
_HEADS = sorted({path.split("/")[0] for _, _, path in _ROWS if path and not path.startswith(":")})
_BY_HAND = re.compile(r"(?<![\w/])/(" + "|".join(re.escape(head) for head in _HEADS) + r")(?=/|$)")
# The module whose strings are not links to a page: the table itself. The REST routes under /api (`route_files`) are
# left out too.
_NOT_LINKS = {"addresses.py"}


def _strings(tree: ast.Module) -> list[tuple[int, str]]:
    """Return every string of a module but its docstrings, with its line; an f-string gives its text parts."""
    docstrings = {id(node.body[0].value) for node in ast.walk(tree)
                  if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
                  and node.body and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant)}
    return [(node.lineno, node.value) for node in ast.walk(tree)
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings]


def test_every_server_link_names_a_page_of_the_ui():
    # Mutation: rename `resetByLink`'s path in pages.ts to 'password-reset/:token'; this test fails by name.
    rows = {name: (where, path) for name, where, path in _ROWS}
    assert len(rows) >= 50, "the guard read too few rows of pages.ts"
    assert len(addresses.PAGES) >= 6, "the guard read too few of the server's pages"
    for page, path in addresses.PAGES.items():
        assert page in rows, f"pages.ts has no row {page!r}"
        where, ui_path = rows[page]
        assert ui_path == path, f"{page}: the server links to {path!r}, pages.ts gives {ui_path!r}"
        assert where in ("outside", "both"), f"{page} lives in a project: a server's link names no project"


def test_no_link_to_a_page_is_written_by_hand():
    # Mutation: write accounts.py's reset link back as f"{address}/reset/{token}"; this test fails by name. A link to
    # a page the server does not link to, f"{address}/account/security", fails it too.
    assert len(_HEADS) >= 20, "the guard read too few pages of pages.ts"
    files =[path for path in sorted(APP.rglob("*.py"))
             if path.name not in _NOT_LINKS and path not in route_files() and "__pycache__" not in path.parts]
    assert len(files) >= 90, "the guard read too few modules"
    found = [f"{path.relative_to(ROOT)}:{line} {text!r}" for path in files
             for line, text in _strings(ast.parse(path.read_text(encoding="utf-8"))) if _BY_HAND.search(text)]
    assert found == [], f"a link to a page written by hand; use addresses.address_of: {found}"


def test_the_unsubscribe_address_is_a_route_of_the_server():
    # Mutation: rename the route at identity/routes.py:60 to "/email-stop/{link}"; this test fails by name.
    from app.main import create_app

    # Read from the server's description: FastAPI 0.142 keeps an included router's routes inside it, not in `app.routes`.
    routes = {(method.upper(), path) for path, methods in create_app(serve_web=False).openapi()["paths"].items()
              for method in methods}
    assert len(routes) >= 100, "the guard read too few routes"
    assert ("POST", addresses.UNSUBSCRIBE_ROUTE) in routes


def test_a_link_fills_its_page_s_values():
    assert addresses.address_of("https://qa.example.com", "resetByLink", token="abc") == "https://qa.example.com/reset/abc"
    assert addresses.address_of("", "home") == "/home"
