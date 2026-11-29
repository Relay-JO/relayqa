# RelayQA: instructions for every agent

This repository has one set of instructions, for Claude Code, Codex and any other agent. This file copies none of it,
so the two never disagree.

Before any task:

1. Read `CLAUDE.md` whole. It is the contract for every agent, not for Claude alone: the documents to read and when, and the
   rules every agent follows.
2. Read each file of `.claude/rules/` whose `paths:` header covers a folder you will touch. Claude Code loads them by
   itself; another agent reads them.
3. Name every concept by its term in `CONTEXT.md`.
