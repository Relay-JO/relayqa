"""What the tickets' routes add: the wire refuses a ticket with no kind, a priority at its opening, and a note that
opens a feature."""
from tests.build import CHECK_ELEMENT
from tests.entries.conftest import OWNER


def test_kind_is_required(build, client):
    r = client.post(f"/api/p/{build.slug}/tickets", json={"title": "x", "node_id": build.section().id}, headers=OWNER)
    assert r.status_code == 422, r.text


def test_no_request_sets_the_priority_at_the_opening(build, client):
    # no request sets the priority at the opening: the wire refuses the field
    r = client.post(f"/api/p/{build.slug}/tickets", json={"kind": "feature", "title": "x", "node_id": build.section().id,
                                                          "severity": "major", "priority": "urgent"}, headers=OWNER)
    assert (r.status_code, r.json()["code"], r.json()["params"]) == (422, "INPUT_INVALID", {"fields": ["priority"]})


def test_a_note_cannot_open_a_feature(build, client):
    build.section(checks=(CHECK_ELEMENT,))
    rnd = build.round()
    r = client.put(f"/api/p/{build.slug}/rounds/{rnd.id}/results/USR-001",
                   json={"result": "note", "note": "ينقصه زر", "ticket_kind": "feature", "severity": "minor"},
                   headers=OWNER)
    # the wire refuses the value itself, before any rule
    assert (r.status_code, r.json()["code"], r.json()["params"]) == (422, "INPUT_INVALID", {"fields": ["ticket_kind"]})
