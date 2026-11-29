---
paths:
  - "plugin/**"
---

# Plugin

Each rule states its check and its reason. A guard written `::name` is in `api/tests/guards/test_plugin.py`; a change
here runs that file and the MCP tests it reaches.

- **This folder is the plugin for Claude Code** (`.claude-plugin/`, `.mcp.json`) **and Codex** (`.codex-plugin/`, its
  `plugin.json` and `mcp.json`); the skills serve both. Each client reads its own folder; no connection file is shared.
  A change to one client's configuration leaves the other's as it is.
  Checked by: `::test_the_marketplace_points_at_the_plugin_and_its_manifest`,
  `::test_the_codex_manifest_names_the_plugin_as_claudes_does_and_both_carry_the_tool_version`,
  `::test_both_connections_name_one_server_at_the_same_default_address`.
  **Why:** a client that reads another's file breaks when that file changes for its own client.
- **Skills describe the method; the server's tools own permissions and domain rules.** An agent operates the tool
  through MCP alone, never REST or the database.
  Checked by: `::test_no_skill_reaches_the_tool_but_through_its_tools`.
  **Why:** a rule held in a skill binds one agent; held in the server, it binds every person and every agent.
- **Files stay portable:** no machine path, developer name, product-specific identifier or credential. Plugin text is
  English, except quoted Arabic trigger phrases in a skill's description.
  Checked by: `::test_nothing_in_the_plugin_names_a_machine_or_a_project` for the machine, the developer and the
  product; the review for the English and the trigger phrases.
  **Why:** the plugin is installed on machines and for projects its authors never see.
- **`.relayqa.json` selects a project only.** The address and the token come from the user, never from a repo: in
  Claude Code the environment's `RELAYQA_URL` and `RELAYQA_TOKEN`; in Codex the plugin's default address or the
  user's own Codex config, and the token from `RELAYQA_TOKEN`.
  Checked by: `::test_no_connection_file_holds_a_token`.
  **Why:** a token in a repo is read by everyone who can read the repo.
- **`qa-checks` and `qa-fix` are the product's skills** and ship with this plugin: they carry the method, the MCP
  door's tools carry the rules.
  Checked by: `::test_each_skill_is_named_after_its_folder`; the review for the skills' wording and links.
  **Why:** a person who installs the plugin gets the way of working with the tool, not only its tools.
