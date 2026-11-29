"""What REST adds to a check that joins a running round: the page the route answers carries the count of
what joined, which the UI reads."""
from tests.entries.conftest import OWNER


def test_the_page_after_a_write_carries_what_joined(build, client):
    # the UI reads only the page the route answers, so the count must reach it
    section = build.section("Users", "USR", checks=("first",))
    rnd = build.round()
    written = client.post(f"/api/p/{build.slug}/checks", headers=OWNER, json={
        "node_id": section.id, "check_type": "boundary", "element": "through the route",
        "steps": [{"action": "do", "expected": "see"}]})
    assert (written.status_code, written.json()["joined"]) == (201, [{"round": rnd.number, "checks": 1}])
    read = client.get(f"/api/p/{build.slug}/checks/{written.json()['code']}", headers=OWNER)
    assert read.json()["joined"] == []
