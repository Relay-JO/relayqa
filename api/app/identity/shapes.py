"""Identity's shapes: the first run, the account's requests, the person signed in, the links and the mail server.

Pydantic alone with no fastapi, and `SignedIn`, the session a sign-in opens, which the doors read and never send. A
shape lives with the lowest module that takes it, so the names these shapes carry and the modules above reuse (a
person's name, a password, an email, the UI's language, the mail server's security) live here too.
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from pydantic import Field

from app.infrastructure.shapes import Model

# A mail server's encryption: STARTTLS on 587 by default.
MAIL_SECURITY = ("starttls", "ssl", "none")

# A password's length is judged by the engine (PASSWORD_TOO_SHORT), so the rule has one home; the cap here only bounds
# what the hash is asked to work on.
Password = Field(min_length=1, max_length=200)
Email = Field(min_length=1, max_length=254)
UiLang = Literal["en", "ar"]
MailSecurity = Literal[MAIL_SECURITY]

# A person's name, as an agent's owner writes it.
PersonName = Field(min_length=1, max_length=80)


class FirstRunOut(Model):
    """What the pages outside the frame ask before anyone signs in.

    `state` is what the first run asks for: create the admin, or nothing.
    `open_sign_up` says whether the sign-in page offers "Create an account".
    `email_on` says whether the tool sends email: the forgot pages' words follow it.
    """
    state: Literal["create_admin", "done"]
    open_sign_up: bool = False
    email_on: bool = False


class ResetRequestIn(Model):
    """A request for a reset link, from the "Forgot password" page: the email of the account."""
    email: str = Email


class ResetLinkPage(Model):
    """What a reset link shows before it is used: the email of the account whose password it sets."""
    email: str
    expires_at: datetime


class EmailWaiting(Model):
    """A new email waiting for its link."""
    email: str
    expires_at: datetime


class EmailConfirmed(Model):
    """The account's email once its new one is confirmed."""
    email: str


class MeOut(Model):
    """The person signed in: their profile, and whether they are the admin.

    `key` is the person's stable name in the tool's answers, the one a timeline event carries as `done_by_key`.
    """
    id: int
    key: str
    name: str
    email: str
    lang: UiLang
    is_admin: bool
    # The slug of the project the person opened last, where a sign-in lands.
    last_project: str | None = None
    # After how many days without an act a ticket in their own hands shows in their "Stuck".
    stall_days: int
    # The zone every time is shown in, and whether the person picked it; automatic follows the browser.
    time_zone: str
    time_zone_picked: bool
    # What the person holds, for the card at the top of "My account" (design-system.md § 9.5): their projects and their agents.
    projects: int
    agents: int
    # Whether the tool sends email now: the invite dialog and My account's email lines follow it.
    email_on: bool = False
    # The tool's address from Tool settings, which My agents writes in each client's setup; None when none is saved.
    tool_address: str | None = None
    # The new email that waits for its link, while one waits.
    email_waiting: EmailWaiting | None = None
    # How often the person's notifications are emailed, in minutes; None is off.
    notify_every: int | None = None


@dataclass(frozen=True)
class SignedIn:
    """A session just opened: the token its cookie carries, and the person it belongs to."""
    token: str
    me: MeOut


class EmailOffOut(Model):
    """What a turn-off link did: the address its account's notifications go to, and whether they go now."""
    email: str
    on: bool


class PasswordChange(Model):
    """A person's change of their own password, proven by the current one."""
    current_password: str = Password
    new_password: str = Password


class SignUpLinkOut(Model):
    """A sign-up link as the admin sees it: who made it and when, and "waiting", or "expired" once its 7 days passed."""
    id: int
    created_by_name: str
    created_at: datetime
    expires_at: datetime
    state: Literal["waiting", "expired"]


class SignUpLinkPage(Model):
    """What a sign-up link shows before it is used: who made it, and when it stops working."""
    created_by_name: str
    expires_at: datetime


class MailServerIn(Model):
    """The mail server and the tool's address the admin saves; a password left out keeps the saved one."""
    tool_address: str = Field(min_length=1, max_length=200)
    host: str = Field(min_length=1, max_length=200)
    port: int = Field(ge=1, le=65535)
    security: MailSecurity
    user_name: str = Field(default="", max_length=200)
    password: str | None = Field(default=None, max_length=200)
    sender: str = Email


class FirstRunIn(Model):
    """A request to create the admin: the setup code, and the account to open."""
    setup_code: str = Field(min_length=1, max_length=64)
    name: str = PersonName
    email: str = Email
    password: str = Password


class SignIn(Model):
    """A request to sign in."""
    email: str = Email
    password: str = Password


class SignUpIn(Model):
    """What a person gives to create an account while sign-up is open."""
    name: str = PersonName
    email: str = Email
    password: str = Password


class NewPasswordIn(Model):
    """The new password a reset link sets."""
    password: str = Password


class NotifyEveryIn(Model):
    """How often the person's notifications are emailed, in minutes: 15, 30, 60, 360 or 720; None is off."""
    every: int | None


class ProfileUpdate(Model):
    """A person's change of their own name, UI language, stall days and time zone."""
    name: str = PersonName
    lang: UiLang
    # required: a save that left it out would put the person's days back to 7 unseen; the range is the service's, so its
    # refusal has its own code (STALL_DAYS_OUT_OF_RANGE)
    stall_days: int
    # required: None is automatic, a name picks it
    time_zone: str | None


class BrowserZoneIn(Model):
    """The zone the person's browser is in, which an automatic zone follows."""
    time_zone: str = Field(min_length=1, max_length=64)


class EmailChange(Model):
    """A person's change of their own email, proven by their current password."""
    email: str = Email
    current_password: str = Password


class InvitationAccountIn(Model):
    """What a person with no account gives to create one from an invitation link."""
    name: str = PersonName
    email: str = Email
    password: str = Password
