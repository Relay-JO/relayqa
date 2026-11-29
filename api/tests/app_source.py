"""Read the server's own source as syntax trees, and name the closed lists drawn from it: guards and tests both use them.

It lives outside tests/guards/ so a product test (permissions, isolation, the logs) never imports a guard.
"""
import ast
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
WORKFLOWS = APP / "workflows"
# The folders whose public functions are the commands: a workflow is a command that needs several modules.
COMMAND_FOLDERS = (WORKFLOWS,)
# A module's package holds its commands in its `commands.py`, and its REST routes in its `routes.py`.
PACKAGE_COMMANDS = "commands.py"
PACKAGE_ROUTES = "routes.py"
PACKAGE_TOOLS = "tools.py"
# The files of a command folder that hold no command: its doors and its share.
NOT_COMMANDS = {"__init__.py", PACKAGE_ROUTES, PACKAGE_TOOLS, "permissions.py", "copy.py"}

# The closed list of creating writes: each needs a key at its protocol boundary.
KEYED_ROUTES = {
    ("post", "/api/p/{slug}/drafts/accept"), ("post", "/api/p/{slug}/drafts/{draft_id}/accept"),
    ("post", "/api/p/{slug}/drafts/reject"), ("post", "/api/p/{slug}/prerequisites"),
    ("post", "/api/p/{slug}/nodes/{node_id}/prerequisites"), ("post", "/api/p/{slug}/checks"),
    ("put", "/api/p/{slug}/rounds/{round_id}/results/{code}"), ("post", "/api/p/{slug}/rounds"),
    ("post", "/api/p/{slug}/tickets"), ("post", "/api/p/{slug}/tickets/{code}/actions")}


def module_name(path: Path) -> str:
    """Return the dotted name of a source file under api/app."""
    parts = path.relative_to(APP.parent).with_suffix("").parts
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def parse_modules() -> dict[str, ast.Module]:
    """Parse every module of api/app, keyed by dotted name."""
    return {module_name(p): ast.parse(p.read_text(encoding="utf-8")) for p in sorted(APP.rglob("*.py"))}


def command_key(path: Path) -> str:
    """Return the name a command file's commands are keyed by: a package's `commands.py` by its package, else its stem."""
    return path.parent.name if path.name == PACKAGE_COMMANDS else path.stem


def public_commands() -> set[tuple[str, str]]:
    """Return (module, function) for each public function of the command files (`command_files`), keyed by `command_key`."""
    found = set()
    for path in command_files():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        found |= {(command_key(path), n.name) for n in tree.body
                  if isinstance(n, ast.FunctionDef) and not n.name.startswith("_")}
    return found


def engine_files() -> list[Path]:
    """Return the source files of the logic under the entries: infrastructure and each module's package.

    A module's `routes.py` and `tools.py` are entries, so they are left out.
    """
    folders = [p for p in APP.iterdir() if p.is_dir() and p.name not in {"workflows", "__pycache__"}]
    entries = {PACKAGE_ROUTES, PACKAGE_TOOLS}
    return sorted(path for folder in folders for path in folder.glob("*.py") if path.name not in entries)


def route_files() -> list[Path]:
    """Return the source files of the REST entry: each module's `routes.py`."""
    return sorted(APP.glob(f"*/{PACKAGE_ROUTES}"))


def mcp_files() -> list[Path]:
    """Return the source files of the MCP entry: `mcp_entry.py`, the tools' shared kit, and each module's `tools.py`."""
    return [APP / "mcp_entry.py", APP / "mcp_tools.py", *sorted(APP.glob(f"*/{PACKAGE_TOOLS}"))]


def command_files() -> list[Path]:
    """Return the source files that hold the commands.

    Those of api/app/workflows outside its doors and its share (`NOT_COMMANDS`), and each package's `commands.py`.
    """
    return sorted([path for folder in COMMAND_FOLDERS for path in folder.glob("*.py") if path.name not in NOT_COMMANDS]
                  + list(APP.glob(f"*/{PACKAGE_COMMANDS}")))


def command_function(module: str, name: str):
    """Return a command's function by its module's key and its own: a package's, or `app.workflows`'."""
    from importlib import import_module

    for dotted in (f"app.{module}.commands", f"app.workflows.{module}"):
        try:
            found = getattr(import_module(dotted), name, None)
        except ModuleNotFoundError:
            continue
        if found is not None:
            return found
    raise AttributeError(f"no command {module}.{name}")
