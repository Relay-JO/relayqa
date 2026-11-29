"""What the password routes add: a request that waits for a password slot holds no thread, so the other pages answer
during a flood of sign-ins."""
import threading
from concurrent.futures import ThreadPoolExecutor

import anyio
import httpx2
import pytest

from app.identity import commands as commands_identity
from app.workflows import accounts as workflows_accounts
from app.projects import commands as commands_projects
from app.deps import PASSWORD_SLOTS, who
from app.infrastructure.errors import DomainError
from app.main import create_app
from app.identity import accounts as accounts_engine
from tests.account_snapshot import OMAR_EMAIL, accounts_admin, accounts_admin_snapshot, database_template
from tests.build import PASSWORD, proven
from tests.entries.conftest import OWNER

# How long the test waits for what must happen at once: past it, the test fails, never passes.
DEADLINE_SECONDS = 10


def test_a_page_answers_while_every_password_slot_is_held(build, client, monkeypatch):
    # 40 sign-ins at once, each password check held until the page has answered: before the slots they held every one
    # of AnyIO's 40 threads, and the page waited for them. No clock decides. Mutation: `in_password_slot` runs
    # the command with no slot; the page finds no thread and the test fails at its deadline.
    check = accounts_engine.verify_password
    inside, release, held = threading.Condition(), threading.Event(), []

    def held_check(*args):
        with inside:
            held.append(args)
            inside.notify_all()
        release.wait(DEADLINE_SECONDS)
        return check(*args)

    monkeypatch.setattr(accounts_engine, "verify_password", held_check)
    monkeypatch.setattr("app.deps.PASSWORD_WAIT_SECONDS", 1)
    flood = [threading.Thread(target=client.post, args=("/api/sign-in",),
                              kwargs={"json": {"email": f"p{n}@example.com", "password": "x"}}) for n in range(40)]
    for sign_in in flood:
        sign_in.start()
    with inside:
        assert inside.wait_for(lambda: len(held) >= PASSWORD_SLOTS, DEADLINE_SECONDS), "the slots never filled"
    answers = []
    page = threading.Thread(target=lambda: answers.append(client.get("/api/me", headers=OWNER)))
    page.start()
    page.join(DEADLINE_SECONDS)
    answered_while_held = not page.is_alive()
    release.set()
    for sign_in in flood:
        sign_in.join()
    page.join()
    assert answered_while_held, "the page waited for the password checks"
    assert answers[0].status_code == 200, answers[0].text


_SLOT_ACCOUNT = {"name": "سارة", "email": "sara@example.com", "password": PASSWORD}


@pytest.mark.parametrize("method, path, body, commands, command", [
    ("POST", "/api/first-run/admin", {"setup_code": "x", **_SLOT_ACCOUNT}, workflows_accounts, "create_admin"),
    ("POST", "/api/sign-in", {"email": "sara@example.com", "password": PASSWORD}, workflows_accounts, "sign_in"),
    ("POST", "/api/invitations/x/account", _SLOT_ACCOUNT, workflows_accounts, "accept_invitation_with_account"),
    ("POST", "/api/sign-up", _SLOT_ACCOUNT, workflows_accounts, "sign_up"),
    ("POST", "/api/sign-up-links/x", _SLOT_ACCOUNT, workflows_accounts, "sign_up_by_link"),
    ("POST", "/api/reset-links/x", {"password": PASSWORD}, workflows_accounts, "use_reset_link"),
    ("PUT", "/api/me/email", {"email": "sara@example.com", "current_password": PASSWORD},
     workflows_accounts, "change_email"),
    ("PUT", "/api/me/password", {"current_password": PASSWORD, "new_password": "secret-2"},
     commands_identity, "change_password"),
])
def test_every_password_route_takes_a_slot(monkeypatch, method, path, body, commands, command):
    # Stand in at the command so both requests exercise the real slot without making an account per route.
    def reached_command(*args, **kwargs):
        raise DomainError("SIGN_IN_FAILED")

    app = create_app(serve_web=False)
    app.dependency_overrides[who] = lambda: proven(None)
    monkeypatch.setattr(commands, command, reached_command)

    async def ask():
        limiter = anyio.CapacityLimiter(1)
        app.state.password_slots = limiter
        async with httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app), base_url="http://tool") as client:
            holder = object()
            with monkeypatch.context() as patch:
                patch.setattr("app.deps.PASSWORD_WAIT_SECONDS", 0)
                await limiter.acquire_on_behalf_of(holder)
                try:
                    busy = await client.request(method, path, json=body)
                finally:
                    limiter.release_on_behalf_of(holder)
            return busy, await client.request(method, path, json=body)

    response, twin = anyio.run(ask)
    assert (response.status_code, response.json().get("code")) == (503, "SERVER_BUSY"), response.text
    assert (twin.status_code, twin.json().get("code")) == (401, "SIGN_IN_FAILED"), twin.text


def test_a_sign_in_waits_for_a_free_slot(client, accounts_admin):
    limiter = client.portal.call(lambda: anyio.CapacityLimiter(1))
    entered = threading.Event()

    class ObservedSlot:
        async def acquire(self):
            entered.set()
            await limiter.acquire()

        def release(self):
            limiter.release()

    client.app.state.password_slots = ObservedSlot()
    client.portal.call(limiter.acquire_on_behalf_of, limiter)
    with ThreadPoolExecutor(max_workers=1) as executor:
        started = executor.submit(client.post, "/api/sign-in",
                                  json={"email": OMAR_EMAIL, "password": PASSWORD})
        try:
            assert entered.wait(DEADLINE_SECONDS), "sign-in never tried to acquire a slot"
            assert not started.done(), "sign-in answered while the slot was held"
        finally:
            client.portal.call(limiter.release_on_behalf_of, limiter)
        response = started.result(timeout=DEADLINE_SECONDS)
    assert response.status_code == 200, response.text
