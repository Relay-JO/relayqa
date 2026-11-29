"""Architecture guards: the quality criteria of .claude/rules/architecture.md, each a test that fails the build.

Each guard asserts no violation at all; the lists of known violations the guards started with are empty.
"""
import ast
import inspect
import json
import re
import typing
from pathlib import Path

from app.infrastructure import catalog
from app.infrastructure.config import API_ROOT
from app.infrastructure.i18n import COUNTS
from app.tickets import lifecycle
from app.tickets.transitions import TICKET_EVENT_TYPES
from tests.app_source import (
    APP, KEYED_ROUTES, PACKAGE_COMMANDS, PACKAGE_ROUTES, PACKAGE_TOOLS, command_files, command_function, module_name,
    parse_modules, public_commands, engine_files, mcp_files, route_files)

ROOT = Path(__file__).resolve().parents[3]

# The UI's count words: `'count.<name>.<form>': '<words>'` in web/src/i18n/<lang>.ts.
UI_COUNT = re.compile(r"'count\.(\w+)\.(\w+)': '([^']*)'")

# What the REST entry may import from app: the doors' shared kit, the project's world (the keyed write's one call),
# anything inside the workflows, and a package's `commands` and `shapes` (fastapi is not an app module, so this guard
# does not see it).
REST_ALLOWED = {"app.deps", "app.projects.world"}
# A package's public modules an entry imports (Reusability).
PACKAGE_ENTRY_MODULES = re.compile(r"app\.\w+\.(commands|shapes)")


def _rest_allowed(module: str) -> bool:
    """Return True when the REST entry may import this module: an allowed one, or one inside a package of commands."""
    return (module in REST_ALLOWED or module.startswith("app.workflows.")
            or bool(PACKAGE_ENTRY_MODULES.fullmatch(module)))


# What the MCP entry may import from app: the commands and the workflows, the answers' shapes, the refusals and their
# language, the address a request came from, the request limit's answer, who a request is, the project's world, the
# tools' shared kit and each module's tools (the SDK is not an app module, so this guard does not see it).
MCP_ALLOWED = {"app.infrastructure.errors", "app.infrastructure.i18n", "app.infrastructure.sessions",
               "app.infrastructure.request_limit", "app.workflows", "app.identity.proven", "app.projects.world",
               "app.mcp_tools"}
# A package's commands, wire shapes and tools.
PACKAGE_MCP_MODULES = re.compile(r"app\.\w+\.(commands|shapes|tools)")


def _module_names() -> set[str]:
    """Return the dotted names of the modules of api/app, without parsing them."""
    return {module_name(p) for p in APP.rglob("*.py")}


def _import_lines(name: str, tree: ast.Module, known: set[str]) -> list[tuple[int, str, str | None]]:
    """Return (line, app module, name) for each app module this module imports, at any depth, function-level included.

    `from app.tickets import tickets` names the module app.tickets.tickets and no name; `from app.infrastructure.config
    import X` names app.infrastructure.config and X.
    """
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            targets = [(a.name, None) for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                is_package = any(k.startswith(name + ".") for k in known)
                package = (name if is_package else name.rsplit(".", 1)[0]).split(".")
                package = package[: len(package) - (node.level - 1)]
                base = ".".join(package + ([node.module] if node.module else []))
            targets = [(f"{base}.{a.name}", None) if f"{base}.{a.name}" in known else (base, a.name)
                       for a in node.names]
        else:
            continue
        found += [(node.lineno, t, n) for t, n in targets if t in known and t != name]
    return found


def _imports(name: str, tree: ast.Module, known: set[str]) -> set[str]:
    """Return the app modules this module imports, at any depth — function-level imports included."""
    return {target for _line, target, _name in _import_lines(name, tree, known)}


def _import_graph() -> dict[str, set[str]]:
    """Return the import edges between the modules of api/app."""
    modules = parse_modules()
    known = set(modules)
    return {name: _imports(name, tree, known) for name, tree in modules.items()}


def _reachable(graph: dict[str, set[str]], start: str) -> set[str]:
    """Return every module the start module imports, directly or through others."""
    seen, todo = set(), [start]
    while todo:
        for target in graph[todo.pop()] - seen:
            seen.add(target)
            todo.append(target)
    return seen


def _cycle_edges(graph: dict[str, set[str]]) -> set[tuple[str, str]]:
    """Return the import edges inside a cycle: an edge whose imported module imports its importer back, at any depth."""
    reach = {name: _reachable(graph, name) for name in graph}
    return {(a, b) for a, targets in graph.items() for b in targets if a in reach[b]}


def test_no_import_cycles():
    graph = _import_graph()
    assert len(graph) >= 15, "the guard read too few modules"
    assert sum(len(targets) for targets in graph.values()) >= 30, "the guard found too few imports"
    # a function-level import must count: the edges that hid the old cycle lived inside functions
    nested = ast.parse("def f():\n    from app.tickets import tickets\n")
    assert _imports("app.workflows.x", nested, {"app.tickets.tickets"}) == {"app.tickets.tickets"}
    # the reader must see a cycle through a third module, and leave out an edge that only leads into one
    sample = {"a": {"b"}, "b": {"c"}, "c": {"a"}, "d": {"a"}}
    assert _cycle_edges(sample) == {("a", "b"), ("b", "c"), ("c", "a")}
    cycles = _cycle_edges(graph)
    assert not cycles, f"import-cycle edges, as (importer, imported): {sorted(cycles)}"


# A package's files that are its entries: they compose its commands and sit above every layer.
ENTRY_FILES = {Path(PACKAGE_ROUTES).stem, Path(PACKAGE_TOOLS).stem}


def _place(module: str, packages: set[str]) -> tuple[str | None, bool]:
    """Return the package a module of api/app is in (None at the top of `app/`), and whether it is in the entry layer."""
    parts = module.split(".")
    package = parts[1] if len(parts) > 1 and parts[1] in packages else None
    return package, package is None or (len(parts) > 2 and parts[-1] in ENTRY_FILES)


def _is_private(module: str, name: str | None) -> bool:
    """Return whether an import reaches a `_` file or a `_` name."""
    return module.rsplit(".", 1)[-1].startswith("_") or bool(name and name.startswith("_"))


def _layer_breaks(modules: dict[str, ast.Module], packages: set[str], layers) -> list[str]:
    """Return each import that breaks the layers, as `<module>:<line>: <package> imports <package>, <the rule>`.

    A package imports only from a lower layer, and never a `_` file or name of another package; an entry imports any
    layer, and nothing but an entry imports an entry. A package missing from the layers, a name of the layers that is
    no package, and a package in two layers are each a break of their own.
    """
    level = {package: index for index, layer in enumerate(layers) for package in layer}
    listed = [package for layer in layers for package in layer]
    breaks = [f"{package}: a package missing from composition.LAYERS" for package in sorted(packages - set(level))]
    breaks += [f"{name}: in composition.LAYERS, but no package" for name in sorted(set(level) - packages)]
    twice = {package for package in listed if listed.count(package) > 1}
    breaks += [f"{name}: in two layers of composition.LAYERS" for name in sorted(twice)]
    known = set(modules)
    for importer, tree in modules.items():
        source, source_entry = _place(importer, packages)
        for line, target, name in _import_lines(importer, tree, known):
            dest, dest_entry = _place(target, packages)
            where = f"{importer}:{line}: {source or 'app'} imports {dest or target}"
            if dest_entry and not source_entry:
                breaks.append(f"{where}, the entry layer")
            elif dest is not None and dest != source and _is_private(target, name):
                breaks.append(f"{where}'s private {target if name is None or not name.startswith('_') else name}")
            elif not source_entry and dest in level and source in level and dest != source:
                if level[dest] > level[source]:
                    breaks.append(f"{where}, a higher layer")
                elif level[dest] == level[source]:
                    breaks.append(f"{where}, the same layer")
    return breaks


def test_no_package_imports_a_higher_layer_its_own_layer_or_a_private_name():
    # Mutations: releases/commands.py imports app.rounds inside a function; admin/commands.py imports
    # app.reports; views imports app.projects._agents; rounds imports a `_` name of checks; transfer leaves LAYERS.
    from app.composition import LAYERS

    modules = parse_modules()
    packages = {path.name for path in APP.iterdir() if (path / "__init__.py").is_file()}
    assert len(packages) >= 10 and len(modules) >= 150, "the guard read too few packages or modules"
    # the reader must see a `_` name, an upward import inside a function, a sideways one, and leave a lower one green
    sample = {"app.low.a": ast.parse("def f():\n    from app.high.b import c\n"), "app.high.b": ast.parse(""),
              "app.high.c": ast.parse("from app.side import x\nfrom app.low.a import _y\nfrom app.low import a\n"),
              "app.side": ast.parse(""), "app.high.routes": ast.parse(""),
              "app.low.d": ast.parse("from app.high import routes\n")}
    assert _layer_breaks(sample, {"low", "high", "side"}, ({"low"}, {"high", "side"})) == [
        "app.low.a:2: low imports high, a higher layer", "app.high.c:1: high imports side, the same layer",
        "app.high.c:2: high imports low's private _y", "app.low.d:1: low imports high, the entry layer"]
    breaks = _layer_breaks(modules, packages, LAYERS)
    assert breaks == [], "imports that break the layers of app/composition.py:\n" + "\n".join(breaks)


def test_ticket_action_names_are_defined_once():
    from app.tickets.transitions import TICKET_ACTIONS
    from app.infrastructure.i18n import LABELS
    from app.tickets.shapes import TicketAction
    from app.tickets.transitions import TRANSITIONS

    literal = typing.get_args(TicketAction.model_fields["action"].annotation)
    labels = set(LABELS["actions"])
    rows = {name for name, row in TRANSITIONS.items() if row.wire}
    assert len(rows) >= 9, "the guard read too few actions"
    assert set(TICKET_ACTIONS) == set(literal) == labels == rows, {
        "schema": set(literal) ^ rows, "labels": labels ^ rows, "table": set(TICKET_ACTIONS) ^ rows}
    assert literal == TICKET_ACTIONS, "the wire lists the actions in the table's order"


def test_rest_entry_imports_only_commands():
    # Mutation: `identity/routes.py` imports an identity service; this names it.
    names = _module_names()
    imported = {name for path in route_files()
                for name in _imports(module_name(path), ast.parse(path.read_text(encoding="utf-8")), names)}
    assert len(imported) >= 5, "the guard read too few imports"
    allowed = {m for m in imported if _rest_allowed(m)}
    assert allowed, "the guard did not see the imports the REST entry is allowed"
    assert imported == allowed, f"the REST entry imports logic besides the commands: {sorted(imported - allowed)}"


def test_mcp_entry_imports_only_commands():
    # Mutation: `projects/tools.py` imports a projects service; this names it.
    names = _module_names()
    imported = {name for path in mcp_files()
                for name in _imports(module_name(path), ast.parse(path.read_text(encoding="utf-8")), names)}
    assert len(imported) >= 4, "the guard read too few imports"
    allowed = {m for m in imported if m in MCP_ALLOWED or m.startswith("app.workflows.")
               or PACKAGE_MCP_MODULES.fullmatch(m)}
    assert imported == allowed, f"the MCP entry imports logic besides the commands: {sorted(imported - allowed)}"


# The helpers of `app/deps.py` an async route hands its command to: each calls it in a worker thread.
THREAD_HELPERS = {"in_password_slot", "in_a_thread"}


def _calls_a_command(node: ast.AST) -> bool:
    """Return whether the node calls a function of a `commands_*` or `workflows_*` module, as the routes name them."""
    return (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name) and node.func.value.id.startswith(("commands_", "workflows_")))


def test_an_async_route_calls_its_command_in_a_thread():
    # An async route is on the server's one loop, so a command it calls there holds every other request.
    # Mutation: `upload_attachment` calls its command with no `in_a_thread`; this test fails by name.
    tree = ast.Module(body=[node for path in route_files() for node in ast.parse(path.read_text(encoding="utf-8")).body],
                      type_ignores=[])
    routes = [node for node in ast.walk(tree) if isinstance(node, ast.AsyncFunctionDef)]
    assert len(routes) >= 5, "the guard read too few async routes"
    in_a_thread = {id(call) for helper in ast.walk(tree)
                   if isinstance(helper, ast.Call) and isinstance(helper.func, ast.Name)
                   and helper.func.id in THREAD_HELPERS
                   for argument in helper.args if isinstance(argument, ast.Lambda)
                   for call in ast.walk(argument) if _calls_a_command(call)}
    assert len(in_a_thread) >= 5, "the guard saw too few commands called in a thread"
    on_the_loop = sorted({route.name for route in routes for call in ast.walk(route)
                          if _calls_a_command(call) and id(call) not in in_a_thread})
    assert on_the_loop == [], f"an async route calls a command on the server's loop: {on_the_loop}"


def test_the_committed_openapi_matches_the_server():
    from app.main import create_app

    committed = json.loads((ROOT / "web" / "openapi.json").read_text(encoding="utf-8"))
    # through JSON, as tools/openapi.py prints it: the comparison is of parsed values, so key order and line endings
    # cannot make it flaky
    built = json.loads(json.dumps(create_app(serve_web=False).openapi()))
    assert len(built["components"]["schemas"]) >= 30, "the guard read too few schemas"
    assert committed == built, "a REST answer changed: run `npm run types` in web/ and commit web/openapi.json"


# The command tests: the folder where a test calls a command by name.
COMMAND_TESTS = ROOT / "api" / "tests" / "commands"


def _called_commands(source: str) -> set[tuple[str, str]]:
    """Return the (module, function) of the commands a test file calls by name; a package's are keyed by the package."""
    tree = ast.parse(source)
    packages = {path.parent.name for path in APP.glob(f"*/{PACKAGE_COMMANDS}")}
    in_packages = {(package, function) for package in packages
                   for module, function in _calls_into(f"app.{package}", tree, tree) if module == "commands"}
    return _calls_into("app.workflows", tree, tree) | in_packages


def _calls_into(package: str, tree: ast.Module, scope: ast.AST) -> set[tuple[str, str]]:
    """Return the (module, function) of `package` that `scope`, a part of the module `tree`, calls by name.

    A call counts through an alias of the module (`from app.tickets import commands as x` then `x.f()`) or through the
    function imported by name (`from app.tickets.commands import f` then `f()`), whatever the alias.
    """
    modules, functions = {}, {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == package:
            modules.update({a.asname or a.name: a.name for a in node.names})
        elif isinstance(node, ast.ImportFrom) and node.module and node.module.startswith(package + "."):
            functions.update({a.asname or a.name: (node.module.rsplit(".", 1)[1], a.name) for a in node.names})
    called = set()
    for node in ast.walk(scope):
        if not isinstance(node, ast.Call):
            continue
        if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) \
                and node.func.value.id in modules:
            called.add((modules[node.func.value.id], node.func.attr))
        elif isinstance(node.func, ast.Name) and node.func.id in functions:
            called.add(functions[node.func.id])
    return called


def test_every_command_is_exercised():
    public = public_commands()
    assert {"create_ticket", "act_on_ticket", "ticket_page", "ticket_list"} <= {name for _, name in public}, \
        "the guard did not find the ticket functions"
    sources = list(COMMAND_TESTS.glob("test_*.py"))
    assert sources, "the guard found no test under api/tests/commands"
    called = set().union(*(_called_commands(p.read_text(encoding="utf-8")) for p in sources))
    assert not public - called, f"commands no test under api/tests/commands calls by name: {sorted(public - called)}"
    # the reader must tell a call of the command from a call of the engine function of the same name
    sample = "from app.tickets import commands as c\nfrom app.tickets import tickets\nc.create_ticket(1)\ntickets.act_on_ticket(1)\n"
    assert _called_commands(sample) == {("tickets", "create_ticket")}


def _constructs_timeline_events(tree: ast.Module) -> bool:
    """Return whether a module builds a TimelineEvent: a call of the class, or an insert into its table."""
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", None)
        if name == "TimelineEvent":
            return True
        if name == "insert" and any(isinstance(a, ast.Name) and a.id == "TimelineEvent" for a in node.args):
            return True
    return False


def test_the_timeline_has_one_writer():
    modules = parse_modules()
    assert "app.tickets.lifecycle" in modules and len(modules) >= 15, "the guard read too few modules"
    # the reader must see a construction, and an insert, and not a mere mention
    assert _constructs_timeline_events(ast.parse("TimelineEvent(ticket_id=1)"))
    assert _constructs_timeline_events(ast.parse("m.TimelineEvent(ticket_id=1)"))
    assert _constructs_timeline_events(ast.parse("insert(TimelineEvent).values(a=1)"))
    assert not _constructs_timeline_events(ast.parse("select(TimelineEvent)"))
    writers = {name for name, tree in modules.items() if _constructs_timeline_events(tree)}
    # transfer.py imports the class to restore a project's history row by row (`model(**values)` for every table): that
    # is restoring history, not making it, and it never names the class in a call
    assert writers == {"app.tickets.lifecycle"}, f"modules that write the timeline besides the lifecycle: {writers}"


# ── the one write path of the bell ──


def _writes_notifications(tree) -> bool:
    """Return whether a module builds a Notification, or inserts into its table by name or by raw SQL."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", None)
            if name == "Notification":
                return True
            if name == "insert" and any(
                    getattr(a, "id", getattr(a, "attr", None)) == "Notification" for a in node.args):
                return True
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and "insert into notifications" in                 node.value.lower():
            return True
    return False


def test_nothing_writes_notifications_but_notify():
    modules = parse_modules()
    assert "app.infrastructure.bell" in modules and len(modules) >= 15, "the guard read too few modules"
    # the reader must see a construction, an insert and a raw statement, and not a mere mention
    assert _writes_notifications(ast.parse("Notification(kind='x')"))
    assert _writes_notifications(ast.parse("m.Notification(kind='x')"))
    assert _writes_notifications(ast.parse("session.execute(insert(Notification).values(a=1))"))
    assert _writes_notifications(ast.parse("session.execute(text('INSERT INTO notifications (kind) VALUES (1)'))"))
    assert not _writes_notifications(ast.parse("select(Notification)"))
    writers = {name for name, tree in modules.items() if _writes_notifications(tree)}
    assert writers == {"app.infrastructure.bell"}, f"modules that write the bell besides `notify`: {writers}"


# ── the one write path of the queue ──


def _writes_messages(tree) -> bool:
    """Return whether a module builds a Message, or inserts into its table by name or by raw SQL."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", None)
            if name == "Message":
                return True
            if name == "insert" and any(
                    getattr(a, "id", getattr(a, "attr", None)) == "Message" for a in node.args):
                return True
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and "insert into messages" in node.value.lower():
            return True
    return False


def test_nothing_writes_messages_but_queue():
    modules = parse_modules()
    assert "app.identity.messages" in modules and len(modules) >= 15, "the guard read too few modules"
    # the reader must see a construction, an insert and a raw statement, and not a mere mention
    assert _writes_messages(ast.parse("Message(kind='x')"))
    assert _writes_messages(ast.parse("m.Message(kind='x')"))
    assert _writes_messages(ast.parse("session.execute(insert(Message), [{}])"))
    assert _writes_messages(ast.parse("session.execute(text('INSERT INTO messages (kind) VALUES (1)'))"))
    assert not _writes_messages(ast.parse("select(Message)"))
    writers = {name for name, tree in modules.items() if _writes_messages(tree)}
    assert writers == {"app.identity.messages"}, f"modules that write the queue besides `queue`: {writers}"


def _writes_the_log(tree) -> bool:
    """Return whether a module builds a CheckEvent or CheckEventLanguage, or inserts into its table by name or raw SQL."""
    names = {"CheckEvent", "CheckEventLanguage"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", None)
            if name in names:
                return True
            if name == "insert" and any(getattr(a, "id", getattr(a, "attr", None)) in names for a in node.args):
                return True
        if isinstance(node, ast.Constant) and isinstance(node.value, str) \
                and re.search(r"insert\s+into\s+check_event", node.value, re.IGNORECASE):
            return True
    return False


def test_nothing_writes_the_check_log_but_record():
    modules = parse_modules()
    assert "app.checks.check_log" in modules and len(modules) >= 15, "the guard read too few modules"
    # the reader must see a construction, an insert and a raw statement, and not a mere mention
    assert _writes_the_log(ast.parse("CheckEvent(kind='x')"))
    assert _writes_the_log(ast.parse("m.CheckEventLanguage(check_event_id=1)"))
    assert _writes_the_log(ast.parse("session.execute(insert(CheckEvent).values(a=1))"))
    assert _writes_the_log(ast.parse("session.execute(text('INSERT INTO check_events (kind) VALUES (1)'))"))
    assert not _writes_the_log(ast.parse("select(CheckEvent)"))
    writers = {name for name, tree in modules.items() if _writes_the_log(tree)}
    assert writers == {"app.checks.check_log"}, f"modules that write the check log besides `record`: {writers}"


def _writes_the_security_log(tree) -> bool:
    """Return whether a module builds a SecurityEvent, or inserts into its table by name or by raw SQL."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", None)
            if name == "SecurityEvent":
                return True
            if name == "insert" and any(
                    getattr(a, "id", getattr(a, "attr", None)) == "SecurityEvent" for a in node.args):
                return True
        if isinstance(node, ast.Constant) and isinstance(node.value, str) \
                and re.search(r"insert\s+into\s+security_events", node.value, re.IGNORECASE):
            return True
    return False


def test_nothing_writes_the_security_log_but_record():
    modules = parse_modules()
    assert "app.infrastructure.security_log" in modules and len(modules) >= 15, "the guard read too few modules"
    # the reader must see a construction, an insert and a raw statement, and not a mere mention
    assert _writes_the_security_log(ast.parse("SecurityEvent(event_type='x')"))
    assert _writes_the_security_log(ast.parse("m.SecurityEvent(event_type='x')"))
    assert _writes_the_security_log(ast.parse("session.execute(insert(SecurityEvent).values(a=1))"))
    assert _writes_the_security_log(ast.parse("session.execute(text('INSERT INTO security_events (at) VALUES (now())'))"))
    assert not _writes_the_security_log(ast.parse("select(SecurityEvent)"))
    writers = {name for name, tree in modules.items() if _writes_the_security_log(tree)}
    assert writers == {"app.infrastructure.security_log"}, f"modules that write the security log besides `record`: {writers}"


def test_every_event_a_service_writes_by_name_is_a_listed_type():
    # a type handed to add_event as a literal is a copy of the list; the lifecycle's rows are listed by derivation
    found = []
    for path in sorted((Path(lifecycle.__file__).parent).glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "attr", getattr(node.func, "id", None)) == "add_event":
                third = node.args[3] if len(node.args) > 3 else None
                if isinstance(third, ast.Constant):
                    found.append((path.stem, third.value))
    assert ("tickets", "child_opened") in found, "the guard read too few calls"
    assert [pair for pair in found if pair[1] not in TICKET_EVENT_TYPES] == []


def test_the_check_state_has_one_writer():
    # Modifiability: `check_states` is written by state._write alone, so a change, its
    # state and its totals move together or not at all; and the rules it is written by are read there alone
    modules = parse_modules()
    assert "app.rounds.state" in modules and len(modules) >= 15, "the guard read too few modules"
    sample = ast.parse("insert(CheckState)\ndelete(CheckState).where(x)\nupdate(m.CheckState)\nselect(CheckState)")
    assert _writes(sample, "CheckState") == 3
    writers = {name for name, tree in modules.items() if _writes(tree, "CheckState")}
    assert writers == {"app.rounds.state"}, f"modules that write check_states besides state: {writers}"
    ledgers = {name for name, tree in modules.items() if _writes(tree, "RoundProgress") or _calls(tree, "upsert")}
    assert ledgers == {"app.rounds.state"}, f"modules that move round_progress besides state: {ledgers}"
    readers = {name for name, tree in modules.items()
               if any(_calls(tree, rule) for rule in ("step_progress", "result_by_the_rule"))}
    assert readers == {"app.rounds.state"}, f"modules that work a check's state out by the rules: {readers}"


def _holds_by_membership(tree: ast.AST) -> bool:
    """Return whether a module reads a part's holder against a membership: a `holder_id` compared with a `person_id`,
    in a module that names `Membership`. The rule of who holds a check."""
    def compares(node):
        return {getattr(side, "attr", None) for side in (node.left, *node.comparators)} >= {"person_id", "holder_id"}

    return (any(isinstance(n, ast.Name) and n.id == "Membership" for n in ast.walk(tree))
            and any(isinstance(n, ast.Compare) and compares(n) for n in ast.walk(tree)))


def test_the_holder_is_worked_out_in_one_place():
    # Analysability: who holds a check is the rule over the parts, said once in
    # holders.held; a second place that reads a part's holder against the memberships would drift from it, as the
    # stored holder did
    modules = parse_modules()
    assert "app.rounds.holders" in modules and len(modules) >= 15, "the guard read too few modules"
    assert _holds_by_membership(ast.parse("M = aliased(Membership)\ndef f():\n    x = M.person_id == part.holder_id"))
    assert not _holds_by_membership(ast.parse("y = Membership.person_id == Ticket.assignee_id"))
    readers = {name for name, tree in modules.items() if _holds_by_membership(tree)}
    assert readers == {"app.rounds.holders"}, f"modules that work out who holds a check besides holders: {readers}"


# The engine calls that can make a check counted in a running round, as (file of app.checks, function): creating
# checks, editing one, turning one or a place on, accepting drafts.
_JOINING_CALLS = frozenset({("checks", "create_check"), ("checks", "create_batch"), ("checks", "create_many"),
                            ("checks", "update_check"), ("checks", "rewrite_unclear_check"),
                            ("checks", "set_check_active"), ("tree", "set_node_active"), ("drafts", "accept")})


def test_a_command_that_can_join_a_round_tells_its_holders():
    # A command that calls one of `_JOINING_CALLS`, under any alias, tells the
    # holders through `joins.tell_after` or `joins.tell_new`, nested functions and lambdas included. Mutations: in
    # workflows/checks.set_check_active, call the engine alone (`return engine.check_out(engine.set_check_active(
    # ctx.session, ctx.person, code, active))`); in workflows/checks.py, a function that calls
    # `checks_engine.create_check` alone. Each fails naming its function.
    acts, silent = [], []
    for path in command_files():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for function in tree.body:
            if not isinstance(function, ast.FunctionDef):
                continue
            called = _calls_into("app.checks", tree, function)
            if called & _JOINING_CALLS:
                acts.append(f"{path.name}:{function.name}")
                if not _calls_into("app.rounds", tree, function) & {("joins", "tell_after"), ("joins", "tell_new")}:
                    silent.append(f"{path.name}:{function.name}")
    assert len(acts) >= 7, f"the guard found too few acts that can join a round: {acts}"
    assert silent == [], silent


def test_no_read_counts_the_check_states():
    # A round's totals are balances, never counted on a read; the guard was added after a
    # draft counted them
    modules = parse_modules()
    assert "app.rounds.state" in modules and len(modules) >= 15, "the guard read too few modules"
    assert _counts(ast.parse("x = select(CheckState.node_id, func.count()).group_by(CheckState.node_id)"), "CheckState")
    assert not _counts(ast.parse("x = select(RoundProgress.total).group_by(RoundProgress.node_id)"), "CheckState")
    counters = {name for name, tree in modules.items() if name != "app.rounds.state" and _counts(tree, "CheckState")}
    assert not counters, f"modules that count check_states on a read: {counters}"


def _counts(tree: ast.AST, model: str) -> int:
    """Return how many simple statements name the model and group, count or sum (never a block, which holds many)."""
    def counts(node: ast.AST) -> bool:
        return isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and (
            node.func.attr == "group_by"
            or (node.func.attr in ("count", "sum") and getattr(node.func.value, "id", None) == "func"))

    def names(node: ast.AST) -> bool:
        return getattr(node, "id", getattr(node, "attr", None)) == model

    return sum(1 for statement in ast.walk(tree)
               if isinstance(statement, (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.Expr, ast.Return))
               and any(map(names, ast.walk(statement))) and any(map(counts, ast.walk(statement))))


def _writes(tree: ast.AST, model: str) -> int:
    """Return how many insert(), update() and delete() calls name the model as their first argument."""
    return sum(1 for node in ast.walk(tree)
               if isinstance(node, ast.Call) and getattr(node.func, "id", getattr(node.func, "attr", None))
               in ("insert", "update", "delete") and node.args
               and getattr(node.args[0], "id", getattr(node.args[0], "attr", None)) == model)


def test_the_ball_has_one_reader():
    # Analysability: whose turn a ticket is is read by ball.ticket_ball alone; a second reader
    # would drift from the rule the owner set, as the role a status gave the ball did
    modules = parse_modules()
    assert "app.tickets.ball" in modules and len(modules) >= 15, "the guard read too few modules"
    sample = ast.parse("ticket_ball(t, o, team)\nball.ticket_ball(t, o, team)\nball_holder(s)")
    assert _calls(sample, "ticket_ball") == 2
    callers = {name for name, tree in modules.items() if _calls(tree, "ticket_ball")}
    assert callers <= {"app.tickets.ball"}, f"modules that work out whose turn it is besides the ball: {callers}"
    gone = {name for name, tree in modules.items()
            if any(isinstance(n, ast.Attribute) and n.attr == "ball_with" for n in ast.walk(tree))}
    assert not gone, f"the role that held the ball is read again: {gone}"


def _lines_matching(pattern: str) -> dict[str, list[str]]:
    """Return, for each source file under api/app, its lines that match the pattern, as {"app/x.py": ["12: …"]}."""
    found = {}
    for path in sorted(APP.rglob("*.py")):
        lines = [f"{n}: {line.strip()}" for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1)
                 if re.search(pattern, line)]
        if lines:
            found[path.relative_to(APP.parent).as_posix()] = lines
    return found


def test_the_results_of_a_round_have_one_condition():
    # Analysability: "this result row counts in this round" is written in counted.result_in alone, so the latest row,
    # a lifted block and a result per product language change one place;
    # a block waiting in a running round too (`.in_(` escaped the first pattern)
    pattern = r"Result\.round_id\s*(==|\.in_\()"
    found = _lines_matching(pattern)
    assert "app/rounds/counted.py" in found, "the guard did not find the one condition"
    assert (re.search(pattern, "Result.round_id  == rnd.id") and re.search(pattern, "Result.round_id.in_(ids)")
            and not re.search(pattern, "Round.id == Result.round_id"))
    others = {path: lines for path, lines in found.items() if path != "app/rounds/counted.py"}
    assert not others, f"a result row's round is compared outside counted.result_in; use result_in: {others}"
    # counted.py composes which results count and reads them by language. reports.py names the language on the report.
    language = r"\bResult\.product_language_id\b"
    read = _lines_matching(language)
    assert "app/rounds/counted.py" in read, "the guard did not find the one condition on a result's language"
    allowed = {"app/rounds/counted.py", "app/reports/reports.py"}
    others = {path: lines for path, lines in read.items() if path not in allowed}
    assert not others, f"a result's product language is compared outside counted.py; use its conditions: {others}"
    assert set(read) == allowed, f"a result's product language is no longer read in: {sorted(allowed - read.keys())}"


def test_where_a_ticket_was_found_is_composed_once():
    # Analysability: the round a ticket was found in is read through found.found_round alone; four
    # engines each joined it by hand before, and "My tasks" would have been a fifth. It is now the ticket's
    # column, read there alone; the join by hand stays refused.
    pattern = (r"Ticket\.found_round_id\b|Result\.id\s*==\s*Ticket\.opened_by_result_id"
               r"|Ticket\.opened_by_result_id\s*(==|\.in_\()")
    found = _lines_matching(pattern)
    assert re.search(pattern, "Result.id == Ticket.opened_by_result_id") and re.search(pattern, "Ticket.opened_by_result_id.in_(x)")
    assert re.search(pattern, "Ticket.found_round_id == 3")
    assert set(found) <= {"app/tickets/found.py"}, f"where a ticket was found is joined by hand: {found}"
    assert "app/tickets/found.py" in found, "the guard did not find the one composition"


def test_a_running_rounds_check_is_composed_once():
    # Analysability: "the check is in this running round" (its scope, and one of its languages) is composed in
    # progress.in_running_round alone; a copy of it drifted from in_scope once already.
    # Its languages' part is counted.takes_a_language.
    pattern = r"(?<!def )\btakes_a_language\(|languages_taken\([^)]*\)\s*>\s*0"
    found = _lines_matching(pattern)
    assert "app/rounds/progress.py" in found, "the guard did not find the one composition"
    assert re.search(pattern, "takes_a_language(round_id)") and not re.search(pattern, "def takes_a_language(round_id)")
    assert len(found["app/rounds/progress.py"]) == 1 and set(found) == {"app/rounds/progress.py"}, (
        f"a running round's check is composed outside progress.in_running_round: {found}")


def test_no_count_reads_the_projects_active_languages():
    # Analysability: a round counts by its own languages; the project's active languages are read
    # where a round starts and where the settings keep them, never by a count, which would let a change of the
    # settings change a round
    pattern = r"\b(ProductLanguage|language|product_language)\.is_active\b"
    found = _lines_matching(pattern)
    assert "app/rounds/rounds.py" in found, "the guard did not find where a round takes its languages"
    # check_languages.py: "all" means every active language, so the check's count and the languages it would take in a
    # round started now meet the project's languages there, in the module that owns the check's choice
    allowed = {"app/rounds/rounds.py", "app/projects/product_languages.py", "app/checks/check_languages.py"}
    others = {path: lines for path, lines in found.items() if path not in allowed}
    assert not others, f"the project's active languages are read outside the round's start and the settings: {others}"


def test_a_checks_languages_are_read_in_one_place():
    # Analysability: which product languages a check takes in a round is said in counted.takes_in_round alone, with its
    # grouped form counted.takes_a_language; a count that read a check's choice
    # itself would drift from it. The check's own engine (checks.py)
    # and its languages (check_languages.py) read the choice to show it and to keep it; the check log (`check_log.py`)
    # copies the choice into its line.
    pattern = r"\b(Check|check)\.languages\b"
    found = _lines_matching(pattern)
    assert "app/rounds/counted.py" in found, "the guard did not find the one condition"
    assert re.search(pattern, "choice = select(check.languages)") and not re.search(pattern, "check.languages_x")
    allowed = {"app/rounds/counted.py", "app/checks/check_languages.py", "app/checks/checks.py",
               "app/checks/check_log.py"}
    others = {path: lines for path, lines in found.items() if path not in allowed}
    assert not others, f"a check's languages are read outside counted.takes_in_round: {others}"


def test_no_engine_looks_up_the_running_round():
    # Analysability: a command picks the round once, with rounds.round_for, and hands it down; the
    # round in view changed that one function, and no function looks "the" running round up any more
    picks = _lines_matching(r"\bdef round_for\(")
    assert list(picks) == ["app/rounds/rounds.py"], f"the guard did not find the one picker: {picks}"
    pattern = r"\b(running_round|current_round)\("
    looks = _lines_matching(pattern)
    assert re.search(pattern, "x = running_round(session)") and not re.search(pattern, "running_rounds(session)")
    assert not looks, f"a round is looked up outside rounds.round_for; take it from there in the command: {looks}"


def test_no_engine_counts_today_in_utc():
    # A person's today is their zone's, through accounts.today_of or the account's zone; `.date()` of a UTC moment
    # in an engine is a today in UTC. The scan proves it read the engines.
    engines = engine_files()
    assert len(engines) > 30 and APP / "identity" / "accounts.py" in engines
    hits = [f"{p.name}:{n}" for p in engines for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
            if re.search(r"(utcnow\(\)|\bnow)\.date\(\)", line)]
    assert hits == []


def test_a_checks_languages_have_one_writer():
    # Modifiability: which product languages a check is checked in is written by checks/check_languages.py alone,
    # so "all" stays a rule and never turns into a row per language. The model defines the class and
    # the transfer restores rows by name.
    pattern = r"\bCheckLanguage\("
    found = _lines_matching(pattern)
    assert "app/checks/check_languages.py" in found, "the guard did not find the one writer"
    assert re.search(pattern, "session.add(CheckLanguage(check_id=1))") and not re.search(pattern, "delete(CheckLanguage)")
    allowed = {"app/checks/models.py", "app/checks/check_languages.py", "app/transfer/transfer.py"}
    others = {path: lines for path, lines in found.items() if path not in allowed}
    assert not others, f"a check's languages are written outside checks/check_languages.py: {others}"


def test_a_rounds_scope_is_read_in_one_place():
    # Analysability: what a round's scope holds is read by rounds/progress.py alone, so every count,
    # the tree, "save and next" and the recording rule agree on which checks a round has. rounds.py writes the scope and
    # reads it once more, for the overlap of a new round with a running one; the transfer
    # restores its rows. The model defines the tables.
    pattern = r"\bRoundScope(Node|Check)\b"
    found = _lines_matching(pattern)
    assert "app/rounds/progress.py" in found, "the guard did not find the one reader"
    assert re.search(pattern, "select(RoundScopeCheck.round_id)") and not re.search(pattern, "round_scope_checks")
    allowed = {"app/rounds/models.py", "app/rounds/progress.py", "app/rounds/rounds.py", "app/transfer/transfer.py"}
    others = {path: lines for path, lines in found.items() if path not in allowed}
    assert not others, f"a round's scope is read outside rounds/progress.py: {others}"


def test_no_answer_says_by_itself_what_a_person_may_do():
    # Analysability: what a person may do in a project is said once, by the frame's allowed_commands;
    # a field of an answer of its own (`can_…`) would be a second answer. A ticket's actions are a ticket's,
    # `allowed_actions`, which this does not read.
    from pydantic import BaseModel

    import app.admin.shapes as admin_shapes
    import app.checks.shapes as checks_shapes
    import app.infrastructure.shapes as shapes
    import app.identity.shapes as identity_shapes
    import app.projects.shapes as projects_shapes
    import app.reports.shapes as reports_shapes
    import app.rounds.shapes as rounds_shapes
    import app.tickets.shapes as tickets_shapes
    import app.views.shapes as views_shapes

    models = [m for module in (identity_shapes, projects_shapes, shapes, checks_shapes, rounds_shapes, tickets_shapes,
                               views_shapes, reports_shapes, admin_shapes)
              for m in vars(module).values()
              if isinstance(m, type) and issubclass(m, BaseModel)]
    assert len(models) > 50 and "Bootstrap" in {m.__name__ for m in models}, "the guard read too few answers"
    own = sorted(f"{m.__name__}.{field}" for m in models for field in m.model_fields if field.startswith("can_"))
    assert not own, f"an answer says by itself what the person may do; read the frame's allowed_commands: {own}"


def _first_parameter(module: str, name: str):
    """Return the annotation of a command's first parameter, or None for a command that takes no parameter."""
    parameters = list(inspect.signature(command_function(module, name)).parameters.values())
    return parameters[0].annotation if parameters else None


def _calls(tree: ast.AST, name: str) -> int:
    """Return how many calls of a function of this name the code makes, as `name(…)` or as `module.name(…)`."""
    return sum(isinstance(node, ast.Call) and getattr(node.func, "attr", getattr(node.func, "id", None)) == name
               for node in ast.walk(tree))


def test_a_command_takes_a_proven_person_or_none():
    # Reusability: an entry proves who asks, once, and no command proves it again. A command whose row in PERMISSIONS
    # is not OPEN takes a proven person, alone or inside a project's world; a command whose row is OPEN takes
    # neither. The rule is read from the table, so it keeps no list.
    from app.projects.world import InProject
    from app.identity.proven import ProvenPerson
    from app.infrastructure.permissions import OPEN, PERMISSIONS

    commands = public_commands()
    assert len(commands) > 80, "the guard read too few commands"
    proven_forms = (InProject, ProvenPerson, "InProject", "ProvenPerson")
    takes = {name: _first_parameter(module, name) in proven_forms for module, name in commands}
    is_open = {name: PERMISSIONS[name].who == OPEN for _module, name in commands}
    # the guard must tell the two kinds apart: most commands take a proven person, and some take none
    assert sum(takes.values()) > 60 and sum(is_open.values()) >= 10, "the guard told no command apart"
    wrong = sorted(name for name in takes if takes[name] == is_open[name])
    assert not wrong, ("a command whose row is OPEN takes a proven person, or one whose row is not OPEN takes none: "
                       f"{wrong}")


def test_the_session_has_one_reader():
    # Reusability: a session is read from its cookie in one place, the proof an entry asks for (`person_of_session`).
    modules = parse_modules()
    assert "app.identity.proven" in modules and len(modules) >= 15, "the guard read too few modules"
    # the reader must see a call, written either way, and not a mention or another function's name
    sample = ast.parse("account_of(s, t, n)\nengine.account_of(s, t, n)\naccount_of_person(s, 1)\nx = account_of")
    assert _calls(sample, "account_of") == 2
    readers = {name: _calls(tree, "account_of") for name, tree in modules.items() if _calls(tree, "account_of")}
    assert readers == {"app.identity.proven": 1}, f"modules that read a session from its cookie: {readers}"
    # and that one call sits in person_of_session, not in another function of the file
    reader = [n for n in modules["app.identity.proven"].body
              if isinstance(n, ast.FunctionDef) and n.name == "person_of_session"]
    assert reader and _calls(reader[0], "account_of") == 1, "the session is not read in person_of_session"


def test_nothing_deletes_a_result_or_its_steps():
    # No delete on any path: a result's correction is a new row, and its steps and attachments stay
    pattern = r"delete\((Result|StepResult|ResultAttachment)\b"
    assert re.search(pattern, "session.execute(delete(StepResult).where(x))")
    assert not re.search(pattern, "session.execute(delete(ResultValue))")
    found = _lines_matching(pattern)
    assert not found, f"a result, its steps or its attachments are deleted: {found}"


def test_only_the_removal_of_abandoned_attachments_deletes_an_attachment():
    # No delete on any path, but an attachment nothing links (tickets/models.py's list)
    pattern = r"delete\(Attachment\b"
    assert re.search(pattern, "session.execute(delete(Attachment).where(x))")
    assert not re.search(pattern, "delete(AttachmentKind)")
    found = _lines_matching(pattern)
    assert list(found) == ["app/infrastructure/attachments.py"] and len(found["app/infrastructure/attachments.py"]) == 1, found


def test_every_advisory_lock_key_is_its_own():
    # A job's lock that shares another's key makes the two wait for each other, or lets one through. Every
    # module-level `*_LOCK = <int>` in app and in the tests holds a key no other one holds (the tests' locks share the
    # test database with the app's).
    keys = {}
    for path in [*APP.rglob("*.py"), *(ROOT / "api" / "tests").rglob("*.py")]:
        for node in ast.parse(path.read_text(encoding="utf-8")).body:
            if (isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                    and node.targets[0].id.endswith("_LOCK") and isinstance(node.value, ast.Constant)
                    and isinstance(node.value.value, int)):
                keys.setdefault(node.value.value, []).append(f"{path.name}:{node.targets[0].id}")
    read = [name for names in keys.values() for name in names]
    assert len(read) >= 6 and "kept.py:KEPT_LOCK" in read, "the guard read too few locks"
    assert not [names for names in keys.values() if len(names) > 1], keys


def test_the_project_write_lock_is_waited_for_in_one_module():
    # The project's write lock (CONTEXT.md), its key and its wait-then-read are written once, in
    # projects/write_lock.py. Elsewhere a write calls `hold_write_lock`, or `hold_and_read` to read a row again after the
    # wait; no module names the key, nor waits inside its own `no_autoflush` block. Mutation: give
    # checks/checks.held_check back its own block (`with session.no_autoflush:`, `state.hold_write_lock(session)`,
    # `get_check`, `session.refresh`); this fails naming checks.py.
    home = APP / "projects" / "write_lock.py"
    assert "def hold_and_read" in home.read_text(encoding="utf-8"), "the guard did not find the lock's module"
    keys, waits, blocks = [], [], 0
    for path in APP.rglob("*.py"):
        if path == home:
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Name) and node.id == "WRITE_LOCK"
                    or isinstance(node, ast.Attribute) and node.attr == "WRITE_LOCK"
                    or isinstance(node, ast.alias) and node.name == "WRITE_LOCK"):
                keys.append(f"{path.name}:{node.lineno}")
            if isinstance(node, ast.With) and "no_autoflush" in ast.unparse(node).partition("\n")[0]:  # its `with` line
                blocks += 1
                if any(isinstance(call, ast.Call) and ast.unparse(call.func).endswith("hold_write_lock")
                       for call in ast.walk(node)):
                    waits.append(f"{path.name}:{node.lineno}")
    assert blocks >= 1, "the guard read no `no_autoflush` block"  # lifecycle.transition keeps one
    assert keys == [], keys
    assert waits == [], waits

def test_only_the_request_reader_names_the_authorization_header():
    # The token must reach no log: one function in each entry reads the header (`deps.no_agent_token` for REST,
    # `mcp_entry._proven` for MCP), and nothing else in the app names it, so nothing else can print it.
    sources = {path.relative_to(API_ROOT).as_posix(): path.read_text(encoding="utf-8").lower()
               for path in sorted((API_ROOT / "app").rglob("*.py"))}
    assert len(sources) >= 30, "the guard read too few files"
    assert [name for name, source in sources.items() if "authorization" in source] == ["app/deps.py", "app/mcp_entry.py"]


# The routes whose command checks or hashes a password: each runs it in a slot. A route
# that joins them joins this list.
PASSWORD_ROUTES = {("post", "/api/first-run/admin"), ("post", "/api/sign-in"),
                   ("post", "/api/invitations/{link}/account"), ("post", "/api/sign-up"),
                   ("post", "/api/sign-up-links/{link}"), ("post", "/api/reset-links/{link}"),
                   ("put", "/api/me/email"), ("put", "/api/me/password")}


def _handlers() -> dict[tuple[str, str], str]:
    """Return each route of the app by method and path, with the name of its function."""
    from app.main import create_app

    contexts = [context for route in create_app(serve_web=False).routes
                for context in (route.effective_route_contexts() if hasattr(route, "effective_route_contexts")
                                else [route])]
    return {(method.lower(), context.path): context.endpoint.__name__
            for context in contexts for method in getattr(context, "methods", None) or ()}


def test_the_routes_that_reach_a_password_are_the_list():
    handlers = _handlers()
    assert PASSWORD_ROUTES <= set(handlers), PASSWORD_ROUTES - set(handlers)
    functions = {node.name: node for path in route_files()
                 for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
                 if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
    slotted = {name for name, node in functions.items()
               if any(isinstance(call, ast.Call) and getattr(call.func, "id", None) == "in_password_slot"
                      for call in ast.walk(node))}
    assert slotted == {handlers[route] for route in PASSWORD_ROUTES}
    assert all(isinstance(functions[name], ast.AsyncFunctionDef) for name in slotted)


# ── every command asks the policy, and no engine compares a role ──


def _asked_names(function: ast.FunctionDef) -> set[str]:
    """Return the command names a function hands to the policy: `permissions.require(..., "name")` or a runner's "name"."""
    asked = set()
    for node in ast.walk(function):
        if isinstance(node, ast.Call) and getattr(node.func, "attr", getattr(node.func, "id", None)) in (
                "require", "signed_in"):
            asked |= {a.value for a in node.args if isinstance(a, ast.Constant) and isinstance(a.value, str)}
    return asked


def test_every_command_asks_the_policy_under_its_own_name():
    # a row nobody asks for would protect nothing, and a name that is another command's row would protect with the wrong
    # one
    checked = 0
    for path in command_files():
        for node in ast.parse(path.read_text(encoding="utf-8")).body:
            if isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
                assert node.name in _asked_names(node), f"{path.stem}.{node.name} does not ask the policy for itself"
                checked += 1
    assert checked > 40, "the guard read too few commands"
    # the reader must tell a call that asks from one that does not
    sample = ast.parse('def a(ctx):\n    permissions.require(ctx.person, ctx.roles, "a")\ndef b(ctx):\n    pass').body
    assert _asked_names(sample[0]) == {"a"} and _asked_names(sample[1]) == set()


def _role_strings(source: str) -> list[str]:
    """Return the role codes written as strings in the code of a module, docstrings and relationship names left out.

    A model's `back_populates="owner"` names the other side of a relationship (an agent's owner), not a role.
    """
    tree = ast.parse(source)
    docstrings = {id(node.body[0].value) for node in ast.walk(tree)
                  if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef)) and node.body
                  and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant)}
    relationships = {id(node.value) for node in ast.walk(tree) if isinstance(node, ast.keyword)
                     and node.arg == "back_populates"}
    return [node.value for node in ast.walk(tree)
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value in catalog.ROLE_CODES
            and id(node) not in docstrings | relationships]


def test_no_service_compares_a_role():
    # the table (permissions.py) and the catalog are the places a role is named; an engine asks them
    named_here = {APP / "infrastructure" / "permissions.py", APP / "infrastructure" / "catalog.py"}
    paths = sorted(set(engine_files()) - named_here)
    assert len(paths) > 15 and any(p.stem == "lifecycle" for p in paths), "the guard read too few modules"
    assert APP / "identity" / "accounts.py" in paths
    found = {p.relative_to(APP).as_posix(): _role_strings(p.read_text(encoding="utf-8")) for p in paths}
    assert not {name: roles for name, roles in found.items() if roles}, "an engine names a role"
    # the reader must see a comparison, and not a docstring
    assert _role_strings('def f(roles):\n    return "owner" in roles') == ["owner"]
    assert _role_strings('"""The owner."""\ndef f():\n    """owner"""') == []
    assert _role_strings('x = relationship(back_populates="owner")') == []


def test_the_servers_counts_are_worded_as_the_uis():
    # A form changed in web/src/i18n and not in COUNTS fails here, by its name and language.
    for lang in ("en", "ar"):
        ui: dict[str, dict[str, str]] = {}
        for name, form, words in UI_COUNT.findall((ROOT / "web" / "src" / "i18n" / f"{lang}.ts")
                                                  .read_text(encoding="utf-8")):
            ui.setdefault(name, {})[form] = words
        for name, forms in COUNTS.items():
            assert forms[lang] == ui[name], (name, lang)


def _top_level_imports(path: Path) -> set[str]:
    """Return the first name of every module a source file imports."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module.split(".")[0])
    return names


def test_services_do_not_import_fastapi():
    # Mutation: add `import fastapi` to app/views/rows.py; this names rows.py.
    services = engine_files()
    assert len(services) > 50 and APP / "infrastructure" / "db.py" in services, "the guard read too few services"
    assert APP / "identity" / "accounts.py" in services
    assert [p.name for p in services if {"fastapi", "starlette"} & _top_level_imports(p)] == []


def test_routers_raise_no_inline_http_errors():
    # Mutation: add `raise HTTPException(404)` to a module's routes.py; this goes red.
    assert [path.name for path in route_files() if "HTTPException" in path.read_text(encoding="utf-8")] == []


def test_every_raised_error_code_is_in_the_catalog():
    # Mutation: raise DomainError("NOT_A_CODE") in a service; this names its file and the code.
    from app.infrastructure.errors import ERROR_CATALOG

    for path in APP.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Call) and getattr(node.func, "id", None) == "DomainError" and node.args
                    and isinstance(node.args[0], ast.Constant)):
                assert node.args[0].value in ERROR_CATALOG, (path.name, node.args[0].value)
