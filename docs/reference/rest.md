# REST

For a developer who reads the wire: REST is the wire of the tool's own UI, and nothing else.

- It answers a signed-in person's session. A request that carries an agent token is refused with `AGENT_USES_MCP`.
- A refusal is `{ code, message, params }`, its text in the request's language: a wrong input (`INPUT_INVALID`, the
  fields refused in `params`) and what the web framework refuses (`REQUEST_UNREADABLE`, `NOT_FOUND`,
  `METHOD_NOT_ALLOWED`) included. One 4XX answer is plain text: 400 or 416 to a `Range` header that an attachment's
  file cannot serve.
- Its description is `openapi.json`, attached to each tool version on the repo's Releases page; the repo holds it as
  [`web/openapi.json`](../../web/openapi.json), generated from the server, and the UI's types are generated from it.
- It changes with the UI, so it is no stable surface for an integration.

An integration, an agent included, uses the MCP door: [The MCP tools](./mcp-tools) lists every tool.
