"""The admin's commands and reads: accounts, reset links, the tool's settings, the projects overview, naming an owner.

The admin keeps the tool from outside every project (ADR 0006). They run in the session that sees every project, since
an account's memberships span them, and none of them answers with a project's content. The admin reaches into a project
in two ways, both through a suspended account: removing it from all projects, and naming an owner for a project left
with no active owner. What the admin does goes to the security log, and to the notifications of the owners it concerns.
The server's own command, `recover_admin`, is the admin's way back. Time is passed in (`now`) so a test moves
it; an entry leaves it out.
"""
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.catalog import MAIL_DEFAULT_PORT, MESSAGE_TRIES, TOOL_NAME
from app.infrastructure.credentials import stored_email
from app.identity.proven import ProvenPerson, signed_in
from app.infrastructure import permissions
from app.infrastructure.db import utcnow
from app.infrastructure.errors import DomainError
from app.infrastructure.i18n import message_text
from app.identity.models import Account, Person
from app.projects.models import Project
from app.projects.registry import project_id_for
from app.admin.shapes import (
    AccountMemberships, AdminAccounts, EmailOnIn, EmailSettings, MailTest, NameOwnerIn, OpenSignUpIn, OwnerCandidate,
    ProjectOverview, ResetLinkOut, SignUpLinkMade, SuspendIn, ToolSettings,
)
from app.projects.shapes import OwnerGrantOut
from app.identity.shapes import MailServerIn, SignUpLinkOut
from app.identity import accounts as accounts_engine
from app.admin import admin as engine
from app.identity import mail, messages, resets
from app.projects import memberships, owner_grants
from app.infrastructure import security_log
# Named apart from this module's own read `sign_up_links`, which this name would hide.
from app.identity import sign_up_links as sign_up_links_engine
# Named apart from this module's own read `tool_settings`, which this name would hide.
from app.identity import tool_settings as settings_engine
from app.infrastructure.message_body import Body, Drawn, account_message
from app.infrastructure.bell import notify
from app.infrastructure.sessions import across_projects
from app.infrastructure.config import project_attachments_dir
from app.infrastructure import attachments as attachments_engine
from app.views.shapes import SecurityLogOut
from app.views import security_log_page as security_log_page_engine


# ── accounts ──


def admin_accounts(proven: ProvenPerson, *, now: datetime | None = None) -> AdminAccounts:
    """Return every account, and the sign-up links `sign_up_links` lists: the admin's accounts page in one read.

    An account says who it is, whether it is suspended, its last sign-in, and the reset link it asked for.
    """
    now = now or utcnow()
    with signed_in(proven, "admin_accounts", across=True) as (session, _admin):
        return AdminAccounts(accounts=engine.accounts(session, now),
                             sign_up_links=sign_up_links_engine.waiting(session, proven.lang, now))


def memberships_of(proven: ProvenPerson, person_id: int) -> AccountMemberships:
    """Return the projects an account belongs to with its roles in each, and each project's other owners.

    For the dialogs that suspend an account or remove it: names and roles, never content.
    """
    with signed_in(proven, "memberships_of", across=True) as (session, _admin):
        account = accounts_engine.account_of_person(session, person_id)
        return engine.memberships_of(session, session.get(Person, account.person_id), proven.lang)


def suspend_account(proven: ProvenPerson, person_id: int, data: SuspendIn, *, now: datetime | None = None) -> None:
    """Suspend an account: its sessions end at once, and its agents stop.

    With `remove_from_projects`, every membership ends too, the owner role included, and a return is by a new
    invitation. The owners of each project the person belongs to are told, one notification per project. The admin cannot suspend
    their own account, so the tool never loses its admin this way.

    Raises:
        DomainError: ADMIN_CANNOT_SUSPEND_SELF.
    """
    now = now or utcnow()
    with signed_in(proven, "suspend_account", across=True) as (session, admin):
        if person_id == admin.id:
            raise DomainError("ADMIN_CANNOT_SUSPEND_SELF")
        account = accounts_engine.account_of_person(session, person_id)
        accounts_engine.suspend(session, account, now)
        security_log.record(session, "account_suspended", done_by=admin.id, subject_id=person_id, ip=proven.ip, at=now)
        if data.remove_from_projects:
            _remove(session, admin, person_id, "account_suspended_removed", proven, now)
        else:
            held = memberships.memberships_held(session, person_id)
            _tell_owners(session, admin, person_id, held, "account_suspended", "account_suspended", proven, now)


def reactivate_account(proven: ProvenPerson, person_id: int, *, now: datetime | None = None) -> None:
    """Lift an account's suspension: the person signs in again, and their agents work again.

    The memberships a "suspend only" kept are theirs as before; the ones a removal ended stay ended.
    """
    now = now or utcnow()
    with signed_in(proven, "reactivate_account", across=True) as (session, admin):
        accounts_engine.reactivate(accounts_engine.account_of_person(session, person_id))
        security_log.record(session, "account_reactivated", done_by=admin.id, subject_id=person_id, ip=proven.ip,
                            at=now)


def remove_from_all_projects(proven: ProvenPerson, person_id: int, *, now: datetime | None = None) -> None:
    """End every membership of an account that is already suspended, the owner role included.

    The admin has no removal for an active account: that is the project's owner's act.
    """
    now = now or utcnow()
    with signed_in(proven, "remove_from_all_projects", across=True) as (session, admin):
        accounts_engine.require_suspended(accounts_engine.account_of_person(session, person_id))
        _remove(session, admin, person_id, "account_removed", proven, now)


def _remove(session: Session, admin: Person, person_id: int, kind: str, proven: ProvenPerson, now: datetime) -> None:
    """End every membership of the person, log it for the tool and for each project, and tell each project's owners.

    Args:
        kind: the notification kind the owners get.
    """
    # the one act that may leave a project with no owner at all: the last-owner rule binds the owners, not this act of
    # the admin, who then names an owner; the callers check that the account is suspended
    held = memberships.end_all_memberships(session, session.get(Person, person_id), now)
    security_log.record(session, "removed_from_all_projects", done_by=admin.id, subject_id=person_id, ip=proven.ip,
                        detail=", ".join(project.slug for project, _ in held) or None, at=now)
    _tell_owners(session, admin, person_id, held, kind, "member_removed", proven, now)


def _tell_owners(session: Session, admin: Person, person_id: int, held: list[tuple[Project, list[str]]], kind: str,
                 event_type: str, proven: ProvenPerson, now: datetime) -> None:
    """Log the act in each project it concerns, and tell that project's active owners, with the roles the person had.

    One notification per owner and project. The admin gets none about their own act, and neither does the person it
    was done to; a project with no active owner tells no one, and shows in the admin's overview.
    """
    owners = memberships.active_owners_of(session, [project.id for project, _ in held])
    for project, roles in held:
        detail = ",".join(roles)
        security_log.record(session, event_type, done_by=admin.id, subject_id=person_id, project_id=project.id,
                            ip=proven.ip, detail=detail, at=now)
        for owner in owners.get(project.id, []):
            if owner.id not in (admin.id, person_id):
                notify(session, kind, owner.id, done_by=admin.id, project_id=project.id, subject_id=person_id,
                       detail=detail, at=now)


# ── reset links ──


def give_reset_link(proven: ProvenPerson, person_id: int, *, now: datetime | None = None) -> ResetLinkOut:
    """Make a one-time reset link for an account, valid 24 hours, and answer its token, which no later answer carries.

    The admin sends it by hand and never sees a password. Giving it closes the account's reset request.
    """
    now = now or utcnow()
    with signed_in(proven, "give_reset_link", across=True) as (session, admin):
        account = accounts_engine.account_of_person(session, person_id)
        link, expires_at = resets.give_link(session, account, admin.id, now)
        security_log.record(session, "reset_link_given", done_by=admin.id, subject_id=person_id, ip=proven.ip, at=now)
        return ResetLinkOut(token=link, expires_at=expires_at)


# ── sign-up links ──


def make_sign_up_link(proven: ProvenPerson, *, now: datetime | None = None) -> SignUpLinkMade:
    """Make a one-time sign-up link, valid 7 days, and answer its token, which no later answer carries.

    One person with no account creates an account from it, with no project. The admin sends it by hand.
    """
    now = now or utcnow()
    with signed_in(proven, "make_sign_up_link") as (session, admin):
        link, link_token = sign_up_links_engine.make(session, admin.id, now)
        security_log.record(session, "sign_up_link_made", done_by=admin.id, ip=proven.ip, detail=str(link.id),
                            at=now)
        return SignUpLinkMade(link=sign_up_links_engine.as_out(link, admin, proven.lang, now),
                              token=link_token)


def sign_up_links(proven: ProvenPerson, *, now: datetime | None = None) -> list[SignUpLinkOut]:
    """Return the sign-up links not used and not cancelled, newest first; one whose 7 days passed shows as expired."""
    now = now or utcnow()
    with signed_in(proven, "sign_up_links") as (session, _admin):
        return sign_up_links_engine.waiting(session, proven.lang, now)


def cancel_sign_up_link(proven: ProvenPerson, link_id: int, *, now: datetime | None = None) -> None:
    """Cancel a sign-up link before it is used."""
    now = now or utcnow()
    with signed_in(proven, "cancel_sign_up_link") as (session, admin):
        sign_up_links_engine.cancel(session, link_id, now)
        security_log.record(session, "sign_up_link_cancelled", done_by=admin.id, ip=proven.ip, detail=str(link_id),
                            at=now)


# ── the tool's settings ──


def _settings(session: Session, admin: Person, now: datetime) -> ToolSettings:
    """Return the tool's settings as "Tool settings" shows them. Five queries."""
    found = mail.facts(mail.server(session))
    count, reason, at = messages.failures(session, now)
    email = session.scalar(select(Account.email).where(Account.person_id == admin.id))
    test = MailTest(at=found.test_at, to=found.test_to, failure=found.test_failure) if found and found.test_at else None
    return ToolSettings(open_sign_up=settings_engine.open_sign_up(session), email=EmailSettings(
        state="not_set" if found is None else ("on" if found.is_on else "off"),
        tool_address=found and found.tool_address, host=found and found.host,
        port=found.port if found else MAIL_DEFAULT_PORT, security=found.security if found else "starttls",
        user_name=found.user_name if found else "", has_password=bool(found and found.has_password),
        sender=found and found.sender, admin_email=email, last_test=test, failed=count, tries=MESSAGE_TRIES,
        failed_reason=reason, failed_at=at, turned_off_at=found and found.turned_off_at, removed=found.removed_count if found else 0))


def tool_settings(proven: ProvenPerson, *, now: datetime | None = None) -> ToolSettings:
    """Return the tool's own settings."""
    with signed_in(proven, "tool_settings", across=True) as (session, admin):
        return _settings(session, admin, now or utcnow())


def set_open_sign_up(proven: ProvenPerson, data: OpenSignUpIn, *, now: datetime | None = None) -> ToolSettings:
    """Open or close sign-up: while it is open, anyone who reaches the tool creates an account."""
    with signed_in(proven, "set_open_sign_up", across=True) as (session, admin):
        settings_engine.set_open_sign_up(session, data.open_sign_up)
        return _settings(session, admin, now or utcnow())


def save_mail_server(proven: ProvenPerson, data: MailServerIn, *, now: datetime | None = None) -> ToolSettings:
    """Save the mail server and the tool's address; the security log records it, never the password."""
    now = now or utcnow()
    with signed_in(proven, "save_mail_server", across=True) as (session, admin):
        found = mail.save(session, data, now)
        security_log.record(session, "mail_server_saved", done_by=admin.id, ip=proven.ip,
                            detail=f"{found.host}:{found.port} {found.security} from {found.sender}", at=now)
        return _settings(session, admin, now)


def set_email_on(proven: ProvenPerson, data: EmailOnIn, *, now: datetime | None = None) -> ToolSettings:
    """Turn email on or off; off removes the waiting messages and counts them.

    A switch already where it is asked to be changes nothing, so the security log records nothing.
    """
    now = now or utcnow()
    with signed_in(proven, "set_email_on", across=True) as (session, admin):
        found = mail.server(session)
        was_on = mail.is_on(found)
        found = mail.turn(session, found, data.on, now)
        if was_on != data.on:
            security_log.record(session, "email_turned_on" if data.on else "email_turned_off", done_by=admin.id,
                                ip=proven.ip, detail=None if data.on else str(found.removed_count), at=now)
        return _settings(session, admin, now)


def _test_message(server: mail.ServerValues, lang: str) -> tuple[Drawn, str]:
    """Return the test message's two copies and its subject, in the admin's language."""
    security = {"starttls": "STARTTLS", "ssl": "SSL"}.get(server.security) or message_text("security_none", lang)
    body = Body(title=message_text("test_title", lang),
                paragraphs=[message_text("test_body", lang, host=server.host, port=server.port, security=security,
                                         sender=server.sender)],
                after=message_text("test_after", lang))
    drawn = account_message(lang, message_text("test_reader", lang), body, message_text("account_why", lang),
                            server.tool_address)
    return drawn, message_text("test_subject", lang, tool=TOOL_NAME)


def send_test_message(proven: ProvenPerson, *, now: datetime | None = None) -> ToolSettings:
    """Send a test message to the admin's own address now, outside the queue, and keep its result.

    The send happens between two transactions: no transaction waits on the mail server.

    Raises:
        DomainError: MAIL_SERVER_NOT_SET.
    """
    now = now or utcnow()
    with signed_in(proven, "send_test_message", across=True) as (session, admin):
        server = mail.server_values(mail.server(session))
        if server is None:
            raise DomainError("MAIL_SERVER_NOT_SET")
        to = session.scalar(select(Account.email).where(Account.person_id == admin.id))
    drawn, subject = _test_message(server, proven.lang)
    try:
        mail.deliver(server, mail.envelope(server, to, subject, drawn.html, drawn.plain))
        failure = None
    except mail.MailError as reason:
        failure = str(reason)
    with signed_in(proven, "send_test_message", across=True) as (session, admin):
        mail.record_test(mail.server(session), server, to, failure, now)
        return _settings(session, admin, now)


# ── projects ──


def projects_overview(proven: ProvenPerson, *, now: datetime | None = None) -> list[ProjectOverview]:
    """Return every project's name, owners, member count and size, and whether it has an active owner.

    No check, ticket or ticket text is in the answer: the admin sees no project content.
    """
    now = now or utcnow()
    with signed_in(proven, "projects_overview", across=True) as (session, _admin):
        return engine.overview(session, now)


def owner_candidates(proven: ProvenPerson, slug: str) -> list[OwnerCandidate]:
    """Return the members the admin may name as the project's owner: names, emails and roles, never content."""
    with signed_in(proven, "owner_candidates", across=True) as (session, admin):
        return engine.owner_candidates(session, project_id_for(session, slug), admin.id)


def name_owner(proven: ProvenPerson, slug: str, data: NameOwnerIn, *, now: datetime | None = None) -> OwnerGrantOut:
    """Name an owner for a project with no active owner: a member, or a person from outside it by their email.

    The named person accepts as any owner grant is accepted, and is a member and an owner from that moment; not
    answered, the grant lapses after 3 days and the admin names again. Never the admin themself.

    Raises:
        DomainError: ACCOUNT_SUSPENDED.
    """
    now = now or utcnow()
    with signed_in(proven, "name_owner", across=True) as (session, admin):
        project_id = project_id_for(session, slug)
        person = _named_person(session, project_id, data)
        grant = owner_grants.name_owner(session, project_id, admin, person, now)
        # an owner who cannot sign in is no owner: the named person has an account, and it is active
        if accounts_engine.account_of_person(session, person.id).suspended_at is not None:
            raise DomainError("ACCOUNT_SUSPENDED")
        security_log.record(session, "owner_named", done_by=admin.id, subject_id=person.id,
                            project_id=project_id, ip=proven.ip, at=now)
        notify(session, "owner_grant", person.id, done_by=admin.id, project_id=project_id, subject_id=grant.id,
               at=now)
        return owner_grants.as_out(session, grant, proven.lang)


def _named_person(session: Session, project_id: int, data: NameOwnerIn) -> Person:
    """Return the person a naming names: a member of the project by their id, or anyone by their account's email.

    Raises:
        DomainError: NO_SUCH_ACCOUNT.
    """
    if data.person_id is not None:
        return memberships.member_person(session, project_id, data.person_id)
    person_id = accounts_engine.person_id_of_email(session, data.email)
    if person_id is None:
        raise DomainError("NO_SUCH_ACCOUNT", email=stored_email(data.email))
    return session.get(Person, person_id)


# ── the admin's way back ──


def remove_abandoned_attachments(*, now: datetime | None = None) -> int:
    """Remove the abandoned attachments, rows then files, and return how many went.

    The server runs it at start and once a day. The owner's command `python -m app.cli abandoned-attachments --remove`
    runs it too, after reading the list.
    """
    permissions.require(None, permissions.NO_ROLES, "remove_abandoned_attachments")
    now = now or utcnow()
    with across_projects() as session:
        attachments_engine.hold_removal(session)
        found = engine.abandoned(session, now)
        attachments_engine.remove(session, found, now)
    # the rows are gone: their files go now, after the commit
    for attachment in found:
        (project_attachments_dir(attachment.project_slug) / attachment.stored_name).unlink(missing_ok=True)
    return len(found)


def abandoned_attachments(*, now: datetime | None = None) -> list[attachments_engine.Abandoned]:
    """Return every abandoned attachment; nothing is removed."""
    permissions.require(None, permissions.NO_ROLES, "abandoned_attachments")
    with across_projects() as session:
        return engine.abandoned(session, now or utcnow())


def admin_security_log(proven: ProvenPerson, *, project_slug: str | None = None, offset: int = 0,
                       limit: int | None = None) -> SecurityLogOut:
    """Return the whole log, every project's events and the tool's own, newest first, for the admin alone.

    The first page (`offset` 0) names the projects the log may be narrowed to, so the admin's log page loads in one
    request.

    Args:
        project_slug: narrows the log to the events of this project.
    """
    with signed_in(proven, "admin_security_log") as (session, _admin):
        project_id = project_id_for(session, project_slug) if project_slug else None
        log = security_log_page_engine.page(session, project_id=project_id, offset=offset, limit=limit, lang=proven.lang)
        if offset == 0:
            log.projects = engine.project_names(session)
        return log
