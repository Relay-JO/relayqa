"""Identity's commands and reads, the sessions' daily delete, and the messages' two jobs.

The first run, the setup code, sign-out, the password, the reset links, the new email, the turn-off link, the sign-up
link's page and the admin's recovery. They run outside any project (`sessions.outside_projects`). A command that needs
a person takes the proven person its entry made (`proven.ProvenPerson`). The server runs the messages' jobs; they act
for no person. Time is passed in (`now`) so a test moves it; an entry leaves it out. The commands that answer the person
signed in, and writing and sending the messages, are workflows (`workflows/accounts.py`, `workflows/mail.py`).
"""
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.infrastructure import config
from app.infrastructure.addresses import address_of
from app.infrastructure.catalog import RESET_HOURS
from app.infrastructure.credentials import stored_email
from app.identity.proven import ProvenPerson, signed_in
from app.infrastructure.sessions import outside_projects
from app.infrastructure import permissions
from app.infrastructure.db import utcnow
from app.infrastructure.errors import DomainError
from app.infrastructure.i18n import message_text
from app.identity.models import Account, MailServer, Person
from app.identity.shapes import (
    EmailConfirmed,
    EmailOffOut,
    FirstRunOut,
    PasswordChange,
    ResetLinkPage,
    ResetRequestIn,
    SignUpLinkPage,
)
from app.identity import accounts as engine
from app.identity import (
    _email_confirmations as email_confirmations,
    mail,
    messages,
    resets,
    sign_up_links,
    tool_settings,
)
from app.infrastructure import security_log
from app.infrastructure.message_body import Body, account_message
from app.identity.messages import Draft
from app.infrastructure.bell import notify


def first_run_state() -> FirstRunOut:
    """Return what the first run asks for (create the admin, or nothing), the sign-up and the email."""
    permissions.require(None, permissions.NO_ROLES, "first_run_state")
    with outside_projects() as session:
        return FirstRunOut(state=engine.first_run_state(session), open_sign_up=tool_settings.open_sign_up(session),
                           email_on=mail.is_on(mail.server(session)))


def make_setup_code() -> None:
    """Print the first run's setup code on server start, and keep it in the data folder, under the first run's lock.

    Only its hash goes to the database, so the console and the file are the two copies. The code in the file stays
    while it is valid: every process of a start prints the same one. Once an account exists no code is
    made, and a file left from before is deleted. The file is written before the commit, so a second process, waiting
    on the lock, reads the code the first kept.
    """
    permissions.require(None, permissions.NO_ROLES, "make_setup_code")
    path = config.setup_code_file()
    with outside_projects() as session:
        engine.hold_first_run(session)
        kept = path.read_text(encoding="utf-8").strip() if path.exists() else None
        code = engine.setup_code(session, kept)
        if code is None:
            path.unlink(missing_ok=True)
            return
        if code != kept:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(code + "\n", encoding="utf-8")
    print(f"[relayqa] first run: the setup code is {code} (also in {path})", flush=True)


def sign_out(proven: ProvenPerson, *, now: datetime | None = None) -> None:
    """End the session the person was proven by, at once."""
    now = now or utcnow()
    with signed_in(proven, "sign_out") as (session, person):
        if engine.end_session(session, proven.session_id, now):
            security_log.record(session, "sign_out", done_by=person.id, ip=proven.ip, at=now)


def change_password(proven: ProvenPerson, data: PasswordChange, *, now: datetime | None = None) -> None:
    """Change the person's own password, proven by the current one, and end the account's other sessions.

    A session someone else holds (a stolen cookie) stops with the old password; the one that made the change stays.
    """
    now = now or utcnow()
    with signed_in(proven, "change_password") as (session, person):
        account = engine.human_account(session, person.id)
        engine.change_password(session, account, data.current_password, data.new_password, proven.session_id, now)
        security_log.record(session, "password_changed", done_by=person.id, ip=proven.ip, at=now)


# ── with no identity: open sign-up, and the way back for a person who forgot their password ──


def read_sign_up_link(link: str, lang: str, *, now: datetime | None = None) -> SignUpLinkPage:
    """Return what a sign-up link shows before it is used: who made it, and when it stops working."""
    permissions.require(None, permissions.NO_ROLES, "read_sign_up_link")
    with outside_projects() as session:
        return sign_up_links.page_of(session, sign_up_links.by_token(session, link, now or utcnow()), lang)


def ask_reset_link(data: ResetRequestIn, *, ip: str | None = None, now: datetime | None = None) -> None:
    """Ask for a reset link for the account of an email, from the "Forgot password" page.

    It answers nothing, for every email. With email on, a new link goes to the account's address at once, at most 3 an
    hour, and no admin is told; a suspended account is sent none. With email off, the request waits for the
    admin, who is told, and a second one while the first waits makes nothing. A request of an account goes to the
    security log; one that sends nothing goes once an hour, or anyone who knows an address fills the log.
    """
    permissions.require(None, permissions.NO_ROLES, "ask_reset_link")
    now = now or utcnow()
    with outside_projects() as session:
        server = mail.server(session)
        if mail.is_on(server):
            _send_reset_link(session, server, data.email, ip, now)
            return
        account = resets.ask(session, data.email, now)
        if account is None:
            return
        security_log.record(session, "reset_link_asked", done_by=account.person_id, ip=ip, detail=account.email, at=now)
        for admin_id in session.scalars(select(Person.id).where(Person.is_admin.is_(True))):
            notify(session, "reset_link_asked", admin_id, done_by=account.person_id, at=now)


def _send_reset_link(session: Session, server: MailServer, email: str, ip: str | None, now: datetime) -> None:
    """Send a new reset link to the account of an email, and record the request; nothing for an email with no account.

    The page is open to anyone and the log keeps a row for 90 days, so a request that sends nothing is recorded once an
    hour.
    """
    account = engine.account_of_email(session, email)
    if account is None:
        return
    token = None if account.suspended_at else resets.send_link(session, account, now)
    if token:
        security_log.record(session, "reset_link_asked", done_by=account.person_id, ip=ip, detail=account.email, at=now)
        _queue_reset_message(session, server, account, token, now)
    elif not security_log.noted_since(session, "reset_link_asked", account.person_id, now - resets.RESET_LIMIT_WINDOW):
        note = "suspended" if account.suspended_at else "over the limit"
        security_log.record(session, "reset_link_asked", done_by=account.person_id, ip=ip, detail=account.email,
                            note=note, at=now)


def _queue_reset_message(session: Session, server: MailServer, account: Account, token: str, now: datetime) -> None:
    """Queue the reset link's message, in the account's language, by the mail `server`."""
    lang, address = account.lang, mail.tool_address(server)
    body = Body(title=message_text("reset_title", lang),
                paragraphs=[message_text("reset_body", lang, email=account.email, hours=RESET_HOURS)],
                after=message_text("reset_after", lang), button=message_text("reset_button", lang),
                link=address_of(address, "resetByLink", token=token))
    drawn = account_message(lang, session.get(Person, account.person_id).name, body, message_text("account_why", lang),
                            address)
    messages.queue(session, server, [Draft("reset_link", account.email, message_text("reset_subject", lang), drawn,
                                   person_id=account.person_id)], now)


def read_reset_link(link: str, *, now: datetime | None = None) -> ResetLinkPage:
    """Return what a reset link shows before it is used: the email of the account whose password it sets.

    The refusal says whether a new link comes by email (`by_email`).
    """
    permissions.require(None, permissions.NO_ROLES, "read_reset_link")
    with outside_projects() as session, resets.saying_how_a_link_comes(session):
        found = resets.by_token(session, link, now or utcnow())
        return ResetLinkPage(email=session.get(Account, found.account_id).email, expires_at=found.expires_at)


def confirm_email(link: str, *, ip: str | None = None, now: datetime | None = None) -> EmailConfirmed:
    """Make a confirmed new email the account's, and tell the old address."""
    permissions.require(None, permissions.NO_ROLES, "confirm_email")
    now = now or utcnow()
    with outside_projects() as session:
        account, before = email_confirmations.confirm(session, link, now)
        security_log.record(session, "email_changed", done_by=account.person_id, ip=ip,
                            detail=f"{before} -> {account.email}", at=now)
        _queue_email_changed(session, account, before, now)
        return EmailConfirmed(email=account.email)


def turn_notifications_email(link: str, on: bool, *, now: datetime | None = None) -> EmailOffOut:
    """Turn the notifications email of the account a turn-off link names off, or on at every 15 minutes.

    The link proves nothing but the mailbox it was sent to, and does nothing but this, so no sign-in is asked.
    """
    permissions.require(None, permissions.NO_ROLES, "turn_notifications_email")
    now = now or utcnow()
    with outside_projects() as session:
        account = engine.account_of_email_off_link(session, link)
        engine.set_notify_every(account, engine.NOTIFY_EVERY_DEFAULT if on else None, now)
        return EmailOffOut(email=account.email, on=on)


def _queue_email_changed(session: Session, account: Account, before: str, now: datetime) -> None:
    """Tell the old address that the account's email changed, with the time in the account's zone; no button."""
    server = mail.server(session)
    lang, address = account.lang, mail.tool_address(server)
    time = now.astimezone(ZoneInfo(account.time_zone)).strftime("%H:%M")
    body = Body(title=message_text("changed_subject", lang),
                paragraphs=[message_text("changed_body", lang, email=account.email, time=time)],
                after=message_text("changed_after", lang))
    drawn = account_message(lang, session.get(Person, account.person_id).name, body, message_text("account_why", lang),
                            address)
    messages.queue(session, server, [Draft("email_changed", before, message_text("changed_subject", lang), drawn,
                                   person_id=account.person_id)], now)


@dataclass(frozen=True)
class AdminRecovered:
    """What the server's command hands back: the reset link's token, when it stops working, and whose it is."""
    token: str
    expires_at: datetime
    email: str


def recover_admin(email: str, *, now: datetime | None = None) -> AdminRecovered:
    """Give the admin mark to the account of this email, take it from whoever held it, and make a reset link for it.

    The server's own command (`python -m app.cli admin <email>`): whoever holds the server holds the tool, as with the
    setup code. With the admin's own email it only makes the link, for a forgotten password; with another account's it
    hands the tool over, for an admin who left, and the sign-up links the old admin made stop working. One account holds
    the mark after it.

    Raises:
        DomainError: NO_SUCH_ACCOUNT, ACCOUNT_SUSPENDED.
    """
    permissions.require(None, permissions.NO_ROLES, "recover_admin")
    now = now or utcnow()
    with outside_projects() as session:
        account = engine.account_of_email(session, email)
        if account is None:
            raise DomainError("NO_SUCH_ACCOUNT", email=stored_email(email))
        person = session.get(Person, account.person_id)
        if account.suspended_at is not None:
            raise DomainError("ACCOUNT_SUSPENDED")
        before = session.scalar(select(Account.email).join(Person, Person.id == Account.person_id)
                                .where(Person.is_admin.is_(True), Person.id != person.id))
        session.execute(update(Person).where(Person.is_admin.is_(True), Person.id != person.id).values(is_admin=False))
        person.is_admin = True
        sign_up_links.end_others(session, person.id, now)
        token, expires_at = resets.give_link(session, account, None, now)
        security_log.record(session, "admin_recovered", subject_id=person.id, detail=before, at=now)
        return AdminRecovered(token=token, expires_at=expires_at, email=account.email)


# ── the server's jobs: no person, no project ──


def delete_ended_sessions(*, now: datetime | None = None) -> int:
    """Delete the sessions that ended or expired, each account keeping its last use; return how many."""
    permissions.require(None, permissions.NO_ROLES, "delete_ended_sessions")
    with outside_projects() as session:
        return engine.delete_ended(session, now or utcnow())


def delete_old_failures(*, now: datetime | None = None) -> int:
    """Delete the failed messages kept past their 7 days; return how many."""
    permissions.require(None, permissions.NO_ROLES, "delete_old_failures")
    with outside_projects() as session:
        return messages.delete_old_failures(session, now or utcnow())


def message_health() -> dict[str, int]:
    """Return how many messages wait and how many failed in the days kept, for the health check."""
    permissions.require(None, permissions.NO_ROLES, "message_health")
    now = utcnow()
    with outside_projects() as session:
        return {"waiting": messages.waiting_count(session), "failed": messages.failures(session, now)[0]}
