"""Workflows' routes, an entry of the REST API: the translation layer between HTTP and the workflows.

No logic here: read the request, call the engine, return its shape. Every path under /api/p/{slug}/ works on that
project's data alone; the accounts' paths are outside any project, and are the only ones that write the session's
cookie. Every router but `open_router` asks who the request is (`deps.who`) before anything else, so a route added to
one is closed to a request with no identity. Of this module's routes, `open_router` holds the first run's admin, the
sign-in, an invitation link's account, open sign-up, a sign-up link's account and a reset link's password; each
package's own routes are in its `routes.py`. The whole closed list of open
routes, the health check and the UI's files of `main.py` with them, is `OPEN_ROUTES` in
`tests/entries/rest/test_identity.py`.
"""
from typing import Literal

from fastapi import APIRouter, Depends, Request, Response

from app.projects.world import answer_once
from app.checks import commands as commands_checks
from app.views import commands as commands_views
from app.rounds import commands as commands_rounds
from app.workflows import accounts as workflows_accounts
from app.workflows import bell as workflows_bell
from app.workflows import checks as workflows_checks
from app.workflows import members as workflows_members
from app.workflows import projects as workflows_projects
from app.workflows import record_result as workflows_record_result
from app.workflows import releases as workflows_releases
from app.workflows import rounds as workflows_rounds
from app.workflows import settings as workflows_settings
from app.deps import (RepeatKeyHeader, ClientIp, Lang, ProjectCtx, Proven, in_password_slot, limit_by_address,
                      set_session_cookie, who)
from app.checks.shapes import CheckCreate, CheckOut, CheckUpdate, DraftIds, DraftsAccepted, NodeCreate, NodeUpdate
from app.identity.shapes import (
    BrowserZoneIn, EmailChange, FirstRunIn, InvitationAccountIn, MeOut, NewPasswordIn, NotifyEveryIn, ProfileUpdate,
    SignIn, SignUpIn,
)
from app.infrastructure.shapes import NotificationsRead
from app.projects.shapes import (
    EnvironmentIn, EnvironmentMove, ProductLanguageIn, ProductLanguageMove, ProjectCreate, RolesIn,
)
from app.releases.shapes import ReleaseIn, VerdictIn
from app.rounds.shapes import RoundOut, ResultIn
from app.views.shapes import (
    CheckDetail, EnvironmentOut, ProductLanguageOut, NodeDetail, Notifications, ProjectOut, ReleaseOut, ReleasePage,
    ResultRecorded, ResultSaved,
)

# The routes a request with no identity reaches: the first run, the sign-in, an invitation link, open sign-up, a sign-up
# link and the reset links. Closed by `tests/entries/rest/test_identity.py`.
open_router = APIRouter(prefix="/api", tags=["accounts"], dependencies=[Depends(limit_by_address)])
accounts_router = APIRouter(prefix="/api", tags=["accounts"], dependencies=[Depends(who)])
# The bell's own router, which holds the route that marks it read; its list and polling route are in
# `app/views/routes.py`, under the same prefix. The router asks for no identity itself and each route asks for its own.
notifications_router = APIRouter(prefix="/api/me/notifications", tags=["notifications"])
projects_router = APIRouter(prefix="/api/projects", tags=["projects"], dependencies=[Depends(who)])
router = APIRouter(prefix="/api/p/{slug}", tags=["project"], dependencies=[Depends(who)])


# ── accounts ──


@open_router.post("/first-run/admin", response_model=MeOut, status_code=201)
async def create_admin(data: FirstRunIn, lang: Lang, request: Request, response: Response, ip: ClientIp):
    """Create the admin, and sign them in."""
    signed_in = await in_password_slot(request, lambda: workflows_accounts.create_admin(data, lang, ip=ip))
    set_session_cookie(response, request, signed_in.token)
    return signed_in.me


@open_router.post("/sign-in", response_model=MeOut)
async def sign_in(data: SignIn, request: Request, response: Response, _lang: Lang, ip: ClientIp):
    """Sign a person in: the answer carries the session's cookie. Four passwords are checked at once."""
    # `_lang` only keeps the Accept-Language header in the route's schema: a refusal is answered in it.
    signed_in = await in_password_slot(request, lambda: workflows_accounts.sign_in(data, ip=ip))
    set_session_cookie(response, request, signed_in.token)
    return signed_in.me


@open_router.post("/invitations/{link}/account", response_model=MeOut, status_code=201)
async def accept_invitation_with_account(link: str, data: InvitationAccountIn, lang: Lang, request: Request,
                                         response: Response, ip: ClientIp):
    """Create an account from an invitation link, join its project, and sign the new person in."""
    signed_in = await in_password_slot(
        request, lambda: workflows_accounts.accept_invitation_with_account(link, data, lang, ip=ip))
    set_session_cookie(response, request, signed_in.token)
    return signed_in.me


@open_router.post("/sign-up", response_model=MeOut, status_code=201)
async def sign_up(data: SignUpIn, lang: Lang, request: Request, response: Response, ip: ClientIp):
    """Create an account while sign-up is open, and sign the new person in."""
    signed_in = await in_password_slot(request, lambda: workflows_accounts.sign_up(data, lang, ip=ip))
    set_session_cookie(response, request, signed_in.token)
    return signed_in.me


@open_router.post("/sign-up-links/{link}", response_model=MeOut, status_code=201)
async def sign_up_by_link(link: str, data: SignUpIn, lang: Lang, request: Request, response: Response,
                          ip: ClientIp):
    """Create an account with no project from a sign-up link, and sign the new person in."""
    signed_in = await in_password_slot(request, lambda: workflows_accounts.sign_up_by_link(link, data, lang, ip=ip))
    set_session_cookie(response, request, signed_in.token)
    return signed_in.me


@open_router.post("/reset-links/{link}", response_model=MeOut)
async def use_reset_link(link: str, data: NewPasswordIn, request: Request, response: Response, _lang: Lang,
                         ip: ClientIp):
    """Set a new password from a reset link, and sign the person in: the answer carries the session's cookie."""
    signed_in = await in_password_slot(request, lambda: workflows_accounts.use_reset_link(link, data, ip=ip))
    set_session_cookie(response, request, signed_in.token)
    return signed_in.me


@accounts_router.get("/me", response_model=MeOut)
def get_me(proven: Proven):
    """Return the person signed in."""
    return workflows_accounts.me(proven)


@accounts_router.put("/me/profile", response_model=MeOut)
def update_profile(data: ProfileUpdate, proven: Proven):
    """Change the person's own name, UI language, stall days and time zone."""
    return workflows_accounts.update_profile(proven, data)


@accounts_router.put("/me/browser-zone", response_model=MeOut)
def set_browser_zone(data: BrowserZoneIn, proven: Proven):
    """Follow the browser's zone while the person picked none."""
    return workflows_accounts.set_browser_zone(proven, data)


@accounts_router.put("/me/email", response_model=MeOut)
async def change_email(data: EmailChange, proven: Proven, request: Request):
    """Change the person's own email."""
    return await in_password_slot(request, lambda: workflows_accounts.change_email(proven, data))


@accounts_router.put("/me/notify-every", response_model=MeOut)
def set_notify_every(data: NotifyEveryIn, proven: Proven):
    """Set how often the person's notifications are emailed."""
    return workflows_accounts.set_notify_every(proven, data)


@accounts_router.delete("/me/email-confirmation", response_model=MeOut)
def cancel_email_change(proven: Proven):
    """Cancel the person's new email that waits for its link."""
    return workflows_accounts.cancel_email_change(proven)


# ── notifications ──


@notifications_router.post("/read", response_model=Notifications, dependencies=[Depends(who)])
def read_notifications(data: NotificationsRead, proven: Proven):
    """Mark notifications read: the ones named, or every unread one."""
    return workflows_bell.read_notifications(proven, data)


# ── projects ──


@projects_router.post("", response_model=ProjectOut, status_code=201)
def create_project(data: ProjectCreate, proven: Proven):
    """Create a project, owned by the person who asks."""
    return workflows_projects.create_project(proven, data)


# ── members ──


@router.put("/members/{person_id}/roles", status_code=204)
def change_roles(ctx: ProjectCtx, person_id: int, data: RolesIn):
    """Set the roles a member holds. For the owners, an owner's own roles excepted. Answer 204."""
    workflows_members.change_roles(ctx, person_id, data)


@router.delete("/members/{person_id}", status_code=204)
def remove_member(ctx: ProjectCtx, person_id: int):
    """End a member's access at once. For the owners, another owner excepted. Answer 204."""
    workflows_members.remove_member(ctx, person_id)


@router.post("/leave", status_code=204)
def leave_project(ctx: ProjectCtx):
    """Leave the project by oneself. The last owner cannot. Answer 204."""
    workflows_members.leave_project(ctx)


@router.post("/members/{person_id}/away", status_code=204)
def set_member_away(ctx: ProjectCtx, person_id: int):
    """Set away a member who left with no warning. For the owners. Answer 204."""
    workflows_members.set_member_away(ctx, person_id)


# ── project settings ──


@router.post("/environments", response_model=EnvironmentOut, status_code=201)
def add_environment(ctx: ProjectCtx, data: EnvironmentIn):
    """Add an environment at the end of the list. For the owners."""
    return workflows_settings.add_environment(ctx, data)


@router.patch("/environments/{environment_id}", response_model=EnvironmentOut)
def rename_environment(ctx: ProjectCtx, environment_id: int, data: EnvironmentIn):
    """Rename an environment. For the owners."""
    return workflows_settings.rename_environment(ctx, environment_id, data)


@router.post("/environments/{environment_id}/move", response_model=list[EnvironmentOut])
def move_environment(ctx: ProjectCtx, environment_id: int, data: EnvironmentMove):
    """Put an environment before another, or at the end, and answer the list. For the owners."""
    return workflows_settings.move_environment(ctx, environment_id, data)


@router.post("/environments/{environment_id}/{state}", response_model=EnvironmentOut)
def set_environment_active(ctx: ProjectCtx, environment_id: int, state: Literal["activate", "deactivate"]):
    """Disable or enable an environment. For the owners."""
    return workflows_settings.set_environment_active(ctx, environment_id, state == "activate")


@router.post("/product-languages", response_model=ProductLanguageOut, status_code=201)
def add_product_language(ctx: ProjectCtx, data: ProductLanguageIn):
    """Add a product language at the end of the list. For the owners."""
    return workflows_settings.add_product_language(ctx, data)


@router.patch("/product-languages/{product_language_id}", response_model=ProductLanguageOut)
def rename_product_language(ctx: ProjectCtx, product_language_id: int, data: ProductLanguageIn):
    """Rename a product language. For the owners."""
    return workflows_settings.rename_product_language(ctx, product_language_id, data)


@router.post("/product-languages/{product_language_id}/move", response_model=list[ProductLanguageOut])
def move_product_language(ctx: ProjectCtx, product_language_id: int, data: ProductLanguageMove):
    """Put a product language before another, or at the end, and answer the list. For the owners."""
    return workflows_settings.move_product_language(ctx, product_language_id, data)


@router.post("/product-languages/{product_language_id}/{state}", response_model=ProductLanguageOut)
def set_product_language_active(ctx: ProjectCtx, product_language_id: int,
                                state: Literal["activate", "deactivate"]):
    """Disable or enable a product language. For the owners."""
    return workflows_settings.set_product_language_active(ctx, product_language_id, state == "activate")


@router.delete("/product-languages/{product_language_id}", status_code=204)
def delete_product_language(ctx: ProjectCtx, product_language_id: int):
    """Delete a product language. For the owners. Answer 204."""
    workflows_settings.delete_product_language(ctx, product_language_id)


# ── tree ──


@router.post("/nodes", response_model=NodeDetail, status_code=201)
def create_node(ctx: ProjectCtx, data: NodeCreate):
    """Create a top section or a branch."""
    node = commands_checks.create_node(ctx, data)
    return commands_views.node_page(ctx, node.id)


@router.patch("/nodes/{node_id}", response_model=NodeDetail)
def update_node(ctx: ProjectCtx, node_id: int, data: NodeUpdate):
    """Edit a node."""
    node = commands_checks.update_node(ctx, node_id, data)
    return commands_views.node_page(ctx, node.id)


@router.post("/nodes/{node_id}/{state}", response_model=NodeDetail)
def set_node_active(ctx: ProjectCtx, node_id: int, state: Literal["activate", "deactivate"]):
    """Deactivate or activate a node."""
    node = workflows_checks.set_node_active(ctx, node_id, state == "activate")
    return commands_views.node_page(ctx, node.id).model_copy(update={"joined": node.joined})


# ── checks ──


@router.post("/checks", response_model=CheckDetail, status_code=201)
def create_check(ctx: ProjectCtx, data: CheckCreate, key: RepeatKeyHeader = None):
    """Create a check with an automatic code. A repeat key sent again gets the first answer."""
    check = answer_once(ctx, key, CheckOut, workflows_checks.create_check, data)
    return commands_views.check_page(ctx, check.code).model_copy(update={"joined": check.joined})


@router.patch("/checks/{code}", response_model=CheckDetail)
def update_check(ctx: ProjectCtx, code: str, data: CheckUpdate):
    """Edit a check; a changed text becomes a new version."""
    check = workflows_checks.update_check(ctx, code, data)
    return commands_views.check_page(ctx, check.code).model_copy(update={"joined": check.joined})


@router.post("/checks/{code}/{state}", response_model=CheckDetail)
def set_check_active(ctx: ProjectCtx, code: str, state: Literal["activate", "deactivate"]):
    """Deactivate or activate a check."""
    check = workflows_checks.set_check_active(ctx, code, state == "activate")
    return commands_views.check_page(ctx, check.code).model_copy(update={"joined": check.joined})


@router.put("/rounds/{round_id}/results/{code}", response_model=ResultSaved)
def record_result(ctx: ProjectCtx, round_id: int, code: str, data: ResultIn, _lang: Lang, key: RepeatKeyHeader = None):
    """Save a check's result in a round. A repeat key sent again gets the first answer."""
    # The context already carries the language; `_lang` only keeps the Accept-Language header in the route's schema.
    recorded = answer_once(ctx, key, ResultRecorded, workflows_record_result.record_result, round_id, code, data)
    # Asked after the save, in the same transaction: asked before, it would point at the check just saved.
    return ResultSaved(result=recorded.result, ticket_changes=recorded.ticket_changes,
                       next_target=commands_rounds.next_check(ctx, round_id, code))


# ── releases ──


@router.post("/releases", response_model=ReleaseOut, status_code=201)
def create_release(ctx: ProjectCtx, data: ReleaseIn):
    """Create a release. For the owners."""
    return workflows_releases.create_release(ctx, data)


@router.patch("/releases/{release_id}", response_model=ReleaseOut)
def update_release(ctx: ProjectCtx, release_id: int, data: ReleaseIn):
    """Correct an open release's name and target date. For the owners."""
    return workflows_releases.update_release(ctx, release_id, data)


@router.post("/releases/{release_id}/verdict", response_model=ReleasePage)
def give_verdict(ctx: ProjectCtx, release_id: int, data: VerdictIn):
    """Give an open release its readiness verdict: ready, or not ready with the reason. For the owners."""
    return workflows_releases.give_verdict(ctx, release_id, data)


@router.post("/releases/{release_id}/release", response_model=ReleasePage)
def mark_released(ctx: ProjectCtx, release_id: int):
    """Mark a release released, once its rounds are closed and its verdict is "ready". For the owners."""
    return workflows_releases.mark_released(ctx, release_id)


# ── rounds ──


@router.post("/rounds/{round_id}/close", response_model=RoundOut)
def close_round(ctx: ProjectCtx, round_id: int):
    """Close a round."""
    return workflows_rounds.close_round(ctx, round_id)


# ── drafts ──


@router.post("/drafts/accept", response_model=DraftsAccepted)
def accept_drafts(ctx: ProjectCtx, data: DraftIds, key: RepeatKeyHeader = None):
    """Accept waiting drafts, once for its repeat key."""
    return answer_once(ctx, key, DraftsAccepted, workflows_checks.accept_drafts, data)


@router.post("/drafts/{draft_id}/accept", response_model=DraftsAccepted)
def edit_and_accept_draft(ctx: ProjectCtx, draft_id: int, data: CheckCreate, key: RepeatKeyHeader = None):
    """Accept one waiting draft with an edited text and place, once for its repeat key."""
    return answer_once(ctx, key, DraftsAccepted, workflows_checks.edit_and_accept_draft, draft_id, data)


