"""What REST adds to the members: the cookie an account made from a link carries, the routes of a person's answers to an
invitation and an owner grant, the bell that renews no session, and the bell's identity."""
from datetime import timedelta

from app.projects.world import in_project
from app.infrastructure.db import utcnow
from app.deps import SESSION_COOKIE
from tests.build import PASSWORD, proven
from tests.entries.conftest import OWNER, Identity
from app.views import commands as commands_views

ACCOUNT = {"name": "Newcomer", "email": "newcomer@example.com", "password": PASSWORD}


def _last_active(slug: str, name: str):
    """Return when the member was last active, as the project's owner reads the members."""
    with in_project(slug, proven("owner")) as ctx:
        return {m.name: m.last_active_at for m in commands_views.member_list(ctx).members}[name]


def _human(build, key: str) -> Identity:
    """Add a human with an account whose email is `<key>@example.com`; answer the proof their requests send."""
    build.person(key)
    build.account(key)
    return Identity(key)


def test_an_account_made_from_a_link_is_signed_in_by_its_cookie(build, client):
    made = client.post(f"/api/invitations/{build.invite_link().token}/account", json=ACCOUNT)
    assert made.status_code == 201, made.text
    cookie = {"Cookie": f"{SESSION_COOKIE}={made.cookies[SESSION_COOKIE]}"}
    client.cookies.clear()  # the client keeps the new session otherwise, and a request with no identity would carry it
    frame = client.get(f"/api/p/{build.slug}/bootstrap", headers=cookie)
    assert (frame.status_code, frame.json()["my_roles"]) == (200, ["tester"])


def test_a_signed_in_person_joins_by_the_links_route(build, client):
    joined = client.post(f"/api/invitations/{build.invite_link().token}/accept", headers=_human(build, "sara"))
    assert (joined.status_code, joined.json()) == (200, {"project_slug": build.slug})


def test_an_invitation_into_an_account_is_accepted_by_its_route(build, client):
    sara = _human(build, "sara")
    accepted = client.post(f"/api/me/invitations/{build.invite('sara@example.com', 'tester')}/accept", headers=sara)
    assert (accepted.status_code, accepted.json()) == (200, {"project_slug": build.slug})


def test_an_invitation_into_an_account_is_declined_by_its_route(build, client):
    omar = _human(build, "omar")
    declined = client.post(f"/api/me/invitations/{build.invite('omar@example.com', 'tester')}/decline", headers=omar)
    assert declined.status_code == 204
    assert client.get(f"/api/p/{build.slug}/bootstrap", headers=omar).status_code == 404  # declined: no member


def test_an_owner_grant_is_declined_by_its_route(build, client):
    grant = build.grant_owner(build.person("tester", "tester"))
    build.account("tester")
    declined = client.post(f"/api/me/owner-grants/{grant}/decline", headers=Identity("tester"))
    assert declined.status_code == 204
    assert client.get(f"/api/p/{build.slug}/members", headers=OWNER).json()["owner_grants"] == []


def test_the_bell_is_marked_read_by_its_route(build, client):
    sara = _human(build, "sara")
    build.invite("sara@example.com", "tester")
    read = client.post("/api/me/notifications/read", json={"ids": None}, headers=sara)
    assert (read.status_code, read.json()["unread"]) == (200, 0)


def test_reading_notifications_does_not_renew_the_session(build, client):
    # Mutation: give the bell's route `who` in place of `who_quiet`; the session is renewed and this goes red.
    # A session opened 10 minutes ago is due its renewal, which any other request makes; its last use is the member's
    # `last_active_at` on the members' list.
    joined = build.newcomer("tester", now=utcnow() - timedelta(minutes=10))
    cookie = {"Cookie": f"{SESSION_COOKIE}={joined.token}"}
    before = _last_active(build.slug, "Newcomer")
    assert client.get("/api/me/notifications", headers=cookie).status_code == 200
    assert _last_active(build.slug, "Newcomer") == before
    assert client.get("/api/me/invitations", headers=cookie).status_code == 200  # the twin
    assert _last_active(build.slug, "Newcomer") > before


def test_the_bell_asks_for_a_person(client):
    assert client.get("/api/me/notifications").status_code == 401
    assert client.post("/api/me/notifications/read", json={"ids": None}).status_code == 401
