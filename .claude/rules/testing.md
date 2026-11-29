---
paths:
  - "api/tests/**"
  - "web/src/**/*.test.*"
  - "web/src/test/**"
---

# Tests

How a server test is written here, in one way; § 10 is the web's page test. Each clause states its rule, the check
that fails when the rule breaks, and why.

## 1. A behaviour is tested at the lowest layer where it shows

The folders, what each one gets and why each matters:
[`CONTRIBUTING.md` § How the suite is laid out](../../CONTRIBUTING.md#how-the-suite-is-laid-out).

A business rule is proven once, at the command. A refusal's status is the catalog's (`ERROR_CATALOG`), so an entry
test of a refusal proves only what the entry adds. Project isolation and permissions are proven at the command and at
both entries, because each has its own mechanism.

Checked by: a fixture outside its folder is not found (`client` in `commands/`, `world` in `entries/`, `raw_db`
outside `database/`); `pure/conftest.py` fails a test that asks for a database. Which layer shows a behaviour: the
review.

**Why:** a rule proven once, at its lowest layer, is changed in one test.

## 2. A test gets only what it asks for

The database comes with `project`, `build`, `world`, `client` or `raw_db`; nothing gives it by default.

Checked by: a test that reaches the database without asking connects to `NO_DATABASE_URL` and fails on its first
statement, within 2 s (`connect_timeout=2` in the URL):
`api/tests/database/test_harness.py::test_a_test_that_asks_for_nothing_reaches_no_database`.

**Why:** a test that gets the whole tool by default hides what it depends on, and pays for what it never reads.

## 3. Data is built with `build`, through the commands

- `api/tests/build.py` is the one way to build: one method a command, defaults for what a test does not read. A shape
  it lacks is added to it, with a docstring that says what it builds and its test in `commands/test_build.py`, never
  written in a test file.
  Checked by: the review.
- A fixture or helper in a test file names a step of that file alone and builds nothing `build` builds.
  Checked by: the review.
- HTTP is an entry to test, never a way to build.
  Checked by: the review.
- No row is written past the commands. The exceptions are a closed list:
  - the budget's bulk rows (`performance/large_project.py`), which the state check covers;
  - a test person's account (`build.account`), which no command gives an existing person.

  No test writes a row of a shape from before `1.0.0`: no install holds one.
  Checked by: `raw_db` is defined in `database/conftest.py` alone; `performance/` imports it.

**Why:** data built through the commands is the data the product makes, so a test reads what an install holds.

## 4. Each database test has its own copy, commits for real, and ends with the state check

Every test that asks for the database gets a copy of the worker's template, commits like the product does, and the
state check compares the stored state with the history after it. Never turn it off; never roll back to isolate.

Checked by: `api/tests/database/test_harness.py` proves each copy fresh and separate
(`test_each_database_is_fresh_and_separate`) and the check alive
(`test_the_state_check_names_a_stored_state_no_write_posted`). That `api/tests/conftest.py`'s `database` calls it
after every test: the review.

**Why:** a rolled-back write never meets the commit, the lock and the state check that a real write meets.

## 5. Arrange, Act, Assert, in straight lines

- Arrange with `build`; Act with one command, one request or one tool call (two at one moment with `twice_at_once`);
  Assert what a person or the agent would see. One behaviour a test, named after it (`.claude/rules/code-style.md`,
  Test function).
- A table of cases is `pytest.mark.parametrize`, one case a row; no `for` or `if` decides what is asserted. A loop that
  builds is fine; a condition inside a stand-in a test patches in is the stand-in's.
- No `assert all(...)` or `assert any(...)`: compare the projected list with the expected one.
- A guard that walks every route or every command builds its world once and walks its table in one loop: it collects
  each row's problems under the row's number and name, and asserts the list empty (`assert failures == []`), so each
  failing row is printed by its name: one case a row would copy the database once a row, and check no row more.

Checked by: the review.

**Why:** an assertion in a loop, a condition or an `all(...)` hides the element that fails.

## 6. A negative test needs exactly one mechanism

A test that asserts something did **not** happen ("nothing was written", "404", "no row leaked") asserts the default
state of the world, so it passes for any reason, including ones unrelated to the rule it was written for. It counts only
when exactly one mechanism in the code produces that outcome in its setup.

- **Count the mechanisms** that actually prevent the outcome, not the ones you expect to. One: the test is sensitive.
  More than one: suspect it until a mutation proves otherwise. The warning sign is the rule and an incidental guard
  living in different files.
- **Set up every other condition to pass:** the person holds the other permissions, the row is in the test's project,
  its state allows the act; the rule under test is the one thing broken.
- **Prove it by mutation:** break the rule alone, run the test, watch it fail; then restore the code. A test that stays
  green does not test the rule, whatever its name says.
- **Pair it with its positive twin:** the same request on data where the outcome must happen, so a wrong path or a
  malformed body cannot pass as a refusal.
- **Never remove or reorder a protection to make a test sensitive.** Layers that refuse the same act (the policy, the
  project's isolation, the state) are intended: clause 1 proves isolation and permissions at the command and at both
  entries. When another layer always hides the rule, test the rule at the layer where it stands alone.

Checked by: the review.

**Why:** a test of something that did not happen passes by default, so only a mutation shows it tests its rule.

## 7. Marks are registered

pytest runs with `strict = true`: an unknown mark is an error. The one mark is `performance`.

Checked by: pytest itself, at collection.

**Why:** a mistyped mark selects nothing, and the tests it should select run, or stay out, unseen.

## 8. Tests run on `test-db` only

The test suite creates and drops databases, so it never shares a server with data that matters. It runs on the
compose service `test-db` (its own port, volume, user and password). Test settings never hold the real database's
password.

Checked by: `api/tests/pg.py` stops the run, before it creates or drops a database, when the server of
`RELAYQA_TEST_DATABASE_URL` does not carry the setting `relayqa.test_db=on` that `test-db` starts with
(`api/tests/database/test_harness.py::test_the_suite_stops_on_a_server_that_does_not_say_it_is_test_db`). Its cleanup
drops only databases of its own name form (`test_an_idle_database_of_another_name_is_not_a_leftover`).

**Why:** isolation by name is not isolation: a cleanup that chose test databases by their names once dropped two real
databases on the same container. The server's setting decides where the suite runs; the name form only narrows what
its cleanup drops there.

## 9. Performance is measured at three levels

The tool is built for a large project: 50,000 checks, 5 product languages, 400 past rounds, 30 testers and 2,000
tickets. On it, a page answers within 300 ms and a save within 200 ms on the server, and 60 saves at 1.5 a second keep
their p95 within 400 ms. One server is built to serve 50 people and 20 agents active at the same moment, each page
within 300 ms and each save within 200 ms at p95. The load test
(`cd api && .venv/Scripts/python -m tests.performance.load`, `--processes 2` for two) raises people and agents on the
large project, 10 and 4 a step, until a request fails or a p95 passes 1,000 ms. On an i7-5820K of 2014 (6 cores, the
client, the server and `test-db` on one machine, Linux), both miss the save's 200 ms from the first step (10 people and
4 agents: 321 ms with one process, 335 with two). One process keeps a page within 300 ms at 10 and 4, reaches 30 and 12
(about 9 requests a second) before the break, and breaks at 40 and 16; two processes keep a page within 300 ms up to
20 and 8, reach 60 and 24 (about 18 requests a second), and break at 70 and 28.
The request limit's effect (`--step 30 12 --agent-in-a-loop`, one process, the same machine): an agent calling in a loop
with no limit (303 calls a minute) moves the page's p95 from 429 ms to 774 ms and the save's from 564 ms to 862 ms; at
the agent's limit of 120 the page is 626 ms and the save 832 ms. No step breaks in the four runs.
Each level measures something the one before cannot, and runs only when a change can move what it measures.

| Level | What it holds | Where | When it runs |
|---|---|---|---|
| 1. Structure | a query count that does not grow with rows; one request a page | `api/tests/commands/test_query_counts.py`, `web/src/test/oneRequest.test.tsx`, `web/src/test/oneFrame.test.tsx` | with the full commands, before a pull request |
| 2. Work at size | each read's and act's shared buffers and answer's bytes on the large project; a project's steady saves | `api/tests/performance/` (`-m performance`) | before the pull request of a change that can move its numbers (below) |
| 3. Time | each page and save against the targets above, alone and under a load | the times level 2 prints; `api/tests/performance/load.py` | at a phase's close, and before a release |

**Level 2 runs on a change that can move its numbers:** a query, an index or a migration, what a write stores, a
shape an answer carries, `api/requirements.txt`, or `api/tests/performance/` itself. Code moved or renamed with these
unchanged does not run it: level 1 and the committed OpenAPI hold it.
**Why:** a run takes about an hour, and a measure that cannot move proves nothing.

**Who runs level 2:** a contributor whose change can move its numbers runs it when they can. One who cannot (it needs a
machine with Docker) says so in the pull request, and a maintainer runs it before the merge.
**Why:** CI never runs it (below), so a maintainer's run is the one a merge can count on.

**Level 2 fails on the work, not on the clock.** Each read and act has a ceiling of shared buffers and of bytes
(`test_budget.py::BUFFERS`, `::BYTES`): its measure + 10%. A change that moves one on purpose writes the new number
and its reason. The one clock it holds is the steady saves' p95, since a wait for a lock has no count.
**Why:** a page's time moves 15-20% between runs, so a clock hides a real loss the work shows.

**The large project is kept.** Level 2 measures on `relayqa_kept_large`, a template on `test-db` that each run reuses,
upgrades by the migrations, or builds again when `tests/performance/large_project.py` or `tests/build.py`
changes; its first line says which. Never build it by hand or drop it; a measure of your own copies it
(`CREATE DATABASE … TEMPLATE relayqa_kept_large`, then drop the copy). `RELAYQA_PERF_REBUILD=1` builds it again when a run says
the rules disagree with it.
**Why:** the build is most of a run.

**Level 2 measures the path an install takes.** The large project writes its bulk rows in SQL. When a change alters
what a write stores, the build writes it through the tool's own writer, or a check that fails compares it with the
rule (`state.differences`, run on the kept project each run).
**Why:** rows the tool no longer writes make a read look cheaper than any install sees it.

**Level 3 is read, not gated.** The times are compared with the targets above on a maintainer's machine; a time past
its target is a finding for the maintainers.

**CI never runs `api/tests/performance/`:** the large project is built and measured on a maintainer's machine alone, and
CI's `api` job leaves the folder out by its path.

Checked by: `api/tests/performance/test_kept_project.py`, `api/tests/performance/test_budget.py`;
`api/tests/guards/test_ci.py::test_the_guards_job_runs_the_folders_the_api_job_leaves_out`.

## 10. A page test opens its page inside the frame

A test of a page inside a project opens it with `openAt` (`web/src/test/openAt.tsx`): the app's providers, the frame,
and its five reads answered with the standard answers; the test gives the address, its pages and only the answers
that differ.

Checked by: `web/src/test/routes.test.ts`, "draws no page inside the project's frame by hand".

**Why:** the frame is stubbed in one place, so a change to the frame changes one file, not every page test.

The UI's tests run in jsdom: what only a real browser shows (the layout, a style that hides a control, a script the
browser refuses) is seen by a person's look in a browser, as `.claude/rules/ui.md` asks, and no test opens a browser
yet.

Checked by: the review.

**Why:** a browser test costs every contributor a browser to install and minutes on every run, more than it would
catch today.

## 11. Running

One file: `cd api && .venv/Scripts/python -m pytest tests/<folder>/test_<area>.py -n 0` (on Linux and macOS,
`.venv/bin/python`). Before the pull request: `CONTRIBUTING.md` § Before a merge. What the run needs and how the
workers share `test-db`: [`CONTRIBUTING.md` § Run the tests](../../CONTRIBUTING.md#run-the-tests).

## Guards

### A guard proves it read something

A guard that scans files, routes or rows first asserts it found what it scans (a file it must contain, a minimum
count).

Checked by: the review.

**Why:** a glob that matches nothing passes for the wrong reason.

### The guards live in `api/tests/guards/`

- A test that reads the repo's own files and holds a rule about them (the language, the names, the docstrings, the
  architecture, the commit messages, CI's workflow) is a guard: it lives in `api/tests/guards/`. A test of the
  product's or a tool's behaviour lives beside the others, even when it needs no database.
  Checked by: the review.
- A test outside it never imports a guard: what both read lives in `api/tests/app_source.py`.
  Checked by: `api/tests/guards/test_test_files.py::test_no_test_outside_the_guards_imports_a_guard`.

**Why:** guards in one folder are found by a contributor, and a product test tied to a guard's helpers breaks when the
guard changes.
