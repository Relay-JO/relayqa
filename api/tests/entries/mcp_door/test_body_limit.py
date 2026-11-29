"""The body limit at the MCP door: a body past it is refused before the door proves the agent's token.

A proven agent's body meets the SDK's own cap too (4 MiB, `max_request_body_size`), lower than the limit.
"""
from app.infrastructure.config import MAX_BODY_BYTES
from tests.entries.mcp_door.conftest import _over_http

ACCEPT = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


def _posted(identity, content, headers=None) -> tuple[int, str | None]:
    """Post `content` to the door as this identity; return the answer's status and its refusal's code."""
    async def send(http):
        answer = await http.post("/mcp", content=content, headers={**ACCEPT, **(headers or {})})
        return answer.status_code, answer.json().get("code") if answer.status_code >= 400 else None
    return _over_http(identity, send)


# Mutation: `create_app` installs no `BodyLimit`; the door's proof answers SIGN_IN_REQUIRED, and this goes red.
def test_a_body_past_the_limit_is_refused_before_the_tokens_proof(build):
    assert _posted({}, b"{}", {"Content-Length": str(MAX_BODY_BYTES + 1)}) == (413, "REQUEST_TOO_LARGE")


def test_a_body_within_the_limit_reaches_the_tokens_proof(build):
    assert _posted({}, b"{}") == (401, "SIGN_IN_REQUIRED")
