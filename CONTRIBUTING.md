# Contributing

How to change RelayQA without breaking its rules. For installing and running it, see the [README](README.md) and
the docs site's [Install and the first project](docs/guide/install.md) and [Run the tool](docs/guide/run-the-tool.md).
A maintainer is a person who merges pull requests into `main`. Before your first test, read [§ Tests](#tests).

## Language

- **Code, comments, docstrings, commit messages and test names are in English,** since the next developer may not read
  Arabic.
- **The Arabic UI copy lives in two places only:** the UI's `ar.ts` files (`web/src/i18n/ar.ts` and each module's
  `web/src/modules/<module>/i18n/ar.ts`) and the server's language files
  (`api/app/infrastructure/catalog.py`, `api/app/infrastructure/i18n.py`, `api/app/infrastructure/errors.py`, and each
  module's `api/app/<module>/copy.py`). A new
  UI text gets a key in `en.ts` and `ar.ts` together: in the `i18n/` of the module whose files alone read it, else in
  `web/src/i18n/` (the review holds where; the catalogs refuse a key written twice); a new rejection gets an English and an Arabic text in `ERROR_CATALOG`.
- **Arabic is also allowed in** values frozen in a migration (`api/alembic/versions/`) and in test fixtures, since the
  tool's users write their data in Arabic and the tests must prove that works.
- **Arabic is also allowed in** the docs site's Arabic (`docs/ar/`, its pages and its menus) and in the one source of
  the Arabic diagrams (`docs/diagrams/workflow.ar.html`), since they teach the tool to a reader of Arabic.
- **The plugin (`plugin/`) is English only**, except the trigger phrases in a skill's description.
- **Arabic text writes numbers in Western digits** (0–9) and the percent sign `%`, never Arabic-Indic ones, in the UI
  copy, the server's copy, `README.ar.md` and the pages under `docs/ar/`, so both languages show one form of digit.
  Project data keeps what the tester typed.
- **Project data is never translated:** check texts, notes and item titles stay as the tester wrote them.
- **Every other file is in English:** the docs, the decisions in `docs/adr/` and the glossary (`CONTEXT.md`), whose
  Arabic terms are the names the Arabic UI uses.
- **The teaching pages come in pairs, English the reference.** A change to an English one changes its Arabic pair in
  the same pull request, since a reader of Arabic learns the tool from it alone:

  | English | Arabic |
  |---|---|
  | `README.md` | `README.ar.md` |
  | `docs/index.md` | `docs/ar/index.md` |
  | `docs/guide/quickstart.md` | `docs/ar/guide/quickstart.md` |
  | `docs/guide/tutorial.md` | `docs/ar/guide/tutorial.md` |
  | `docs/guide/how-the-tool-works.md` | `docs/ar/guide/how-the-tool-works.md` |

  An Arabic page keeps its English page's sections, in order, with the same images in their Arabic versions and the
  same links, each to the Arabic page where one exists. It names the UI as the Arabic UI does. A heading takes its
  English heading's anchor (`{#next-steps}`), so one link and the language switch reach the same place in both.
  `README.md` holds one Arabic word, its link to `README.ar.md`.

Each language rule has a test that fails the build: `api/tests/guards/test_english_code.py` (which allows the language
files by their names), `web/src/i18n/noArabicInCode.test.ts`, `api/tests/pure/test_i18n.py`,
`web/src/i18n/glossaryCopy.test.ts` and `api/tests/guards/test_glossary_copy.py`. The review holds the rest: the
plugin's English and its trigger phrases, and that each Arabic teaching page says what its English pair says.

## Names and comments

How code is named and documented — the names per layer, and docstrings (Python) and TSDoc (TypeScript) on every module,
class, function and TypeScript type — is in [.claude/rules/code-style.md](.claude/rules/code-style.md). A domain concept takes its English
term from the glossary in [CONTEXT.md](CONTEXT.md), in every layer. The review holds these rules, and no test does, since no user
sees a form: ruff and ESLint show a name or a docstring that breaks them in the editor, with the Ruff and ESLint
extensions installed (`ruff.toml`, `web/eslint.config.js`).

## Architecture

The architecture's principles and the guards that hold them (import cycles, complexity, one definition per rule, the REST
entry's imports) are in [.claude/rules/architecture.md](.claude/rules/architecture.md). Every guard asserts none:
no guard keeps a list of exceptions (`.claude/rules/architecture.md` § No list of exceptions).

[The server map](docs/server-map.md) shows the modules of `api/app`, lowest layer first, what each owns and how its
tables join. It is written from the code (§ Before a merge).

A file directly under `api/app/` is the assembly (`main.py`, `composition.py`, `cli.py`) or the doors' shared kit
(`deps.py`, `mcp_entry.py`, `mcp_tools.py`); each module's doors are its own `routes.py` and `tools.py`.

## Where a change goes

Each kind of change edits its module's files and the files outside it that its row names, nothing more. The words
module, share, composition root and assembled table are the glossary's ([CONTEXT.md](CONTEXT.md) § The code's
structure).

| Change | In the module | Outside the module | Red when one is missed |
|---|---|---|---|
| A new command | what `.claude/rules/architecture.md` § Modifiability lists | what § Modifiability lists; a test under `api/tests/commands/` that calls it by name; its call in `_counts` (`api/tests/commands/test_query_counts.py`); its route's row in `ROUTES` (`api/tests/entries/rest/test_isolation.py`) for a project route, or in `ADMIN_ROUTES` (`test_admin.py`) for an admin route | § Modifiability's "Checked by"; `test_every_command_is_exercised`, `test_command_query_counts_do_not_grow_with_rows`, `test_the_route_table_covers_every_project_route`, `test_the_admin_route_table_covers_every_admin_route` |
| A command that needs several modules | none: it is a workflow | `api/app/workflows/<act>.py`, with the workflows' `routes.py`, `tools.py`, `permissions.py` and `copy.py`, and every row of a new command | the tests of a new command; `test_no_package_imports_a_higher_layer_its_own_layer_or_a_private_name`, when it is written in a module that imports a higher one |
| A new answer shape | its class in `shapes.py` | `web/openapi.json` and `web/src/lib/apiSchema.ts`, written by `npm run types` (§ Before a merge) | `test_the_committed_openapi_matches_the_server` |
| A new MCP tool | the tool in `tools.py` | its name in `TOOL_ORDER` (`api/app/mcp_entry.py`); for a tool that only reads, its name in the read-only set of `test_each_tool_says_whether_it_only_reads` (`api/tests/entries/mcp_door/test_door.py`); its example in `docs/reference/mcp-examples.json`, and the reference regenerated (§ Before a merge) | `test_the_door_lists_its_tools`: a name missing from `TOOL_ORDER` stops the door from building, so every door test errors; `test_each_tool_says_whether_it_only_reads`; `test_every_mcp_tool_has_an_example_that_fits_its_arguments`, `test_the_committed_mcp_reference_matches_the_server` |
| A new table | its class in `models.py` | a migration in `api/alembic/versions/` whose `down_revision` is the one head; two migrations at once need a merge revision. A module's first `models.py`: its import in `api/alembic/env.py`. The server map regenerated (§ Before a merge) | `test_the_migrations_build_exactly_the_models` (`api/tests/database/test_schema.py`); `test_the_committed_server_map_matches_the_code`; nothing turns red for `env.py`, but `alembic revision --autogenerate` then misses the module's tables |
| A new write in the UI | the screen that sends it | what § Modifiability lists | `npm run typecheck` (the type of `STALE`) |
| A new page | the page in `web/src/modules/<module>/pages/` | what § Modifiability lists | `npm run typecheck` (the types of `PAGES` and `ELEMENTS`) |
| A new module | its package `api/app/<module>/` and its UI folder `web/src/modules/<module>/` | its layer in `LAYERS` and its shares in `ASSEMBLED` (`api/app/composition.py`); its routers in `api/app/main.py`; its `add_tools` call in `api/app/mcp_entry.py`; one import and one spread in `web/src/i18n/en.ts` and in `ar.ts`; the server map regenerated (§ Before a merge) | `test_the_committed_server_map_matches_the_code`; the layered import test above, for a package outside `LAYERS`; `test_every_command_has_a_permission_row` and `test_every_command_has_a_name_in_both_languages`, for a share left out of `ASSEMBLED`; `test_the_door_lists_its_tools`, for a missed `add_tools`; `catalogShares.test.ts`, for a spread left out; the module's REST tests answer 404 without its routers |

A new UI text goes where § Language says. A test the map does not name is read the same way when it turns red: its
name says the rule it holds, its file's opening docstring or comment says what it protects, and the rule sits in
`.claude/rules/` with that test under its "Checked by".

## Set up for development

You need git, Python 3.14 and Node.js 24 (from 24.15), the versions CI and the image run, and Docker (Docker Desktop,
or Docker Engine with compose; check with `docker info`). Claude Code or Codex is for the plugin only
([plugin/README.md](plugin/README.md)).

Clone the repo, and from its folder:

```bash
cp .env.example .env                  # Windows: copy .env.example .env
```

`.env` is outside git. Change the passwords in it (**letters and digits only**: a password goes into a url, and a
character such as `@` or `/` breaks it), and make `RELAYQA_DATABASE_URL` and `RELAYQA_TEST_DATABASE_URL` carry the same
passwords as `RELAYQA_DEV_DB_PASSWORD` and `RELAYQA_TEST_DB_PASSWORD`.

The server runs outside Docker, against a database of its own, `dev-db`: a second compose project (`compose.dev.yaml`)
with its own port (55434), volume, user and password. Two terminals: the UI reloads on every save, and the server
restarts on every change.

```bash
cd api && python -m venv .venv && .venv/Scripts/pip install -r requirements-dev.txt     # once; macOS / Linux: .venv/bin/pip
docker compose -f compose.dev.yaml up -d dev-db                                         # the development database; from the repo root

# terminal 1: the server, from api/. It reads RELAYQA_DATABASE_URL from .env by itself
cd api && .venv/Scripts/python -m uvicorn app.main:app --port 8766 --reload

# terminal 2: the UI
cd web && npm install && npm run dev  # http://localhost:5180: API calls pass through to port 8766
```

Use <http://localhost:5180> while developing. The development server keeps its attachments in `data/` inside the repo,
which is outside git.

- **Development never runs against a tool's database.** The server migrates the database it points at on every start, so
  `RELAYQA_DATABASE_URL` in `.env` points at `dev-db` (`.env.example` has the line), and the server refuses to start when
  that line carries port 55432, where a tool from before 1.0.0 published its database. A tool installed from the run
  book is not touched: its `db` publishes no port, and Docker gives it its own url.
- **The whole tool from the source:** build the image under a local tag, `docker build -t relayqa:local .`, pack
  `deploy/` (`tar -czf relayqa-deploy.tar.gz -C deploy .`), and run the install on them, in a project and a folder of
  their own, so a tool you run is never touched. These are the settings the path uses:

  ```bash
  RELAYQA_ARCHIVE=$PWD/relayqa-deploy.tar.gz RELAYQA_IMAGE=relayqa RELAYQA_VERSION=local RELAYQA_DIR=../relayqa-source \
    RELAYQA_PORT=8770 COMPOSE_PROJECT_NAME=relayqa-source RELAYQA_NO_BROWSER=1 sh install.sh
  ```

  On Windows run `Get-Content -Raw install.ps1 | iex` after setting the same names with `$env:`. The tool starts in that
  folder, and `./relayqa.sh backup` (Windows: `.\relayqa.cmd backup`) backs it up. `python tools/admin_path.py
  relayqa:local` walks the admin's path (the install, a second install refused, backup, restore) the same way, and removes
  its project and folder: run it after a change to `deploy/`, the install scripts or the migrations.
- **Port 8766, not 8765:** a tool installed as "Install and the first project" says keeps running on 8765 while you develop.
- **The first run:** a database with no account asks for the admin. The server prints the setup code in terminal 1 and
  writes it to `data/setup-code.txt`. A restart keeps the same code until the admin exists. For a new code (one that
  leaked), delete the file and restart.
- **An empty development database:** from the repo root, `docker compose -f compose.dev.yaml down -v`, then
  `up -d dev-db` again. That deletes the development data only.
- **Email on the development server:** start Mailpit with `docker compose -f compose.dev.yaml up -d mailpit`. On "Tool
  settings" save the tool's address `http://localhost:5180`, the host `localhost`, the port `1025`, encryption none, no
  user name, and the sender `qa@localhost.test`. Every message shows at <http://localhost:8025>. The tool installed
  as "Install and the first project" says has no Mailpit.
- **The demo project** lives in a database of its own, `demo-db` (port 55435), never `db` and never `dev-db`. One
  command fills a fresh one with the project "Demo shop" (eight checks, a running round and a bug), two people and two
  agents, and prints each password and token once; it refuses a database that holds a project:

  ```bash
  docker compose -f compose.dev.yaml up -d demo-db                                     # from the repo root
  cd api && RELAYQA_DATABASE_URL=postgresql+psycopg://relayqa_demo:relayqa_demo@127.0.0.1:55435/relayqa_demo RELAYQA_DATA_DIR=../data-demo .venv/Scripts/python -m app.cli demo
  ```

  To open it, start the server of terminal 1 with the same two variables. An agent connects with one of the printed
  tokens, by the plugin (`RELAYQA_URL` and `RELAYQA_TOKEN`) or by hand:
  `claude mcp add --transport http demo http://127.0.0.1:8766/mcp --header "Authorization: Bearer <token>"`. To start it
  again from nothing: `docker compose -f compose.dev.yaml rm -sfv demo-db`, then `docker volume rm relayqa-dev_demodata`.
- **A port is taken:** `docker compose up` fails with "port is already allocated", or the development server reports
  the address in use, when something else uses 8766 (the development server), 55433 (`RELAYQA_TEST_DB_PORT`), 55434
  (`RELAYQA_DEV_DB_PORT`), 55435 (`RELAYQA_DEMO_DB_PORT`), 1025 (`RELAYQA_DEV_MAIL_PORT`) or 8025 (`RELAYQA_DEV_MAIL_PAGE_PORT`). Stop the other one
  (find it with `netstat -ano | findstr 8766`); a port that `.env` names can be changed there instead.

A development run keeps its data apart from the tool's:

| What | Where |
|---|---|
| The tests' databases | the Docker volume `relayqa_testdata`, container `test-db`. Disposable: the tests create and drop everything in it |
| The development database | the Docker volume `relayqa-dev_devdata`, container `dev-db`. Disposable |
| The demo project | the Docker volume `relayqa-dev_demodata`, container `demo-db`; its attachments in `data-demo/`. Invented data only: no real data enters it. Disposable |

### Turn on the hooks

Once per clone, turn on the hooks that check each commit message (§ Commit messages) and each document:

```bash
git config core.hooksPath .githooks
```

The second hook, `.githooks/pre-commit`, runs the docs-only guards of § Before a merge (`tools/docs_guards.py`, about
15 seconds) before a commit that stages a Markdown file or anything under `.scratch/`, and refuses the commit when one
fails, so a document never reaches `main` unchecked.

### The docs site

The user's guide and the reference are a VitePress site in `docs/`, with its own `package.json` and lock. Open it
locally, with live reload, from the repo's root:

```bash
cd docs && npm ci && npm run dev
```

- **A page** goes in `docs/guide/` (the user's guide) or `docs/reference/`, and opens with one sentence on who it is
  for. `docs/adr/`, `docs/design-system.md` and `docs/server-map.md` are the contributors' and stay out of the site.
- **The side menu** is the `sidebar` of `docs/.vitepress/config.mts`: a new page adds its row there.
- **A link is relative,** to a page (`./run-the-tool#backup-and-restore`) or to a file outside `docs/`
  (`../../plugin/README.md`), so it works on GitHub too; on the site, a link that leaves `docs/` opens the file on
  GitHub. Link outside `docs/` only where the reader needs that file.
- **The site's address,** its GitHub links and its wordmark come from `web/src/lib/product.json`, and its colours and
  fonts from the tool's `web/src/styles/tokens.css`; `docs/.vitepress/` writes none of them.

`npm run build` in `docs/` fails on a dead link between pages, naming it; CI's `docs` job runs it on every pull request.

#### Take the screenshots again

The READMEs and the site show the tool by screenshots in `docs/public/`, each in a light and a dark version, with the
wordmark, the three diagrams and the social card; the Arabic screenshots and diagrams are in `docs/public/ar/`. When a
screen changes, take them all again:

1. Start a tool that holds the projects, checks and tickets the shot list names, in the state the pages that show them
   tell, never a user's real one: a page the tool does not hold is taken as it draws its "not found".
2. Set the variables `RELAYQA_SHOTS_URL` (the tool's address), `RELAYQA_SHOTS_TESTER_EMAIL`,
   `RELAYQA_SHOTS_TESTER_PASSWORD`, `RELAYQA_SHOTS_OWNER_EMAIL` and `RELAYQA_SHOTS_OWNER_PASSWORD`.
3. Run `cd docs && npm run screenshots`. It drives the installed Chrome and stops, naming the variable, when one is
   missing. It takes the shots in English, and then, in Arabic, the ones an Arabic page shows. The one thing it saves in the tool is each person's UI
   language, which it puts back when it ends, also when a shot fails or you press Ctrl+C. A process killed outright
   leaves the language as it was at that moment: set it again on "My account".

The list of shots, each page's address and who signs in for it, lives in `docs/scripts/screenshots.mjs` alone; it
reads the UI's words from the UI's own catalogs. The three diagrams are drawn once in each language, in
`docs/diagrams/workflow.html` and `docs/diagrams/workflow.ar.html`, with the styles both read in
`docs/diagrams/workflow.css`, and the command cuts them from there. Look at every
image before the commit: no token, password or setup code is on a shot.

## Tests

The tests are part of the contract. [.claude/rules/testing.md](.claude/rules/testing.md) holds each rule of a test,
with the check that fails when it breaks and its reason, for a person and an agent alike. Read this section before your
first test: it says where a test goes, walks one from its folder to the merge, and links each rule it meets.

### How the suite is laid out

A behaviour is tested at the lowest layer where it shows
([testing.md § 1](.claude/rules/testing.md#1-a-behaviour-is-tested-at-the-lowest-layer-where-it-shows)). Each folder of
`api/tests/` is one layer, and gets only the fixtures its row names:

| The behaviour | Folder | It gets | Why it matters |
|---|---|---|---|
| a rule computed from values | `api/tests/pure/` | nothing | a wrong total, date or order shows on every page that computes it |
| a command or a read: its rule, refusals, project isolation, the state it posts; two writes at one moment | `api/tests/commands/` | `build`, `world`, `twice_at_once` | a rule is proven here once for every way in: a broken one lets a person do what the product refuses, or see another project's rows |
| what REST adds: status, the error body, cookie and origin, validation, headers, files, a route's wiring | `api/tests/entries/rest/` | `build`, `client`, a proof | the UI gets a wrong status or error text, or a request crosses the cookie and origin checks |
| what the MCP door adds: its tools and their schema, the agent token, a tool calling its command | `api/tests/entries/mcp_door/` | `build`, `client`, `call_tool` | the agent's tools break, or accept a call its token does not allow |
| the CLI: its arguments, exit code and printed reason | `api/tests/cli/` | `build`, `run_cli` | an admin's command exits wrong or prints no reason |
| a migration; what the database refuses by itself | `api/tests/database/` | `raw_db` | an upgrade breaks an install's data, or the database keeps a row the tool refuses |
| a rule about the repo's files | `api/tests/guards/` | nothing | the repo drifts from its rules: Arabic in code, a module that imports upward, a commit with no sign-off |
| size and work | `api/tests/performance/` | the large project | a page that is fast on a small project reads too much on a large one |

Each folder's `conftest.py` holds the fixtures of that folder alone: a fixture asked for in the wrong folder is not
found. The files at the root of `api/tests/` are shared by every folder:

| File | Its role |
|---|---|
| `conftest.py` | the fixtures every test can ask for (`database`, `project`, `build`, `clock`, `rich`), and the temporary data folder and mailbox every test gets |
| `build.py` | the one way a test builds its data: each method one command ([§ 3](.claude/rules/testing.md#3-data-is-built-with-build-through-the-commands)) |
| `pg.py` | the tests' PostgreSQL on `test-db`: one template database per run, and a fresh copy of it for each test |
| `one_writer.py` | fails, during the whole suite, a write to a table by a package that does not own it |
| `app_source.py` | reads the server's own source as syntax trees for guards and tests both, so a product test never imports a guard |
| `isolation.py` | the world the project isolation tests walk: a project with every text marked, and an intruder |
| `rich_project.py` | a project with every kind of data, for the tests that move or copy a whole project |
| `account_snapshot.py` | a clean copy of the admin's account, for the tests that arrange the same first run |
| `account_confirmations.py` | the email-confirmation scenarios that the command and the storage tests share |
| `mailbox.py` | the tests' sender: it keeps every message, so no test reaches a mail server |
| `workbook.py` | reads a report's Excel file as a person opens it: its sheets and their lines |

The UI's tests run with Vitest: a test sits beside its file (`*.test.ts`, `*.test.tsx`) or in `web/src/test/`, which
holds the shared helpers, such as `openAt.tsx` and `pageAnswers.ts`, and the tests that cross pages.
[testing.md § 10](.claude/rules/testing.md#10-a-page-test-opens-its-page-inside-the-frame) is their rule.

### A test, from start to merge

An example: an environment's name may not be blank. The test is
`test_a_blank_environment_name_is_refused` in `api/tests/commands/test_environments.py`.

1. **Pick the folder.** The refusal is a command's rule, so its test goes in `api/tests/commands/`, in the file of its
   area. It is proven once, there; a REST test of it would prove only what REST adds
   ([§ 1](.claude/rules/testing.md#1-a-behaviour-is-tested-at-the-lowest-layer-where-it-shows)).
2. **Ask for what the test needs:** `world` opens the project for a person, and `build` makes the data. Nothing else
   reaches the database ([§ 2](.claude/rules/testing.md#2-a-test-gets-only-what-it-asks-for)).
3. **Arrange with `build`:** `build.environment("Chrome")` makes one environment through its command, as the product
   makes it. No row is written by hand ([§ 3](.claude/rules/testing.md#3-data-is-built-with-build-through-the-commands)).
4. **Act with one command:** `with world("owner") as ctx:`, then `refused(...)` (from `tests/commands/conftest.py`)
   calls one command with a blank name and returns the refusal: `workflows_settings.add_environment`, and
   `rename_environment` as a second case of the same table. The owner holds every permission, so the blank name is the one thing broken
   ([§ 5](.claude/rules/testing.md#5-arrange-act-assert-in-straight-lines),
   [§ 6](.claude/rules/testing.md#6-a-negative-test-needs-exactly-one-mechanism)).
5. **Assert what a person sees:** the refusal's code is `ENVIRONMENT_NAME_REQUIRED`, and the list still reads
   `Chrome` alone. The blank names are a table of cases (`pytest.mark.parametrize`), never a loop
   ([§ 5](.claude/rules/testing.md#5-arrange-act-assert-in-straight-lines)). The test's name says the behaviour, in
   English ([code-style.md](.claude/rules/code-style.md)).
6. **Pair it with its positive twins:** `test_an_owner_adds_an_environment` and `test_an_owner_renames_an_environment`
   write a name and find it listed, so a wrong call cannot pass as a refusal ([§ 6](.claude/rules/testing.md#6-a-negative-test-needs-exactly-one-mechanism)).
7. **See it fail once:** remove the check in `_checked_name` (`api/app/projects/environments.py`) that raises
   `ENVIRONMENT_NAME_REQUIRED`, run the file, watch the test fail by its name, then restore the check
   ([§ 6](.claude/rules/testing.md#6-a-negative-test-needs-exactly-one-mechanism)).
8. **Run the file:** `cd api && .venv/Scripts/python -m pytest tests/commands/test_environments.py -n 0`. The test's
   own database and the state check after it come by themselves
   ([§ 4](.claude/rules/testing.md#4-each-database-test-has-its-own-copy-commits-for-real-and-ends-with-the-state-check)).
9. **Before the pull request,** run the commands of [§ Before a merge](#before-a-merge).

### The large project

The large project is a project at the size the tool is built for. It exists because it is the only place the tool's speed at that size is measured: a read that
answers fast on a small project can read too much on a large one, and only this size shows it. Level 2 of the
performance measure, the budget, runs each read and act on it and fails when one does more work than its ceiling.

It is kept on `test-db` between runs, as the template `relayqa_kept_large`, because building it is most of a run of
about an hour.

The budget runs only on a change that can move its numbers. A new index runs it; a renamed file does not.

[testing.md § 9](.claude/rules/testing.md#9-performance-is-measured-at-three-levels) holds the project's size, its
targets, the list of the changes that run the budget, who runs it and what you do when you cannot, and how to measure
on a copy of your own.

### Run the tests

```bash
docker compose -f compose.dev.yaml up -d test-db   # first. Never a tool's `db`
cd api && .venv/Scripts/python -m pytest <a test file> -n 0
```

The full run is the commands of § Before a merge.

- **The tests run on `test-db` only.** `RELAYQA_TEST_DATABASE_URL` in `.env` points at it. `pytest` stops at once, saying
  it refuses to run, when that line points at nothing or at any server that is not `test-db`: point it at `test-db`
  (`.env.example` has the right line).
- **Each test runs in its own temporary database,** created and dropped on `test-db`, so a test touches none of your data.
- **The tests run in up to 8 workers:** `api/pytest.ini` carries `-n auto --maxprocesses=8`. Each worker keeps one open
  connection under its own name, and the clean-up of a starting worker leaves the databases of a live one alone, so two
  `pytest` commands together are safe too. `-n 0` runs in one process, for a debugger. `test-db` runs without disk sync
  (`compose.dev.yaml`), so it is fast and never holds anything worth keeping.

## Before a merge

```bash
docker compose -f compose.dev.yaml up -d test-db
cd api && .venv/Scripts/python -m pip install -r requirements-dev.txt && .venv/Scripts/python -m pytest
cd api && .venv/Scripts/python -m pytest -m performance -n 0 -s tests/performance   # level 2: when testing.md § 9 says
cd web && npm install && npm test && npm run typecheck
```

On Linux and macOS, the Python is `.venv/bin/python`.

These commands run once, after the last commit and before the pull request. A commit on a branch runs the test files
it changed, and the hooks run on each commit by themselves, so no commit waits for the full run.

CI runs the same lines, but the budget, on every pull request (`.github/workflows/ci.yml`), with the message of the
squash commit and each commit's sign-off; a red job names its failing test.

The budget line is level 2 of the performance measure: it runs only when a change can move what it measures, as
`.claude/rules/testing.md` § 9 says, and reuses [the large project](#the-large-project) kept on `test-db`.

A branch runs before its merge what it touches can break. The exceptions are a closed list:

- **Docs only** (Markdown and `.scratch/`): the language guards alone, `tests/guards/test_english_code.py`
  and `test_glossary_copy.py`, and `npm run build` in `docs/` for a page of the site; no budget, no full suite, since a
  document needs only what it can break.
- **The UI only** (nothing outside `web/` and the docs): `cd web && npm test && npm run typecheck`; no budget, no
  server suite, since the budget measures the server, which a UI change cannot move, and the UI's reads are held by
  `web/src/test/oneRequest.test.tsx`.

The two installs matter on a fresh clone only: ruff is a dev dependency, which the complexity test runs, and ESLint is one for the editor. The
server's tests need the `test-db` container up (`docker compose -f compose.dev.yaml up -d test-db`, never a tool's `db`; [§ Run the tests](#run-the-tests)).

When a pydantic shape in a module's `shapes.py` changes (a REST answer), regenerate the UI's types and commit the two
files it writes, `web/openapi.json` and `web/src/lib/apiSchema.ts`. Run it with the API's virtual environment first on
the `PATH`, since `tools/openapi.py` imports the app:

```bash
cd web && npm run types
```

`api/tests/guards/test_architecture.py::test_the_committed_openapi_matches_the_server` fails until you do, and
`web/src/test/apiSchema.test.ts` fails when `apiSchema.ts` was edited by hand. Then `npm run typecheck` shows each page
the change reaches.

When an MCP tool changes (its name, description, arguments or read mark), regenerate its reference, and give a new tool
its example in `docs/reference/mcp-examples.json`. Run it from `api/`, with its virtual environment, since
`tools/mcp_reference.py` imports the app:

```bash
cd api && .venv/Scripts/python ../tools/mcp_reference.py > ../docs/reference/mcp-tools.md
```

`api/tests/guards/test_mcp_reference.py` fails until you do.

When a table or a foreign key changes, or a module of `api/app`, its layer or the first sentence of its package's
docstring, regenerate [the server map](docs/server-map.md). Run it from `api/`, with its virtual environment, since
`tools/server_map.py` imports the app:

```bash
cd api && .venv/Scripts/python ../tools/server_map.py > ../docs/server-map.md
```

`api/tests/guards/test_server_map.py` fails until you do.

When `api/requirements.txt` changes, make the lock again and commit it. The image installs `api/requirements.lock`
alone, each package by its hash, and the lock is made inside the image's own Python, since a package's markers differ
between Windows and Linux. Run it from the repo's root:

```bash
docker build --target lock --output api .
```

`api/tests/guards/test_docker_files.py::test_the_lock_holds_every_pin_of_the_requirements` fails until you do.

The `Security` workflow (`.github/workflows/security.yml`) scans the lock, `requirements-dev.txt`, the UI's packages
and the built image every Monday, and on a pull request that changes one of them. A red run names the package and the
version that fixes it. A hole in a Debian package of the image is fixed by moving the `Dockerfile`'s `DEBIAN_SNAPSHOT`
to the day the fix was published; a hole in Python or Node itself, by that base image's newest digest.

## Publish a tool version

A maintainer publishes a **tool version** (RelayQA's own number, `X.Y.Z`) by one tag, once the number is merged.

1. **Choose the number**, as semantic versioning does: a fix raises `Z` (`1.2.0` to `1.2.1`), a feature raises `Y`
   (`1.3.0`), and a change that breaks an install or a stored file raises `X` (`2.0.0`).
2. **Write it in the three places that carry it:** the key `version` of `web/src/lib/product.json`, the one source, and
   the `version` of `plugin/.claude-plugin/plugin.json` and `plugin/.codex-plugin/plugin.json`. Then regenerate the
   REST description, which carries it too, and commit what it writes (§ Before a merge):

   ```bash
   cd web && npm run types
   ```

   `api/tests/guards/test_plugin.py` fails while a manifest differs from `product.json`, and
   `test_the_committed_openapi_matches_the_server` fails until `npm run types` ran.
   Update `README.md` § What comes next to what the version after this one brings.
3. **Merge the change** by a pull request, as every change.
4. **Tag `main`** with the number, `v` first, from a clone at the merge:

   ```bash
   git switch main && git pull && git tag vX.Y.Z && git push origin vX.Y.Z
   ```

5. **The workflow does the rest** (`.github/workflows/publish.yml`). It first checks that the tag equals the tool
   version, and stops naming both numbers when it does not: delete the tag (`git push origin :refs/tags/vX.Y.Z`),
   fix the number by a pull request, and tag again. Then it builds the image for `linux/amd64` and `linux/arm64`, pushes
   `X.Y.Z` and `latest` to `ghcr.io`, and creates GitHub's release page with notes made from the merged pull requests'
   titles, with `web/openapi.json` and `relayqa-deploy.tar.gz` attached. The archive is `deploy/` as it stands at the
   tag, packed whole (`tar -czf relayqa-deploy.tar.gz -C deploy .`): `install.sh` and `install.ps1` unpack it, and its name
   carries no version. The image's name comes from `sourceCode` in `product.json`. Last, it builds the docs site and
   deploys it to GitHub Pages, naming the tool version.
6. **Check the result:** the repo's Releases page shows "RelayQA X.Y.Z" with its notes and both files, and
   `docker pull ghcr.io/<owner>/<repo>:X.Y.Z` (lower case) answers.

A manual run of the workflow (Actions, Publish, Run workflow) builds both platforms and pushes nothing: it proves the
build before a tag.

## Commit messages

A commit message follows [Conventional Commits](https://www.conventionalcommits.org/):

```
<type>(<scope>): <summary>

<body>

Co-Authored-By: <another human> <email>
Generated-By: <agent>
Signed-off-by: <you> <email>
```

- **The type and the scope come from closed lists kept in [`tools/commit_message.py`](tools/commit_message.py):**
  `TYPES`, each with when it applies, and `SCOPES`, all optional: an area of the code or a doc. A refused message
  names the list it broke. A new scope joins by editing `SCOPES`.
- **The summary** is lower case, with no full stop at the end, at most 72 characters, and names each concept by its
  glossary term ([CONTEXT.md](CONTEXT.md)).
- **The body** says why the change was made. It is required for `feat` and `fix`, and optional for the other types.
- **The author** is the human who made the commit, recorded by git from `git config user.name` and `user.email`: set
  both to your real name and email once. A commit an agent writes on your machine is still yours as its author.
- **`Co-Authored-By:`** names another human who wrote the commit with the author, as `Name <email>`, one line each. It
  never names the author again, and never an agent.
- **`Generated-By:`** names the agent that wrote the commit, by its model name: `Generated-By: Claude Opus 5.5`. A
  commit written by a human has no `Generated-By:` line. The key `Generated-By` has a hyphen and no space, so git reads
  the line as a trailer; the model's name after it keeps its spaces.
- **`Signed-off-by:`** is the author's statement that they have the right to give the code (the Developer Certificate
  of Origin, <https://developercertificate.org/>), as `Name <email>`, the author's own. `git commit -s` writes it.
  Every commit of a pull request carries it, an agent's included; CI's `dco` job refuses a pull request with a commit
  that lacks it.
- **The trailers come last, in this order:** `Co-Authored-By:`, `Generated-By:`, `Signed-off-by:`.
- **A branch** is named `<type>/<short-name>`, such as `docs/set-up-section`, and enters `main` by a pull request,
  merged on GitHub by squash once CI is green: the pull request's title is the commit's first line, and GitHub adds
  ` (#N)` to it, inside the 72 characters; its body is the commit's body and trailers. An issue the change closes is
  named in the pull request's body, `Fixes #12`, in a paragraph of its own before the trailers. A branch behind `main`
  catches up with `git rebase main`, never by merging `main` into it.
- **A revert** is written by hand as a `fix:` commit whose body says why and names the reverted hash
  (`Reverts a1b2c3d.`), never with the `Revert "…"` message git writes.

Each clause has one validator, `tools/commit_message.py`. The `.githooks/commit-msg` hook runs it on every commit and
refuses a broken message; CI's `message` job runs it on the squash commit's message, the pull request's title and body,
so a message that skipped the hook still fails the pull request.

## Reports and conduct

A hole is reported in private ([SECURITY.md](SECURITY.md)); conduct is the Contributor Covenant ([CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)).
