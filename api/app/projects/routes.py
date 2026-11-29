"""Projects' routes, an entry of the REST API.

An invitation's link and the person's own invitations, owner grants and agents (outside any project), and, inside a
project, its repo link, its invitations, the owner role's grants, a member's state, a human's agents in it, an
environment's delete and the attachments' upload and file. An entry: it reads the request, calls a projects command and
returns its shape. The routes that need a workflow, or wrap another module's command, are in `app/workflows/routes.py`.
"""
from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import FileResponse

from app.deps import Lang, ProjectCtx, Proven, Slug, in_a_thread, limit_by_address, who
from app.infrastructure.shapes import AttachmentOut
from app.projects import commands as commands_projects
from app.projects.shapes import (
    AgentDrafts,
    AgentName,
    AgentOut,
    AgentTokenIssued,
    InvitationLinkOut,
    InvitationOut,
    InvitationPage,
    InviteByLinkIn,
    InviteIn,
    Joined,
    MyInvitation,
    OwnerGrantOut,
    ProjectUpdate,
)
from app.projects.shapes import AddAgentIn, LastProjectIn, OwnerGrantIn, StateIn

# The route a request with no identity reaches: an invitation link's page.
open_router = APIRouter(prefix="/api", tags=["accounts"], dependencies=[Depends(limit_by_address)])
accounts_router = APIRouter(prefix="/api", tags=["accounts"], dependencies=[Depends(who)])
router = APIRouter(prefix="/api/p/{slug}", tags=["project"], dependencies=[Depends(who)])


@open_router.get("/invitations/{link}", response_model=InvitationPage)
def read_invitation(link: str, lang: Lang):
    """Return what an invitation link shows before it is used: the project, the roles and who asks."""
    return commands_projects.read_invitation(link, lang)


@accounts_router.post("/invitations/{link}/accept", response_model=Joined)
def accept_invitation_link(link: str, proven: Proven):
    """Join a project with an invitation link, as the person signed in."""
    return commands_projects.accept_invitation(proven, link=link)


@accounts_router.get("/me/invitations", response_model=list[MyInvitation])
def my_invitations(proven: Proven):
    """Return the invitations into the account of the person signed in that wait for their answer."""
    return commands_projects.my_invitations(proven)


@accounts_router.post("/me/invitations/{invitation_id}/accept", response_model=Joined)
def accept_invitation(invitation_id: int, proven: Proven):
    """Accept an invitation into the person's account: they join its project with its roles."""
    return commands_projects.accept_invitation(proven, invitation_id=invitation_id)


@accounts_router.post("/me/invitations/{invitation_id}/decline", status_code=204)
def decline_invitation(invitation_id: int, proven: Proven):
    """Decline an invitation into the person's account. Answer 204."""
    commands_projects.decline_invitation(proven, invitation_id)


@accounts_router.post("/me/owner-grants/{grant_id}/accept", response_model=Joined)
def accept_owner_grant(grant_id: int, proven: Proven):
    """Accept an owner grant: the person becomes an owner of its project."""
    return commands_projects.accept_owner_grant(proven, grant_id)


@accounts_router.post("/me/owner-grants/{grant_id}/decline", status_code=204)
def decline_owner_grant(grant_id: int, proven: Proven):
    """Decline an owner grant. Answer 204."""
    commands_projects.decline_owner_grant(proven, grant_id)


@accounts_router.put("/me/last-project", status_code=204)
def remember_last_project(data: LastProjectIn, proven: Proven):
    """Keep the project the person opened as the one their next sign-in lands on. Answer 204, kept or not."""
    commands_projects.remember_last_project(proven, data.slug)


@accounts_router.get("/me/agents", response_model=list[AgentOut])
def my_agents(proven: Proven):
    """Return the agents of the person signed in."""
    return commands_projects.my_agents(proven)


@accounts_router.post("/me/agents", response_model=AgentOut, status_code=201)
def create_agent(data: AgentName, proven: Proven):
    """Create an agent owned by the person signed in."""
    return commands_projects.create_agent(proven, data)


@accounts_router.patch("/me/agents/{agent_id}", response_model=AgentOut)
def rename_agent(agent_id: int, data: AgentName, proven: Proven):
    """Change an agent's name. For its owner."""
    return commands_projects.rename_agent(proven, agent_id, data)


@accounts_router.post("/me/agents/{agent_id}/token", response_model=AgentTokenIssued, status_code=201)
def create_agent_token(agent_id: int, proven: Proven):
    """Issue an agent a new agent token, shown in this answer alone. For its owner."""
    return commands_projects.create_token(proven, agent_id)


@accounts_router.patch("/me/agents/{agent_id}/drafts", response_model=AgentOut)
def set_agent_drafts(agent_id: int, data: AgentDrafts, proven: Proven):
    """Turn the agent's draft setting on or off. For its owner."""
    return commands_projects.set_agent_drafts(proven, agent_id, data)


@accounts_router.post("/me/agents/{agent_id}/token/revoke", response_model=AgentOut)
def revoke_agent_token(agent_id: int, proven: Proven):
    """Revoke an agent's agent token, at once. For its owner."""
    return commands_projects.revoke_token(proven, agent_id)


@accounts_router.post("/me/agents/{agent_id}/retire", status_code=204)
def retire_agent(agent_id: int, proven: Proven):
    """Retire an agent for good: its token revoked, its memberships ended. For its owner. Answer 204."""
    commands_projects.retire_agent(proven, agent_id)


@router.patch("", status_code=204)
def update_project(ctx: ProjectCtx, data: ProjectUpdate):
    """Set the link of the project's code repo. For its owners. Answer 204."""
    commands_projects.update_project(ctx, data)


@router.post("/members/{person_id}/owner-grants", response_model=OwnerGrantOut, status_code=201)
def grant_owner(ctx: ProjectCtx, person_id: int, data: OwnerGrantIn):
    """Offer a member the owner role, as a transfer when `drop_mine` is true."""
    return commands_projects.grant_owner(ctx, person_id, data.drop_mine)


@router.post("/owner-grants/{grant_id}/cancel", status_code=204)
def cancel_owner_grant(ctx: ProjectCtx, grant_id: int):
    """Cancel an owner grant before it is answered. For its granter. Answer 204."""
    commands_projects.cancel_owner_grant(ctx, grant_id)


@router.put("/state", status_code=204)
def set_my_state(ctx: ProjectCtx, data: StateIn):
    """Set oneself Available or Away in the project. Answer 204."""
    commands_projects.set_my_state(ctx, data.away)


@router.get("/invitations", response_model=list[InvitationOut])
def pending_invitations(ctx: ProjectCtx):
    """Return the invitations that wait for an answer. For the owners."""
    return commands_projects.pending_invitations(ctx)


@router.post("/invitations", response_model=InvitationOut, status_code=201)
def invite(ctx: ProjectCtx, data: InviteIn):
    """Invite the person whose account has this email, with these roles. For the owners."""
    return commands_projects.invite(ctx, data)


@router.post("/invitations/link", response_model=InvitationLinkOut, status_code=201)
def invite_by_link(ctx: ProjectCtx, data: InviteByLinkIn):
    """Make an invitation link for a person with no account; its token is in this answer alone. For the owners."""
    return commands_projects.invite_by_link(ctx, data)


@router.post("/invitations/{invitation_id}/cancel", status_code=204)
def cancel_invitation(ctx: ProjectCtx, invitation_id: int):
    """Cancel an invitation before it is used. For the owners. Answer 204."""
    commands_projects.cancel_invitation(ctx, invitation_id)


@router.post("/agents", status_code=204)
def add_my_agent(ctx: ProjectCtx, data: AddAgentIn):
    """Add one of the person's own agents to the project, with roles they hold. Answer 204."""
    commands_projects.add_my_agent(ctx, data.agent_id, data.roles)


@router.delete("/agents/{agent_id}", status_code=204)
def remove_my_agent(ctx: ProjectCtx, agent_id: int):
    """Remove an agent from the project: its owner's call, or any owner's. Answer 204."""
    commands_projects.remove_my_agent(ctx, agent_id)


@router.delete("/environments/{environment_id}", status_code=204)
def delete_environment(ctx: ProjectCtx, environment_id: int):
    """Delete an environment. For the owners. Answer 204."""
    commands_projects.delete_environment(ctx, environment_id)


@router.post("/attachments", response_model=AttachmentOut, status_code=201)
async def upload_attachment(ctx: ProjectCtx, file: UploadFile = File(...)):
    """Upload a pasted image as an attachment."""
    # The upload is read here, as FastAPI reads it asynchronously; the command, its file write and its row's save, goes
    # to a worker thread, never the server's one loop.
    content = await file.read(commands_projects.UPLOAD_READ_LIMIT)
    return await in_a_thread(
        lambda: commands_projects.upload(ctx, content, file.content_type or "", file.filename))


@router.get("/attachments/{attachment_id}")
def get_attachment_file(slug: Slug, ctx: ProjectCtx, attachment_id: int):
    """Return the attachment's file itself."""
    # The context already carries the project; `slug` only keeps the path parameters in the order the generated types
    # show.
    path, mime_type = commands_projects.attachment_file(ctx, attachment_id)
    return FileResponse(path, media_type=mime_type)
