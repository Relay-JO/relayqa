"""The invitations engine: an owner brings a person into a project, into their account or with a link.

An invitation carries roles, never the owner role, is used once, expires after 7 days and may be cancelled before use.
A link's token is 32 random bytes and the table keeps its SHA-256 alone, so the token is known when the link is made
and never again. The answer "no account has this email" tells which emails have an account, so it is recorded and a
person gets 10 of them an hour. With email on, a person sends 30 invitations by email an hour. Time is passed in (`now`), never read here, so a test moves it without waiting.
"""
import math
import secrets
from datetime import datetime, timedelta

from sqlalchemy import ColumnElement, and_, func, select
from sqlalchemy.orm import Session, aliased

from app.infrastructure.catalog import INVITATION_DAYS
from app.infrastructure.errors import DomainError
from app.identity.models import Account, Person
from app.projects.models import Invitation, Project
from app.infrastructure.models import SecurityEvent
from app.projects.shapes import InvitationOut, InvitationPage, Joined, MyInvitation
from app.projects import memberships
from app.infrastructure import security_log
from app.identity.people import display_name
from app.infrastructure.credentials import token_hash
from app.infrastructure.bell import notify

INVITATION_LIFETIME = timedelta(days=INVITATION_DAYS)
# A person gets this many answers an hour that an email has no account.
NO_ACCOUNT_ANSWERS_PER_HOUR = 10
# A person sends this many invitations by email an hour, whatever the addresses.
EMAILED_INVITATIONS_AN_HOUR = 30
NO_ACCOUNT_WINDOW = timedelta(hours=1)
# The security event an answer "no account has this email" is recorded as.
NO_ACCOUNT_EVENT = "invitation_no_account"
# The security event an invitation sent by email is recorded as.
EMAILED_EVENT = "invitation_emailed"
# Separate namespaces serialize one sender across projects, then all senders within a project.
EMAIL_SENDER_LOCK = 72510007
EMAIL_PROJECT_LOCK = 72510008


def lock_email_invitation(session: Session, person_id: int, project_id: int) -> None:
    """Hold the sender and project until commit, before reading the email limit or pending invitations.

    Always take the sender first, then the project: requests across projects share the hourly count, and different
    owners of one project share its pending addresses. Transaction locks also protect a first invitation with no row.
    """
    session.execute(select(func.pg_advisory_xact_lock(EMAIL_SENDER_LOCK, person_id)))
    session.execute(select(func.pg_advisory_xact_lock(EMAIL_PROJECT_LOCK, project_id)))


def require_room_for_a_guess(session: Session, person_id: int, now: datetime) -> None:
    """Check that the person has not used up their answers of "no account has this email" for the hour.

    The limit is the person's, across all their projects, and applies whatever the email asked about: a person at it
    learns nothing more until the oldest of their answers is an hour old.

    Raises:
        DomainError: INVITATION_LIMIT_REACHED, with the minutes left.
    """
    _require_room(session, person_id, NO_ACCOUNT_EVENT, NO_ACCOUNT_ANSWERS_PER_HOUR, "INVITATION_LIMIT_REACHED", now)


def require_room_to_email(session: Session, person_id: int, now: datetime) -> None:
    """Check that the person sent fewer than EMAILED_INVITATIONS_AN_HOUR invitations by email in the last hour.

    Every address counts alike, so the limit tells no account.

    Raises:
        DomainError: INVITATION_EMAIL_LIMIT_REACHED, with the minutes left.
    """
    _require_room(session, person_id, EMAILED_EVENT, EMAILED_INVITATIONS_AN_HOUR, "INVITATION_EMAIL_LIMIT_REACHED", now)


def _require_room(session: Session, person_id: int, event_type: str, limit: int, code: str, now: datetime) -> None:
    """Check that the person recorded fewer than `limit` events of this type in the last hour, across all their projects.

    Raises:
        DomainError: `code`, with the limit and the minutes left.
    """
    count, oldest = session.execute(
        select(func.count(), func.min(SecurityEvent.at))
        .where(SecurityEvent.event_type == event_type, SecurityEvent.done_by == person_id,
               SecurityEvent.at > now - NO_ACCOUNT_WINDOW)).one()
    if count >= limit:
        left = math.ceil((oldest + NO_ACCOUNT_WINDOW - now).total_seconds() / 60)
        raise DomainError(code, limit=limit, minutes=max(left, 1))


def _live(invitation: Invitation, now: datetime) -> bool:
    """Return whether the invitation can still be answered: not used, declined, cancelled or expired."""
    return (invitation.used_at is None and invitation.declined_at is None and invitation.cancelled_at is None
            and invitation.expires_at > now)


def waiting_to(session: Session, email: str, now: datetime) -> bool:
    """Return whether an invitation sent to this address waits in the session's project, of either kind. One query."""
    return any(_live(invitation, now) for invitation in session.scalars(
        select(Invitation).where(Invitation.sent_to == email)))


def invite_account(session: Session, project_id: int, caller: Person, person_id: int, roles: list[str],
                   now: datetime, *, sent_to: str | None = None) -> Invitation:
    """Invite the person with an account into the project, with these roles.

    Raises:
        DomainError: MEMBER_EXISTS, INVITATION_PENDING.
    """
    roles = memberships.clean_roles(roles)
    if memberships.roles_of(session, project_id, person_id):
        raise DomainError("MEMBER_EXISTS")
    waiting_for_them = session.scalars(select(Invitation).where(Invitation.invited_id == person_id))
    if any(_live(invitation, now) for invitation in waiting_for_them):
        raise DomainError("INVITATION_PENDING")
    return _add(session, caller, roles, now, invited_id=person_id, sent_to=sent_to)


def invite_link(session: Session, caller: Person, roles: list[str], now: datetime, *,
                sent_to: str | None = None) -> tuple[Invitation, str]:
    """Make an invitation link with these roles, and return it with its token."""
    roles = memberships.clean_roles(roles)
    token = secrets.token_urlsafe(32)
    return _add(session, caller, roles, now, token_hash=token_hash(token), sent_to=sent_to), token


def _add(session: Session, caller: Person, roles: list[str], now: datetime, **kind) -> Invitation:
    """Add an invitation row, of the kind the columns name, to the session's project, and return it with its id."""
    invitation = Invitation(roles=",".join(roles), created_by=caller.id, created_at=now,
                            expires_at=now + INVITATION_LIFETIME, **kind)
    session.add(invitation)
    session.flush()
    return invitation


def as_out(session: Session, invitation: Invitation, lang: str, now: datetime) -> InvitationOut:
    """Return one invitation as the project's owners see it."""
    invited = session.get(Person, invitation.invited_id) if invitation.invited_id else None
    email = session.scalar(select(Account.email).where(Account.person_id == invitation.invited_id))
    return _out(invitation, invited, session.get(Person, invitation.created_by), email, lang, now)


def _out(invitation: Invitation, invited: Person | None, maker: Person, email: str | None, lang: str,
         now: datetime) -> InvitationOut:
    """Return an invitation as the project's owners see it, from the invitation, the two people and the invited email.

    An invitation sent by email reads its address alone, whether it reached an account or not.
    """
    by_email = invitation.sent_to is not None
    kind = "email" if by_email else ("link" if invitation.token_hash else "account")
    return InvitationOut(id=invitation.id, kind=kind, roles=invitation.roles.split(","),
                         invited_name=None if by_email or not invited else display_name(invited, lang),
                         invited_email=invitation.sent_to if by_email else email,
                         created_by_name=display_name(maker, lang),
                         created_at=invitation.created_at, expires_at=invitation.expires_at,
                         state="waiting" if _live(invitation, now) else "expired")


def get(session: Session, invitation_id: int) -> Invitation:
    """Return the invitation of the session's project, held for this transaction.

    Raises:
        DomainError: INVITATION_NOT_FOUND.
    """
    invitation = session.scalar(select(Invitation).where(Invitation.id == invitation_id).with_for_update())
    if invitation is None:
        raise DomainError("INVITATION_NOT_FOUND", invitation_id=invitation_id)
    return invitation


def cancel(session: Session, invitation_id: int, now: datetime) -> Invitation:
    """Cancel an invitation before it is used.

    Raises:
        DomainError: INVITATION_INVALID for one already used, declined or cancelled; one that expired may still be cancelled.
    """
    invitation = get(session, invitation_id)
    # one whose days passed is still on the owners' list, so it can be cancelled off it
    if invitation.used_at or invitation.declined_at or invitation.cancelled_at:
        raise DomainError("INVITATION_INVALID")
    invitation.cancelled_at = now
    return invitation


def waiting(session: Session, lang: str, now: datetime) -> list[InvitationOut]:
    """Return the session's project's invitations that wait for an answer, newest first.

    One whose seven days passed is listed as expired until an owner cancels it. One query however many invitations.
    """
    invited, maker = aliased(Person), aliased(Person)
    rows = session.execute(
        select(Invitation, invited, maker, Account.email).outerjoin(invited, invited.id == Invitation.invited_id)
        .outerjoin(Account, Account.person_id == Invitation.invited_id)
        .join(maker, maker.id == Invitation.created_by)
        .where(Invitation.used_at.is_(None), Invitation.declined_at.is_(None), Invitation.cancelled_at.is_(None))
        .order_by(Invitation.id.desc())).all()
    return [_out(i, who, by, email, lang, now) for i, who, by, email in rows]


def by_link(session: Session, token: str, now: datetime, *, hold: bool = False) -> Invitation:
    """Return the invitation a link's token belongs to, which must still be answerable.

    One answer for an unknown token, a used one, a cancelled one and an expired one, so a token tells nothing it should
    not. `hold` locks the row, so two persons using the link at the same moment follow each other.

    Raises:
        DomainError: INVITATION_INVALID.
    """
    query = select(Invitation).where(Invitation.token_hash == token_hash(token))
    invitation = session.scalar(query.with_for_update() if hold else query)
    if invitation is None or not _live(invitation, now):
        raise DomainError("INVITATION_INVALID")
    return invitation


def for_person(session: Session, invitation_id: int, person_id: int, now: datetime) -> Invitation:
    """Return the invitation into this person's account, held for this transaction, which must still be answerable.

    Raises:
        DomainError: INVITATION_INVALID, the same for one that is not theirs, so an id tells nothing it should not.
    """
    invitation = session.scalar(select(Invitation).where(Invitation.id == invitation_id).with_for_update())
    if invitation is None or invitation.invited_id != person_id or not _live(invitation, now):
        raise DomainError("INVITATION_INVALID")
    return invitation


def page_of(session: Session, invitation: Invitation, lang: str) -> InvitationPage:
    """Return what a link shows before it is used: the project, the roles, and who asks."""
    project = session.get(Project, invitation.project_id)
    return InvitationPage(project_name=project.name, project_slug=project.slug, roles=invitation.roles.split(","),
                          invited_by_name=display_name(session.get(Person, invitation.created_by), lang),
                          expires_at=invitation.expires_at)


def mine(session: Session, person_id: int, lang: str, now: datetime) -> list[MyInvitation]:
    """Return the invitations into this person's account that still wait for their answer, newest first.

    One query however many. The session must see every project.
    """
    maker = aliased(Person)
    rows = session.execute(
        select(Invitation, Project, maker).join(Project, Project.id == Invitation.project_id)
        .join(maker, maker.id == Invitation.created_by)
        .where(_waits_for(person_id, now))
        .order_by(Invitation.id.desc())).all()
    return [MyInvitation(id=i.id, project_slug=p.slug, project_name=p.name, roles=i.roles.split(","),
                         invited_by_name=display_name(by, lang), created_at=i.created_at, expires_at=i.expires_at)
            for i, p, by in rows]


def count_mine(session: Session, person_id: int, now: datetime) -> int:
    """Return how many invitations `mine` lists, in one query. The session must see every project."""
    return session.scalar(select(func.count()).select_from(Invitation)
                          .join(Project, Project.id == Invitation.project_id).where(_waits_for(person_id, now)))


def _waits_for(person_id: int, now: datetime) -> ColumnElement[bool]:
    """Return the condition of an invitation into this person's account that still waits for their answer.

    The query joins the invitation's project: an invitation into a project no longer active waits for nobody.
    """
    return and_(Invitation.invited_id == person_id, Invitation.used_at.is_(None), Invitation.declined_at.is_(None),
                Invitation.cancelled_at.is_(None), Invitation.expires_at > now, Project.is_active.is_(True))


def use(session: Session, invitation: Invitation, person: Person, now: datetime) -> list[str]:
    """Bring the person into the invitation's project with its roles, once, and return the roles.

    Raises:
        DomainError: MEMBER_EXISTS for a person who already belongs to the project.
    """
    if memberships.roles_of(session, invitation.project_id, person.id):
        raise DomainError("MEMBER_EXISTS")
    roles = invitation.roles.split(",")
    memberships.add_member(session, invitation.project_id, person.id, roles, now)
    invitation.used_at, invitation.used_by = now, person.id
    return roles


def project_slug(session: Session, project_id: int) -> str:
    """Return the slug of a project, for the answer that opens it."""
    return session.scalar(select(Project.slug).where(Project.id == project_id))


def join(session: Session, invitation: Invitation, person: Person, ip: str | None, now: datetime) -> Joined:
    """Bring the person in by the invitation, log it, and tell the person who sent it."""
    roles = use(session, invitation, person, now)
    security_log.record(session, "member_added", done_by=invitation.created_by, subject_id=person.id,
                        project_id=invitation.project_id, ip=ip, detail=",".join(roles), at=now)
    notify(session, "invitation_accepted", invitation.created_by, done_by=person.id, project_id=invitation.project_id,
           detail=",".join(roles), at=now)
    return Joined(project_slug=project_slug(session, invitation.project_id))
