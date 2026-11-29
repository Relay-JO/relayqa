"""The accounts engine: passwords, the first run and its setup code, sign-in with the admin's lock, sessions, and suspension.

Time is passed in (`now`), never read here, so a test moves it without waiting. A function that refuses raises a
DomainError; `sign_in` alone returns its refusal, because a failed attempt must be saved before it is answered.
"""
import base64
import hashlib
import hmac
import math
import re
import secrets
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo, available_timezones

from sqlalchemy import delete, func, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.infrastructure.addresses import address_of
from app.infrastructure.errors import DomainError
from app.infrastructure.i18n import message_text
from app.identity.models import Account, AccountSession, MailServer, Person, SetupCode, SignInLock
from app.identity.shapes import EmailWaiting, MeOut
from app.identity import _email_confirmations as email_confirmations, mail, messages, sign_up_links, tool_settings
from app.infrastructure import config, security_log
from app.infrastructure.credentials import EMAIL_PATTERN, clean_email, stored_email, token_hash
from app.identity.people import clean_name
from app.infrastructure.message_body import Body, account_message
from app.identity.messages import Draft

# The intervals a person picks, in minutes; 15 the default.
NOTIFY_EVERY = (15, 30, 60, 360, 720)
NOTIFY_EVERY_DEFAULT = 15
# The days a person may set for their own stall: from a day to a month.
STALL_DAYS_MIN, STALL_DAYS_MAX = 1, 30

PASSWORD_MIN_LENGTH = 8
# scrypt's cost: 2**14 rounds over 8 blocks, about 50 ms and 16 MB a password. The stored form names them, so a later
# change leaves the old hashes readable.
SCRYPT_N, SCRYPT_R, SCRYPT_P = 2**14, 8, 1
SALT_BYTES = 16

SESSION_LIFETIME = timedelta(days=30)
# A use renews the session only when the last renewal is this old: one write a minute, not one a request.
SESSION_RENEW_AFTER = timedelta(minutes=1)

ADMIN_LOCK_AFTER = 5
ADMIN_LOCK_FOR = timedelta(minutes=15)
# Behind a trusted proxy, an address with this many failed sign-ins in the window is refused until the oldest leaves it.
ADDRESS_LIMIT = 10
ADDRESS_WINDOW = timedelta(minutes=1)

# The setup code: 20 characters with no look-alikes (no 0, O, 1, I, L), shown in groups of 4.
SETUP_CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
SETUP_CODE_LENGTH = 20
# The advisory lock two first runs at the same moment wait on: any fixed number, the same in every server.
FIRST_RUN_LOCK = 72510002


# ── passwords ──


def hash_password(password: str) -> str:
    """Return the form a password is stored in: `scrypt$n=…,r=…,p=…$salt$hash`, with a salt of its own.

    A route whose command reaches it runs the command in deps.in_password_slot.
    """
    salt = secrets.token_bytes(SALT_BYTES)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P)
    return "$".join(("scrypt", f"n={SCRYPT_N},r={SCRYPT_R},p={SCRYPT_P}", _b64(salt), _b64(digest)))


def verify_password(password: str, stored: str) -> bool:
    """Return whether the password is the one stored, hashed with the parameters the stored form names.

    A route whose command reaches it runs the command in deps.in_password_slot.
    """
    try:
        scheme, params, salt, expected = stored.split("$")
        cost = dict(part.split("=") for part in params.split(","))
        digest = hashlib.scrypt(password.encode("utf-8"), salt=_unb64(salt), n=int(cost["n"]), r=int(cost["r"]),
                                p=int(cost["p"]), dklen=len(_unb64(expected)))
    except (ValueError, KeyError):
        return False
    return scheme == "scrypt" and hmac.compare_digest(digest, _unb64(expected))


def _b64(raw: bytes) -> str:
    """Return bytes as text that holds no `$`, the separator of a stored password."""
    return base64.urlsafe_b64encode(raw).decode("ascii")


def _unb64(encoded: str) -> bytes:
    """Return the bytes of a `_b64` text."""
    return base64.urlsafe_b64decode(encoded.encode("ascii"))


# What an unknown email is checked against, so its answer takes as long as a wrong password's.
_NO_ACCOUNT_HASH = hash_password(secrets.token_urlsafe(16))


def _require_password_length(password: str) -> None:
    """Check the one rule of a password.

    Raises:
        DomainError: PASSWORD_TOO_SHORT.
    """
    if len(password) < PASSWORD_MIN_LENGTH:
        raise DomainError("PASSWORD_TOO_SHORT", minimum=PASSWORD_MIN_LENGTH)


# ── the first run ──


def first_run_state(session: Session) -> str:
    """Return what the first run asks for: "create_admin" while no account exists, then "done"."""
    return "done" if session.scalar(select(func.count()).select_from(Account)) else "create_admin"


def hold_first_run(session: Session) -> None:
    """Take the first run's lock for the caller's transaction: no code changes while a first run checks one."""
    session.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": FIRST_RUN_LOCK})


def setup_code(session: Session, kept: str | None) -> str | None:
    """Return the setup code a start prints: the kept one while it is valid, else a new one; None once an account exists.

    `kept` is the code in the data folder. It stays while its hash is the stored one, so every process of a start, and
    a restart, prints the same code. The caller holds `hold_first_run`.
    """
    if first_run_state(session) == "done":
        session.execute(delete(SetupCode))
        return None
    if kept and session.scalar(select(SetupCode.id).where(SetupCode.code_hash == _setup_code_hash(kept))):
        return kept
    session.execute(delete(SetupCode))
    code = "".join(secrets.choice(SETUP_CODE_ALPHABET) for _ in range(SETUP_CODE_LENGTH))
    session.add(SetupCode(code_hash=_setup_code_hash(code)))
    return "-".join(code[i:i + 4] for i in range(0, SETUP_CODE_LENGTH, 4))


def _setup_code_hash(code: str) -> str:
    """Return the hash of a setup code as it was typed: the dashes, the spaces and the letters' size do not count."""
    return hashlib.sha256(re.sub(r"[\s-]", "", code).upper().encode("utf-8")).hexdigest()


def _open_first_account(session: Session, setup_code: str) -> None:
    """Let one first run through, with the right setup code.

    Two first runs at the same moment wait on one lock, so the second finds the first's account.

    Raises:
        DomainError: FIRST_RUN_DONE, SETUP_CODE_INVALID.
    """
    hold_first_run(session)
    if first_run_state(session) == "done":
        raise DomainError("FIRST_RUN_DONE")
    stored = session.scalar(select(SetupCode.code_hash)) or ""
    if not hmac.compare_digest(_setup_code_hash(setup_code), stored):
        raise DomainError("SETUP_CODE_INVALID")
    session.execute(delete(SetupCode))


def _add_account(session: Session, person: Person, email: str, password: str, lang: str, now: datetime) -> Account:
    """Give a human their account. An agent has none: it has an agent token."""
    _require_password_length(password)
    cleaned = clean_email(email)
    email_confirmations.require_free_email(session, cleaned)
    account = Account(person_id=person.id, email=cleaned, password_hash=hash_password(password), lang=lang,
                      created_at=now)
    session.add(account)
    session.flush()
    return account


def create_human_account(session: Session, name: str, email: str, password: str, lang: str, now: datetime) -> Account:
    """Create a new human, with their account: no admin mark and no membership, as an invitation link brings them in."""
    person = Person(key=f"human-{secrets.token_hex(4)}", name=clean_name(name), kind="human", created_at=now)
    session.add(person)
    session.flush()
    return _add_account(session, person, email, password, lang, now)


def create_admin(session: Session, setup_code: str, name: str, email: str, password: str, lang: str,
                 now: datetime) -> Account:
    """Create the admin, a new human with an account.

    The admin gets no membership: they stand outside every project, and are a member only of one they create or are
    invited to.
    """
    _open_first_account(session, setup_code)
    person = Person(key=f"human-{secrets.token_hex(4)}", name=clean_name(name), kind="human",
                    is_admin=True, created_at=now)
    session.add(person)
    session.flush()
    return _add_account(session, person, email, password, lang, now)


# ── sign-in and sessions ──


def sign_in(session: Session, email: str, password: str, ip: str | None, now: datetime) -> Account | DomainError:
    """Return the account of the right email and password, or the refusal (`_checked_sign_in`), logged.

    The refusal goes to the security log with the address it came from, and is returned, not raised, so the caller
    commits the failed attempt and its log entry before answering it. Behind a trusted proxy, an address with
    `ADDRESS_LIMIT` failed sign-ins in the last `ADDRESS_WINDOW` is refused SIGN_IN_ADDRESS_PAUSED first: no password
    is checked and nothing is logged, so the pause does not count, and no account is locked by it.
    """
    if _address_paused(session, ip, now):
        return DomainError("SIGN_IN_ADDRESS_PAUSED")
    outcome = _checked_sign_in(session, email, password, now)
    if isinstance(outcome, DomainError):
        _log_refused_sign_in(session, outcome, email, ip, now)
    return outcome


def _address_paused(session: Session, ip: str | None, now: datetime) -> bool:
    """Return whether the address has used up its failed sign-ins of the last minute.

    The address is the person's only behind a trusted proxy: without one, every person shows the address of Docker's
    gateway, and the limit would hold the whole team out.
    """
    return bool(config.trusted_proxy() and ip
                and security_log.failed_sign_ins_since(session, ip, now - ADDRESS_WINDOW) >= ADDRESS_LIMIT)


def _checked_sign_in(session: Session, email: str, password: str, now: datetime) -> Account | DomainError:
    """Return the account of the right email and password, or the refusal.

    An unknown email and a wrong password get the same refusal, after the same work, so neither tells which emails
    exist. Only the admin's account locks. A suspended account is told so only after the right password, so the answer
    tells a stranger nothing about the email.

    Returns:
        The account to open a session for, or SIGN_IN_FAILED, or the lock's refusal (`_locked`), or ACCOUNT_SUSPENDED.
    """
    account = session.scalar(select(Account).where(Account.email == stored_email(email)))
    if account is None:
        verify_password(password, _NO_ACCOUNT_HASH)
        return DomainError("SIGN_IN_FAILED")
    lock = _admin_lock(session, account)
    if lock is not None and lock.locked_until is not None and lock.locked_until > now:
        return _locked(lock, now)
    if not verify_password(password, account.password_hash):
        return _count_failure(lock, now) if lock is not None else DomainError("SIGN_IN_FAILED")
    if lock is not None:
        lock.failed_count, lock.locked_until = 0, None
    # The row is held from here, once the password is right, and read again: a suspension at the same moment follows
    # this sign-in and ends its session, or comes first and is read here, so no session outlives it. A wrong password
    # holds nothing, so guesses at an email do not queue its owner's sign-in.
    session.refresh(account, with_for_update=True)
    if account.suspended_at is not None:
        return DomainError("ACCOUNT_SUSPENDED")
    return account


def _is_lock(refused: DomainError) -> bool:
    """Return whether the refusal is the admin's lock.

    Returns:
        True for SIGN_IN_LOCKED, False for any other refusal.
    """
    return refused.code == "SIGN_IN_LOCKED"


def _log_refused_sign_in(session: Session, refused: DomainError, email: str, ip: str | None, now: datetime) -> None:
    """Record a refused sign-in in the security log, with the address it came from.

    An attempt on a known email is that person's (the log's "my sign-ins" shows it to them); on an unknown one no
    person did it, and the email tried is all the log can say.
    """
    security_log.record(session, "sign_in_locked" if _is_lock(refused) else "sign_in_failed",
                        done_by=person_id_of_email(session, email), ip=ip, detail=email_tried(email), at=now)


def sign_up(session: Session, name: str, email: str, password: str, lang: str, now: datetime) -> Account:
    """Create an account with no project while sign-up is open.

    Raises:
        DomainError: SIGN_UP_CLOSED.
    """
    if not tool_settings.open_sign_up(session):
        raise DomainError("SIGN_UP_CLOSED")
    return create_human_account(session, name, email, password, lang, now)


def sign_up_by_link(session: Session, link: str, name: str, email: str, password: str, lang: str, ip: str | None,
                    now: datetime) -> Account:
    """Create an account with no project from a sign-up link, use the link once, and record both.

    It works while open sign-up is off: the admin's link is the door for this one person.
    """
    found = sign_up_links.by_token(session, link, now, hold=True)
    account = create_human_account(session, name, email, password, lang, now)
    sign_up_links.use(found, account.person_id, now)
    security_log.record(session, "sign_up_link_used", done_by=account.person_id, subject_id=found.created_by,
                        ip=ip, detail=str(found.id), at=now)
    return account


def change_own_email(session: Session, account: Account, person: Person, email: str, current_password: str,
                     ip: str | None, now: datetime) -> None:
    """Change the person's own email, proven by their current password.

    With email on, the new email waits for its link; with email off it changes at once and cancels the change
    that waits.
    """
    before = account.email
    server = mail.server(session)
    if mail.is_on(server):
        cleaned = checked_new_email(session, account, email, current_password)
        token = email_confirmations.ask(session, account, cleaned, now)
        security_log.record(session, "email_change_asked", done_by=person.id, ip=ip, detail=f"{before} -> {cleaned}",
                            at=now)
        _queue_email_confirmation(session, server, account, person, cleaned, token, now)
        return
    change_email(session, account, email, current_password)
    security_log.record(session, "email_changed", done_by=person.id, ip=ip, detail=f"{before} -> {account.email}",
                        at=now)
    cancel_own_email_change(session, account, ip, now)


def cancel_own_email_change(session: Session, account: Account, ip: str | None, now: datetime) -> None:
    """Cancel the new email of the account that waits for its confirmation, and record it when there was one."""
    if email_confirmations.cancel(session, account.id, now):
        security_log.record(session, "email_change_cancelled", done_by=account.person_id, ip=ip, at=now)


def _queue_email_confirmation(session: Session, server: MailServer, account: Account, person: Person, new_email: str,
                              token: str, now: datetime) -> None:
    """Queue the link that confirms a new email, to that new address, in the account's language, by the mail `server`."""
    lang, address = account.lang, mail.tool_address(server)
    body = Body(title=message_text("confirm_subject", lang),
                paragraphs=[message_text("confirm_body", lang, email=new_email)],
                after=message_text("confirm_after", lang), button=message_text("confirm_button", lang),
                link=address_of(address, "confirmEmail", token=token))
    drawn = account_message(lang, person.name, body, message_text("account_why", lang), address)
    messages.queue(session, server, [Draft("email_confirmation", new_email, message_text("confirm_subject", lang), drawn,
                                   person_id=person.id)], now)


def email_tried(email: str) -> str | None:
    """Return the email typed at a sign-in as the security log keeps it, or None when it is no email.

    A person who pastes their password into the email field must not leave it in a log others read.
    """
    cleaned = email.strip()
    return cleaned if EMAIL_PATTERN.match(cleaned) else None


def keep_last_project(account: Account, project_id: int) -> None:
    """Keep the project the person opened last, where their next sign-in lands."""
    account.last_project_id = project_id


def person_of_account(session: Session, account: Account) -> Person:
    """Return the person an account belongs to."""
    return session.get(Person, account.person_id)


def person_id_of_email(session: Session, email: str) -> int | None:
    """Return the id of the person whose account has the email, or None for an email no account has."""
    return session.scalar(select(Account.person_id).where(Account.email == stored_email(email)))


def _admin_lock(session: Session, account: Account) -> SignInLock | None:
    """Return the lock row of the admin's account, held for this transaction, or None for any other account."""
    if not session.scalar(select(Person.is_admin).where(Person.id == account.person_id)):
        return None
    # The row is made first, and only when it is missing: two first sign-ins at the same moment then wait on one row
    # instead of both inserting it, which would fail the second.
    session.execute(insert(SignInLock).values(account_id=account.id, failed_count=0).on_conflict_do_nothing())
    return session.scalar(select(SignInLock).where(SignInLock.account_id == account.id).with_for_update())


def _count_failure(lock: SignInLock, now: datetime) -> DomainError:
    """Count one failed sign-in of the admin, lock the account at the fifth, and return the refusal.

    Returns:
        The refusal SIGN_IN_FAILED.
    """
    lock.failed_count += 1
    if lock.failed_count < ADMIN_LOCK_AFTER:
        return DomainError("SIGN_IN_FAILED")
    lock.failed_count, lock.locked_until = 0, now + ADMIN_LOCK_FOR
    return _locked(lock, now)


def _locked(lock: SignInLock, now: datetime) -> DomainError:
    """Return the refusal of a locked account, with the minutes left rounded up.

    Returns:
        The refusal SIGN_IN_LOCKED.
    """
    left = math.ceil((lock.locked_until - now).total_seconds() / 60)
    return DomainError("SIGN_IN_LOCKED", minutes=left, failures=ADMIN_LOCK_AFTER,
                       lock_minutes=int(ADMIN_LOCK_FOR.total_seconds() // 60))


def open_session(session: Session, account: Account, now: datetime) -> str:
    """Open a session for the account and return its token: 32 random bytes, which the cookie carries.

    The row keeps the token's hash alone, so the token is known here and never again.
    """
    token = secrets.token_urlsafe(32)
    session.add(AccountSession(id=token_hash(token), account_id=account.id, created_at=now, last_used_at=now,
                               expires_at=now + SESSION_LIFETIME))
    return token


def start_session(session: Session, account: Account, ip: str | None, now: datetime) -> str:
    """Record the account's sign-in, with the address it came from, open its session, and return the session's token.

    The account keeps the sign-in's time, so the admin's accounts page reads one value an account.
    """
    security_log.record(session, "sign_in", done_by=account.person_id, ip=ip, at=now)
    account.last_sign_in_at = now
    return open_session(session, account, now)


def human_account(session: Session, person_id: int) -> Account:
    """Return the account of a human the permissions table already let through.

    Raises:
        DomainError: SIGN_IN_REQUIRED for a person with no account, which the table refuses before this is asked.
    """
    account = own_account(session, person_id)
    if account is None:
        raise DomainError("SIGN_IN_REQUIRED")
    return account


def account_of(session: Session, token: str | None, now: datetime, *, renew: bool = True) -> Account:
    """Return the account a session belongs to, and renew the session when its last renewal is a minute old.

    `renew=False` leaves the session as it is: the bell asks every 30 seconds, and a tab left open must not keep itself
    signed in.

    Raises:
        DomainError: SIGN_IN_REQUIRED for no session, an unknown one, an ended one or an expired one.
    """
    opened = session.get(AccountSession, token_hash(token)) if token else None
    if opened is None or opened.ended_at is not None or opened.expires_at <= now:
        raise DomainError("SIGN_IN_REQUIRED")
    if renew and now - opened.last_used_at >= SESSION_RENEW_AFTER:
        opened.last_used_at, opened.expires_at = now, now + SESSION_LIFETIME
    return session.get(Account, opened.account_id)


def own_account(session: Session, person_id: int) -> Account | None:
    """Return the account a person signs in with, or None for a person who has none: an agent.

    It holds no lock: a command that changes another person's account uses `account_of_person`.
    """
    return session.scalar(select(Account).where(Account.person_id == person_id))


def end_session(session: Session, session_id: str | None, now: datetime) -> bool:
    """End a session at once, by its id, and return whether it was open.

    A session already ended, or unknown, stays as it is and returns False.
    """
    opened = session.get(AccountSession, session_id) if session_id else None
    if opened is None or opened.ended_at is not None:
        return False
    opened.ended_at = now
    return True


def delete_ended(session: Session, now: datetime) -> int:
    """Delete the sessions that ended or expired, and return how many.

    A deleted session opens nothing: it was ended or expired, so `account_of` refused it already. Each account keeps
    the newest use among its deleted sessions, which the members page reads as the person's last active. One
    statement deletes and folds, so a sign-out that commits meanwhile is folded or kept, never deleted unfolded.
    """
    return session.execute(text(
        "WITH gone AS (DELETE FROM sessions WHERE ended_at IS NOT NULL OR expires_at <= :now"
        "              RETURNING account_id, last_used_at),"
        " newest AS (SELECT account_id, max(last_used_at) AS used FROM gone GROUP BY account_id),"
        " folded AS (UPDATE accounts a SET last_active_at = n.used FROM newest n"
        "            WHERE a.id = n.account_id AND (a.last_active_at IS NULL OR a.last_active_at < n.used)"
        "            RETURNING a.id)"
        " SELECT count(*) FROM gone"), {"now": now}).scalar_one()


# ── the profile ──


def me_out(session: Session, account: Account, last_project: str | None, projects: int, now: datetime) -> MeOut:
    """Return the person signed in, as the UI shows them.

    Args:
        last_project: the slug of the project they opened last (`projects.last_project_slug`), read by the caller in a
            session that sees every project.
        projects: the count of the projects the person is a member of, read by the caller in a session that sees every
            project.
        now: the time the new email that waits is read at.
    """
    person = session.get(Person, account.person_id)
    waits = email_confirmations.waiting(session, account.id, now)
    agents = session.scalar(select(func.count()).where(Person.owner_id == person.id, Person.retired_at.is_(None)))
    server = mail.server(session)
    return MeOut(id=person.id, key=person.key, name=person.name, email=account.email, lang=account.lang,
                 is_admin=person.is_admin, last_project=last_project,
                 stall_days=account.stall_days, time_zone=account.time_zone,
                 time_zone_picked=account.time_zone_picked, projects=projects, agents=agents,
                 email_on=mail.is_on(server), tool_address=mail.tool_address(server),
                 notify_every=account.notify_every,
                 email_waiting=EmailWaiting(email=waits.new_email, expires_at=waits.expires_at) if waits else None)


def update_profile(session: Session, account: Account, name: str, lang: str, stall_days: int,
                   time_zone: str | None) -> None:
    """Change the person's own name, UI language, stall days and time zone.

    `None` sets the zone automatic, the zone in force kept until the browser tells it.

    Raises:
        DomainError: STALL_DAYS_OUT_OF_RANGE.
    """
    if not STALL_DAYS_MIN <= stall_days <= STALL_DAYS_MAX:
        raise DomainError("STALL_DAYS_OUT_OF_RANGE", minimum=STALL_DAYS_MIN, maximum=STALL_DAYS_MAX)
    if time_zone is not None:
        account.time_zone = require_time_zone(time_zone)
    account.time_zone_picked = time_zone is not None
    session.get(Person, account.person_id).name = clean_name(name)
    account.lang = lang
    account.stall_days = stall_days


def require_time_zone(time_zone: str) -> str:
    """Return the zone's IANA name, which the server's zone data must know.

    Raises:
        DomainError: TIME_ZONE_UNKNOWN.
    """
    if time_zone not in available_timezones():
        raise DomainError("TIME_ZONE_UNKNOWN", time_zone=time_zone[:64])
    return time_zone


def set_browser_zone(account: Account, time_zone: str) -> None:
    """Follow the browser's zone while the person picked none; a picked zone stays."""
    if not account.time_zone_picked:
        account.time_zone = require_time_zone(time_zone)


def checked_new_email(session: Session, account: Account, email: str, current_password: str) -> str:
    """Return the new email cleaned, once the current password proves it is them and no other account holds it."""
    _require_current_password(account, current_password)
    cleaned = clean_email(email)
    email_confirmations.require_free_email(session, cleaned, except_account=account.id)
    return cleaned


def change_email(session: Session, account: Account, email: str, current_password: str) -> None:
    """Change the person's own email at once, as with email not set."""
    account.email = checked_new_email(session, account, email, current_password)


def change_password(session: Session, account: Account, current_password: str, new_password: str,
                    keep_session_id: str | None, now: datetime) -> None:
    """Change the person's own password, once the current one proves it is them, and end their other sessions.

    The new hash and the endings are one transaction: no moment holds the new password and a session of the old one.

    Args:
        keep_session_id: the id of the session that made the change; it is the one session that stays open.
    """
    _require_current_password(account, current_password)
    set_password(session, account, new_password, keep_session_id, now)


def set_password(session: Session, account: Account, new_password: str, keep_session_id: str | None,
                 now: datetime) -> None:
    """Give the account a new password, and end its sessions but the one whose id is `keep_session_id`.

    A reset link calls it with no session to keep: every session of the account ends.
    """
    _require_password_length(new_password)
    account.password_hash = hash_password(new_password)
    end_sessions(session, account, now, keep_session_id=keep_session_id)


def end_sessions(session: Session, account: Account, now: datetime, *, keep_session_id: str | None = None) -> None:
    """End every open session of the account at once, but the one whose id is `keep_session_id`."""
    session.execute(update(AccountSession)
                    .where(AccountSession.account_id == account.id, AccountSession.ended_at.is_(None),
                           AccountSession.id != (keep_session_id or ""))
                    .values(ended_at=now))


def _require_current_password(account: Account, current_password: str) -> None:
    """Check that the password is the account's.

    Raises:
        DomainError: PASSWORD_WRONG.
    """
    if not verify_password(current_password, account.password_hash):
        raise DomainError("PASSWORD_WRONG")


# ── the admin's hold on an account ──


def set_notify_every(account: Account, every: int | None, now: datetime) -> None:
    """Set how often the account's notifications are emailed, None for Off; from Off it starts now.

    Raises:
        DomainError: NOTIFY_EVERY_UNKNOWN for an interval the list does not offer.
    """
    if every is not None and every not in NOTIFY_EVERY:
        raise DomainError("NOTIFY_EVERY_UNKNOWN")
    if account.notify_every is None and every is not None:
        account.notified_at = now
    account.notify_every = every


def account_of_email_off_link(session: Session, link: str) -> Account:
    """Return the account a turn-off link names, held for this transaction.

    Raises:
        DomainError: EMAIL_OFF_LINK_INVALID when no account has that token.
    """
    account = session.scalar(select(Account).where(Account.email_off_token == link).with_for_update())
    if account is None:
        raise DomainError("EMAIL_OFF_LINK_INVALID")
    return account


def account_of_person(session: Session, person_id: int) -> Account:
    """Return the account of a person, held for this transaction.

    Raises:
        DomainError: ACCOUNT_NOT_FOUND for a person with no account: an agent, or an id no person has.
    """
    account = session.scalar(select(Account).where(Account.person_id == person_id).with_for_update())
    if account is None:
        raise DomainError("ACCOUNT_NOT_FOUND", person_id=person_id)
    return account


def account_of_email(session: Session, email: str) -> Account | None:
    """Return the account with the email, held for this transaction, or None for an email no account has."""
    return session.scalar(select(Account).where(Account.email == stored_email(email)).with_for_update())


def suspend(session: Session, account: Account, now: datetime) -> None:
    """Suspend the account and end its sessions at once.

    Its agents stop with it: their agent tokens are refused while the suspension lasts.

    Raises:
        DomainError: ACCOUNT_ALREADY_SUSPENDED.
    """
    if account.suspended_at is not None:
        raise DomainError("ACCOUNT_ALREADY_SUSPENDED")
    account.suspended_at = now
    end_sessions(session, account, now)


def reactivate(account: Account) -> None:
    """Lift the suspension: the person signs in again, and their agents' tokens work again."""
    require_suspended(account)
    account.suspended_at = None


def require_suspended(account: Account) -> None:
    """Check that the account is suspended: the admin reaches into a project only through a suspended account.

    Raises:
        DomainError: ACCOUNT_IS_ACTIVE.
    """
    if account.suspended_at is None:
        raise DomainError("ACCOUNT_IS_ACTIVE")


def mark_emailed(session: Session, account_ids: list[int], now: datetime) -> None:
    """Mark that the accounts' notifications message was made now: the next holds only the lines after it. One update."""
    if account_ids:
        session.execute(update(Account).where(Account.id.in_(account_ids)).values(notified_at=now))


def zone_of(session: Session, person: Person) -> ZoneInfo:
    """Return the person's time zone; an agent's is its owner's. One query."""
    zone = session.scalar(select(Account.time_zone).where(Account.person_id == (person.owner_id or person.id)))
    return ZoneInfo(zone or "UTC")


def today_of(session: Session, person: Person, now: datetime) -> date:
    """Return the person's today in their time zone; an agent's is its owner's. One query."""
    return now.astimezone(zone_of(session, person)).date()
