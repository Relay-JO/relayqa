---
paths:
  - "api/app/**"
  - "web/src/**"
---

# Architecture

The principles the code is built to. Each one has a definition, the rules it takes in this code, the reason, and the
check that fails when a rule breaks. A change that would break a rule says so before it starts.

The first five are the maintainability characteristics of ISO/IEC 25010. Deep modules, complexity and performance
complete them. A guard written `::name` is in `api/tests/guards/test_architecture.py`.

## Modularity

**Definition:** the code is made of parts that depend on each other little, so a change to one barely touches the
others.

- No import cycle between the modules of `api/app`. An import inside a function counts.
  Checked by: `::test_no_import_cycles`.
- A UI page imports no other page. What two pages share lives in a component or a `lib` file.
  Checked by: `web/src/test/pageImports.test.ts`.
- A UI module (`web/src/modules/<module>/`) imports no other module, and no file outside `modules/` imports one,
  the three registries aside: `components/AppRoutes.tsx`, `i18n/en.ts` and `i18n/ar.ts`. What two modules share lives
  in `components/` or `lib/`.
  Checked by: `web/src/test/pageImports.test.ts`.
- A module of ADR 0008 never imports a module above it. What it needs from above takes the form the need decides:

  | The need | The form |
  |---|---|
  | a fact a higher module owns | the caller passes the value |
  | an event higher modules must react to | a signal |
  | one act that writes in two modules or more | a workflow, which coordinates and decides nothing |
  | a data shape | it lives with the lowest module that takes it |

  The layers are `LAYERS` in `api/app/composition.py`, lowest first; two packages of one layer import neither each
  other. The files at the top of `api/app` and each package's `routes.py` and `tools.py` are the entry layer, above
  them all. No package imports a `_` file or a `_` name of another package.
  Checked by: `::test_no_package_imports_a_higher_layer_its_own_layer_or_a_private_name`.

**Why:** a cycle, an upward import, a page imported by another, or a module imported by another makes every
change ripple through the parts it joins; a form set by the need solves each case one way.

## Analysability

**Definition:** a reader finds why the code behaves as it does in one place. Every rule is written once, and every
other place derives from it, never copies it.

- A ticket action's name is defined once; every other copy derives from it.
  Checked by: `::test_ticket_action_names_are_defined_once`.
- The UI derives the wire from `web/src/lib/apiSchema.ts`: every call's path, method, body and answer, every stub of the
  tests' stand-in, and every closed list the server holds (roles, kinds, statuses, refusal codes). None is written by
  hand in `web/src`.
  Checked by: `::test_the_committed_openapi_matches_the_server`, `web/src/test/apiSchema.test.ts`,
  `npm run typecheck` over `web/src/lib/wire.ts`, `web/src/test/wireTypes.test.ts`.
- The MCP tools' reference, `docs/reference/mcp-tools.md`, derives from the door's own tools (their names, descriptions,
  read marks and arguments) by `tools/mcp_reference.py`, and each tool's example sits in
  `docs/reference/mcp-examples.json`. Nobody edits the page by hand.
  Checked by: `api/tests/guards/test_mcp_reference.py`.
- The server map, `docs/server-map.md`, derives from `LAYERS`, each package's docstring and the mapped tables and keys
  by `tools/server_map.py`. Nobody edits the page by hand.
  Checked by: `api/tests/guards/test_server_map.py`.
- A request's round is picked once, by `rounds.round_for`, and handed down.
  Checked by: `::test_no_engine_looks_up_the_running_round`.
- Which result rows count is said once, in `counted.result_in` and `counted.counted_result`.
  Checked by: `::test_the_results_of_a_round_have_one_condition`.
- Which product languages a check takes in a round is said once, in `counted.takes_in_round` and
  `counted.languages_taken`; for a closed round, by the check log as it stood at the close. No count reads the
  project's active languages.
  Checked by: `::test_no_count_reads_the_projects_active_languages`, `::test_a_checks_languages_are_read_in_one_place`,
  `api/tests/commands/test_round_languages.py`.
- A running round's check (in its scope, taking one of its languages) is said once, in `progress.in_running_round`; a
  closed round's, in `progress.counted_at_close`. A block waiting for a ticket is said once, in
  `counted.block_waiting_for`.
  Checked by: `::test_a_running_rounds_check_is_composed_once`, `::test_the_results_of_a_round_have_one_condition`.
- A check's state in a round (whether the round counts it, its counted result, partial, walked, finished) is worked out
  at each change and stored once the check has a result, by `rounds/state.py` alone; every read looks it up. Each
  state row holds its check's choice of languages, written with it, and a closed round keeps it as its close found it
  (`CheckState.languages`, `counted.took_at_close`).
  Checked by: the end of every test, `_state_follows_the_history` in `api/tests/conftest.py` (`state.differences`);
  `::test_the_check_state_has_one_writer`.
- A round's totals (its progress at each place, by holder) are balances that each change moves, in its own
  transaction, by `rounds/state.py` alone. No read counts them.
  Checked by: the end of every test (`state.balance_differences`); `::test_no_read_counts_the_check_states`.
- A write writes the fact it adds and the balances of the places it touches, never a row per check for a fact about a
  place or a round.
  Checked by: `api/tests/commands/test_check_state.py::test_a_running_round_keeps_a_row_for_a_check_with_a_result_alone`;
  `api/tests/performance/test_budget.py::test_a_round_start_keeps_its_budget` and
  `::test_a_language_added_to_a_round_keeps_its_budget`.
- The project's write lock, its key and its wait-then-read live in one module, so a round's writers wait for each other.
  Checked by: `::test_the_project_write_lock_is_waited_for_in_one_module`,
  `api/tests/commands/test_round_write_serialization.py`.
- Who holds a check is the newest part over it not given back, worked out in `holders.held` for the checks a read draws
  or a write touches.
  Checked by: `::test_the_holder_is_worked_out_in_one_place`.
- An act that can make a check counted in a running round tells its holders through one call of `joins`.
  Checked by: `::test_a_command_that_can_join_a_round_tells_its_holders`.
- What a person may do is read from `PERMISSIONS` alone: the frame's `allowed_commands` for the project, and each thing
  a person acts on in a pool (a ticket, a round, a check in a round) carries its own `allowed_actions`, from the same
  table with the person's relations to it and its lock. No answer carries a permission of its own.
  Checked by: `::test_no_answer_says_by_itself_what_a_person_may_do`, `web/src/test/roundActions.test.ts`,
  `api/tests/commands/test_pools.py::test_a_check_offers_and_accepts_what_its_lock_admits` and
  `::test_a_check_neither_offers_nor_accepts_what_its_lock_refuses`.

**Why:** a rule written twice drifts: one copy changes and the other goes on answering the old way.

## Modifiability

**Definition:** a change is made in a few known places, without breaking what works.

- A new command is one function, its row in `PERMISSIONS` and its name in both languages, and its row in the isolation
  table when it takes a project. The row and the name sit in its module's share (`app/<module>/permissions.py`,
  `app/<module>/copy.py`) when the module is a package, else in `api/app/infrastructure/permissions.py` and
  `api/app/infrastructure/i18n.py`; the composition root (`app/composition.py`) assembles the shares, and a key written
  twice stops the server at its start. No engine compares a role by hand. The files every other kind of change edits
  outside its module are in `CONTRIBUTING.md` § Where a change goes.
  Checked by: `api/tests/pure/test_assembly.py`; `api/tests/pure/test_permissions.py`
  (`::test_every_command_has_a_permission_row`, `::test_every_command_has_a_name_in_both_languages`, and the tests of each
  kind of row, such as `::test_a_project_row_refuses_a_human_with_none_of_its_roles_naming_the_command_and_the_roles`);
  `::test_every_command_asks_the_policy_under_its_own_name`, `::test_no_service_compares_a_role`;
  `api/tests/commands/test_isolation.py` (`::test_the_command_table_covers_every_command`,
  `::test_no_command_reaches_another_project`).
- A new ticket status is one row in `catalog.TICKET_STATUSES` and the migration that seeds it. A new ticket action is
  one row in the lifecycle table (`api/app/tickets/transitions.py`), its row in `PERMISSIONS`
  (`api/app/tickets/permissions.py`), its name in both languages (`ACTION_NAMES` in `api/app/tickets/copy.py`), and,
  when it writes an event type no row wrote before, its row in `web/src/lib/ticketEvents.ts`.
  Checked by: `api/tests/commands/test_ticket_matrix.py::test_every_cell_matches_the_golden_matrix`,
  `api/tests/commands/test_lifecycle.py::test_one_row_is_all_a_new_action_needs`,
  `api/tests/pure/test_lifecycle.py::test_every_line_a_row_owes_has_its_writer`, the type of `TICKET_EVENTS`
  (`npm run typecheck`) and `web/src/lib/ticketEvents.test.ts`.
- The timeline, the ball and the security log each have one writer or reader.
  Checked by: `::test_the_timeline_has_one_writer`, `::test_the_ball_has_one_reader`,
  `::test_nothing_writes_the_security_log_but_record`.
- A new write in the UI is one call in `web/src/lib/apiClient.ts` and its row in the table of what each write makes
  stale (`web/src/lib/stale.ts`). A screen reloads nothing by itself.
  Checked by: the type of `STALE` (`npm run typecheck`), `web/src/test/stale.test.ts`, and
  `web/src/test/tickets.test.tsx` "an action on a ticket sends the write and the frame…".
- A new page is one row in the table of pages (`web/src/lib/pages.ts`) and its element in
  `web/src/components/AppRoutes.tsx`. No address is written by hand.
  Checked by: the types of `PAGES` and `ELEMENTS` (`npm run typecheck`), `web/src/lib/pages.test.ts`,
  `web/src/test/addresses.test.ts`, `web/src/test/routes.test.ts`.

**Why:** a place the rule does not name is a place a change forgets.

## Testability

**Definition:** every behaviour can be proven by a test, through the interface its callers use.

- Every command is exercised in-process by a test that calls it by name.
  Checked by: `::test_every_command_is_exercised` (from `api/tests/commands/`).

**Why:** a command no test calls can break with the build still green.

## Reusability

**Definition:** the logic is written once and serves every entry: REST, MCP and the tests.

- An entry composes and never decides. The REST entry (each module's `routes.py`, `app/workflows/routes.py` among them)
  imports nothing from the logic but `app.workflows`, and each module's `commands` and `shapes`, besides `fastapi` and
  `app.deps`.
  Checked by: `::test_rest_entry_imports_only_commands`.
- An entry proves who asks, once, and no command proves it again. A command whose row in `PERMISSIONS` is not `OPEN`
  takes a proven person, alone or inside a project's world; a command whose row is `OPEN` takes neither.
  Checked by: `::test_a_command_takes_a_proven_person_or_none`.
- A session is read from its cookie in one place: `accounts.account_of` is called from `proven.person_of_session`
  (`api/app/identity/proven.py`) alone.
  Checked by: `::test_the_session_has_one_reader`.

**Why:** the MCP entry has no cookie and no form; logic tied to one entry cannot serve the other.

## Deep modules

**Definition:** a module is deep when a small interface hides much behaviour, and shallow when its interface is nearly
as complex as what it does. The interface is everything a caller must know to use the module: its signature, and also
its order of calls, its errors and its side effects. In this code, a package's `commands.py` is the deep interface: an entry
calls one command, and the rules, the permissions, the state and the balances stay behind it.

- A new function, class or layer hides something its callers would otherwise have to know. Apply the deletion test:
  delete it in thought. If the complexity vanishes, it was a pass-through; if it reappears in its callers, it earns its
  place.
- A function that only forwards its arguments to another of the same shape is merged into its caller or its callee.
- A design decision (a format, a rule, an order of steps) lives in one module. Two modules that both know it leak it;
  bring it together in one place.
- Split code by the knowledge each part hides, not by the order its steps run.
- Hard work goes inside the module, not onto its callers: a simple interface matters more than a simple implementation.
- A seam, an interface with something swappable behind it, exists only when two adapters exist, such as the real one
  and the tests' one. With one adapter it is indirection, and goes.
- Size alone is no reason to split: a module stays whole while it hides one decision. A file past about 1,000 lines is
  decomposed.

**Why:** a shallow layer adds to what a reader must learn and hides nothing, and every change then crosses it.

Checked by: the review. No test can judge depth, so this principle is guidance.

## Complexity

**Definition:** a function stays small enough to read, and to cover with tests, in one go.

- No function above McCabe complexity 10.
  Checked by: ruff `C90` with `max-complexity` in `ruff.toml`, run by
  `api/tests/guards/test_lint.py::test_ruff_finds_no_function_above_the_complexity_limit`.

**Why:** each branch is a path a test must cover; past ten, the paths outgrow the tests.

## Performance

**Definition:** the work a page or a command does is bounded by what it shows, never by the size or the age of the
project. The targets, how and when they are measured are in `.claude/rules/testing.md` § 9.

- A page's or a command's query count does not grow with rows.
  Checked by: `api/tests/commands/test_query_counts.py` (every public command, the set read from the package).
- A command reads each fact once and hands it down: the caller passes the value, never a cache. No statement is sent
  twice with the same values unless a write, a new transaction or the wait for the project's write lock came between.
  Checked by: `api/tests/commands/test_query_counts.py::test_no_command_sends_a_read_twice` (every public command).
- A read's work is bounded by the window, the period or the page it shows, and served by an index that holds that
  bound. It does not grow with the project's history. The exceptions are a closed list:
  - The admin's projects page (`GET /api/admin/projects`) counts every project's rows. Why: one admin reads it, and a
    kept count costs more to hold right than the read costs.
  - A round's report (`GET /api/p/{slug}/rounds/{round_id}/report`) carries every ticket of each check it lists. Why:
    the report shows each check's tickets whole.
  Checked by: the kept project's doubled history, older than every window (`api/tests/performance/large_project.py`),
  under every ceiling of `api/tests/performance/test_budget.py`.
- A page loads with one request: one read for what it shows, beside the frame's reads (the session, the lookups, the
  project's frame, its counts, the bell), which load once when the app or the project opens. Never a request per
  project, card or row. A page whose design adds data extends its one read.
  Checked by: `web/src/test/oneRequest.test.tsx`; a move between pages, `web/src/test/oneFrame.test.tsx`.
- A read an act needs (a dialog's list, the search, a preview) is sent by the act, not by the page's load.
  Checked by: `web/src/test/oneRequest.test.tsx`.
- A write reloads the frame's counts, and the frame's shell only when it changes what the shell holds.
  Checked by: the type of `STALE` in `web/src/lib/stale.ts` (`npm run typecheck`), and `web/src/test/tickets.test.tsx`
  "an action on a ticket sends the write and the frame…".
**Why:** the tool must stay fast on the large project of `.claude/rules/testing.md` § 9 and years of history.

## Data ownership

**Definition:** each table has one owning module, and only that module writes it.

- A table's owner is the package whose `models.py` declares it. A row built, an insert, update or delete statement, a
  column set on a loaded row, and a loaded row deleted are each a write, made by the package of the newest frame under
  `api/app`. A copy of rows with no decision is not a write by another module: the migrations and the archive import
  (`transfer.import_project` and what it calls).
  Checked by: `api/tests/one_writer.py`, installed by `api/tests/conftest.py` over the whole suite: a non-owner's write
  fails the test that made it, naming the table, its owner, the writer and the kind;
  `api/tests/database/test_harness.py::test_a_write_to_a_table_another_package_owns_fails_naming_both`.

**Why:** a table two modules write holds a rule in two places, and one of them drifts.

## No list of exceptions

Every guard asserts "none": no known violation is listed beside it. A list hides a violation the build should report.
The review holds this; no test reads the guards for such a list.
