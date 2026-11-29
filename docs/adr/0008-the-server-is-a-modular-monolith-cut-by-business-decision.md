# The server is a modular monolith, cut by business decision, with tickets above rounds

`api/app` is cut into **modules**, each a package that owns one business decision and the tables that record it, if
any. The packages sit in one layer list: **infrastructure** at the bottom, then the modules identity, projects,
releases, checks, rounds and tickets, then the read side (views, reports, admin, transfer), then **workflows** on top.
The names are the glossary's (`CONTEXT.md` § The code's structure).

- **Dependencies point one way.** A module imports only lower layers. A name that starts with `_` never crosses a
  package. A module's `routes.py` and `tools.py` count as the entry layer: they compose commands and decide nothing.
- **Each module owns its data.** Each table has one owning module, and only it writes the table, by any of the three
  kinds of write: a row built, a column set on a loaded row, a statement. A copy of rows with no decision is not a write
  by another module: the migrations and the archive import (`transfer.import_project`).
- **Tickets sit above rounds.** Recording a result is the one act of rounds that reaches tickets; it goes through the
  record-result workflow. Closing a ticket lifts its blocks by a downward call.
- **A command whose act or answer needs a higher module is a workflow**, in `workflows/`, above every module: the
  cross-module acts, the commands whose answer reads a higher module, the check writes that name a related ticket and
  the check writes that answer with the rounds they joined.
- **A workflow coordinates and holds no rule.** It takes the project's write lock, calls the owners' public operations
  in order in one transaction, and answers with a shape the owner or the read side defines. It has no refusal code (each
  module holds its own share of the codes), no table, no shape and no query; it imports what an entry imports. Each
  decision stays with its owner, and a composed answer's read is a read-side function.
- **One signal, `ChecksChanged`.** A check write that moves a running round's state publishes it, and rounds reacts in
  the same transaction. Its handlers are listed in one place. Any other upward need is a workflow or a downward call.
- **The read side reads tables across modules** in one query, so a page stays one request. It owns no table; it writes
  only through the owners' operations, the archive import's copy aside (above).
- **Shared copy and lookups are written in shares.** Each module keeps its own permission rows, refusal codes and copy;
  infrastructure keeps what every module shares and assembles the shares at startup, refusing a key written twice.
- **Shapes and MCP tools sit in their module.** A shape goes to the lowest module that uses it.
- **A module's file exists only when it holds content:** no `tools.py` without a tool, no `models.py` without a table.

What the design does **not** have: no repository class, no port, no internal HTTP call, no message broker, no base class
a module must inherit, and no PostgreSQL schema per module.

We chose this because, without it, most changes edit a few central server files that every feature shares. A cut by
business decision keeps a rule's change inside its module, lets a contributor add a command inside one module with no
edit to a shared file beyond one line in a registry, and makes each boundary a test that turns the server suite red by
name. The cost: a feature that crosses modules still edits `workflows/`, and a new answer shape regenerates the committed
OpenAPI. One server, one database and one image stay ([ADR 0004](0004-one-self-hosted-server.md)).

## Consequences

- **Two checks guard the boundaries:** a layered import check
  (`test_no_package_imports_a_higher_layer_its_own_layer_or_a_private_name`: an upward import, or a `_` name across
  packages, is red by name) and a run-time one-writer check over the whole suite (`api/tests/one_writer.py`: a write by a
  module that does not own the table is red by name). Both read the structure itself, with no file map and no
  table-owner list in code.
- **`.claude/rules/architecture.md` states these rules, each with its check,** so no rule is written before something
  can fail it (`CLAUDE.md` § Rules that can fail).
- **Some commands sit in `workflows/`, not in their module,** so that their answer stays as it is on the wire.
- **A new module** adds its name to one layer of `LAYERS` in `app/composition.py` and its shares to `composition.py`'s
  lists; **a new table** needs no edit beyond its own module's `models.py`: the checks read the packages, and a table's
  owner is the package whose `models.py` declares it.

## Options discussed

- **Modules cut by the existing imports:** it keeps the boundaries the code grew with, and four of its
  modules would own no business decision.
- **Tickets below rounds:** closing a ticket would need another signal, which hides who reacts, or a transition
  workflow on every path that closes one, and tickets would read rounds' tables in many places.
- **Signals as the general way modules talk,** or a signal for a deleted product language: a signal hides who reacts;
  the one reaction a language delete has goes in its workflow.
- **A PostgreSQL schema per module:** strict isolation, but it breaks the one-request page read.
- **Answers cut to their module's data,** so those commands leave `workflows/`: it changes their answers on the wire and
  the tests that assert them.
- **The archive import split into a bulk insert per module:** the renumbering of ids, one decision, would spread over
  several modules.
