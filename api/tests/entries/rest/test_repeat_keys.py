"""What REST adds to a repeat key: the `Repeat-Key` header on each keyed route."""
from app.main import create_app
from tests.app_source import KEYED_ROUTES
from tests.entries.conftest import OWNER


def test_a_ticket_sent_again_is_opened_once(build, client):
    given = {"kind": "bug", "title": "Synthetic repeated write", "severity": "major", "steps_to_reproduce": "Open"}
    headers = {**dict(OWNER), "Repeat-Key": "synthetic-key-1"}
    first = client.post(f"/api/p/{build.slug}/tickets", headers=headers, json=given)
    second = client.post(f"/api/p/{build.slug}/tickets", headers=headers, json=given)
    assert first.status_code == second.status_code == 201
    assert first.json()["code"] == second.json()["code"]


def test_the_keyed_routes_read_a_repeat_key():
    # Mutation: drop the `Repeat-Key` header from one keyed route; this goes red, naming the route.
    paths = create_app(serve_web=False).openapi()["paths"]
    assert paths
    found = {(method, path) for path, methods in paths.items() for method, operation in methods.items()
             if any(p["name"] == "Repeat-Key" and p["in"] == "header" for p in operation.get("parameters", []))}
    assert found == KEYED_ROUTES
