"""Projects' commands: the repo link, the environments, the invitations, the owner grants, Available or Away, agents.

Also an upload and a file, and an entry's keyed write.

Inside a project a command takes the world (`InProject`); outside one it takes the proven person and runs in the session
that sees every project. A change goes to the security log and, where it concerns another person, to their notifications.
Time is passed in (`now`) so a test moves it; an entry leaves it out. Creating a project answers it as the
list shows it, so it is `workflows.projects`.
"""
from datetime import datetime
from pathlib import Path

from sqlalchemy import select

from app.identity import accounts as accounts_engine
from app.identity import agents as agents_engine
from app.identity import mail, messages
from app.identity.messages import Draft
from app.identity.models import Account, MailServer, Person
from app.identity.people import display_name
from app.identity.proven import ProvenPerson, signed_in
from app.infrastructure import attachments, permissions, security_log
from app.infrastructure.addresses import address_of
from app.infrastructure.bell import notify
from app.infrastructure.catalog import TRANSFER_DETAIL
from app.infrastructure.config import MAX_ATTACHMENT_BYTES, project_attachments_dir
from app.infrastructure.credentials import clean_email
from app.infrastructure.db import utcnow
from app.infrastructure.errors import DomainError
from app.infrastructure.i18n import label, message_text
from app.infrastructure.message_body import Body, account_message
from app.infrastructure.sessions import across_projects, outside_projects
from app.infrastructure.shapes import AttachmentOut
from app.projects import _agents, _members, availability, environments, invitations, memberships, owner_grants, registry
from app.projects.models import Invitation, Project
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
from app.projects.world import InProject


# ── projects ──


def update_project(ctx: InProject, data: ProjectUpdate) -> None:
    """Set or clear the link of the project's code repo. For its owners."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "update_project")
    registry.set_repo_url(ctx.session, ctx.project_id, data.repo_url)


def remember_last_project(proven: ProvenPerson, slug: str) -> None:
    """Keep the project the person just opened, so their next sign-in lands on it.

    An agent has no account and no sign-in to land: for it nothing is kept, and nothing is refused.
    """
    with signed_in(proven, "remember_last_project", across=True) as (session, person):
        account = accounts_engine.own_account(session, person.id)
        if account is not None:
            registry.remember_last_project(session, account, slug)


# ── environments ──


def delete_environment(ctx: InProject, environment_id: int) -> None:
    """Delete an environment."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "delete_environment")
    environments.delete_environment(ctx.session, environment_id)


# ── invitations ──


def pending_invitations(ctx: InProject, *, now: datetime | None = None) -> list[InvitationOut]:
    """Return the invitations that wait for an answer, or whose days passed and no owner cancelled them yet."""
    permissions.require(ctx.person, ctx.roles, "pending_invitations")
    return invitations.waiting(ctx.session, ctx.lang, now or utcnow())


def invite(ctx: InProject, data: InviteIn, *, now: datetime | None = None) -> InvitationOut:
    """Invite the person whose account has this email, with these roles; it shows in their notifications.

    An email with no account is answered as such, which tells which emails have an account: each such answer is recorded
    in the security log, and a person gets 10 of them an hour, across all their projects. With email
    on, any address is invited by its own message, and the answer is the same for every address; 30 an hour.

    Raises:
        DomainError: EMAIL_INVALID, NO_SUCH_ACCOUNT.
    """
    permissions.require(ctx.person, ctx.roles_under_lock(), "invite")
    now = now or utcnow()
    server = mail.server(ctx.session)
    if mail.is_on(server):
        return _invite_by_email(ctx, server, data, now)
    invitations.require_room_for_a_guess(ctx.session, ctx.person.id, now)
    email = accounts_engine.email_tried(data.email)
    if email is None:
        raise DomainError("EMAIL_INVALID")
    person_id = accounts_engine.person_id_of_email(ctx.session, email)
    if person_id is None:
        _record_no_account(ctx, email.lower(), now)
        raise DomainError("NO_SUCH_ACCOUNT", email=email.lower())
    invitation = invitations.invite_account(ctx.session, ctx.project_id, ctx.person, person_id, data.roles, now)
    notify(ctx.session, "invitation", person_id, done_by=ctx.person.id, project_id=ctx.project_id,
           subject_id=invitation.id, detail=invitation.roles, at=now)
    return invitations.as_out(ctx.session, invitation, ctx.lang, now)


def _invite_by_email(ctx: InProject, server: MailServer, data: InviteIn, now: datetime) -> InvitationOut:
    """Invite any address by its own message: into the account it has, or by a link for one with none.

    The answer and the owners' list read the same for both, so neither tells which addresses have an account.

    Raises:
        DomainError: INVITATION_PENDING.
    """
    invitations.lock_email_invitation(ctx.session, ctx.person.id, ctx.project_id)
    invitations.require_room_to_email(ctx.session, ctx.person.id, now)
    email = clean_email(data.email)
    if invitations.waiting_to(ctx.session, email, now):
        raise DomainError("INVITATION_PENDING")
    person_id = accounts_engine.person_id_of_email(ctx.session, email)
    if person_id is not None:
        invitation = invitations.invite_account(ctx.session, ctx.project_id, ctx.person, person_id, data.roles, now,
                                                sent_to=email)
        notify(ctx.session, "invitation", person_id, done_by=ctx.person.id, project_id=ctx.project_id,
               subject_id=invitation.id, detail=invitation.roles, at=now)
        _queue_invitation(ctx, server, invitation, email, person_id, None, now)
    else:
        invitation, token = invitations.invite_link(ctx.session, ctx.person, data.roles, now, sent_to=email)
        _queue_invitation(ctx, server, invitation, email, None, token, now)
    security_log.record(ctx.session, invitations.EMAILED_EVENT, done_by=ctx.person.id, project_id=ctx.project_id,
                        ip=ctx.ip, detail=email, at=now)
    return invitations.as_out(ctx.session, invitation, ctx.lang, now)


def _queue_invitation(ctx: InProject, server: MailServer, invitation: Invitation, email: str, person_id: int | None,
                      token: str | None, now: datetime) -> None:
    """Queue an invitation's message by the mail `server`: its link for an address with no account, My invitations for an account.

    It is in the account's language, or the inviter's for an address with none: the one language the tool knows.
    """
    account = ctx.session.scalar(select(Account).where(Account.person_id == person_id)) if person_id else None
    lang = account.lang if account else ctx.lang
    reader = ctx.session.get(Person, person_id).name if person_id else ""
    inviter, project = display_name(ctx.person, lang), ctx.session.get(Project, ctx.project_id).name
    roles = invitation.roles.split(",")
    number = "two" if len(roles) > 1 else "one"
    address = mail.tool_address(server)
    body = Body(title=message_text("invite_title", lang),
                paragraphs=[message_text(f"invite_body_{number}", lang, inviter=inviter, project=project)],
                badges=[label("roles", role, lang) for role in roles],
                after=message_text(f"invite_after_{number}" if token else "invite_account_after", lang),
                button=message_text("invite_button" if token else "invite_account_button", lang),
                link=address_of(address, "inviteByLink", token=token) if token
                else address_of(address, "accountInvitations"))
    drawn = account_message(lang, reader, body, message_text("invite_why", lang, inviter=inviter), address)
    subject = message_text("invite_subject", lang, inviter=inviter, project=project)
    messages.queue(ctx.session, server, [Draft("invitation" if token else "invitation_to_account", email, subject, drawn,
                                       person_id=person_id)], now)


def _record_no_account(ctx: InProject, email: str, now: datetime) -> None:
    """Record an answer "no account has this email" in a transaction of its own.

    The command refuses right after, which rolls its own transaction back: the record must outlive it, or the limit
    would count nothing.
    """
    with outside_projects() as session:
        security_log.record(session, invitations.NO_ACCOUNT_EVENT, done_by=ctx.person.id, project_id=ctx.project_id, ip=ctx.ip,
                            detail=email, at=now)


def invite_by_link(ctx: InProject, data: InviteByLinkIn, *, now: datetime | None = None) -> InvitationLinkOut:
    """Make an invitation link for a person with no account, and answer its token, which no later answer carries."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "invite_by_link")
    now = now or utcnow()
    invitation, token = invitations.invite_link(ctx.session, ctx.person, data.roles, now)
    return InvitationLinkOut(invitation=invitations.as_out(ctx.session, invitation, ctx.lang, now), token=token)


def cancel_invitation(ctx: InProject, invitation_id: int, *, now: datetime | None = None) -> None:
    """Cancel an invitation before it is used."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "cancel_invitation")
    invitations.cancel(ctx.session, invitation_id, now or utcnow())


def read_invitation(link: str, lang: str, *, now: datetime | None = None) -> InvitationPage:
    """Return what an invitation link shows before it is used, to a person with no identity."""
    permissions.require(None, permissions.NO_ROLES, "read_invitation")
    with across_projects() as session:
        return invitations.page_of(session, invitations.by_link(session, link, now or utcnow()), lang)


def my_invitations(proven: ProvenPerson, *, now: datetime | None = None) -> list[MyInvitation]:
    """Return the invitations into the account of the person signed in that wait for their answer."""
    now = now or utcnow()
    with signed_in(proven, "my_invitations", across=True) as (session, person):
        return invitations.mine(session, person.id, proven.lang, now)


def decline_invitation(proven: ProvenPerson, invitation_id: int, *, now: datetime | None = None) -> None:
    """Decline an invitation into the person's account; the person who sent it is told."""
    now = now or utcnow()
    with signed_in(proven, "decline_invitation", across=True) as (session, person):
        invitation = invitations.for_person(session, invitation_id, person.id, now)
        invitation.declined_at = now
        notify(session, "invitation_declined", invitation.created_by, done_by=person.id,
               project_id=invitation.project_id, detail=invitation.roles, at=now)


# ── owner_grants ──


def grant_owner(ctx: InProject, member_id: int, drop_mine: bool = False, *, now: datetime | None = None) -> OwnerGrantOut:
    """Offer a member the owner role; they become an owner on accepting. With `drop_mine` it is a transfer."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "grant_owner")
    now = now or utcnow()
    grant = owner_grants.offer(ctx.session, ctx.project_id, ctx.person, member_id, drop_mine, now)
    security_log.record(ctx.session, "owner_granted", done_by=ctx.person.id, subject_id=grant.person_id,
                        project_id=ctx.project_id, ip=ctx.ip, detail=TRANSFER_DETAIL if drop_mine else None, at=now)
    notify(ctx.session, "owner_grant", grant.person_id, done_by=ctx.person.id, project_id=ctx.project_id,
           subject_id=grant.id, detail=TRANSFER_DETAIL if drop_mine else None, at=now)
    return owner_grants.as_out(ctx.session, grant, ctx.lang)


def cancel_owner_grant(ctx: InProject, grant_id: int, *, now: datetime | None = None) -> None:
    """Cancel an owner grant before it is answered; only its granter may."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "cancel_owner_grant")
    now = now or utcnow()
    grant = owner_grants.cancel(ctx.session, grant_id, ctx.person, now)
    security_log.record(ctx.session, "owner_grant_cancelled", done_by=ctx.person.id, subject_id=grant.person_id,
                        project_id=ctx.project_id, ip=ctx.ip, at=now)


def decline_owner_grant(proven: ProvenPerson, grant_id: int, *, now: datetime | None = None) -> None:
    """Decline an owner grant offered to the person; its granter is told."""
    now = now or utcnow()
    with signed_in(proven, "decline_owner_grant", across=True) as (session, person):
        grant = owner_grants.for_member(session, grant_id, person.id, now)
        grant.declined_at = now
        security_log.record(session, "owner_declined", done_by=person.id, subject_id=grant.granted_by,
                            project_id=grant.project_id, ip=proven.ip, at=now)
        notify(session, "owner_grant_declined", grant.granted_by, done_by=person.id,
               project_id=grant.project_id, at=now)


# ── availability ──


def set_my_state(ctx: InProject, away: bool, *, now: datetime | None = None) -> None:
    """Set the person who asks Available or Away in the project."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "set_my_state")
    availability.set_state(ctx.session, ctx.person, away, ctx.person, now or utcnow())


# ── members ──


def add_my_agent(ctx: InProject, agent_id: int, roles: list[str], *, now: datetime | None = None) -> None:
    """Make one of the human's own agents a member of the project, with roles the human holds, never the owner role."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "add_my_agent")
    now = now or utcnow()
    agent = _members.add_agent(ctx.session, ctx.project_id, ctx.person, agent_id, roles, now)
    security_log.record(ctx.session, "member_added", done_by=ctx.person.id, subject_id=agent.id,
                        project_id=ctx.project_id, ip=ctx.ip, detail=",".join(memberships.roles_of(
                            ctx.session, ctx.project_id, agent.id)), at=now)


def remove_my_agent(ctx: InProject, agent_id: int, *, now: datetime | None = None) -> None:
    """End an agent's membership: its owner's call, or any owner of the project's."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "remove_my_agent")
    now = now or utcnow()
    agent = _members.remove_agent(ctx.session, ctx.project_id, agent_id, permissions.may(ctx.person, ctx.roles, "remove_member"),
                                ctx.person, now)
    security_log.record(ctx.session, "member_removed", done_by=ctx.person.id, subject_id=agent.id,
                        project_id=ctx.project_id, ip=ctx.ip, at=now)


# ── outside a project: an invitation or an owner grant offered to the person signed in ──


def accept_invitation(proven: ProvenPerson, *, invitation_id: int | None = None, link: str | None = None,
                      now: datetime | None = None) -> Joined:
    """Join a project with an invitation's roles: one into the person's account (`invitation_id`) or a link (`link`).

    The person who sent it is told. The invitation is used once, whoever follows it.

    Raises:
        ValueError: when the caller names both the link and the id, or neither: a bug of the caller.
    """
    if (link is None) == (invitation_id is None):
        raise ValueError("accept an invitation by its link or by its id, and by one of them")
    now = now or utcnow()
    with signed_in(proven, "accept_invitation", across=True) as (session, person):
        if link is not None:
            invitation = invitations.by_link(session, link, now, hold=True)
        else:
            invitation = invitations.for_person(session, invitation_id, person.id, now)
        return invitations.join(session, invitation, person, proven.ip, now)


def accept_owner_grant(proven: ProvenPerson, grant_id: int, *, now: datetime | None = None) -> Joined:
    """Become an owner of the project by the grant offered to the person; with a transfer, the granter's role drops."""
    now = now or utcnow()
    with signed_in(proven, "accept_owner_grant", across=True) as (session, person):
        grant = owner_grants.for_member(session, grant_id, person.id, now)
        owner_grants.accept(session, grant, now)
        security_log.record(session, "owner_accepted", done_by=person.id, subject_id=grant.granted_by,
                            project_id=grant.project_id, ip=proven.ip, at=now)
        if grant.drop_mine:
            security_log.record(session, "owner_transferred", done_by=grant.granted_by, subject_id=person.id,
                                project_id=grant.project_id, ip=proven.ip, at=now)
        notify(session, "owner_grant_accepted", grant.granted_by, done_by=person.id,
               project_id=grant.project_id, at=now)
        return Joined(project_slug=invitations.project_slug(session, grant.project_id))


# ── agents ──


def my_agents(proven: ProvenPerson) -> list[AgentOut]:
    """Return the agents of the human signed in, oldest first."""
    with signed_in(proven, "my_agents", across=True) as (session, owner):
        return _agents.agents_of(session, owner, proven.lang)


def create_agent(proven: ProvenPerson, data: AgentName, *, now: datetime | None = None) -> AgentOut:
    """Create an agent owned by the human signed in, with no token yet, and answer the agent."""
    now = now or utcnow()
    with signed_in(proven, "create_agent", across=True) as (session, owner):
        agent = agents_engine.create_agent(session, owner, data.name, now)
        return _agents.agents_of(session, owner, proven.lang, agent.id)[0]


def rename_agent(proven: ProvenPerson, agent_id: int, data: AgentName) -> AgentOut:
    """Change the name of an agent of the human signed in, and answer the agent."""
    with signed_in(proven, "rename_agent", across=True) as (session, owner):
        agents_engine.rename_agent(session, agents_engine.own_agent(session, owner, agent_id), data.name)
        return _agents.agents_of(session, owner, proven.lang, agent_id)[0]


def set_agent_drafts(proven: ProvenPerson, agent_id: int, data: AgentDrafts) -> AgentOut:
    """Turn the agent's draft setting on or off as its owner, leaving waiting drafts intact."""
    with signed_in(proven, "set_agent_drafts", across=True) as (session, owner):
        agents_engine.set_drafts(session, agents_engine.own_agent(session, owner, agent_id), data.on)
        return _agents.agents_of(session, owner, proven.lang, agent_id)[0]


def create_token(proven: ProvenPerson, agent_id: int, *, now: datetime | None = None) -> AgentTokenIssued:
    """Issue an agent of the human signed in a new agent token, and answer it once: no later answer carries it.

    The agent's active token is revoked first, so the agent holds one at a time.
    """
    now = now or utcnow()
    with signed_in(proven, "create_token", across=True) as (session, owner):
        agent = agents_engine.own_agent(session, owner, agent_id)
        issued, revoked = agents_engine.create_token(session, agent, now)
        if revoked:
            security_log.record(session, "token_revoked", done_by=owner.id, subject_id=agent.id, ip=proven.ip,
                                at=now)
        security_log.record(session, "token_issued", done_by=owner.id, subject_id=agent.id, ip=proven.ip, at=now)
        return AgentTokenIssued(agent=_agents.agents_of(session, owner, proven.lang, agent_id)[0], token=issued)


def revoke_token(proven: ProvenPerson, agent_id: int, *, now: datetime | None = None) -> AgentOut:
    """Revoke the agent token of an agent of the human signed in, at once, and answer the agent.

    An agent that holds no token stays as it is, and nothing is logged.
    """
    now = now or utcnow()
    with signed_in(proven, "revoke_token", across=True) as (session, owner):
        agent = agents_engine.own_agent(session, owner, agent_id)
        if agents_engine.revoke_token(session, agent, now):
            security_log.record(session, "token_revoked", done_by=owner.id, subject_id=agent.id, ip=proven.ip,
                                at=now)
        return _agents.agents_of(session, owner, proven.lang, agent_id)[0]


def retire_agent(proven: ProvenPerson, agent_id: int, *, now: datetime | None = None) -> None:
    """Retire an agent of the human signed in, for good: it stops at once and leaves every project."""
    now = now or utcnow()
    with signed_in(proven, "retire_agent", across=True) as (session, owner):
        agent = agents_engine.own_agent(session, owner, agent_id)
        revoked, left = _agents.retire_agent(session, agent, now)
        if revoked:
            security_log.record(session, "token_revoked", done_by=owner.id, subject_id=agent.id, ip=proven.ip,
                                at=now)
        security_log.record(session, "agent_retired", done_by=owner.id, subject_id=agent.id, ip=proven.ip,
                            detail=", ".join(left) or None, at=now)


# ── attachments ──


# The most an entry reads of an upload: one byte past the size cap, enough for the engine to refuse it. Reading the
# whole upload first put any size in the server's memory.
UPLOAD_READ_LIMIT = MAX_ATTACHMENT_BYTES + 1


def upload(ctx: InProject, content: bytes, mime_type: str, filename: str | None) -> AttachmentOut:
    """Save an uploaded attachment in the project's attachments folder, and answer the attachment."""
    permissions.require(ctx.person, ctx.roles_under_lock(), "upload")
    attachment = attachments.store_attachment(ctx.session, ctx.person.id, project_attachments_dir(ctx.slug), content, mime_type,
                                   filename)
    return attachments.attachment_out(attachment)


def attachment_file(ctx: InProject, attachment_id: int) -> tuple[Path, str]:
    """Return where the attachment's file is on disk, and its type."""
    permissions.require(ctx.person, ctx.roles, "attachment_file")
    attachment = attachments.get_attachment(ctx.session, attachment_id)
    return project_attachments_dir(ctx.slug) / attachment.stored_name, attachment.mime_type
