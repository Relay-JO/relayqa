"""A write is committed before its answer starts.

Found live: the session dependency committed after the response was sent, so a request fired right after
another (one action right after another) could read the state from before the first. The test reads the ticket through
the command's read at the exact moment the response starts, the only point where the ordering is observable without a
timing race; the read opens a session of its own, which sees only what was committed.
"""
from fastapi.testclient import TestClient

from app.projects.world import in_project
from app.tickets import commands as commands_tickets
from app.main import create_app
from tests.build import proven
from tests.entries.conftest import OWNER


def test_write_is_committed_when_response_starts(build):
    # Mutation: declare `deps.ProjectCtx` without `scope="function"`; the priority read at the start is not "urgent".
    code = build.ticket(node=build.section().id)
    inner = create_app(serve_web=False)
    seen: list[str | None] = []

    async def probe(scope, receive, send):
        async def send_and_read(message):
            if message["type"] == "http.response.start" and scope.get("path", "").endswith("/actions"):
                with in_project(build.slug, proven("owner")) as ctx:
                    seen.append(commands_tickets.ticket_page(ctx, code).priority)
            await send(message)

        await inner(scope, receive, send_and_read)

    with TestClient(probe) as client:
        answered = client.post(f"/api/p/{build.slug}/tickets/{code}/actions", headers=OWNER,
                               json={"action": "set_priority", "priority": "urgent"})
        assert answered.status_code == 200
    assert seen == ["urgent"]
