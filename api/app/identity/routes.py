"""Identity's routes, an entry of the REST API.

The first run, a sign-up link's page, a reset request and its link, the confirmation of a new email, the turn-off
link, sign-out and the password. An entry: it reads the request, calls an identity command, and returns its shape. The routes that need a workflow (the
sign-in, the sign-up, the profile) are in `app/workflows/routes.py`. The closed list
of routes a request with no identity reaches is `OPEN_ROUTES` in `tests/entries/rest/test_identity.py`.
"""
from fastapi import APIRouter, Depends, Request, Response

from app.deps import ClientIp, Lang, Proven, clear_session_cookie, in_password_slot, limit_by_address, who
from app.identity import commands as commands_identity
from app.identity.shapes import (
    EmailConfirmed,
    EmailOffOut,
    FirstRunOut,
    PasswordChange,
    ResetLinkPage,
    ResetRequestIn,
    SignUpLinkPage,
)

# The routes a request with no identity reaches: the first run, a sign-up link's page, the reset links and the
# confirmation of a new email.
open_router = APIRouter(prefix="/api", tags=["accounts"], dependencies=[Depends(limit_by_address)])
accounts_router = APIRouter(prefix="/api", tags=["accounts"], dependencies=[Depends(who)])


@open_router.get("/first-run", response_model=FirstRunOut)
def get_first_run():
    """Return what the first run asks for."""
    return commands_identity.first_run_state()


@open_router.get("/sign-up-links/{link}", response_model=SignUpLinkPage)
def read_sign_up_link(link: str, lang: Lang):
    """Return what a sign-up link shows before it is used: who made it, and when it stops working."""
    return commands_identity.read_sign_up_link(link, lang)


@open_router.post("/reset-requests", status_code=204)
def ask_reset_link(data: ResetRequestIn, ip: ClientIp):
    """Ask for a reset link for the account of an email. Answer 204 for every email."""
    commands_identity.ask_reset_link(data, ip=ip)


@open_router.get("/reset-links/{link}", response_model=ResetLinkPage)
def read_reset_link(link: str, _lang: Lang):
    """Return what a reset link shows before it is used: the email of its account."""
    # `_lang` only keeps the Accept-Language header in the route's schema: a refusal is answered in it.
    return commands_identity.read_reset_link(link)


@open_router.post("/email-confirmations/{link}", response_model=EmailConfirmed)
def confirm_email(link: str, _lang: Lang, ip: ClientIp):
    """Make a confirmed new email the account's: the link proves the mailbox, so no sign-in is asked."""
    # `_lang` only keeps the Accept-Language header in the route's schema: a refusal is answered in it.
    return commands_identity.confirm_email(link, ip=ip)


@open_router.post("/email-off/{link}", response_model=EmailOffOut)
def turn_notifications_email_off(link: str, _lang: Lang):
    """Turn off the notifications email of the account the link names: the page's script, or a mail program's click.

    A mail program posts `List-Unsubscribe=One-Click` as a form, so the route reads no body.
    """
    return commands_identity.turn_notifications_email(link, False)


@open_router.post("/email-off/{link}/on", response_model=EmailOffOut)
def turn_notifications_email_on(link: str, _lang: Lang):
    """Turn the notifications email of the account the link names back on, every 15 minutes."""
    return commands_identity.turn_notifications_email(link, True)


@accounts_router.post("/sign-out", status_code=204)
def sign_out(response: Response, proven: Proven):
    """End the session and clear its cookie. Answer 204."""
    commands_identity.sign_out(proven)
    clear_session_cookie(response)


@accounts_router.put("/me/password", status_code=204)
async def change_password(data: PasswordChange, proven: Proven, request: Request):
    """Change the person's own password, and end their other sessions. Answer 204."""
    await in_password_slot(request, lambda: commands_identity.change_password(proven, data))
