# Run the tool

For the admin who keeps RelayQA running: start it, update it, back it up, and open it to a team. The install is in
[Install and the first project](./install); how rounds, tickets and pools work, in
[How the tool works](./how-the-tool-works). The commands run in the tool's folder, which the install made.

## Start the tool

In the tool's folder, which the install already started:

```bash
docker compose up -d
```

Then open <http://127.0.0.1:8765> (or the port `RELAYQA_PORT` names). The server migrates the database to the latest
schema on every start, so a new version never needs a manual migration step.

The tool listens on `127.0.0.1` only; to open it to a team's other machines, see [Reach from the network](#reach-from-the-network).
Everyone signs in; the first visit asks for the setup code of [the first install](./install#first-install).

To stop it: `docker compose stop`. The containers come back by themselves when Docker starts, because they restart
`unless-stopped`; `docker compose stop` keeps them down until the next `docker compose up -d`.

## After an update

In the tool's folder, one command updates the tool to the latest tool version, on Windows through `relayqa.cmd`:

```bash
./relayqa.sh update                   # Windows: .\relayqa.cmd update
./relayqa.sh update 1.2.0             # a tool version by name
```

It starts only on a healthy tool: while `app` is starting, restarting or unhealthy, it refuses with exit `2` and changes
nothing; wait until it runs, or read `docker compose logs app`. A tool you stopped yourself updates as it is.

It pulls the new image first: a tool version with no image stops the command with exit `1` before anything changes.
Then it stops `app`, so nobody saves while it works, backs up (see [Backup and restore](#backup-and-restore); the file
stays in `backups/`), puts the new tool version's files over the folder's own (`compose.yaml` and the scripts), names the
version in `.env`, starts it, and says "updated from 1.0.0; the server runs 1.1.0". The tool is down from the backup
until the new version runs. Your `.env` (but its version line), your data and `backups/` stay as they were. When the
tool already runs that version it says so and changes nothing. Hard-refresh the browser (`Ctrl+F5`) so it drops the
cached old files.

**If the new version does not start, the update goes back by itself.** It prints the end of `app`'s log, which says why,
puts the previous files and the previous version back, restores the backup it wrote a moment before, starts the tool,
and ends with exit `1` and one line: "1.1.0 did not start; RelayQA runs 1.0.0 again, with your data as it was". You type
nothing.

**If going back fails too**, the line says so and names the backup. Then, in the tool's folder:

1. In `.env`, set `RELAYQA_VERSION=<the old version>`.
2. If `.update/old/` holds files, move them into the folder, over the new ones.
3. Run `./relayqa.sh restore backups/<the backup the line names>` and type `yes`.

The migrations apply themselves when the server starts. An older tool version never runs on a newer schema: its server
finds a revision it does not know, logs "Database startup upgrade failed" and does not start. That is why going back
restores the backup: the restore replaces the data with the backup's.

Startup commits the schema change in one PostgreSQL transaction, under a lock that makes a second starter wait. If it
fails, startup fails and the change rolls back; after correcting the cause shown in the server logs, restart the same
version to retry. The log names the failed phase and the previous revision. Do not stamp the schema to head to bypass a
failure, or run a standalone Alembic upgrade: a revision commits together with any data work it needs. Keep the upgrade
backup until startup succeeds.

If the plugin changed (anything under `plugin/`), update it as [the plugin's README](../../plugin/README.md) says.

## Where the data lives

| What | Where |
|---|---|
| The tool's database, every project | the Docker volume `relayqa_pgdata`, container `db` |
| The pasted images (attachments) | the Docker volume `relayqa_files`, mounted at `/data` in `app`: `projects/<slug>/attachments/` |
| Backups | `backups/` in the tool's folder ([Backup and restore](#backup-and-restore)) |

The volumes' names start with the compose project's name, `relayqa` unless `COMPOSE_PROJECT_NAME` in `.env` says
otherwise.

- `docker compose down` **without** `-v` deletes nothing: the volumes stay and the next `up` finds the data.
- `docker compose down -v` **deletes everything:** the database and the attachments. Run it only when you mean to start
  from nothing.

## Backup and restore

In the tool's folder, on Windows through `relayqa.cmd` (it lets Windows run the PowerShell script beside it):

```bash
./relayqa.sh backup                   # Windows: .\relayqa.cmd backup
```

It writes one `.tar` file into `backups/` with the database of every project, every attachment and a manifest, and
prints each project's checks, tickets and events. **A backup holds every project's data:** keep `backups/` private, and
**copy the file to a place outside this machine** (an external disk, or a cloud folder): a copy on the same disk does not
survive a failing disk. Put a file you copy back into `backups/` first.

```bash
./relayqa.sh restore backups/<the file>.tar         # Windows: .\relayqa.cmd restore backups\<the file>.tar
```

`restore` shows what the file holds and asks you to type `yes`; `--yes` answers it, for a script. Before it replaces
anything it refuses a file from a newer version of the tool or a newer PostgreSQL than the tool's, and writes a backup
of what the tool holds now into `backups/`. Then it stops `app` and restores the file's database and attachments beside
the tool's; only when both are whole does it swap them in for the tool's. A file that cannot be restored whole (a cut or
damaged copy) changes nothing: `app` starts again on the data it had, and `restore` says "the backup could not be
restored; nothing was changed". If a step fails after the swap began, restore the backup it wrote first. Last, it starts
`app` and compares the counts of each project with the file's: it says "the restored counts match the backup", or fails
saying they differ. The exit code is `0` when it is done, `2` when it refused (no file, not `yes`, a file that does not
fit or cannot be restored whole), and `1` when a step failed.

A restore needs free disk space for about twice the tool's data: the file's copy sits beside the tool's until the swap.

**Restoring on a clean machine, or trying a restore without touching your data:** make a second copy of the tool's
folder, give its `.env` a `COMPOSE_PROJECT_NAME` and a `RELAYQA_PORT` of its own, start it, restore into it, and remove
it. Under its own project name it shares no volume and no port with the real tool.

```bash
cp -r ~/relayqa ~/relayqa-copy && cd ~/relayqa-copy
printf 'COMPOSE_PROJECT_NAME=relayqa-copy\nRELAYQA_PORT=8767\n' >> .env
docker compose config | grep '^name:'   # must print "name: relayqa-copy"; if not, stop here
docker compose up -d --wait
./relayqa.sh restore backups/<the file>.tar --yes
# look at http://127.0.0.1:8767, then:
docker compose down -v
```

`down -v` deletes the volumes of the project it finds: run it only after the check above printed the copy's name.

## Export or import one project

One project travels as one `.zip` file (its data and its attachments). Both commands run inside the `app` container; use
`docker compose cp` to move the file in or out.

```bash
docker compose exec app python -m app.cli export <slug> /tmp/<slug>.zip
docker compose cp app:/tmp/<slug>.zip .

docker compose cp <slug>.zip app:/tmp/<slug>.zip
docker compose exec app python -m app.cli import /tmp/<slug>.zip [--slug <new slug>]
```

`export` needs no pause while people work: the file holds the project as it stood when the export began, and a save made
after that waits for the next export.

`import` creates a new project and never overwrites one: it is refused, and nothing is written, when a project with that
slug already exists. Import under another name with `--slug`.

**Abandoned attachments.** An attachment that no result or timeline event links after 7 days is removed at server start
and daily, row first and file after the commit. Each run records the removed ids in the project's security log.
To read the list first, run `docker compose exec app python -m app.cli abandoned-attachments`; nothing is removed. To
remove them at once, use `docker compose exec app python -m app.cli abandoned-attachments --remove`. Files with no
database row are outside this list.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `docker` prints a connection error | Docker Desktop is not running | Start Docker Desktop, wait until `docker info` answers, then try again |
| The browser shows an old screen after an update | The browser cached it | `Ctrl+F5` |
| `docker compose up` fails with "port is already allocated" | Something else uses 8765 (`RELAYQA_PORT`) | Stop the other one (find it with `netstat -ano \| findstr 8765`), or put another port in `.env` |
| `password authentication failed`, or a vague connection error, in the `app` log | A password with a special character broke the url, **or** `.env` was changed after the `db` volume was created: PostgreSQL reads `POSTGRES_PASSWORD` only when it creates the volume | Use letters and digits only. For a changed password, put the old one back in `.env`, or set the new one inside the running database (`ALTER ROLE` through `psql` in the `db` container) |
| `permission denied` on `/data` in the `app` log | The `files` volume was created before the image gave `/data` to the server's user | Only on a fresh install, with no attachments you need: `docker compose down`, then `docker volume rm relayqa_files`, then `up` again. **That deletes the attachments** |
| `app` is `unhealthy`, and `/api/health` answers 503 | The database is not running | `docker compose up -d db`. `app` becomes healthy again by itself, with no restart |
| The agent says "the tool is off" | The server is not running | [Start the tool](#start-the-tool) |
| A round's counts disagree with its results, or the checks' stability shows a pattern its results do not | The stored state, its totals or the stability patterns drifted from the results' history | `docker compose exec app python -m app.cli rebuild-state --check` prints how many rows of each differ and changes nothing (exit code 1 when any differs). `docker compose exec app python -m app.cli rebuild-state` writes every running round's state, every total and every project's stability patterns again from the history, and prints how many differed. Nothing a person sees changes when none differed |

## The security log

What happened to accounts, tokens and memberships: the table `security_events` of the tool's database. Each person reads
their own sign-ins in "My account", a project's owners read the project's events on the "Security log" tab of
"Members and agents", and the admin reads all of it, on the "Security log" page of the "Admin panel" in the top bar
(`GET /api/admin/security-log`).

- **Kept 90 days.** The server deletes the older rows when it starts and once a day. A database trigger refuses every
  other delete, every update and `TRUNCATE`, so a row changes in no other way.
- **The address of a request** is the connection's. Behind a proxy of yours, set `RELAYQA_TRUSTED_PROXY=1` in `.env`: the security
  log then reads the last address of `X-Forwarded-For`, the one the proxy added. That is right for one proxy; with two in
  a row the last address is the first proxy's, so the security log would record it for every request. Without the setting the
  header is ignored, because any requester could write it. The same setting makes the session cookie `Secure` when the
  proxy's `X-Forwarded-Proto` says `https`. With no proxy in front, the tool listens on `127.0.0.1` only; [Reach from the network](#reach-from-the-network) sets the proxy up.
- **A backup holds the security log** like any table, so a restore brings back the rows the retention had not yet deleted.

## The admin's way back

The admin's own reset request reaches no one but them, and no page gives the admin mark. So the way back is one command
on the server: whoever holds the server holds the tool, as with the setup code of the first run.

```powershell
docker compose exec app python -m app.cli admin <email>
```

- **With the admin's own email** it only prints a one-time reset link: a forgotten password.
- **With another account's email** it hands the tool over: that account gets the admin mark, the account that held it
  becomes a plain account, and the link is for the new admin. For an admin who left.
- It prints the link as a path, `/reset/<token>`: add it to the tool's address and open it in a browser. The link works
  for 24 hours and once, and setting the password ends every session of the account.
- It refuses an email with no account, an agent, and a suspended account, and changes nothing then. There is one admin
  at a time. The security log records it as "Admin recovered".

## Reach from the network

By default the tool listens on `127.0.0.1`, so only the machine itself opens it. To let a team open it from its other
machines, the tool's folder runs `caddy`, a proxy that ends the HTTPS and gets and renews its certificate by itself.
It is off until `.env` turns it on.

**1. Pick the name.** The team opens the tool at `https://<name>`.

| Name | Certificate | A browser |
|---|---|---|
| public (`qa.example.com`): its DNS points at the machine, and ports 80 and 443 reach it from the internet | Let's Encrypt, obtained and renewed by Caddy | trusts it |
| local (`localhost` or a name ending `.localhost`, `.local`, `.internal` or `.home.arpa`, or a private IP address) | Caddy's own authority | warns until it trusts that authority's root |

Any other name asks Let's Encrypt for a certificate, so a private name such as `qa.corp`, which Let's Encrypt cannot
reach, gets none: give a machine on your network a name that ends `.internal`.

For a local name, copy the root out of the tool's folder, and add it to the trust of each machine that opens the tool:

```bash
docker compose cp caddy:/data/caddy/pki/authorities/local/root.crt .
```

**2. Add three lines to `.env`** (in the tool's folder):

```
COMPOSE_PROFILES=https
RELAYQA_DOMAIN=qa.example.com
RELAYQA_TRUSTED_PROXY=1
```

`RELAYQA_DOMAIN` is required while the profile is on. With it empty, Caddy starts and serves nothing: every connection
to port 443 fails with a TLS error, and port 80 only redirects to it.

**3. Start it.**

```bash
docker compose up -d
```

`caddy` opens ports 80 and 443 on every interface; they must be free on the machine, and `docker compose up -d` names
the one that is not. `app`'s own port stays on `127.0.0.1`. Every command of `relayqa.sh` and `relayqa.cmd` (`update`
included) reads `.env`, so it brings `caddy` up with the rest. On Windows, run the host commands as `.\relayqa.cmd …`.

**4. Tell the tool its address.** Save `https://<name>` as the address on "Tool settings": emails link there. An
agent's connection sets `RELAYQA_URL=https://<name>`, as the [plugin's README](../../plugin/README.md) says.

**What the trusted proxy turns on.** The [security log](#the-security-log) records each person's own address, and the limit of failed
sign-ins by address holds each address apart: an address with 10 failed sign-ins in the last minute is paused until a
minute has passed since the oldest of them, and no other address is. The session cookie is marked `Secure`.

**Another proxy** (nginx, a load balancer) must do three things, and then `RELAYQA_TRUSTED_PROXY=1` goes in `.env`:

- pass `Host` unchanged: a proxy that rewrites it (nginx's default `proxy_set_header Host $proxy_host`) makes the tool
  refuse every write with `ORIGIN_MISMATCH`;
- set `X-Forwarded-For` to the client's address, replacing what the client sent;
- set `X-Forwarded-Proto` to `https`.

**Never turn the trusted proxy on while `app`'s port can be reached without the proxy.** Anyone who reaches it can write
any `X-Forwarded-For`, so the log and the limit would take their word. The tool's own compose file keeps that port on
`127.0.0.1`.

## Next steps

- [Install and the first project](./install): the first account and the first project.
- [Quickstart](./quickstart): from a running tool to a recorded result.
