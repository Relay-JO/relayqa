# The tester's guide

For a member with the tester's role: where the work waits, how to record a result, and how a retest ends a ticket. The
examples follow Leo, a tester on the project "Corner shop".

## My tasks

"My tasks" in the top bar lists everything whose ball is with you now, in every project. Each row says what is expected
of you: "Check" a check in your queue, "Verdict" a retest, "Reply" a question on a ticket you opened.

- **Next** holds what waits for you: what others wait on first, then the highest priority, then the oldest.
- **In progress** holds what you started, the last you worked on first.

Inside a project, the page shows that project's work alone.

![My tasks, with work from three projects](../public/screenshots/my-tasks-light.png)

## Enter a round

You record results inside a round: one pass over the checks on one build and one environment, such as build
`2.3.0-rc1` on Chrome. The top bar names the round you are in. Its menu enters another running round; on "Releases",
"Enter it" in a round's menu does the same. A closed round shows its results and takes none.

On the "Round" tab, the checks show as tiles, each coloured by its result. Three views filter them: "Mine" (the checks
in your queue), "Pool" (the checks no one holds) and "All". "Continue" opens your next check not yet checked.

![A round's page: its counts, its sections as tiles, and what needs attention](../public/screenshots/round-light.png)

## Take a part

A round starts in its pool, and you record on a check once it is yours: press "Take it" on one check, or "Take
them" on a section or a branch. They move to your queue and show in "My tasks". The round's starter, or an owner, can
also assign a part to you.

What you hold is yours alone while you are available. To hand it back, press "Give back" and write the reason; the
round's starter reads it. When you are away for a while, set yourself "Away" in the project's menu in the top bar: your
queue opens to your colleagues, and what no one took comes back locked to you when you are available again.

## Record a result

A check's page shows "What to do" and the "Expected outcome". A field check has one step; a scenario has several, each
with its own result.

| Result | When |
|---|---|
| Pass | it works as expected; a scenario needs a result for every step |
| Fail | it does not; a scenario needs at least one failed step |
| Note | it works, but something should be different or better |
| N/A | the step does not apply here |
| Unclear | you do not understand the check: your question goes to a developer, who rewrites it, and no ticket opens |
| Blocked | the whole check cannot be checked: pick the open ticket that blocks it, or write the reason |

A scenario's overall result is never better than its worst step ("N/A" does not count). When every step is better than
the overall result, write what did not happen in the end. A scenario saved at "Fail" or "Note" with some steps still
lacking a result shows as "partial" until they are recorded.

A fail and a note take a severity: blocker, major or minor (a note is never a blocker). Write what you saw, not your
explanation. "Save and next" saves and opens your next check not checked in this round; "Save and exit" goes back where
you came from.

When the ticket that blocked a check closes, the check counts as not checked again, and its page says to test it now.

## A fail's ticket

Saving a fail or a note opens a ticket by itself, one for each step that failed or got a note:

- **The kind.** A fail opens a bug (`BUG-`). For a note you pick the kind: a bug, or an enhancement (`ENH-`) when it works
  as written but should be better.
- **One ticket for two steps.** "Same cause as step 2" puts a step in that step's ticket, with its severity.
- **The steps to reproduce** are the check's steps up to the failed one, each with its expected outcome, then your note.
- **The priority** is born from the severity: urgent for a blocker, soon for major, later for minor. An owner changes it
  later.

Leo records a fail on `CRT-002`: he typed 21 in the quantity field and it was accepted. He picks "Major" and writes what
he saw. `BUG-001` opens, and waits in Leo's pool for a developer.

A ticket you open stays in your pool. When a developer asks a question on it, it shows in "My tasks" with "Reply".

![A bug in its pool, with its steps and its timeline](../public/screenshots/ticket-light.png)

## The retest

A developer marks a ticket ready for retest with the commit that carries the fix. It comes back to the person who opened
it, as a row with "Verdict" in "My tasks".

1. Open it from "My tasks" or from the ticket's page. The page says where to check it: the environment and the steps
   where it was found.
2. Check it, and give the verdict: "Fixed" or "Not fixed" for a bug, "Done" or "Not done" for an enhancement or a
   feature. "What you saw" is required with "Not fixed" and "Not done".
3. The build you checked on is filled from the latest round on that environment; change it if you checked on another.

"Fixed" and "Done" close the ticket. "Not fixed" and "Not done" reopen it, held by the developer who last marked it
ready. One verdict covers the whole ticket: "Not fixed" if any of its steps is still bad.

A retest is given from the retest queue or the ticket's page, never from a round's result.

## Next steps

- [Tutorial](./tutorial): the whole cycle on a real project, step by step.
- [How the tool works](./how-the-tool-works#ticket): what each ticket status means.
- [Connect an agent](./agent): an agent can record results and retest for you.
