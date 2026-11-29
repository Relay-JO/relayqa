"""The workflows of the person signed in: an account act is done by identity, then answered with who they are now.

Identity writes the account; projects says the project the person opened last and how many they belong to; the answer is
the profile with both beside it (`MeOut`). The commands that open a session also answer its token (`SignedIn`). They run
outside any project (`sessions.outside_projects`); the two facts of projects are read in a session of its own that sees
every project. The one exception is the invitation sign-up: it joins a project, so it runs in the session that sees every
project, and reads the profile there. Time is passed in (`now`) so a test moves it; an entry leaves it out.
"""
from datetime import datetime

from sqlalchemy.orm import Session

from app.infrastructure import config
from app.identity.proven import ProvenPerson, signed_in
from app.infrastructure.sessions import across_projects, outside_projects
from app.infrastructure import permissions
from app.infrastructure.db import utcnow
from app.infrastructure.errors import DomainError
from app.identity.models import Account
from app.identity.shapes import (
    BrowserZoneIn,
    EmailChange,
    FirstRunIn,
    InvitationAccountIn,
    NewPasswordIn,
    NotifyEveryIn,
    ProfileUpdate,
    SignIn,
    SignUpIn,
)
from app.identity.shapes import MeOut, SignedIn
from app.identity import accounts as engine
from app.views import profile_page
from app.projects import invitations
from app.identity import resets


def _me(session: Session, account: Account, now: datetime | None = None) -> MeOut:
    """Return the person signed in: the read side answers them, reading projects' two facts in a session of its own."""
    with across_projects() as projects_session:
        return profile_page.me_out(session, projects_session, account, now or utcnow())


def _signed_in(session: Session, account: Account, ip: str | None, now: datetime) -> SignedIn:
    """Record the sign-in, open the account's session, and answer its token and who signed in."""
    return SignedIn(engine.start_session(session, account, ip, now), _me(session, account))


def create_admin(data: FirstRunIn, lang: str, *, ip: str | None = None, now: datetime | None = None) -> SignedIn:
    """Create the admin, sign them in, and delete the setup code's file.

    The sign-in goes to the security log like any other.
    """
    permissions.require(None, permissions.NO_ROLES, "create_admin")
    now = now or utcnow()
    with outside_projects() as session:
        account = engine.create_admin(session, data.setup_code, data.name, data.email, data.password, lang, now)
        opened = _signed_in(session, account, ip, now)
    # The file follows the saved account: a refused first run keeps its code.
    config.setup_code_file().unlink(missing_ok=True)
    return opened


def sign_in(data: SignIn, *, ip: str | None = None, now: datetime | None = None) -> SignedIn:
    """Open a session for the right email and password.

    A failed attempt is saved, with identity's log entry of it, before it is refused, which is how the admin's lock
    counts it.
    """
    permissions.require(None, permissions.NO_ROLES, "sign_in")
    now = now or utcnow()
    with outside_projects() as session:
        outcome = engine.sign_in(session, data.email, data.password, ip, now)
        if not isinstance(outcome, DomainError):
            return _signed_in(session, outcome, ip, now)
    raise outcome


def me(proven: ProvenPerson) -> MeOut:
    """Return the person signed in."""
    with signed_in(proven, "me") as (session, person):
        return _me(session, engine.human_account(session, person.id))


def update_profile(proven: ProvenPerson, data: ProfileUpdate) -> MeOut:
    """Change the person's own name, UI language, stall days and time zone."""
    with signed_in(proven, "update_profile") as (session, person):
        account = engine.human_account(session, person.id)
        engine.update_profile(session, account, data.name, data.lang, data.stall_days, data.time_zone)
        return _me(session, account)


def set_browser_zone(proven: ProvenPerson, data: BrowserZoneIn) -> MeOut:
    """Follow the browser's zone, while the person picked none."""
    with signed_in(proven, "set_browser_zone") as (session, person):
        account = engine.human_account(session, person.id)
        engine.set_browser_zone(account, data.time_zone)
        return _me(session, account)


def change_email(proven: ProvenPerson, data: EmailChange, *, now: datetime | None = None) -> MeOut:
    """Change the person's own email, proven by their current password, and answer who they are then."""
    now = now or utcnow()
    with signed_in(proven, "change_email") as (session, person):
        account = engine.account_of_person(session, person.id)
        engine.change_own_email(session, account, person, data.email, data.current_password, proven.ip, now)
        return _me(session, account, now)


def set_notify_every(proven: ProvenPerson, data: NotifyEveryIn, *, now: datetime | None = None) -> MeOut:
    """Set how often the person's notifications are emailed; from Off, no line before now comes."""
    now = now or utcnow()
    with signed_in(proven, "set_notify_every") as (session, person):
        account = engine.human_account(session, person.id)
        engine.set_notify_every(account, data.every, now)
        return _me(session, account, now)


def cancel_email_change(proven: ProvenPerson, *, now: datetime | None = None) -> MeOut:
    """Cancel the person's new email that waits for its confirmation."""
    now = now or utcnow()
    with signed_in(proven, "cancel_email_change") as (session, person):
        account = engine.account_of_person(session, person.id)
        engine.cancel_own_email_change(session, account, proven.ip, now)
        return _me(session, account, now)


def sign_up(data: SignUpIn, lang: str, *, ip: str | None = None, now: datetime | None = None) -> SignedIn:
    """Create an account with no project while sign-up is open, and sign the new person in."""
    permissions.require(None, permissions.NO_ROLES, "sign_up")
    now = now or utcnow()
    with outside_projects() as session:
        account = engine.sign_up(session, data.name, data.email, data.password, lang, now)
        return _signed_in(session, account, ip, now)


def sign_up_by_link(link: str, data: SignUpIn, lang: str, *, ip: str | None = None,
                    now: datetime | None = None) -> SignedIn:
    """Create an account with no project from a sign-up link, once, and sign the new person in."""
    permissions.require(None, permissions.NO_ROLES, "sign_up_by_link")
    now = now or utcnow()
    with outside_projects() as session:
        account = engine.sign_up_by_link(session, link, data.name, data.email, data.password, lang, ip, now)
        return _signed_in(session, account, ip, now)


def use_reset_link(link: str, data: NewPasswordIn, *, ip: str | None = None, now: datetime | None = None) -> SignedIn:
    """Set a new password from a reset link, end every session of the account, and sign the person in."""
    permissions.require(None, permissions.NO_ROLES, "use_reset_link")
    now = now or utcnow()
    with outside_projects() as session:
        account = resets.use_link(session, link, data.password, ip, now)
        return _signed_in(session, account, ip, now)


def accept_invitation_with_account(link: str, data: InvitationAccountIn, lang: str, *, ip: str | None = None,
                                   now: datetime | None = None) -> SignedIn:
    """Create an account from an invitation link, join its project, and sign the new person in.

    It works while open sign-up is off: the link is the section for a new person. It runs in the one session that sees
    every project, so the profile is read there too.
    """
    permissions.require(None, permissions.NO_ROLES, "accept_invitation_with_account")
    now = now or utcnow()
    with across_projects() as session:
        invitation = invitations.by_link(session, link, now, hold=True)
        account = engine.create_human_account(session, data.name, data.email, data.password, lang, now)
        invitations.join(session, invitation, engine.person_of_account(session, account), ip, now)
        token = engine.start_session(session, account, ip, now)
        return SignedIn(token, profile_page.me_out(session, session, account, now))
