"""The email-confirmation scenarios shared by the command and storage tests."""
import re
import threading
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from psycopg.errors import UniqueViolation
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError

from app.identity import commands as commands_identity
from app.workflows import mail as workflows_mail
from app.infrastructure.db import get_engine
from app.infrastructure.errors import DomainError
from app.identity.shapes import EmailChange
from app.identity import _email_confirmations as email_confirmations
from app.workflows import accounts as workflows_accounts
from tests.build import PASSWORD, proven
from tests.build import set_mail_server
from tests.commands.conftest import until, wait_for_contender

CLOCK_START = datetime(2026, 10, 10, 9, 0, tzinfo=timezone.utc)
SARA_EMAIL = "sara@example.com"


def change_email_and_send(who, email, at=CLOCK_START, password=PASSWORD):
    """Change the email at this moment, then let the job send what waits; return the answer."""
    changed = workflows_accounts.change_email(who, EmailChange(email=email, current_password=password), now=at)
    workflows_mail.send_messages(now=at)
    return changed


def confirm_token_in(message) -> str:
    """Return the confirmation link's token a message carries."""
    return re.search(r"https://qa\.example\.com/confirm-email/([\w-]+)",
                     message.get_body(("html",)).get_content()).group(1)


def overlapping_email_commands(first, second, monkeypatch, *, pause_in="cancel"):
    """Run the second command while the first is held, letting PostgreSQL tell when it waits."""
    inside, release, known, reached = (threading.Event() for _ in range(4))
    backend = []
    original = getattr(email_confirmations, pause_in)

    def capture(connection, *_args):
        if threading.current_thread().name.startswith("email-second") and not known.is_set():
            backend.append(connection.connection.driver_connection.info.backend_pid)
            known.set()

    def pause_after_call(*args, **kwargs):
        answer = original(*args, **kwargs)
        if threading.current_thread().name.startswith("email-first"):
            inside.set()
            assert release.wait(15), "the first change was never released"
        if threading.current_thread().name.startswith("email-second"):
            reached.set()
        return answer

    monkeypatch.setattr(email_confirmations, pause_in, pause_after_call)
    engine = get_engine()
    event.listen(engine, "before_cursor_execute", capture)
    try:
        with ThreadPoolExecutor(max_workers=1, thread_name_prefix="email-first") as one, \
                ThreadPoolExecutor(max_workers=1, thread_name_prefix="email-second") as two:
            first_answer = one.submit(first)
            try:
                until(inside, first_answer, "the first change never reached its stand-in")
                second_answer = two.submit(second)
                until(known, second_answer, "the contender never opened its session")
                wait_for_contender(backend[0], second_answer, reached)
            finally:
                release.set()
            return first_answer.result(timeout=15), second_answer.result(timeout=15)
    finally:
        event.remove(engine, "before_cursor_execute", capture)


def request_two_email_changes(admin, mailbox, monkeypatch) -> tuple[str, str]:
    """Request two changes to one account at once and return the links in request order."""
    set_mail_server(admin)
    overlapping_email_commands(
        lambda: workflows_accounts.change_email(
            admin, EmailChange(email="first@example.com", current_password=PASSWORD), now=CLOCK_START),
        lambda: workflows_accounts.change_email(
            admin, EmailChange(email="second@example.com", current_password=PASSWORD), now=CLOCK_START + timedelta(minutes=1)),
        monkeypatch,
    )
    workflows_mail.send_messages(now=CLOCK_START + timedelta(minutes=1))
    first = confirm_token_in(mailbox.to("first@example.com")[0])
    second = confirm_token_in(mailbox.to("second@example.com")[0])
    return first, second


def confirm_one_address_at_once(build, admin, mailbox, monkeypatch) -> tuple[list[str], int]:
    """Race two accounts' links for one address, returning their answers and the second person's id."""
    set_mail_server(admin)
    sara = build.newcomer("tester", name="Sara", email=SARA_EMAIL, now=CLOCK_START)
    sara_id = sara.me.id
    change_email_and_send(admin, "wanted@example.com")
    change_email_and_send(proven(sara_id), "wanted@example.com")
    tokens = [confirm_token_in(message) for message in mailbox.to("wanted@example.com")]
    checked = threading.Barrier(2)
    original = email_confirmations.require_free_email

    def pause_after_check(*args, **kwargs):
        original(*args, **kwargs)
        checked.wait(timeout=10)

    monkeypatch.setattr(email_confirmations, "require_free_email", pause_after_check)

    def confirm(token):
        try:
            return commands_identity.confirm_email(token, now=CLOCK_START).email
        except DomainError as refused:
            return refused.code

    with ThreadPoolExecutor(max_workers=2) as executor:
        answers = list(executor.map(confirm, tokens))
    return answers, sara_id


@contextmanager
def unrelated_confirmation_violation(monkeypatch) -> Iterator[None]:
    """Make the confirmation's flush report a unique violation from a different constraint."""
    original = email_confirmations.require_free_email

    class DuplicateConfirmation(UniqueViolation):
        """An unrelated constraint failure reported by the driver during the confirmation flush."""

        @property
        def diag(self):
            """Name the constraint that caused the injected write failure."""
            return SimpleNamespace(constraint_name="uq_email_confirmations_token_hash")

    def duplicate_confirmation(session, email, *, except_account):
        original(session, email, except_account=except_account)

        def fail_flush():
            raise IntegrityError(None, None, DuplicateConfirmation())

        patch.setattr(session, "flush", fail_flush)

    with monkeypatch.context() as patch:
        patch.setattr(email_confirmations, "require_free_email", duplicate_confirmation)
        yield
