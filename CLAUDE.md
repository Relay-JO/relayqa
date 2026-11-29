# RelayQA

A self-hosted test-management tool for any product, any environment and any team size. A coding agent works in it as a
teammate: the agent is a layer on top of the tool, not the tool.

**This file, `.claude/rules/` and `CONTEXT.md` are the contract.** Every session and every contributor follows them as
written; where a clause and a habit disagree, the clause wins. A clause changes by a pull request that edits it, and its
reason goes in the commit. In `.claude/rules/`, a clause states the rule, its reason in one sentence, and its check. An
exception is a closed list: a new case joins it by editing the list.

| Read | When |
|---|---|
| `CONTEXT.md` | the **glossary**: every domain term, the terms to avoid, and each term's name in code |
| `docs/adr/` | locked decisions. Output that contradicts one says so explicitly |
| `CONTRIBUTING.md` | which language each file is in, and the commands to run before a merge, and how a commit message is written |
| `docs/guide/run-the-tool.md` | how to run the tool, and where a user's real data lives |
| `.claude/rules/` | **naming and comments, architecture, tests, UI, the plugin** — each file loads by itself when you work in the folders it covers |

## One name per concept

The glossary is the single source of names. A concept carries its glossary term everywhere: class, table, column, API
path, TypeScript type, file name, i18n key and UI copy, in both languages. A concept missing from the glossary is a
signal: add it to `CONTEXT.md`, in the same pull request, before naming it in code. The review holds the names in code, and no test does (see
§ Rules that can fail); a test still holds the glossary's terms in the copy.

## Rules that can fail

A rule about the code or the files has a test, a lint or a type check that turns the build red when it is broken. A
rule nothing can fail is guidance, and belongs in an issue. The exception: a rule of form (how code is named and
documented) stays in its rules file as guidance held by the review, and its "Checked by" says so, since no user sees a
form.

A guard is proven only once you have seen it go red: break the rule it guards once (a mutation), watch it fail by name,
then restore the code.

A verification command is one you ran literally, as written in the doc or the pull request.

## Working with the person you work for

- Ask until you know what to build. A question costs a minute; a wrong build costs a rebuild.
- After a change, give the exact command that verifies it.
- A user's real data (`docs/guide/run-the-tool.md` § Where the data lives) is touched by nothing but the running
  tool. Tests and scripts use their own databases or copies. A destructive command on it runs only after the person
  names exactly what goes.

## Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

## Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

## Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

## Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

---

**These guidelines are working if:** fewer unnecessary changes in diffs, fewer rewrites due to overcomplication, and clarifying questions come before implementation rather than after mistakes.
