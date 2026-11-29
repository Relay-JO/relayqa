"""The MCP door's helpers: one way to connect and to call a tool, through the SDK's own client."""
import uuid

import anyio
import httpx2
from mcp.client import Client
from mcp.client.streamable_http import streamable_http_client

from app.main import create_app
from mcp_types.version import LATEST_HANDSHAKE_VERSION

# A handshake's first message, as the SDK's `ClientSession.initialize` sends it.
INITIALIZE = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
              "params": {"protocolVersion": LATEST_HANDSHAKE_VERSION, "capabilities": {},
                         "clientInfo": {"name": "test", "version": "1"}}}


def _over_http(identity, use, lang="en", app=None):
    """Return what `use` answers of an HTTP client sending this identity's headers to the tool's app.

    A new app unless one is given; an app's door runs once (its session manager), so one `use` per app. `lang=None`
    sends no `Accept-Language`, as Claude Code.
    """
    app = app or create_app(serve_web=False)

    async def connect():
        headers = {**dict(identity), **({"Accept-Language": lang} if lang else {})}
        async with app.state.mcp.session_manager.run():
            async with httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app), base_url="http://tool",
                                          headers=headers) as http:
                return await use(http)
    return anyio.run(connect)


def connected(identity, use, lang="en", app=None):
    """Connect to the door as this identity, and return what `use` answers of the SDK's client."""
    async def with_client(http):
        async with Client(streamable_http_client("http://tool/mcp", http_client=http)) as client:
            return await use(client)
    return _over_http(identity, with_client, lang, app)


def call_tool(identity, tool, arguments=None, lang="en", app=None, *, fill_key=True):
    """Call one tool of the door as this identity, and return the SDK's result.

    A tool whose schema requires `repeat_key` gets a new one, unless the test gives it or `fill_key` is False: the
    door's own tool list says which tools take one, so no list of them is kept here.
    """
    arguments = dict(arguments or {})

    async def use(client):
        if fill_key and "repeat_key" not in arguments:
            listed = (await client.list_tools()).tools
            schema = next((listed_tool.input_schema for listed_tool in listed if listed_tool.name == tool), {})
            if "repeat_key" in schema.get("required", []):
                arguments["repeat_key"] = uuid.uuid4().hex
        return await client.call_tool(tool, arguments)

    return connected(identity, use, lang, app)


def handshake(identity, method="POST", lang="en"):
    """Return (status, code, message) of a request to /mcp as this identity: a handshake, or a GET for a stream."""
    async def send(http):
        return await http.request(method, "/mcp", json=INITIALIZE if method == "POST" else None,
                                  headers={"Accept": "application/json, text/event-stream"})
    answer = _over_http(identity, send, lang)
    body = answer.json() if answer.headers.get("content-type") == "application/json" else {}
    return answer.status_code, body.get("code"), body.get("message")
