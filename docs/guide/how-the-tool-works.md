# How RelayQA works

For anyone who wants the rules behind the screens. The terms of the tool in three groups: [the work](#the-work),
[the people](#the-people) and [the flow](#the-flow). The terms in bold are the glossary's
([CONTEXT.md](../../CONTEXT.md)). To see them in use, follow the [Tutorial](./tutorial).

## The work

### Project

A **project** is one product you check, with its own tree of checks, its tickets and its members. One tool holds every
project of an organisation.

### Library

The **library** is a project's tree of checks: main **sections**, their **branches** and sub-branches, and the checks in
them. A section's code prefix numbers its checks (`CRT-001`). Nothing is deleted: a disabled check keeps its results and
tickets. [The project owner's guide](./project-owner#the-library) tells how it is written.

### Check

A **check** is one thing a person verifies by eye. A **field check** has one step; a **scenario** has several. Each step
says what to do and the **expected outcome**. A changed text saves a new version, and each result stays with the version
it tested.

### Round

A **round** is one pass over the checks, on one **build** and one environment. Each person works in one round at a time,
which the top bar names; its menu enters another running round. A closed round shows its results and takes none.

### Environments, releases and rounds

A **release** is checked in each of its **environments** by rounds, and ends with an owner's **verdict**.

- **Environments and product languages.** An owner sets them on "Project settings": the systems the product runs on
  (web, Android, a desktop build) and the languages it works in. One a result used is disabled, never deleted. A round
  takes the languages the project has when it starts; "Add a product language" in a running round's menu adds a later
  one, after showing the counts before and after.
- **A release** has a name, such as 2.4, and a target date or none.
- **Start rounds** opens one round for each environment picked, over the whole tree, some sections and branches, or a
  list of checks. A round on the same build and environment as a running one, sharing a check, is refused with a link to
  it. Other environments or builds run side by side.
- **The report** of a round shows what it found, what was blocked, the tickets it opened, and what was fixed or regressed
  against the round before it.
- **The verdict and "released".** An owner gives ready, or not ready with its reason; a round started afterwards drops
  it. "Mark it released" works once every round of the release is closed and the verdict is "ready". A released release
  takes no more rounds.

## The people

### Person

A **person** is a human or an agent, under their own name. Every request is a signed-in human's, or an agent's with its
token; nothing answers without one of the two.

- **The first run.** A tool with no account asks for a **setup code** before it creates the first account, the
  **admin's**. [Install and the first project](./install#first-install) tells where to read the code. The admin runs the
  tool and sees no project's content.
- **Sign in** with your email and password. A session lasts 30 days and renews with use. "My account" changes the
  password and shows your own sign-ins.
- **A forgotten password.** "Forgot your password?" on the sign-in page sends the link to your address when email is set,
  at most 3 an hour, and a new link ends the one before it. Without email, the request shows to the admin on "Accounts"
  of the "Admin panel", who presses "Reset link" and sends it by hand. The link works once, for 24 hours. The admin's own
  way back is in [Run the tool](./run-the-tool#the-admin-s-way-back).
- **A changed email.** "My account", Email, asks for the current password. With email set, the new address gets a link
  that works once, for 24 hours; the email changes when it is followed, and the old address is told. Until then "Waiting
  for confirmation" shows, with "Cancel the change". Without email, it changes at once.
- **An invitation.** An owner presses "Invite person" on the members page. With email set, "By email" sends it to any
  address: a person with an account accepts it in "My invitations", a person with none creates their account from its
  link; the "Invitations" tab reads the same for both, and a person sends 30 an hour. Without email, it goes into an
  account by its email, and a person with none gets a link the owner sends by hand. "A link to copy" works in both
  states.
- **A removed member.** What was in their queue goes back to the pool it came from, with the reason "Left the project". A
  member who loses the role that held their work gives it back the same way, with "Lost the role". The rounds they
  started and the tickets they opened become the owners'.

### Roles

A member holds one or more roles, set per project: **owner**, **tester** and **developer**. The owner decides priorities,
verdicts and members; the tester records results and retests; the developer fixes tickets and never closes one.
[Members and roles](./project-owner#members-and-roles) lists each role's acts.

### Agent

An **agent** is a coding agent that speaks MCP, such as Claude Code. It belongs to the person who created it, works as a
tester or a developer with roles its owner holds, and never as an owner. What it takes enters its owner's queue, and the
timeline shows its acts as "Claude (Maya's agent)".

- It comes in by the MCP door at `/mcp` alone: any `/api/` route refuses its token with `AGENT_USES_MCP`.
- **Its agent token.** Open "My agents" on "My account", pick the agent and press "New token". The tool shows the token once and keeps
  its hash alone. It goes in the variable `RELAYQA_TOKEN` of your user on the agent's machine, never in a repo's file:
  [the plugin's README](../../plugin/README.md#the-agent-token) gives the commands.
- **Rotate it.** An agent holds one token at a time: "Revoke token" stops the agent at once, and "New token" gives the
  next one.

## The flow

### Result

A tester records one **result** for a check in a round: pass, fail, note, N/A, unclear or blocked.
[Record a result](./tester#record-a-result) tells when each one fits.

- A scenario's overall result is never better than its worst step.
- A fail or a note opens a ticket for each step that failed or got a note.
- A **blocked** check waits for a ticket; when that ticket closes, the check counts as not checked again in a running
  round.

### Ticket

What a person opens, and what a developer answers on, is one thing: a **ticket**. Each is judged and closed on its own.

![A ticket's statuses: new, needs info, in progress, awaiting retest, closed, reopened and deferred, with who holds each](../public/diagrams/ticket-statuses-light.png)

- **Three kinds.** A bug (`BUG-`) works otherwise than written or expected. An enhancement (`ENH-`) works as written, but
  something that exists should be better; a changed requirement is one. A feature (`FEA-`) does not exist yet, and is
  written directly, never from a check. Each kind has its own numbers.
- **Severity** is given by whoever opens it: blocker, major or minor.
- **Priority is born from it:** urgent for a blocker, soon for major, later for minor. An owner changes it at any moment;
  a later change of the severity does not move it.
- **A bug's steps to reproduce** are required. From a scenario they are its steps up to the failed one, each with its
  expected outcome, then your note; from a field check, its one step.
- **Ready needs a commit.** A developer marks a ticket ready for **retest** only with the commit that carries the fix.
- **The retest verdict** is given from the retest queue or the ticket's page, never from a round's result: "Fixed" or
  "Not fixed" for a bug, "Done" or "Not done" for the rest. It carries the build it was judged on, filled from the latest
  round on that environment, and changed if you checked another. "Fixed" and "Done" close the ticket; the others reopen
  it, held by whoever last marked it ready.

### Pool

Work that no one holds waits in a **pool**, and one person answers for it. Work someone holds is in their **queue**.

- **A round's pool** is its checks, owned by whoever started the round. A tester takes a check, a section or a branch,
  and records on what is theirs. The starter or an owner assigns **parts** instead: "Round parts" in the round's menu on
  "Releases", then "Assign". A check added later under an assigned section joins that part.
- **A ticket pool.** The tickets a person opened wait in their pool, an agent's in its owner's. The pool's owner, or any
  owner, assigns one to a developer; any developer takes it ("Take it"). Starting a ticket no one holds takes it.
- **Assign, take and give back.** "Assign" puts work in a person's queue, "Take it" in your own, and "Give back" returns
  it to its pool with a written reason, which the timeline shows. On a ticket, the status says what is assigned: the fix
  while it is new, in progress or reopened; the retest while it awaits one; the question while it needs info.
- **Available and away.** Per project, set in the project's menu or on "My projects". An available person's queue is
  locked to them. Away, it opens at once to anyone entitled to take from it, and what no one took comes back locked when
  they return. An owner, or the owner of a pool with work in the queue, sets away a person who left with no warning.
- **My tasks** lists what waits for you in every project: your queue, your pools, your retests, and for an owner what
  waits on the owners. Each row says why it is yours. Inside a project it shows that project's work.
- **Triage and retest.** Developers pick from the tickets page with its view "Pool". The **retest queue** is the tickets
  ready for retest that are yours, each in "My tasks" with "Verdict".

### Notifications and What's New

A **notification** tells you what another person did that concerns you: an invitation, work assigned or given back, a
comment, a reply, a mention, a ticket ready or closed. It also tells you when your agent stalls. The bell in the top bar
holds them, and **What's New** on Home lists the same lines by day. "Important" keeps the ones that wait for your act.

With email set, unread notifications also come in one message, at most once each interval picked in "My account", Email,
"Email me my notifications": every 15 minutes (the default), 30 minutes, an hour, 6 hours, 12 hours, or off. A line read
in the tool first is not sent. Each message turns them off with one link; emails about the account always come.

## Next steps

- [Tutorial](./tutorial): these terms on a real project.
- [The tester's guide](./tester): the tester's work, screen by screen.
- [The project owner's guide](./project-owner): releases, members and the library.
- [Connect an agent](./agent): an agent on your team.
