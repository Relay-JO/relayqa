<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/public/wordmark-dark.png">
    <img alt="RelayQA" src="docs/public/wordmark-light.png" height="64">
  </picture>
</p>

<p align="center"><b>A self-hosted test-management tool, with a coding agent as a teammate.</b></p>

<p align="center">
  <a href="https://github.com/Relay-JO/relayqa/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/Relay-JO/relayqa/actions/workflows/ci.yml/badge.svg"></a>
  <a href="https://github.com/Relay-JO/relayqa/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/Relay-JO/relayqa"></a>
  <a href="https://github.com/Relay-JO/relayqa"><img alt="Stars" src="https://img.shields.io/github/stars/Relay-JO/relayqa"></a>
</p>

<p align="center">
  <a href="https://relay-jo.github.io/relayqa/">Docs</a> ·
  <a href="#install">Install</a> ·
  <a href="https://relay-jo.github.io/relayqa/guide/agent">Connect an agent</a> ·
  <a href="https://github.com/Relay-JO/relayqa/discussions">Discussions</a> ·
  <a href="https://github.com/Relay-JO/relayqa/releases">Releases</a> ·
  <a href="README.ar.md">العربية</a>
</p>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/public/screenshots/round-hero-dark.png">
  <img alt="A round: what is checked, what passed, each section's checks, and what needs attention" src="docs/public/screenshots/round-hero-light.png">
</picture>

## What RelayQA is

RelayQA holds the checks a person makes by eye, the rounds they run on each build, and the tickets those rounds open.
A coding agent works in it as a member of the team: it writes checks from the code, records results, and fixes tickets,
under the same rules as a person. You run it on your own server, with every project of your organisation in one place.

From a check to a release:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/public/diagrams/from-check-to-release-dark.png">
  <img alt="From a check to a release: the owner creates the release, checks are written, a round starts and testers record results, a fail opens a ticket, and the owner gives the verdict" src="docs/public/diagrams/from-check-to-release-light.png">
</picture>

From a ticket to its close:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/public/diagrams/from-ticket-to-close-dark.png">
  <img alt="From a ticket to its close: it waits in a pool, a developer or an agent takes it and marks it ready with the commit, and a tester's retest closes it or sends it back" src="docs/public/diagrams/from-ticket-to-close-light.png">
</picture>

## When it fits, when it does not

**It fits:**

- a team that tests its product by hand, build after build, and wants to know what was checked, what failed and what
  was fixed;
- a developer or a product owner who works with Claude Code, Codex or another agent that speaks MCP;
- an organisation that keeps its test data on its own machines.

**Another kind of tool serves better:**

- automated tests in code: a test runner and CI hold those;
- a team's whole backlog and planning: an issue tracker holds those; RelayQA's tickets are the ones testing opens;
- a hosted service with no server to run.

## The library

*Every check of a project, in one tree.*

- [Sections, branches and sub-branches](https://relay-jo.github.io/relayqa/guide/project-owner#the-library) hold the
  checks; a section's prefix numbers them (`CRT-001`).
- [A check](https://relay-jo.github.io/relayqa/guide/project-owner#the-library) is one step or a scenario of steps,
  each with what to do and the expected outcome. A changed text saves a new version.
- [An agent writes checks from the code](https://relay-jo.github.io/relayqa/guide/agent#the-plugin), as drafts you
  accept or reject.

## A round

*One pass over the checks, on one build and one environment.*

- [Start rounds](https://relay-jo.github.io/relayqa/guide/project-owner#releases-and-rounds) for a release, one per
  environment, and split each into parts.
- [Testers take parts](https://relay-jo.github.io/relayqa/guide/tester#take-a-part) and
  [record a result](https://relay-jo.github.io/relayqa/guide/tester#record-a-result) on each check: pass, fail, note,
  N/A, unclear or blocked.
- [The round's report](https://relay-jo.github.io/relayqa/guide/project-owner#releases-and-rounds) shows what it found,
  and what was fixed or regressed against the round before it.

## Tickets and the pools

*A fail opens a ticket; the ticket comes back to its tester for a retest.*

- [A fail's ticket](https://relay-jo.github.io/relayqa/guide/tester#a-fail-s-ticket) opens by itself, with the steps to
  reproduce and a priority born from its severity.
- [Work no one holds waits in a pool](https://relay-jo.github.io/relayqa/guide/how-the-tool-works#pool), and one
  person answers for it.
- [A developer marks it ready with the commit](https://relay-jo.github.io/relayqa/guide/how-the-tool-works#ticket);
  [the retest](https://relay-jo.github.io/relayqa/guide/tester#the-retest) closes it or reopens it.

## Reports

*What each round found, and how the project's quality moves.*

- [A round's report](https://relay-jo.github.io/relayqa/guide/project-owner#releases-and-rounds) lists its fails, its
  blocked checks and its tickets, and "Compare" puts two rounds side by side.
- [Reports](https://relay-jo.github.io/relayqa/guide/project-owner#reports) read the project's history: quality, the
  tickets' flow, the checks' stability, the hot spots and the team. A report downloads as an Excel file.

## An agent on the team

*Claude Code, Codex or another MCP agent, connected by lines you copy once.*

- [An agent is a member](https://relay-jo.github.io/relayqa/guide/agent#what-an-agent-may-do) under its own name, with
  the roles its owner holds. It never gives a product verdict; as a tester, its retest verdict can close a ticket.
- ["Connect an agent"](https://relay-jo.github.io/relayqa/guide/agent#create-the-agent-and-its-token) gives the lines
  for its machine, with its token and the tool's address.
- [`/qa-checks` and `/qa-fix`](https://relay-jo.github.io/relayqa/guide/agent#the-plugin) write checks from the code,
  and fix the tickets waiting for it.

## My projects

*Every product you test, and what waits for you in each.*

- [A project](https://relay-jo.github.io/relayqa/guide/install#the-first-project) is one product, with its own members,
  environments and library.
- [My tasks](https://relay-jo.github.io/relayqa/guide/tester#my-tasks) gathers your work from every project in one list.
- [Away](https://relay-jo.github.io/relayqa/guide/how-the-tool-works#pool) opens your queue to your colleagues
  while you are gone.

## Install

With Docker running, one line installs the latest version and opens the tool on <http://127.0.0.1:8765>.

On macOS and Linux:

```bash
curl -fsSL https://raw.githubusercontent.com/Relay-JO/relayqa/main/install.sh | sh
```

On Windows, in PowerShell:

```powershell
irm https://raw.githubusercontent.com/Relay-JO/relayqa/main/install.ps1 | iex
```

[Install and the first project](https://relay-jo.github.io/relayqa/guide/install) tells the setup code, the settings and
the first project.

## Your first round in three steps

1. **Create a project.** On "My projects", press "New project", then add an environment in "Project settings".
2. **Write the checks.** Open "Library", add a section and its checks, or ask your agent: `/qa-checks the cart`.
3. **Start a round and record.** On "Releases", press "Start rounds"; open a check, press "Take it" and save its
   result. A fail opens a ticket.

[The quickstart](https://relay-jo.github.io/relayqa/guide/quickstart) walks each step with what you should see.

## Connect your agent

The plugin gives Claude Code and Codex the MCP connection and two skills:

- `/qa-checks` writes the checks of one screen, one backend area or one flow from your code, shows you the draft, and
  creates them once you agree.
- `/qa-fix` fixes the tickets waiting for the developer, and marks each ready with its commit.

**1. Create the agent and its token.** In the tool: your menu › "My account" › "My agents" › "New agent". Its token
shows in full once. Under the list, "Connect an agent" gives the lines for your machine: run them in a terminal, then
open a new terminal. In the project's "Members and agents", press "Add agent" and pick its roles.

**2. Install the plugin**, in a terminal: the chat of the VS Code extension has no `/plugin`.

```bash
# Claude Code
claude plugin marketplace add Relay-JO/relayqa
claude plugin install relayqa-mcp@relayjo-plugins

# Codex
codex plugin marketplace add Relay-JO/relayqa
codex plugin add relayqa-mcp@relayjo-plugins
```

Any other agent that speaks MCP: "Connect an agent" › "Another agent" gives the address and the header.

**3. Check the connection.** In Claude Code, `claude mcp list` shows the line of `plugin:relayqa-mcp:qa-tools`:

| It ends with | What to do |
|---|---|
| `✓ Connected` | go on |
| `TOKEN_INVALID` (HTTP 401) | the token is wrong or not set: run the lines of "Connect an agent" again, then open a new terminal |
| `ECONNREFUSED` | the tool does not answer at that address: start it, or check `RELAYQA_URL` |

Codex lists the server (`codex mcp list`) without calling it. In either agent, the last check is a new session: ask
"What waits for me in RelayQA?". The agent calls `my_tasks` and shows its summary line: the token, the address and the
tool all answered.

[Connect an agent](https://relay-jo.github.io/relayqa/guide/agent) tells what an agent may do;
[the plugin's README](plugin/README.md) tells how to update it.

## Docs

| I want to… | Start here |
|---|---|
| get a first result | [Quickstart](https://relay-jo.github.io/relayqa/guide/quickstart) |
| learn the whole cycle on a real project | [Tutorial](https://relay-jo.github.io/relayqa/guide/tutorial) |
| install the tool | [Install and the first project](https://relay-jo.github.io/relayqa/guide/install) |
| record results and retest | [The tester's guide](https://relay-jo.github.io/relayqa/guide/tester) |
| set up a project, its rounds and its team | [The project owner's guide](https://relay-jo.github.io/relayqa/guide/project-owner) |
| connect a coding agent | [Connect an agent](https://relay-jo.github.io/relayqa/guide/agent) |
| understand roles, rounds, tickets and pools | [How the tool works](https://relay-jo.github.io/relayqa/guide/how-the-tool-works) |
| back up, update or open it to my network | [Run the tool](https://relay-jo.github.io/relayqa/guide/run-the-tool) |
| call the tool from an agent or a script | [The MCP tools](https://relay-jo.github.io/relayqa/reference/mcp-tools) · [REST](https://relay-jo.github.io/relayqa/reference/rest) |

## Architecture

```
  Browser (the UI)              Coding agent
        │                            │
        │ REST /api                  │ MCP /mcp, agent token
        ▼                            ▼
  ┌──────────────────────────────────────────┐
  │ Server: one process, the same commands   │
  │ and rules behind both entries            │
  └──────────────────────────────────────────┘
                     │
                     ▼
               PostgreSQL 18
```

| Layer | Stack |
|---|---|
| UI | React 19, TypeScript, Vite; English and Arabic |
| Server | Python 3.14, FastAPI, SQLAlchemy, Alembic; a modular monolith |
| Agent's entry | the MCP server inside the tool's server, at `/mcp` |
| Database | PostgreSQL 18, one database for every project |
| Install | one Docker image and a compose file |

The locked decisions are in [`docs/adr/`](docs/adr/), and [the server map](docs/server-map.md) shows each module of
the server and its tables.

## Development

The setup, the rules every change keeps and how a commit is written are in [CONTRIBUTING.md](CONTRIBUTING.md); how
the tests are laid out and how one is written, in its [§ Tests](CONTRIBUTING.md#tests). The glossary of every term is
[CONTEXT.md](CONTEXT.md).

## Why "RelayQA"?

Testing is a relay. A tester finds a fault and hands the ticket on; a developer or an agent fixes it and hands it back
with the commit; the tester retests it. The work passes from hand to hand until it holds, and RelayQA keeps each
handover in the ticket's timeline.

## What comes next

Next, in this order:

1. The hub: an agent works the tickets with no editor open; the tool hands it the work over a live connection.
2. An agent connects by OAuth, with no token to copy.
3. A new project starts from a template.
4. Many checks are created from one CSV file, each row seen before anything is written.

Ideas and questions: [Discussions](https://github.com/Relay-JO/relayqa/discussions).

## License

RelayQA is licensed under the [AGPL-3.0](LICENSE), with one added term: a copy keeps "Built with RelayQA" in its UI, as
[NOTICE](NOTICE) says. The folder `plugin/` is licensed under the MIT License ([plugin/LICENSE](plugin/LICENSE)).
