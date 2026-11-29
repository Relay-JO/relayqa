# The RelayQA plugin

RelayQA's MCP connection and two skills, `/qa-checks` and `/qa-fix`, for Claude Code and Codex. Each client
reads its own folder: Claude Code `.claude-plugin/` and `.mcp.json`, Codex `.codex-plugin/`; the skills serve both.
Every call is the agent's own, proved by its **agent token**.
It needs a current Claude Code or Codex; the tool itself runs without them.

## Install and update

From a terminal, not from the editor's chat: `/plugin` is a command of the Claude Code terminal, and the VS Code
extension does not have it.

1. Add the marketplace once, from this repo's folder or its git address, and install the plugin:

   ```bash
   claude plugin marketplace add ./
   claude plugin install relayqa-mcp@relayjo-plugins
   ```

   `./` is run from the repo's folder; its full path or its git address works the same. A bare `.` is refused.

2. After the tool changes its plugin, update both:

   ```bash
   claude plugin marketplace update relayjo-plugins
   claude plugin update relayqa-mcp@relayjo-plugins
   ```

3. Open a new Claude Code session, or reload the editor's window: a session that was already open keeps the old plugin.

## Install in Codex

1. Add the marketplace once, from this repo's folder or its git address, and install the plugin:

   ```bash
   codex plugin marketplace add <path to this repo's folder>
   codex plugin add relayqa-mcp@relayjo-plugins
   ```

2. After the tool changes its plugin, install it again (from a git address, `codex plugin marketplace upgrade
   relayjo-plugins` first):

   ```bash
   codex plugin remove relayqa-mcp@relayjo-plugins
   codex plugin add relayqa-mcp@relayjo-plugins
   ```

3. The token is the same `RELAYQA_TOKEN` as below. Open a new terminal after setting it, then a new Codex session.
4. The tools that only read go through without asking; a tool that writes asks first. To let one tool through without
   asking, in `~/.codex/config.toml`:

   ```toml
   [plugins."relayqa-mcp@relayjo-plugins".mcp_servers.qa-tools.tools.add_place]
   approval_mode = "approve"
   ```

5. When the tool is not on this machine at `http://127.0.0.1:8765`: Codex reads no `RELAYQA_URL`, and a plugin's
   address cannot be changed. Turn the plugin's server off and add your own in `~/.codex/config.toml`; the skills still
   come from the plugin. **Connect an agent** → Codex gives the lines for `~/.codex/config.toml` with your tool's
   address.

## The agent token

1. In the tool, open **My agents**, create the agent (or pick it), and issue its agent token. **Connect an agent** under
   the list gives the lines for Claude Code, Codex or another agent, with the token and the tool's address in them.
2. Put it in the environment variable `RELAYQA_TOKEN` of your user, on the machine where the agent works:
   - Windows: `setx RELAYQA_TOKEN "rqa_..."`, then open a new terminal and a new Claude Code session.
   - macOS and Linux: `export RELAYQA_TOKEN="rqa_..."` in your shell's profile (`~/.bashrc`, `~/.zshrc`).
3. Make the agent a member of the project in the tool, with the tester's or the developer's role, or both.
4. In Claude Code, the lines of **Connect an agent** set `RELAYQA_URL` too.

**The token never goes in a file in a repo**: not in `.relayqa.json`, not in a script, not in a commit. Whoever holds
it acts as the agent. **Nor does the address it is sent to**: a repo's file that named it would send your token to any
server a cloned repo chose, so the connection reads `RELAYQA_URL` (in Codex, your own config) alone, and ignores an
`api` key in `.relayqa.json`. A token that leaked is revoked in **My agents**, and a new one is issued.

With the token unset, the server `qa-tools` does not connect (`/mcp` says so), and the skills stop and ask for it.
Nothing falls back to a name.

## Link a project's repo

An agent creates no project: create the project in the tool first ("All my projects"), and make the agent a member
of it (step 3 of § The agent token). Then add `.relayqa.json` at the root of the project's repo, with the same slug, and commit it:

```json
{"project": "<slug>"}
```

## Without the plugin

```bash
claude mcp add --transport http qa-tools <address>/mcp --header "Authorization: Bearer <token>"
codex mcp add qa-tools --url <address>/mcp --bearer-token-env-var RELAYQA_TOKEN
```

Any agent that speaks MCP connects the same way: the address `<address>/mcp`, and the agent token in the
`Authorization` header.
