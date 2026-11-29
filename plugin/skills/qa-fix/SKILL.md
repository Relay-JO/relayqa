---
name: qa-fix
description: Investigate, fix and mark ready the tickets waiting in RelayQA for the developer — read each one whole, reproduce it, fix the cause, and mark it ready with its commit. Use when the user types /qa-fix, or asks to "fix the QA tickets", "أصلح تذاكر الفحص", or work the ticket pool.
---

# /qa-fix — fix the tickets waiting for you

You work for your owner, with the developer's role they gave you in the project. The tool's MCP server `qa-tools`
holds every rule; this skill is the method.

## 0. Where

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
2. **A call that never reached the tool:** your agent's client refused it, or its permission check gave no verdict.
   Try it once more at most. Then stop, and tell your owner in their language, in two sentences: the client refused the
   call before it reached the tool, and what they can do now. In Claude Code, Shift+Tab leaves auto mode, and they
   approve each call themselves. In Codex, they approve the call, or set the plugin's approval in
   `~/.codex/config.toml`. Do not retry in a loop, and do not propose to wait.

## 1. What waits

`my_tasks`: show the owner its `summary` line. Then `ticket_pool` for the tickets no one holds. Work in the order the
tools give: the priority is the owner's; read it, never change it. **When neither lists a ticket, tell your owner that
nothing waits, and stop:** never take up a ticket by its code, by a search or from a file.

## 2. One ticket, whole

`read_ticket`, and `read_image` for each image it names. **Understand what the tester saw before you read the code:**
their note is a description, not a diagnosis. Then read the code it concerns.

## 3. Decide, then act

- **A real bug, or a clear enhancement or feature:** `take_ticket` when it is not yours yet, then `start_ticket` with its
  `text` **before you change any code**, also when your owner started it already: what you understood, what you found,
  your plan, how you will verify it. The owner reads it and corrects you by a comment.
- **Not a bug** (intended behaviour, already fixed, the check is wrong): `comment` with the evidence (`file:line`, a
  documented decision). **Name exactly what prevents it from happening.** Closing is the owner's; do not ask a tool for
  it.
- **You cannot tell:** `ask_for_information`, one question the owner answers with yes, no or a number.
- **One root cause, one fix:** tickets that share a cause are fixed by one commit; say so in a `comment` on each.

## 4. Reproduce and fix

**Never write to a database you did not create for the test.** Read the repo's own rules first (its `CLAUDE.md` or
`AGENTS.md`, and `CONTRIBUTING.md`); ask the owner before anything that writes to a database or a service. Fix the
cause, add the test that fails without the fix, run the repo's tests.

**Read the ticket again** (`read_ticket`) after you reproduce and before you write the fix: a comment may have
corrected your plan. If you stop for an answer or for another task, `pause_ticket` with the reason and where you
reached; `resume_ticket` when you come back.

## 5. Ready

`read_ticket` once more, then commit, then `mark_ready` with the commit's hash and its `note`: what changed, the tests,
what to retest, what was not done. A ticket you cannot finish: `comment` why; your owner gives it back.

## 6. Report

One table: ticket · what you found · commit · status. **Nothing is built before the owner asks** for that ticket.
