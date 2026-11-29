"""The body limit at REST: a body past it is refused before the form's parser or the route reads it, with no session."""
import json

import anyio

from app.infrastructure.config import MAX_BODY_BYTES

CHUNK = 1024 * 1024
HEAD = b'--x\r\nContent-Disposition: form-data; name="file"; filename="a.png"\r\nContent-Type: image/png\r\n\r\n'


def _form(pulled: list[int], chunks: int):
    """Yield one form's file part in `chunks` chunks of CHUNK, writing in `pulled` each chunk the server asked for."""
    for number in range(1, chunks + 1):
        pulled.append(number)
        yield (HEAD if number == 1 else b"") + b"\0" * CHUNK + (b"\r\n--x--\r\n" if number == chunks else b"")


def _upload(client, build, content, headers):
    """Post `content` as a multipart upload to the project's attachments, with no session."""
    return client.post(f"/api/p/{build.slug}/attachments", content=content,
                       headers={"Content-Type": "multipart/form-data; boundary=x", **headers})


# Mutation: `create_app` installs no `BodyLimit`; the form is parsed, the route refuses SIGN_IN_REQUIRED, and this
# goes red.
def test_a_body_that_declares_a_length_past_the_limit_is_refused_before_a_byte_is_read(client, build):
    pulled = []
    refused = _upload(client, build, _form(pulled, 11), {"Content-Length": str(MAX_BODY_BYTES + 1)})
    assert (refused.status_code, refused.json()["code"]) == (413, "REQUEST_TOO_LARGE")
    assert pulled == []


def _sent_in_chunks(app, slug: str, chunks: int) -> tuple[int, dict, int]:
    """Post a form of `chunks` chunks to the app as a server hands it one, with no `Content-Length` and no session.

    Return the answer's status, its body and how many chunks the app asked for: the tests' client reads a body whole
    before it sends it, so only the ASGI messages show where the reading stopped.
    """
    asked, answer = [], {"body": b""}
    scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "POST", "scheme": "http",
             "path": f"/api/p/{slug}/attachments", "raw_path": f"/api/p/{slug}/attachments".encode(),
             "query_string": b"", "root_path": "", "client": ("127.0.0.1", 1), "server": ("tool", 80),
             "headers": [(b"host", b"tool"), (b"content-type", b"multipart/form-data; boundary=x")]}
    form = _form([], chunks)

    async def receive():
        if len(asked) == chunks:
            return {"type": "http.disconnect"}
        asked.append(next(form))
        return {"type": "http.request", "body": asked[-1], "more_body": len(asked) < chunks}

    async def send(message):
        if message["type"] == "http.response.start":
            answer["status"] = message["status"]
        else:
            answer["body"] += message.get("body", b"")

    anyio.run(app, scope, receive, send)
    return answer["status"], json.loads(answer["body"]), len(asked)


# Mutation: `counted_receive` stops counting (`counted += 0`); the parser reads the whole body, and this goes red.
def test_a_body_sent_in_chunks_is_refused_at_the_chunk_past_the_limit(client, build):
    status, body, asked = _sent_in_chunks(client.app, build.slug, 30)
    assert (status, body["code"], asked) == (413, "REQUEST_TOO_LARGE", MAX_BODY_BYTES // CHUNK + 1)


def test_a_body_in_chunks_within_the_limit_reaches_the_route(client, build):
    status, body, asked = _sent_in_chunks(client.app, build.slug, 3)
    assert (status, body["code"], asked) == (401, "SIGN_IN_REQUIRED", 3)


def test_the_refusal_is_in_the_requests_language(client, build):
    refused = _upload(client, build, b"", {"Content-Length": str(MAX_BODY_BYTES + 1), "Accept-Language": "ar"})
    assert refused.json()["message"] == "ما أرسلته أكبر من 10 ميغابايت"
