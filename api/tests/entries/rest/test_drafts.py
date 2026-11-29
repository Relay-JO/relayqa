"""What the drafts' routes add: a repeated acceptance or rejection with the same `Repeat-Key` is answered once."""
from sqlalchemy import func, select

from app.projects.world import in_project
from app.checks.models import Check
from tests.build import AGENT_KEY, person_id, proven
from tests.entries.conftest import OWNER


def test_acceptance_routes_answer_once_for_a_repeat_key(build, client):
    node = build.section("Synthetic drafts", "DFT").id
    build.drafts_on()
    ids = [made.draft_id for made in build.checks(node, "First", "Second", "Third", who=AGENT_KEY)]
    url = f"/api/p/{build.slug}/drafts"
    accept = {**OWNER, "Repeat-Key": "synthetic-accept"}
    first = client.post(f"{url}/accept", json={"ids": ids[:1]}, headers=accept)
    again = client.post(f"{url}/accept", json={"ids": ids[:1]}, headers=accept)
    assert (first.status_code, again.json()) == (200, first.json())
    reject = {**OWNER, "Repeat-Key": "synthetic-reject"}
    answers = [client.post(f"{url}/reject", json={"ids": ids[1:]}, headers=reject) for _ in range(2)]
    assert [answer.status_code for answer in answers] == [204, 204]
    with in_project(build.slug, proven("owner")) as ctx:
        assert ctx.session.scalar(select(func.count()).select_from(Check)) == 1


def test_the_owner_turns_the_agents_draft_setting_on_and_off_by_its_route(build, client):
    url = f"/api/me/agents/{person_id(AGENT_KEY)}/drafts"
    turned = [client.patch(url, json={"on": on}, headers=OWNER) for on in (True, False)]
    assert [(answer.status_code, answer.json()["drafts_on"]) for answer in turned] == [(200, True), (200, False)]
