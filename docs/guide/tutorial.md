# Tutorial: from a check to a closed ticket

For a newcomer who wants the whole cycle. You follow one real project, "RelayQA": the tool's own checks, written in the
tool and run on it. Three people work on it:

| Who | Role | Does |
|---|---|---|
| Abdallah | [owner](./how-the-tool-works#roles) | sets the project up and starts the round |
| Kayan | [tester](./how-the-tool-works#roles) | records results and retests |
| Claude | Abdallah's [agent](./how-the-tool-works#agent) | writes checks and fixes a ticket |

The story is one fault: in the library, a long title ran into the check under it. Kayan finds it, a ticket opens, Claude
fixes it, and Kayan's retest closes it. Follow the same steps on your own product, with your own names.

Each section ends with a **Success check**: what you see when the step worked.

## Before you start

You need three things:

- **A running tool** and your account in it. The [Quickstart](./quickstart) gets you there in one line.
- **An agent connected to it**, for the two steps where the agent acts. Open the person's menu in the top bar, then
  **My account**, then **My agents**. Press **New agent**, and copy the token it shows. Under the list, **Connect an
  agent** gives the lines to run on the agent's machine. [Connect an agent](./agent) tells each step, and the plugin
  that gives the agent `/qa-checks` and `/qa-fix`.
- **Your product's repo linked to the project**, so the agent knows which project it works on:
  [Link the project's repo](./agent#link-the-project-s-repo).

![My agents, and the lines that connect an agent](../public/screenshots/connect-agent-light.png)

Everyone in the story is a member of the project. **My projects** lists the projects you belong to, with what waits for
you in each.

![My projects, as Kayan sees it: three projects](../public/screenshots/my-projects-light.png)

**Success check:** in a new session of your agent, ask what waits for you. It answers from the tool, even when the
answer is that nothing waits.

```text
What waits for me in RelayQA?
```

## The project, its environment and its release

A [project](./how-the-tool-works#project) is one product you check. It holds its own members, checks and tickets.

1. On **My projects**, press **New project**. Type the **Project name** and **Its code in the address**, then press
   **Create**. You become its first owner.
2. On **Project settings**, add each [environment](./how-the-tool-works#environments-releases-and-rounds) the product
   runs on: type its name and press **Add**. Later, **+ Environment** adds another. RelayQA has one, `Development`; a
   product on the web might list `Chrome` and `Safari`.

![Project settings: the project's environments](../public/screenshots/tutorial-settings-light.png)

3. Open the project's menu in the top bar, then **Members and agents**. Press **Invite person** for each teammate and
   pick their roles. Press **Add agent** to bring your agent in.
4. Open **Releases** and press **New release**. Type the **Release name**, such as `1.0.0`, and press **Save**.

A [release](./how-the-tool-works#environments-releases-and-rounds) is the version you want to ship. Its rounds tell you
whether it is ready, and the owner gives the verdict.

![The release 1.0.0 and the round counted in it](../public/screenshots/tutorial-release-light.png)

**Success check:** **Releases** lists `1.0.0` as **open**, with **No verdict**.

## The library: one section by hand, the rest by the agent

The [library](./how-the-tool-works#library) is the tree of everything you check. A
[check](./how-the-tool-works#check) is one thing a person verifies by eye: what to do, and what should happen.

### A section you write yourself

Kayan wants to check how the pages look.

1. Open **Library**. Press the **+** at the head of **Sections**, then **New main section**.
2. Type the **Name**, `The look of the pages`, and the **Code prefix**, `LOK`. The prefix numbers the section's checks:
   `LOK-001`, `LOK-002`.
3. Say in **Description** what the section covers: `What a person sees on a page: nothing overlapped, nothing cut.`
4. Press **Save**.

![The form of a new main section](../public/screenshots/tutorial-new-section-light.png)

Now write its first check:

1. Press **Check** at the head of the section's checks.
2. Type what is checked: `A long title keeps to its own row`.
3. Pick the check type, `Display`.
4. Under **What to do**, type: `In a window 1280 px wide, open "Library", choose "Rounds and results", and look at the
   list of its checks, at RND-004.`
5. Under **Expected outcome**, type: `The title and "2 steps" of each check stay inside its own row.`
6. Press **Save**.

![The check Kayan wrote: its title, what to do and the expected outcome](../public/screenshots/tutorial-new-check-light.png)

Write each step so that a person who never saw the code can follow it: a known starting point, one action, and a result
the eye can judge. A check with several steps is a scenario: choose **Scenario: steps**.

**Success check:** a message says **Saved LOK-001**, and the check shows in its section.

### Sections the agent writes

RelayQA's six other sections were written by Claude, from the tool's code. In your product's repo, paste:

```text
/qa-checks the screen where a round starts and its results are recorded
```

The agent works in this order:

1. It reads the code of that screen and the checks the library already holds.
2. It writes a draft, and **stops**. Read it: each check, each step, and what it left out as covered already.
3. Ask for changes, or approve it.
4. After your approval, it writes all the checks into the tool in one call.

![The library: a section the agent wrote, and one check open](../public/screenshots/library-light.png)

Each check says who wrote it: **Claude (Abdallah's agent)**. Edit any check yourself with **Edit**; a changed text saves
a new version, and each round's result stays with the text it tested.

**Success check:** the section lists the new checks, and each one names your agent as its writer.

## Start a round

A [round](./how-the-tool-works#round) walks the checks on one build and one environment. A new build gets a new round,
so you always know what was checked on what.

1. Open **Releases** and press **Start rounds**.
2. Pick the **Release**, `1.0.0`. The newest open release is chosen for you.
3. Type the **Build** you check: a version or a commit, such as `c9f1a7a2`.
4. Under **Environments**, tick `Development`. Each environment you tick gets a round of its own.
5. Keep the **Scope** on **Whole tree**, or choose **Sections and branches**, or **Checks I pick**.
6. Give the round a **Name** if you want one, and press **Start**.

![The form that starts rounds: release, build, environments and scope](../public/screenshots/tutorial-start-rounds-light.png)

[The rules of a start](./how-the-tool-works#environments-releases-and-rounds) tell when the tool refuses a second round.

A check added to the library later joins a round whose scope covers it: that is how `LOK-001` joined RelayQA's round.

![The round's page: what was checked, each section's tiles, and what needs attention](../public/screenshots/round-light.png)

**Success check:** the top bar reads **Round 1 · Development**, and **Releases** shows it running under `1.0.0`.

## The tester takes a part and records results

A new round starts in its [pool](./how-the-tool-works#pool): no check is anyone's yet. Whoever started the round answers
for it until each check has a tester.

1. Kayan opens the round from the top bar. **Mine** shows their checks, **Pool** the checks no one holds.
2. To take one check, open it and press **Take it**.

![A check in the pool, with "Take it"](../public/screenshots/tutorial-take-light.png)

To take a whole section, open its menu on the round's page and press **Take them**. The owner can also hand out parts:
**Releases**, the round, **Its parts**, then **Assign**.

What you take moves to your [queue](./how-the-tool-works#pool) and shows in **My tasks**. It is yours alone while you are
available.

![My tasks: the work in hand, from every project](../public/screenshots/my-tasks-light.png)

Now record:

1. Open the check and do what **What to do** says, on the build the round names.
2. Compare what you see with the **Expected outcome**.
3. In a scenario, give each step its result. Then pick the check's [result](./how-the-tool-works#result): **Pass**,
   **Fail**, **Note**, **N/A**, **Unclear** or **Blocked**.
4. Press **Save and next** to go on to your next check, or the button beside it to save and go back.

![A check in your queue: its steps and the result's buttons](../public/screenshots/tutorial-result-light.png)

Two results need no fault in the product. **Unclear** means you do not understand the check: your question goes to
whoever can rewrite it. **Blocked** means you cannot check it at all: pick the ticket in the way, or write the reason.

**Success check:** a message names the check and its result, the check's tile takes the result's colour, and the round's
count of checked checks grows by one.

## A fail opens a ticket

Kayan takes `LOK-001` and does its one step. In the list of "Rounds and results", the title of `RND-004` takes two
lines, and its "2 steps" is drawn over the title of `RND-005`.

1. Press **Fail**.
2. Pick the **Severity**: **Blocker**, **Major** or **Minor**. Kayan picks **Major**.
3. Under **Your note**, write what you saw, not your explanation:
   `RND-004's title takes two lines, and its "2 steps" is drawn over the title of RND-005.`
4. A picture helps: paste a screenshot under **Attachments** (Ctrl+V), or drag it in.
5. Press **Save and exit**.

![The check after the save: Fail, Major, and what was seen](../public/screenshots/tutorial-fail-light.png)

You write nothing else. The tool opens the [ticket](./how-the-tool-works#ticket) by itself: its title from the check,
its steps to reproduce from the check's steps and your note, and the round, the build and the environment where you saw
it.

**Success check:** a message says **Saved LOK-001 · Fail** and **opened BUG-002**. **Tickets** lists it under **New**,
held by **Kayan's pool**. No ticket? Read the [common problems](./quickstart#common-problems) or
[A fail's ticket](./tester#a-fail-s-ticket).

## The ticket in the pool

A new ticket waits in the pool of the person who opened it. Open **Tickets** and press **Pool**: these are the tickets
no one holds, the list a developer picks from.

![Tickets in the pool: what a developer picks from](../public/screenshots/tutorial-pool-light.png)

`BUG-002` waited here too, until the agent took it. Kayan picked **Major**, so its
[priority](./how-the-tool-works#ticket) reads **Soon**. [The pool's rules](./how-the-tool-works#pool) tell who assigns a
ticket and who takes it.

**Success check:** your new ticket's page reads **Held by** your pool, and its status is **New**.

## The agent takes the ticket

Abdallah opens the agent in the product's repo and pastes:

```text
/qa-fix
```

The agent asks the tool what waits, and starts with the highest priority. Here that is `BUG-002`: **Soon**, ahead of two
tickets marked **Later**. It reads the ticket whole, takes it into Abdallah's queue, and writes its plan on the ticket
before it changes any code.

It cannot tell how far the fault reaches, so it asks one question:

> Do you see the overlap only at 1280 px, or at other window widths too?

The ticket moves to **Needs your info**, and the question reaches Kayan: in **My tasks**, as a row with **Reply**. Kayan
opens the ticket, writes under **Your reply**, and presses **Send reply**:

> At 1280 and 1440 px, on RND-004. At 1100 px more rows of that list overlap.

The ticket goes back to **In progress**, with the developer.

![The timeline, seen after the close: taken, started, the question and the answer](../public/screenshots/tutorial-question-light.png)

Now the agent reproduces the fault, fixes its cause, runs the repo's tests and commits. Then it marks the ticket ready,
with the commit that carries the fix and a note: what changed, and what to retest.

![The timeline, seen after the close: marked ready, with the commit and the note](../public/screenshots/tutorial-ready-light.png)

The agent stops there: Kayan, who opened the ticket, judges the fix by a retest. The agent never sets a priority or
gives a product verdict. The timeline names every act **Claude (Abdallah's agent)**.

**Success check:** to the person who opened it, the ticket reads **Awaiting your retest**, and its **Details** line shows
the commit.

## The tester's retest closes it

A ticket marked ready comes back to the person who opened it. In **My tasks**, under **Next**, it is a row with
**Verdict**.

![My tasks, "Next": a retest waits with "Verdict", here one from the project Basma](../public/screenshots/tutorial-verdicts-light.png)

1. Get the build that carries the fix onto the environment where the fault was found.
2. Open the ticket. **Check it on** names the environment and the check where the fault was found.
3. Do the steps to reproduce again.
4. In **The build you checked on**, the form fills the build of the latest round on that environment. Change it to the
   one you tested: Kayan types `e07fd14f`.
5. Under **What you saw**, write what you saw. It is required with **Not fixed**.
6. Press **Fixed** when the fault is gone, or **Not fixed** when it is not. The verdict saves at once.

**Fixed** closes the ticket; **Not fixed** sends it back to the developer.
[The retest verdict](./how-the-tool-works#ticket) tells the rest.

![The closed ticket: the verdict and the build it was judged on](../public/screenshots/tutorial-closed-light.png)

**Success check:** the ticket reads **Closed · Fixed**, and its timeline names who judged it, and on which build.

## The round's report

Open **Releases**, choose the round, and press **Report**.

![The round's report: checked, failed, blocked, and the tickets it opened](../public/screenshots/tutorial-report-light.png)

The report answers what a release meeting asks:

- how many checks were done, and how many failed;
- what is blocked, and by which ticket;
- the tickets this round opened, and which are still open;
- what was fixed, and what broke again, since the round before it;
- who recorded the results, people and agents apart.

**Compare** puts two rounds side by side.

When the testing is over, the round's starter or an owner presses **Close it**. What was not checked stays with no
result, and the open tickets stay open. Then the owner opens the release and presses **Give the verdict**: ready, or not
ready with its reason. **Mark it released** works once every round is closed and the verdict is ready.

**Success check:** the report lists `LOK-001` under the failed checks, with `BUG-002` beside it.

## Next steps

- [How the tool works](./how-the-tool-works): every term of the story, in one place.
- [The tester's guide](./tester): each result, parts and retests.
- [The project owner's guide](./project-owner): releases, members and reports.
- [Connect an agent](./agent): what an agent may do, and its first call.
