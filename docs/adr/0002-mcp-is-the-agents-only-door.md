# MCP inside the tool's server is the agent's only door

The agent works with the tool through an MCP server that lives inside the tool's own server. It never uses REST or `curl`. REST stays for the UI alone, and the tools are shaped for the agent, not for the UI.

The agent is its owner's assistant. It works as a tester or a developer, as its owner chooses, and never holds the owner role. It takes no decision of the owner role's (the priority, the product verdict, a round's parts and its close, a ticket's assignment, a give back, a release and its verdicts) and none on people or security, such as changing a member's roles.

We chose this because it gives the logic and the permissions one source and one set of tests. The business rules live in the server, not in the text of skills, and the agent has no tool for what it is not allowed to do.

## Consequences

- **The tools alone are enough to work correctly:** any agent that supports MCP (Claude Code, Cursor, Codex…) works with them and no skills. Claude Code skills add only the method of work, and carry none of the tool's rules.
- **An agent's limits are enforced by a missing tool, not by a warning:** the agent simply has no tool for what it is not allowed to do.

## Options discussed

- **A stdio server inside the plugin that forwards requests to REST:** an extra translation layer, and logic in two places.
- **MCP next to REST for the agent:** leaves two doors, so the rules are enforced twice or not at all.
