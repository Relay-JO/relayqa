"""The body limit: the most any request's body may hold, `config.MAX_BODY_BYTES`, held before anything reads it.

It owns the count and the refusal, REQUEST_TOO_LARGE. A body that declares a length past the limit is refused before a
byte of it is read; a body sent in chunks is counted as it arrives, and refused at the first chunk past the limit, so
neither a form's parser nor the MCP SDK ever holds more. FastAPI parses a form before a route's dependencies prove who
asks, so only this limit bounds what a stranger sends.

It wraps the body's stream itself, so it is a plain ASGI app around the tool's, not a `BaseHTTPMiddleware`; it is an
entry's, beside `main` and `mcp_entry`, since it answers HTTP.
"""
from starlette.datastructures import Headers
from starlette.responses import JSONResponse

from app.infrastructure import config
from app.infrastructure.errors import DomainError


class _PastTheLimitError(Exception):
    """Raised into the app from the body's stream, to stop whatever reads it at the chunk past the limit."""


class BodyLimit:
    """The tool's app behind the body limit; `create_app` installs it around every route and the MCP door."""

    def __init__(self, app):
        """Keep the app that answers every request within the limit."""
        self.app = app

    async def __call__(self, scope, receive, send):
        """Refuse a body past the limit, by its declared length or by its count; hand every other request to the app."""
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = Headers(scope=scope)
        declared = headers.get("content-length")
        if declared is not None and int(declared) > config.MAX_BODY_BYTES:
            return await _refuse(headers, scope, receive, send)
        counted = 0
        past = False

        async def counted_receive():
            """Return the next message of the body, and stop the reader at the first chunk past the limit."""
            nonlocal counted, past
            message = await receive()
            counted += len(message.get("body", b""))
            if counted > config.MAX_BODY_BYTES:
                past = True
                raise _PastTheLimitError
            return message

        async def held_send(message):
            """Send the app's answer, unless the body went past the limit: then the refusal is the answer."""
            if not past:
                await send(message)

        try:
            await self.app(scope, counted_receive, held_send)
        except Exception:
            # FastAPI turns the parser's failure into its own 400, and the MCP SDK into an exception group: once past
            # the limit, whatever the app raised or answered gives way to the refusal.
            if not past:
                raise
        if past:
            await _refuse(headers, scope, receive, send)


async def _refuse(headers: Headers, scope, receive, send) -> None:
    """Answer REQUEST_TOO_LARGE, in the request's language, in the shape every refusal takes."""
    refused = DomainError("REQUEST_TOO_LARGE", megabytes=config.MAX_ATTACHMENT_MEGABYTES)
    await JSONResponse(**refused.answer(headers.get("accept-language")))(scope, receive, send)
