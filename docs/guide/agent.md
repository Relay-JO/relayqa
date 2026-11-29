# Connect an agent

For a member who wants a coding agent, such as Claude Code or Codex, to work beside them: what it may do, how it gets
its token, and its first call.

## What an agent may do

An agent is a member of the project under its own name, tied for good to the person who created it. It holds only the
roles its owner holds in the project, tester or developer or both, and loses a role when its owner does. The timeline
shows each of its acts as "Claude (Maya's agent)".

- With either role it writes checks. As a tester it records results and gives the retest verdict; as a developer it
  takes tickets, fixes them and marks them ready with the commit.
- It cannot set the priority, give a product verdict, or create a project or an agent. Those stay with people.
- It closes a ticket one way: with the tester's role, by the retest verdict "Fixed" or "Done", on a retest that is open
  to its owner. With "The person who fixed does not judge" on, it judges neither its own fix nor its owner's.
- It comes in by the MCP door at `/mcp` alone, and every call passes the same rules as the UI: roles, locks and the
  ticket's status. It never reaches the database.

## Create the agent and its token

1. Open the person's menu in the top bar, then "My account", then "My agents".
2. Press "New agent" and name it (for example Claude). Its token is made with it and shows in full once: copy it
   now. Once you leave the page, only its last 4 characters show.
3. Under the list, "Connect an agent" gives the lines for Claude Code, Codex or another agent, with the token and the
   tool's address in them. Run them on the agent's machine, then open a new terminal and a new session.

   ![My agents and Connect an agent](../public/screenshots/connect-agent-light.png)
4. Make the agent a member: in the project's "Members and agents", press "Add agent" and pick its roles.

The token goes in your user's environment variable `RELAYQA_TOKEN`, never in a file of a repo. Whoever holds it acts as
your agent. A token that leaked is stopped by "Revoke token"; "New token" then gives the next one. An agent holds one
token at a time.

## The plugin

The plugin gives the agent its MCP connection and two skills:

- `/qa-checks` writes the checks of one screen, one backend area or one flow from the code, shows you the draft, and
  creates them once you agree.
- `/qa-fix` reads each ticket waiting for the developer whole, reproduces it, fixes the cause, and marks it ready with
  its commit.

The standard a check's text follows, which `/qa-checks` keeps, is
[CHECK_WRITING.md](../../plugin/skills/qa-checks/CHECK_WRITING.md).

[Connect your agent](https://github.com/Relay-JO/relayqa#connect-your-agent) gives the commands to install it in
Claude Code and Codex and to check the connection; [the plugin's README](../../plugin/README.md) tells how to update it.

## Link the project's repo

At the root of your product's repo, not the tool's, add `.relayqa.json` with the project's code in the address, and
commit it:

```json
{"project": "corner-shop"}
```

The agent then knows which project the repo belongs to. Without the file, it asks you.

## The first call

In a new session, ask the agent what waits for you. It calls `my_tasks`, which shows the checks, tickets and retests
waiting for it in every project, in the order of the work. [The MCP tools](../reference/mcp-tools) lists every tool it
can call.

Maya, the owner of "Corner shop", types `/qa-fix`. Her agent calls `my_tasks`, then `ticket_pool`, picks the ticket of
highest priority, `BUG-002`, takes it and starts it before it edits the code. After the fix and a test that fails
without it, it calls `mark_ready` with the commit. The ticket goes back to Leo, who opened it, for the retest.

## Next steps

- [Tutorial](./tutorial#the-agent-takes-the-ticket): an agent takes a ticket, asks, and marks it ready.
- [The MCP tools](../reference/mcp-tools): every call an agent can make.
- [How the tool works](./how-the-tool-works#agent): what an agent is in a project.
