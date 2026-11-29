---
name: qa-checks
description: Write a list of QA checks into the RelayQA tool for one screen, one backend area, or one flow — drafted from the code, reviewed by the owner, then created in the tool. Use when the user types /qa-checks, or asks to "اكتب فحوصات لشاشة …", "write QA checks for …", or test a backend part by hand.
---

# /qa-checks — write a list of checks into RelayQA

The owner asks for checks on one target: a **screen** ("the add-item screen"), a **backend area** ("approving a purchase
invoice"), or a **flow** across screens ("sell, then return"). This skill reads the code, writes a **draft**, waits for
the owner's approval, then creates the checks in the tool. It is the first step of the loop:

```
[/qa-checks] -> the owner checks -> tickets -> /qa-fix -> retest
```

**This skill only writes new checks.** Existing checks are not edited or deactivated here: the owner restructures them.

**Language:** these instructions are in English, but every text the owner reads (the draft, the check texts, your
report) is written in the owner's language, the one they use with you. Element names are quoted exactly as the screen
shows them.

## 0. Setup

1. Where you are: a folder is a project's code when it holds `.relayqa.json` naming the project, when its `origin`
   names the project's `repo_url` from `my_projects` (same host and path; `.git`, `git@` or web form aside), or when
   your owner names it and its `origin` names no other repo. Check two folders alone: the open one, and one your owner
   names. Never another (the session's extra working directories, a folder with code in sight, one from memory or an
   earlier session, the plugin's), and never search the disk. In a project's code, a general question gets that
   project's work in `my_tasks` order, offering its first item, then one line on what waits in other projects, in
   another folder. Elsewhere, answer about the folder, then one line: it is linked to no project, and what waits by
   project; offer no work of the tool there. For a project whose code is not open, ask your owner for its folder; with
   no `repo_url`, add that an owner of the project can set it in the project's settings. A folder whose `origin` names
   another repo is refused: name both. In an accepted folder with no `.relayqa.json`, write {"project": "<slug>"} at
   its root, then tell your owner where, and that they may commit it.
2. The tool's MCP server `qa-tools` must be connected (`/mcp`); if a tool answers that it cannot connect, stop and
   tell the owner the tool is not reachable: never guess its address.
3. **A call that never reached the tool:** your agent's client refused it, or its permission check gave no verdict.
   Try it once more at most. Then stop, and tell your owner in their language, in two sentences: the client refused the
   call before it reached the tool, and what they can do now. In Claude Code, Shift+Tab leaves auto mode, and they
   approve each call themselves. In Codex, they approve the call, or set the plugin's approval in
   `~/.codex/config.toml`. Do not retry in a loop, and do not propose to wait.

## 1. Find the target in the code

Search for the target by the name the owner used, in screen titles and UI texts, not only in file names.

- **Screen:** the screen file and its dialogs, every API endpoint it calls, and the engine behind each endpoint.
- **Backend area:** the router and the engine, and every screen that calls its endpoints, since the check runs from there.
- **Flow:** the screens in order, and the endpoint that links each screen to the next.

**Done when** you can write the full list of the target's files. Not found, or more than one candidate? **Stop**, show
the owner the 3 closest names with the path of each, and wait for their choice.

## 2. Find its place in the tool

`read_tree` (the sections and branches), then `read_tree` with `place` for the candidate branch: its checks and its
prerequisites (`panel`), its own and those it inherits.

**Done when** you know: the section, the branch the checks go under (an existing one, or a proposed new one), and every existing
check in it, **read**. Each element an existing check already covers is listed in the draft as "covered: `XXX-000`" and
gets no new check.

## 3. Inventory

Read the target's files and pull out everything that can be checked by hand:

| From the UI | From the backend |
|---|---|
| every field · button · dropdown · tab · filter · empty-state message | every rejection in the catalog that the target's endpoints raise (its text as the owner sees it) |
| what shows or hides by state or by role | the role guard on each endpoint: who is allowed, who is refused |
| the limits: shortest and longest length, negative numbers, zero | the state check: what is refused because the document is approved or cancelled |
| | the effect: what changes on **another** screen after saving (a balance, a cost, a counter) |
| | clicking an action that changes state twice, quickly |

**Element names come from the code**, as they show on screen: from the UI text file, not from memory.

**The backend is checked through its effect on a screen.** The owner checks by eye, not through the API. A rule with no
visible effect on any screen (an audit row, an internal column) **does not become a check**: it goes in the draft under
"needs an automated test, not a manual check".

**Done when** every element in the screen file and every catalog rejection the target's endpoints raise is either in the
inventory, in the "needs an automated test" list with a reason, or "covered" by an existing check.

## 4. Grouping — one check per thing

**One thing** = one element (the "Password" field) or one behaviour (approving the invoice). Everything checked on it is
**steps** inside one check of kind scenario, not separate checks. Example: "Password" = one scenario: empty -> `abc` ->
8 characters -> spaces only -> a successful save.

**One thing is split into more than one check under three conditions only, each enough on its own:**

1. Steps that need a **different account** (manager vs owner).
2. Steps that need a **different starting point** (a "draft" invoice vs an "approved" one).
3. The check went past **15 steps**.

Checks that come from a split carry the difference in their name: "Password · as the manager".

- **A field check** (`check_kind: field`) only when the thing really has one step.
- **The check type** (`check_type`) = the purpose of the whole check: an input with its limits and required rule =>
  `input` · a flow across screens => `scenario` · a role => `permission` · an effect on another screen => `effect`. The
  description of `write_checks` names every value.
- **Step order:** from the simplest case to the successful save at the end, so a fault in an early step does not hide
  what came before it.
- **What is needed before starting** and repeats for every check in a section or branch => a prerequisite on it, not a step
  in each check.

## 5. Write the texts

Read [`CHECK_WRITING.md`](CHECK_WRITING.md) next to this skill **before the first step you write**, and write every step
by its seven rules.

**Done when** every step of every check has been reviewed against the seven rules, one by one.

## 6. The draft — then wait

Write the full draft to a file: `.scratch/qa-checks/<slug>.md` in the current repo:

1. **Place:** section -> branch, "proposed new branch" if it does not exist, and the proposed prerequisites.
2. **Table of checks:** # · the thing · check type · number of steps · why it was split (if it was).
3. **The text of each check:** its steps in a "step | expected" table.
4. **Covered by an existing check:** element · check code.
5. **Needs an automated test, not a manual check:** the rule · why it is not visible · file:line.

Then give the owner, in the chat, table (2) and the file link, and **stop**. Nothing is written to the tool before the
owner explicitly approves this draft. A change request => edit the file and show the table again.

## 7. Writing to the tool — after approval

In this order:

1. **A new branch**, if the draft has one: `add_place`. The prefix belongs to the section alone; the branch inherits its
   code from it.
2. **Its prerequisites:** `add_prerequisite`.
3. **All the checks in one call:** `write_checks`, in the draft's order. The server assigns the codes. A check is checked
   once with no specific language, unless the owner says it depends on the language: then send `languages: "all"`, or
   `languages: "some"` with `product_language_ids` (the ids are in `project_settings`).

The tool writes them all or none: a refusal names the check to correct; correct it in the draft, show the owner the
change, and send the whole list again.

**Done when** every check in the approved draft has its answer from the tool written next to it in the draft file: its
code, or its `draft_id` when your owner turned your drafts on. A check answered with a `draft_id` has no code: it waits
for your owner and joins no round. Never send it again.

## 8. The report to the owner

One table: code · the thing · number of steps · branch. Then how many stayed "needs an automated test", and where the
owner starts checking (the branch link in the tool). For checks answered with a `draft_id`, the first column is that id,
and say they wait for the owner to accept them, in place of where to start checking.
