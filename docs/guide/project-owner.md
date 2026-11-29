# The project owner's guide

For a member with the owner's role: how a project is set up, who works in it, and how a release is checked and judged.
The project's menu in the top bar opens "Members and agents" and "Project settings"; the tabs "Library", "Releases",
"Tickets" and "Reports" hold the rest.

## Project settings

What the owners set for the whole project. Every member reads it; only the owners change it.

- **Environments:** whatever the product runs on, such as Chrome or Android 14. Each round checks in one of them. Drag
  to reorder. An environment a result used is disabled, never deleted.
- **Product languages:** the languages the product works in, not this tool's. Each check picks its languages: none in
  particular, all, or some. A language a round has is disabled, never deleted.
- **Code repo:** the link of the project's code. A developer's commit opens there, and each member's agent finds the
  code by it.
- **Retest:** "The person who fixed does not judge" makes sure whoever marks a ticket ready gives it no verdict.

## Members and roles

"Members and agents" lists the people and agents of the project. Roles are for this project alone:

| Role | Does |
|---|---|
| Owner | sets priorities and product verdicts, invites, grants roles |
| Tester | checks, records results, opens tickets, gives the retest verdict |
| Developer | takes tickets, fixes them, marks them ready with the commit; never closes a ticket |

- **Invite a person:** "Invite person". An invitation never carries the owner role.
- **The owner role** is granted to a member from "Roles", and they become an owner on accepting. After that only they
  change their roles. A project keeps at least one owner; "Drop my owner role when they accept" makes it a transfer.
- **Away:** for a person who left with no warning, "Away" opens their queue to their colleagues.
- **Remove:** their access ends at once, and their agents leave with them. Each check and ticket in their queue goes
  back to the pool it came from; their name stays in the timeline.

## Agents

An agent is a member that works under its own name, tied to the person who created it, with roles its owner holds in
the project. A member adds their own agent with "Add agent". An agent cannot set the priority or give a product
verdict; with the tester's role, its retest verdict can close a ticket. [Connect an agent](./agent) tells how one is
created and connected.

## The library

The library is the project's tree of checks: main sections, their branches, sub-branches, and the checks in them.

- **A section's code prefix** numbers its checks (`CRT-001`, `CRT-002`…), and is fixed once checks are built on it.
- **A check** is a field check (one step) or a scenario (several steps), each step with what to do and its expected
  outcome. Changing its text saves a new version; each round's result stays linked to the text it tested.
- **Prerequisites** are what is prepared before checking a place, written once and ticked once per round.
- **No delete:** "Disable" takes a check out of the next rounds and keeps its results and tickets.
- **Drafts:** an agent whose checks are drafts writes them for its owner to accept or reject on "My tasks", "Drafts".
  No one else sees them, and they join no round before they are accepted.

![The library: the tree of sections, a section's checks and one check open](../public/screenshots/library-light.png)

## Releases and rounds

A release is checked in each of its environments by rounds, and ends with an owner's verdict.

1. **A release.** On "Releases", press "New release": a name such as 2.4 and a target date, or none.
2. **Start rounds.** Press "Start rounds": the release, the build (the version or commit you check), the environments
   (one round for each), and the scope: the whole tree, some sections and branches, or a list of checks. A round on the
   same build and environment as a running one, with a scope that shares a check, is refused.
3. **Split it into parts.** A round starts in its pool. Its starter, or an owner, opens "Round parts" in the round's
   menu, presses "Assign" on a section, a branch or one check, and picks a tester. A check added under it later joins
   the part.
4. **Close it.** "Close it" in the round's menu: what it leaves stays with no result, and its tickets stay open.
5. **The report.** "Report" in the round's menu shows what it found, what was blocked, the tickets it opened, and what
   was fixed or regressed against the round before it. "Compare" puts two rounds side by side.

   ![A round's report: checked, failed, blocked, and the tickets it opened](../public/screenshots/reports-light.png)
6. **The verdict.** On the release's page, press "Give the verdict": ready, or not ready with its reason. A round started
   afterwards drops it.
7. **Released.** "Mark it released" works once every round of the release is closed and the verdict is "Ready". No round
   opens in it afterwards; a hotfix goes in a new release.

## The pools

Work no one holds waits in a pool, and one person answers for it.

- **A round's pool** is its checks; its owner is the person who started the round.
- **A ticket pool:** the tickets a person opened wait in their pool, and an agent's in its owner's. The pool's owner, or
  any owner, assigns a ticket to a developer; any developer takes one.
- **The triage queue** is "Tickets" with its view "Pool": the tickets no one holds, or whose holder is away.
- **What waits in your pools** to be assigned shows in your "My tasks", under "To assign".

On "Tickets", the owner changes a ticket's priority at any moment, closes it with its reason (fixed, done, duplicate,
by design, wrong kind…), or defers it until a release or a date.

## Reports

"Reports" reads the project's history in five tabs: the project and its quality, the tickets' flow, the checks'
stability, the hot spots, and the team. The team's tab is the owners'; another member sees their own performance in its
place. A report with enough to show downloads as an Excel file.

## Next steps

- [Tutorial](./tutorial): a release checked from its first check to its report.
- [The tester's guide](./tester): what your testers do in a round.
- [Connect an agent](./agent): an agent can write the checks from the code.
