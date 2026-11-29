# Install and the first project

For the person who installs RelayQA and opens its first project. Running it day to day, updating it and backing it up
are in [Run the tool](./run-the-tool).

## Prerequisites

| Tool | Version | Used for |
|---|---|---|
| Docker | Docker Desktop, or Docker Engine with Compose 2.19 or newer | running the tool: the database and the server, and its backups. Check with `docker info` and `docker compose version` |
| curl | any (macOS and Linux only) | the install's line. Windows needs nothing more: PowerShell and `tar.exe` come with it |

The image builds the UI and installs the server, so using the tool needs no Node.js, no Python and no clone.

## First install

Run once per machine, with Docker running. One line installs the latest tool version in a folder of its own, `relayqa`
in your home folder, and every command of [Run the tool](./run-the-tool) runs in it.

<!--@include: ../parts/install-lines.md-->

Within about a minute the browser opens <http://127.0.0.1:8765> and the terminal prints the setup code. No clone, no
build, no password typed: the line writes `.env` with a random password of 32 letters and digits, readable by you alone.
It stops, changes nothing and says why in one line when the folder holds a tool already, or when the Docker volume
`relayqa_pgdata` exists (PostgreSQL keeps the password of its first start, so a new `.env` over that data never
connects).

Four settings are optional, set before the line: `RELAYQA_DIR` (the folder), `RELAYQA_PORT` (the port the tool opens on,
8765 by default), `RELAYQA_VERSION` (a tool version in place of the latest) and `COMPOSE_PROJECT_NAME` (`relayqa` by
default; a second copy of the tool needs its own).

```bash
curl -fsSL https://raw.githubusercontent.com/Relay-JO/relayqa/main/install.sh | RELAYQA_PORT=9000 sh
```

```powershell
$env:RELAYQA_PORT = '9000'; irm https://raw.githubusercontent.com/Relay-JO/relayqa/main/install.ps1 | iex
```

**Keep `.env`:** the data cannot be read without its password. Copy it to a place outside this machine with your backups.

```bash
cd ~/relayqa                          # Windows: cd $HOME\relayqa
docker compose ps                     # db and app: healthy
```

**The first run.** A tool with no account asks for a setup code before it creates the first account, the admin's. The
server prints the code when it starts and writes it to its data folder, the `files` volume. The install reads it from
there. To read it again, in the tool's folder:

```powershell
docker compose logs app
docker compose exec app cat /data/setup-code.txt
```

In Git Bash write the path as `//data/setup-code.txt`, or the shell rewrites it. A restart keeps the same code until the
admin exists. For a new code (one that leaked), delete the file and restart:

```powershell
docker compose exec app rm /data/setup-code.txt
docker compose restart app
```

## The first project

A project is one product you check. Its members and their roles belong to it alone.

1. **Create it.** On "My projects", press "New project": a project name and its code in the address (lowercase Latin
   letters, digits and hyphens; it does not change after creation). You become its first owner, with the three roles.

   ![My projects, with three projects](../public/screenshots/my-projects-light.png)
2. **Set it up.** The new project opens on "Project settings", in three steps: the environments the product runs on (a
   system, a browser or a device, such as Chrome or Android 14), its product languages if it has more than one, and
   the link of its code repo. Each step can be skipped and set later.
3. **Invite the team.** In the project's menu in the top bar, open "Members and agents" and press "Invite person". Pick
   their roles: tester, developer, or both. Without email set up, a person with an account gets the invitation in
   their account, and a person with none gets a link you copy and send by hand.
4. **Write the checks.** Open "Library", add a main section (the cart, the checkout, the account), then its branches,
   and the checks in them. An agent can write them for you: see [Connect an agent](./agent).
5. **Start a round.** Open "Releases", press "New release", then "Start rounds". The
   [project owner's guide](./project-owner) tells the rest, and the [tester's guide](./tester) what the testers do.

## Next steps

- [Quickstart](./quickstart): your first recorded result.
- [Tutorial](./tutorial): the whole cycle on a real project.
- [Connect an agent](./agent): let a coding agent work beside you.
- [Run the tool](./run-the-tool): back it up, update it, open it to your network.
