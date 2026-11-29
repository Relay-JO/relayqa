"""The admin panel's routes, an entry of the REST API: accounts, sign-up links, projects, settings and the log."""
from fastapi import APIRouter, Depends

from app.admin import commands as commands_admin
from app.deps import Offset, PageSize, ProjectFilter, Proven, Slug, who
from app.views.shapes import SecurityLogOut
from app.admin.shapes import (
    AccountMemberships, AdminAccounts, EmailOnIn, NameOwnerIn, OpenSignUpIn, OwnerCandidate, ProjectOverview,
    ResetLinkOut, SignUpLinkMade, SuspendIn, ToolSettings,
)
from app.projects.shapes import OwnerGrantOut
from app.identity.shapes import MailServerIn, SignUpLinkOut

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(who)])


@router.get("/security-log", response_model=SecurityLogOut)
def admin_security_log(proven: Proven, project: ProjectFilter = None, offset: Offset = None,
                       limit: PageSize = None):
    """Return the whole security log, newest first, or one project's events. For the admin alone."""
    return commands_admin.admin_security_log(proven, project_slug=project, offset=offset or 0,
                                             limit=limit)


@router.get("/accounts", response_model=AdminAccounts)
def admin_accounts(proven: Proven):
    """Return every account, with whether it is suspended and the reset link it asked for, and the sign-up links."""
    return commands_admin.admin_accounts(proven)


@router.get("/accounts/{person_id}/memberships", response_model=AccountMemberships)
def memberships_of(person_id: int, proven: Proven):
    """Return the projects an account belongs to with its roles in each: names and roles, no content."""
    return commands_admin.memberships_of(proven, person_id)


@router.post("/accounts/{person_id}/suspend", status_code=204)
def suspend_account(person_id: int, data: SuspendIn, proven: Proven):
    """Suspend an account, alone or with its removal from all projects. Answer 204."""
    commands_admin.suspend_account(proven, person_id, data)


@router.post("/accounts/{person_id}/reactivate", status_code=204)
def reactivate_account(person_id: int, proven: Proven):
    """Lift an account's suspension. Answer 204."""
    commands_admin.reactivate_account(proven, person_id)


@router.post("/accounts/{person_id}/remove-from-projects", status_code=204)
def remove_from_all_projects(person_id: int, proven: Proven):
    """End every membership of an account that is already suspended. Answer 204."""
    commands_admin.remove_from_all_projects(proven, person_id)


@router.post("/accounts/{person_id}/reset-link", response_model=ResetLinkOut, status_code=201)
def give_reset_link(person_id: int, proven: Proven):
    """Make a one-time reset link for an account; its token is in this answer alone."""
    return commands_admin.give_reset_link(proven, person_id)


@router.get("/sign-up-links", response_model=list[SignUpLinkOut])
def sign_up_links(proven: Proven):
    """Return the sign-up links not used and not cancelled, newest first."""
    return commands_admin.sign_up_links(proven)


@router.post("/sign-up-links", response_model=SignUpLinkMade, status_code=201)
def make_sign_up_link(proven: Proven):
    """Make a one-time sign-up link; its token is in this answer alone."""
    return commands_admin.make_sign_up_link(proven)


@router.post("/sign-up-links/{link_id}/cancel", status_code=204)
def cancel_sign_up_link(link_id: int, proven: Proven):
    """Cancel a sign-up link before it is used. Answer 204."""
    commands_admin.cancel_sign_up_link(proven, link_id)


@router.get("/projects", response_model=list[ProjectOverview])
def projects_overview(proven: Proven):
    """Return every project's name, owners, member count and size: no content. For the admin alone."""
    return commands_admin.projects_overview(proven)


@router.get("/projects/{slug}/owner-candidates", response_model=list[OwnerCandidate])
def owner_candidates(slug: Slug, proven: Proven):
    """Return the members the admin may name as the project's owner."""
    return commands_admin.owner_candidates(proven, slug)


@router.post("/projects/{slug}/owner", response_model=OwnerGrantOut, status_code=201)
def name_owner(slug: Slug, data: NameOwnerIn, proven: Proven):
    """Name an owner for a project with no active owner: a member, or a person from outside by their email."""
    return commands_admin.name_owner(proven, slug, data)


@router.get("/settings", response_model=ToolSettings)
def tool_settings(proven: Proven):
    """Return the tool's own settings. For the admin alone."""
    return commands_admin.tool_settings(proven)


@router.put("/settings", response_model=ToolSettings)
def set_tool_settings(data: OpenSignUpIn, proven: Proven):
    """Open or close sign-up. For the admin alone."""
    return commands_admin.set_open_sign_up(proven, data)


@router.put("/settings/mail-server", response_model=ToolSettings)
def save_mail_server(data: MailServerIn, proven: Proven):
    """Save the mail server and the tool's address. For the admin alone."""
    return commands_admin.save_mail_server(proven, data)


@router.put("/settings/email", response_model=ToolSettings)
def set_email_on(data: EmailOnIn, proven: Proven):
    """Turn email on or off. For the admin alone."""
    return commands_admin.set_email_on(proven, data)


@router.post("/settings/test-message", response_model=ToolSettings)
def send_test_message(proven: Proven):
    """Send a test message to the admin's own address now. For the admin alone."""
    return commands_admin.send_test_message(proven)
