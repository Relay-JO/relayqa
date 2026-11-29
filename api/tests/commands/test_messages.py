"""The mail server, the queue and its job, and the notifications by email: called in-process, with the tests' mailbox as the sender.

What the words of a message are drawn from alone is in `tests/pure/test_messages.py`; the health route's count in
`tests/entries/rest/test_messages.py`.
"""
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.identity.messages import MESSAGE_LEASE_MINUTES
from app.identity import commands as commands_identity
from app.admin import commands as commands_admin
from app.projects.world import in_project
from app.infrastructure.sessions import outside_projects
from app.workflows import mail as workflows_mail
from app.workflows import members as workflows_members
from app.infrastructure.i18n import bell_word
from app.identity.models import Account, Message
from app.identity.shapes import EmailOffOut, MailServerIn, NotifyEveryIn
from app.admin.shapes import EmailOnIn, SuspendIn
from app.infrastructure.shapes import NotificationsRead
from app.identity import mail, messages
from app.infrastructure.message_body import Drawn
from tests.build import person_id, proven, set_mail_server
from tests.commands.conftest import logged_details, read_bell, refused, twice_at_once
from app.views import bell as bell_engine
from app.workflows import bell as workflows_bell
from app.workflows import accounts as workflows_accounts

CLOCK_START = datetime(2026, 11, 6, 9, 0, tzinfo=timezone.utc)
ADMIN_EMAIL = "root@example.com"
DRAWN = Drawn("<p>x</p>", "x")


@pytest.fixture
def admin(build):
    """Return the tool's admin, proven: the tool's first run, made by `build`."""
    return build.admin()


def server(**over) -> MailServerIn:
    """Return the form of a mail server, with what the test changes."""
    return MailServerIn(**{"tool_address": "https://qa.example.com", "host": "smtp.example.com", "port": 587,
                           "security": "starttls", "user_name": "qa", "password": "secret",
                           "sender": "qa@example.com", **over})


def draft(address: str = "reader@example.com", person: int | None = None) -> messages.Draft:
    """Return a draft to this address."""
    return messages.Draft("test", address, "Subject", DRAWN, person_id=person)


def queue(*drafts: messages.Draft, now: datetime = CLOCK_START) -> int:
    """Queue the drafts in a transaction of their own, and return how many were added.

    No command queues a message alone: the queue's own write is called here, as the job that composes them calls it.
    """
    with outside_projects() as session:
        return messages.queue(session, mail.server(session), list(drafts), now)


def rows() -> list[Message]:
    """Return every row of the queue, oldest first."""
    with outside_projects() as session:
        found = session.scalars(select(Message).order_by(Message.id)).all()
        session.expunge_all()
        return found


def test_the_admin_saves_the_mail_server_and_no_answer_carries_its_password(admin):
    answer = commands_admin.save_mail_server(admin, server(), now=CLOCK_START)
    assert (answer.email.state, answer.email.has_password) == ("off", True)
    assert (answer.email.host, answer.email.port) == ("smtp.example.com", 587)
    assert "secret" not in answer.model_dump_json()
    assert "secret" not in commands_admin.tool_settings(admin).model_dump_json()
    assert logged_details(admin, "mail_server_saved") == ["smtp.example.com:587 starttls from qa@example.com"]


@pytest.mark.parametrize("typed", [None, "new"])
def test_a_server_with_no_user_name_keeps_no_password(admin, typed):
    commands_admin.save_mail_server(admin, server())
    answer = commands_admin.save_mail_server(admin, server(user_name=" ", password=typed))
    assert answer.email.has_password is False
    with outside_projects() as session:
        assert mail.server(session).password == ""


def test_the_settings_carry_the_tries_a_message_has(admin, monkeypatch):
    monkeypatch.setattr(commands_admin, "MESSAGE_TRIES", 5)
    assert commands_admin.tool_settings(admin).email.tries == 5


def test_a_password_left_out_keeps_the_saved_one(admin):
    commands_admin.save_mail_server(admin, server())
    commands_admin.save_mail_server(admin, server(password=None, host="other.example.com"))
    with outside_projects() as session:
        found = mail.server(session)
        assert (found.host, found.password) == ("other.example.com", "secret")


@pytest.mark.parametrize("address", ["qa.example.com", "https://", "http://a b", "http://[", "ftp://qa.example.com"])
def test_a_tool_address_without_its_scheme_and_host_is_refused(admin, address):
    assert refused(commands_admin.save_mail_server, admin, server(tool_address=address)).code == "TOOL_ADDRESS_INVALID"


@pytest.mark.parametrize("typed,saved", [("https://qa.example.com/", "https://qa.example.com"), ("http://qa", "http://qa"),
                                         ("http://qa:8765/tool", "http://qa:8765/tool"),
                                         ("http://[::1]:8765", "http://[::1]:8765")])
def test_a_tool_address_is_saved_without_its_last_slash_and_draws_a_message(admin, typed, saved):
    assert commands_admin.save_mail_server(admin, server(tool_address=typed)).email.tool_address == saved
    assert commands_admin.send_test_message(admin).email.last_test.failure is None


def test_email_turns_on_only_after_a_saved_server(admin):
    assert refused(commands_admin.set_email_on, admin, EmailOnIn(on=True)).code == "MAIL_SERVER_NOT_SET"
    commands_admin.save_mail_server(admin, server())
    assert commands_admin.set_email_on(admin, EmailOnIn(on=True)).email.state == "on"


def test_the_test_message_reaches_the_admins_own_address(admin, mailbox):
    set_mail_server(admin, on=False)
    answer = commands_admin.send_test_message(admin, now=CLOCK_START)
    [sent] = mailbox.to(ADMIN_EMAIL)
    assert sent["Subject"] == "A test message from RelayQA"
    assert sent["From"].startswith("RelayQA <")
    assert {part.get_content_type() for part in sent.iter_parts()} == {"text/plain", "text/html"}
    assert sent["Date"] and sent["Message-ID"].endswith("@example.com>")
    assert answer.email.last_test.failure is None and answer.email.last_test.to == ADMIN_EMAIL


def test_the_arabic_test_message_names_no_encryption_in_brackets(admin, mailbox):
    set_mail_server(admin)
    commands_admin.save_mail_server(admin, server(security="none"))
    commands_admin.send_test_message(proven(admin.person_id, lang="ar"))
    [sent] = mailbox.to(ADMIN_EMAIL)
    assert "smtp.example.com:587 (بلا تشفير)،" in sent.get_body(("plain",)).get_content()


def test_a_failed_test_message_shows_its_reason(admin, mailbox):
    set_mail_server(admin)
    mailbox.failure = "SMTPAuthenticationError: 535"
    assert commands_admin.send_test_message(admin).email.last_test.failure == "SMTPAuthenticationError: 535"


@pytest.mark.parametrize("change", [
    {"host": "other.example.com"}, {"port": 2525}, {"security": "none"}, {"user_name": "other"}, {"password": "new"},
    {"sender": "other@example.com"},
])
def test_a_changed_server_drops_the_last_test_of_the_old_one(admin, mailbox, change):
    set_mail_server(admin)
    commands_admin.send_test_message(admin)
    assert commands_admin.save_mail_server(admin, server(**change)).email.last_test is None


def test_a_test_on_its_way_while_the_server_changes_leaves_no_line(admin, mailbox, monkeypatch):
    set_mail_server(admin)
    monkeypatch.setattr(mail, "deliver", lambda *_: commands_admin.save_mail_server(admin, server(host="other.example.com")))
    assert commands_admin.send_test_message(admin).email.last_test is None


def _failed_message(mailbox) -> None:
    """Fail one queued message three times, so it stands in "Tool settings"."""
    queue(draft())
    mailbox.failure = "SMTPServerDisconnected: gone"
    for at in (CLOCK_START, CLOCK_START + timedelta(minutes=1), CLOCK_START + timedelta(minutes=6)):
        workflows_mail.send_messages(now=at)


@pytest.mark.parametrize("change", [{"host": "other.example.com"}, {"port": 2525}, {"password": "new"}])
def test_a_changed_server_removes_the_failed_messages_of_the_old_one(admin, mailbox, change):
    set_mail_server(admin)
    _failed_message(mailbox)
    settings = commands_admin.save_mail_server(admin, server(**change), now=CLOCK_START + timedelta(minutes=7)).email
    assert (settings.failed, settings.failed_reason) == (0, None)
    assert rows() == []


def test_a_changed_server_keeps_the_messages_that_wait(admin, mailbox):
    set_mail_server(admin)
    queue(draft())
    commands_admin.save_mail_server(admin, server(host="other.example.com"))
    assert len(rows()) == 1


def test_a_scan_on_its_way_while_the_server_changes_counts_no_failure(admin, mailbox, monkeypatch):
    set_mail_server(admin)
    queue(draft())
    mailbox.failure = "SMTPServerDisconnected: gone"
    for at in (CLOCK_START, CLOCK_START + timedelta(minutes=1)):
        workflows_mail.send_messages(now=at)
    last_try = CLOCK_START + timedelta(minutes=6)
    deliver = mail.deliver

    def save_then_deliver(found, message):
        commands_admin.save_mail_server(admin, server(host="other.example.com"), now=last_try)
        deliver(found, message)
    with monkeypatch.context() as during:
        during.setattr(mail, "deliver", save_then_deliver)
        workflows_mail.send_messages(now=last_try)
    assert commands_admin.tool_settings(admin, now=last_try).email.failed == 0
    assert rows()[0].attempts == 2
    mailbox.failure = None
    assert workflows_mail.send_messages(now=last_try + timedelta(minutes=MESSAGE_LEASE_MINUTES + 1)) == 1


def test_a_save_that_changes_how_nothing_is_sent_keeps_the_failed_messages(admin, mailbox):
    set_mail_server(admin)
    _failed_message(mailbox)
    kept = commands_admin.save_mail_server(admin, server(password=None, tool_address="https://new.example.com"),
                                           now=CLOCK_START + timedelta(minutes=7))
    assert kept.email.failed == 1


def test_a_save_that_changes_how_nothing_is_sent_keeps_the_last_test(admin, mailbox):
    set_mail_server(admin)
    commands_admin.send_test_message(admin)
    unchanged = commands_admin.save_mail_server(admin, server(password=None, tool_address="https://new.example.com"))
    assert unchanged.email.last_test.to == ADMIN_EMAIL


def test_a_queued_message_is_sent_by_the_job_and_deleted(admin, mailbox):
    set_mail_server(admin)
    assert queue(draft()) == 1
    assert workflows_mail.send_messages(now=CLOCK_START) == 1
    assert len(mailbox.to("reader@example.com")) == 1
    assert rows() == []


def _suspended_person(build, admin, key: str = "sara") -> int:
    """Add a person with an account and let the admin suspend it; return their id."""
    build.person(key)
    build.account(key)
    commands_admin.suspend_account(admin, person_id(key), SuspendIn(), now=CLOCK_START)
    return person_id(key)


def test_many_messages_are_queued_in_one_insert(build, admin, count_queries):
    set_mail_server(admin)
    suspended = _suspended_person(build, admin)
    counts = []
    for size in (3, 20):
        drafts = [draft(f"reader{i}@example.com") for i in range(size - 1)] + [draft(person=suspended)]
        with count_queries(None) as statements:
            assert queue(*drafts) == size - 1
        counts.append(len([s for s in statements if not s.startswith(("BEGIN", "SET"))]))
    assert counts == [3, 3]
    assert len(rows()) == 2 + 19


def test_a_scan_counts_its_failures_in_the_same_statements_however_many(admin, mailbox, count_queries):
    set_mail_server(admin)
    mailbox.failure = "SMTPServerDisconnected"
    counts = []
    for size in (3, 20):
        # the messages of the first scan wait for their next try: the second scan claims the new ones alone
        queue(*[draft(f"reader{size}-{i}@example.com") for i in range(size)])
        with count_queries(None) as statements:
            workflows_mail.send_messages(now=CLOCK_START)
        counts.append(len(statements))
    assert counts[0] == counts[1]


def test_a_broken_message_fails_alone_and_the_others_are_sent_once(admin, mailbox):
    set_mail_server(admin)
    queue(draft("first@example.com"), draft("second@example.com"), draft("third@example.com"))
    mailbox.broken_for = "second@example.com"
    assert workflows_mail.send_messages(now=CLOCK_START) == 2
    [broken] = rows()
    assert (broken.to_address, broken.attempts, broken.last_error) == ("second@example.com", 1, "ValueError: header")
    assert workflows_mail.send_messages(now=CLOCK_START + timedelta(minutes=11)) == 0
    assert [m["To"] for m in mailbox.sent] == ["first@example.com", "third@example.com"]
    assert rows()[0].attempts == 2


def test_a_message_is_tried_three_times_then_kept_as_failed(admin, mailbox):
    set_mail_server(admin)
    queue(draft())
    mailbox.failure = "SMTPServerDisconnected: gone"
    for at in (CLOCK_START, CLOCK_START + timedelta(minutes=1), CLOCK_START + timedelta(minutes=6)):
        workflows_mail.send_messages(now=at)
    [failed] = rows()
    assert failed.failed_at is not None and failed.attempts == 3 and failed.html == "" and failed.plain == ""
    settings = commands_admin.tool_settings(admin, now=CLOCK_START + timedelta(minutes=7)).email
    assert (settings.failed, settings.failed_reason) == (1, "SMTPServerDisconnected: gone")
    assert commands_identity.delete_old_failures(now=CLOCK_START + timedelta(days=7, minutes=5)) == 0
    assert commands_identity.delete_old_failures(now=CLOCK_START + timedelta(days=7, minutes=7)) == 1
    assert rows() == []


def test_a_message_waits_for_its_next_try(admin, mailbox):
    set_mail_server(admin)
    queue(draft())
    mailbox.failure = "SMTPServerDisconnected"
    workflows_mail.send_messages(now=CLOCK_START)
    workflows_mail.send_messages(now=CLOCK_START + timedelta(seconds=30))
    assert rows()[0].attempts == 1


def test_nothing_is_queued_while_email_is_off(admin):
    set_mail_server(admin, on=False)
    assert queue(draft()) == 0
    assert rows() == []
    commands_admin.set_email_on(admin, EmailOnIn(on=True))
    assert queue(draft()) == 1


def test_a_switch_already_there_records_nothing_and_keeps_the_last_count(admin):
    set_mail_server(admin)
    queue(draft(), draft())
    commands_admin.set_email_on(admin, EmailOnIn(on=True))
    commands_admin.set_email_on(admin, EmailOnIn(on=False), now=CLOCK_START)
    settings = commands_admin.set_email_on(admin, EmailOnIn(on=False), now=CLOCK_START + timedelta(hours=1)).email
    assert (settings.removed, settings.turned_off_at) == (2, CLOCK_START)
    assert (len(logged_details(admin, "email_turned_on")), len(logged_details(admin, "email_turned_off"))) == (1, 1)


def test_turning_email_off_removes_the_waiting_messages_and_counts_them(admin, mailbox):
    set_mail_server(admin)
    queue(*[draft() for _ in range(4)])
    settings = commands_admin.set_email_on(admin, EmailOnIn(on=False), now=CLOCK_START).email
    assert rows() == []
    assert (settings.removed, settings.turned_off_at) == (4, CLOCK_START)
    commands_admin.set_email_on(admin, EmailOnIn(on=True))
    assert workflows_mail.send_messages() == 0
    assert mailbox.sent == []


def test_a_suspended_account_is_queued_no_message(build, admin):
    set_mail_server(admin)
    build.person("omar")
    build.account("omar")
    assert queue(draft(person=_suspended_person(build, admin))) == 0
    assert queue(draft(person=person_id("omar"))) == 1


# Mutation: drop `skip_locked=True`; the second run waits on the first's rows, and the test times out.
def test_two_scans_at_once_send_a_message_once(admin, mailbox, monkeypatch):
    set_mail_server(admin)
    queue(draft(), now=CLOCK_START)

    def hold(pause):
        claim = messages.claim

        def held(session, now):
            found = claim(session, now)
            pause()
            return found

        monkeypatch.setattr(messages, "claim", held)

    results = twice_at_once(lambda: workflows_mail.send_messages(now=CLOCK_START), hold, 0)
    assert sorted(results) == [0, 1]
    assert len(mailbox.sent) == 1


# ── the notifications by email ──


def _bell_ready(build, admin) -> None:
    """Turn email on a day before CLOCK_START, and make Lina a member of the project with an account, at every 15 minutes.

    The owner has no account: no message is made for them, whatever the acts of the tests tell the owner.
    """
    set_mail_server(admin, now=CLOCK_START - timedelta(days=1))
    build.person("lina", "tester")
    build.account("lina")


def _line(build, clock, kind: str, at: datetime, *, reader: str = "lina", code: str | None = None) -> str:
    """Write one line of this kind to the reader at this moment, by the act that writes it; return the ticket's code.

    A comment or a close of the owner's on the reader's ticket, or a pause by the developer who started it, tells the
    reader; a comment of the owner's naming the reader on the owner's own ticket mentions them. `code` names a ticket
    the line is about; none opens a new one.
    """
    with clock(at=at):
        if kind == "mentioned":
            code = code or build.ticket(who="owner")
            build.act(code, "comment", who="owner", body="x", mention_ids=[person_id(reader)])
            return code
        code = code or build.ticket(who=reader)
        if kind == "ticket_comment":
            build.act(code, "comment", who="owner", body="x")
        elif kind == "ticket_closed":
            build.act(code, "close", who="owner", close_reason="fixed")
        elif kind == "ticket_paused":
            build.act(code, "start_fix", who="dev")
            build.act(code, "pause", who="dev", body="x", reached="1")
    return code


def _line_id(code: str, reader: str = "lina") -> int:
    """Return the id of the reader's line about the ticket: one line of the ticket, as the bell shows it."""
    (line,) = [line for line in read_bell(reader).notifications if line.facts and line.facts.code == code]
    return line.id


def _compose(at: datetime) -> int:
    """Run the job that queues the notifications messages at this time; return how many it queued."""
    return workflows_mail.compose_notification_messages(now=at)


def _read(*ids: int, at: datetime) -> None:
    """Read Lina's lines in the tool: the ones named, or every one."""
    workflows_bell.read_notifications(proven("lina"), NotificationsRead(ids=list(ids) or None), now=at)


def _emailed(mailbox, at: datetime, address: str = "lina@example.com") -> list[tuple[str, str, str]]:
    """Send the queue at this time; return the messages the address got, oldest first: subject, text, HTML."""
    workflows_mail.send_messages(now=at)
    return [(m["Subject"], m.get_body(("plain",)).get_content(), m.get_body(("html",)).get_content())
            for m in mailbox.to(address)]


def _waiting_notifications() -> int:
    """Return how many notifications messages wait in the queue."""
    return len([found for found in rows() if found.kind == "notifications"])


def _account(key: str = "lina") -> Account:
    """Return the account of a person, read in a transaction of its own."""
    with outside_projects() as session:
        found = session.scalar(select(Account).where(Account.person_id == person_id(key)))
        session.expunge(found)
        return found


def test_a_persons_unread_lines_come_in_one_message(build, clock, admin, mailbox):
    _bell_ready(build, admin)
    comment = _line(build, clock, "ticket_comment", CLOCK_START)
    closed = _line(build, clock, "ticket_closed", CLOCK_START + timedelta(minutes=1))
    paused = _line(build, clock, "ticket_paused", CLOCK_START + timedelta(minutes=2))
    assert _compose(CLOCK_START + timedelta(minutes=14)) == 0
    assert _compose(CLOCK_START + timedelta(minutes=15)) == 1
    [(subject, plain, html)] = _emailed(mailbox, CLOCK_START + timedelta(minutes=15))
    assert subject == "3 new notifications"
    assert mailbox.to("lina@example.com")[0]["List-Unsubscribe"].startswith("<https://qa.example.com/api/email-off/")
    for words in (f"ليث commented on {comment}", f"ليث closed {closed}", f"المبرمج paused {paused}"):
        assert words in plain
    assert "/email-off/" in html


def test_the_first_line_waits_the_interval_and_is_dropped_once_read(build, clock, admin):
    _bell_ready(build, admin)
    line = _line_id(_line(build, clock, "ticket_comment", CLOCK_START))
    _read(line, at=CLOCK_START + timedelta(minutes=5))
    assert _compose(CLOCK_START + timedelta(minutes=15)) == 0


def test_the_next_message_waits_for_the_interval(build, clock, admin, mailbox):
    _bell_ready(build, admin)
    one = _line(build, clock, "ticket_comment", CLOCK_START)
    assert _compose(CLOCK_START + timedelta(minutes=15)) == 1
    two = _line(build, clock, "ticket_closed", CLOCK_START + timedelta(minutes=16))
    assert _compose(CLOCK_START + timedelta(minutes=30)) == 0
    assert _compose(CLOCK_START + timedelta(minutes=31)) == 1
    first, second = _emailed(mailbox, CLOCK_START + timedelta(minutes=31))
    assert one in first[1] and two not in first[1]
    assert f"closed {two}" in second[1] and one not in second[1]


def test_a_line_read_in_the_tool_is_not_sent(build, clock, admin, mailbox):
    _bell_ready(build, admin)
    one = _line(build, clock, "ticket_comment", CLOCK_START)
    two = _line(build, clock, "ticket_closed", CLOCK_START)
    _read(_line_id(one), at=CLOCK_START)
    assert _compose(CLOCK_START + timedelta(minutes=15)) == 1
    [(_subject, plain, _html)] = _emailed(mailbox, CLOCK_START + timedelta(minutes=15))
    assert two in plain and one not in plain
    _line(build, clock, "ticket_comment", CLOCK_START + timedelta(minutes=20))
    _read(at=CLOCK_START + timedelta(minutes=21))
    assert _compose(CLOCK_START + timedelta(minutes=40)) == 0


def test_what_waits_comes_first(build, clock, admin, mailbox):
    _bell_ready(build, admin)
    _line(build, clock, "ticket_comment", CLOCK_START)
    _line(build, clock, "mentioned", CLOCK_START + timedelta(minutes=1))
    _compose(CLOCK_START + timedelta(minutes=15))
    [(_subject, _plain, html)] = _emailed(mailbox, CLOCK_START + timedelta(minutes=15))
    assert html.index("Waits for you") < html.index("mentioned you in") < html.index("For your information")
    assert html.index("For your information") < html.index("commented on")


def test_a_tickets_comments_join_in_one_line_counted_once(build, clock, admin, mailbox):
    _bell_ready(build, admin)
    code = _line(build, clock, "ticket_comment", CLOCK_START)
    for minute in (1, 2):
        _line(build, clock, "ticket_comment", CLOCK_START + timedelta(minutes=minute), code=code)
    _compose(CLOCK_START + timedelta(minutes=15))
    [(subject, plain, _html)] = _emailed(mailbox, CLOCK_START + timedelta(minutes=15))
    assert plain.count(f"3 comments on {code}") == 1 and "commented on" not in plain
    # Every count counts lines as the person sees them
    assert subject == "1 new notification"


def test_comments_on_either_side_of_the_readers_midnight_do_not_join(build, clock, admin, mailbox):
    _bell_ready(build, admin)
    build.profile("lina", name="lina", lang="en", stall_days=7, time_zone="Asia/Amman")
    # Amman is UTC+3 all year: 20:50 UTC is 23:50 there, 21:10 UTC is 00:10 the next day
    late = datetime(2026, 11, 5, 20, 50, tzinfo=timezone.utc)
    code = _line(build, clock, "ticket_comment", late)
    _line(build, clock, "ticket_comment", late + timedelta(minutes=20), code=code)
    _compose(late + timedelta(minutes=35))
    [(subject, plain, _html)] = _emailed(mailbox, late + timedelta(minutes=35))
    assert plain.count(f"commented on {code}") == 2 and "comments on" not in plain
    assert subject == "2 new notifications"


def test_an_invitation_line_is_not_emailed_again(build, clock, admin):
    _bell_ready(build, admin)
    build.project("beta", alone=True).invite("lina@example.com", "tester", now=CLOCK_START)
    assert _compose(CLOCK_START + timedelta(minutes=30)) == 0
    _line(build, clock, "ticket_comment", CLOCK_START)
    assert _compose(CLOCK_START + timedelta(minutes=30)) == 1


def test_off_sends_nothing_and_on_again_sends_no_old_line(build, clock, admin, mailbox):
    _bell_ready(build, admin)
    assert workflows_accounts.set_notify_every(proven("lina"), NotifyEveryIn(every=None), now=CLOCK_START).notify_every is None
    old = _line(build, clock, "ticket_comment", CLOCK_START + timedelta(minutes=1))
    assert _compose(CLOCK_START + timedelta(minutes=20)) == 0
    workflows_accounts.set_notify_every(proven("lina"), NotifyEveryIn(every=15), now=CLOCK_START + timedelta(minutes=21))
    assert _compose(CLOCK_START + timedelta(minutes=40)) == 0
    new = _line(build, clock, "ticket_closed", CLOCK_START + timedelta(minutes=41))
    assert _compose(CLOCK_START + timedelta(minutes=56)) == 1
    [(_subject, plain, _html)] = _emailed(mailbox, CLOCK_START + timedelta(minutes=56))
    assert new in plain and old not in plain


def test_an_interval_the_list_does_not_offer_is_refused(build, admin):
    _bell_ready(build, admin)
    assert refused(workflows_accounts.set_notify_every, proven("lina"), NotifyEveryIn(every=45)).code == "NOTIFY_EVERY_UNKNOWN"
    assert workflows_accounts.set_notify_every(proven("lina"), NotifyEveryIn(every=360)).notify_every == 360


def test_a_suspended_account_and_a_removed_member_get_no_message(build, clock, admin):
    _bell_ready(build, admin)
    build.person("omar", "tester")
    build.account("omar")
    _line(build, clock, "ticket_comment", CLOCK_START, reader="lina")
    _line(build, clock, "ticket_comment", CLOCK_START, reader="omar")
    commands_admin.suspend_account(admin, person_id("lina"), SuspendIn(), now=CLOCK_START)
    with in_project(build.slug, proven("owner")) as ctx:
        workflows_members.remove_member(ctx, person_id("omar"), now=CLOCK_START + timedelta(minutes=1))
    assert _compose(CLOCK_START + timedelta(minutes=30)) == 0


def test_lines_before_email_was_turned_on_are_not_sent(build, clock, admin):
    _bell_ready(build, admin)
    commands_admin.set_email_on(admin, EmailOnIn(on=False), now=CLOCK_START)
    _line(build, clock, "ticket_comment", CLOCK_START + timedelta(minutes=1))
    commands_admin.set_email_on(admin, EmailOnIn(on=True), now=CLOCK_START + timedelta(minutes=2))
    assert _compose(CLOCK_START + timedelta(minutes=30)) == 0


# Mutation: `greatest(last, since)` read as `coalesce(last, since)`; the line of the time email was off comes.
def test_lines_while_email_was_off_are_not_sent_after_an_earlier_message(build, clock, admin, mailbox):
    _bell_ready(build, admin)
    _line(build, clock, "ticket_comment", CLOCK_START)
    assert _compose(CLOCK_START + timedelta(minutes=15)) == 1
    _emailed(mailbox, CLOCK_START + timedelta(minutes=15))
    commands_admin.set_email_on(admin, EmailOnIn(on=False), now=CLOCK_START + timedelta(minutes=20))
    _line(build, clock, "ticket_closed", CLOCK_START + timedelta(minutes=21))
    commands_admin.set_email_on(admin, EmailOnIn(on=True), now=CLOCK_START + timedelta(minutes=22))
    assert _compose(CLOCK_START + timedelta(minutes=60)) == 0
    _line(build, clock, "ticket_paused", CLOCK_START + timedelta(minutes=61))
    assert _compose(CLOCK_START + timedelta(minutes=76)) == 1


def test_a_line_read_before_a_failed_message_is_tried_again_is_dropped_from_it(build, clock, admin, mailbox):
    _bell_ready(build, admin)
    one = _line(build, clock, "ticket_comment", CLOCK_START)
    two = _line(build, clock, "ticket_closed", CLOCK_START)
    _compose(CLOCK_START + timedelta(minutes=15))
    mailbox.failure = "SMTPServerDisconnected"
    assert _emailed(mailbox, CLOCK_START + timedelta(minutes=15)) == []
    _read(_line_id(one), at=CLOCK_START + timedelta(minutes=15, seconds=30))
    mailbox.failure = None
    [(subject, plain, _html)] = _emailed(mailbox, CLOCK_START + timedelta(minutes=16))
    assert two in plain and one not in plain
    assert subject == "1 new notification"


def test_a_message_left_with_nothing_to_tell_is_removed_and_not_sent(build, clock, admin, mailbox):
    _bell_ready(build, admin)
    _line(build, clock, "ticket_comment", CLOCK_START)
    assert _compose(CLOCK_START + timedelta(minutes=15)) == 1
    _read(at=CLOCK_START + timedelta(minutes=15))
    assert _emailed(mailbox, CLOCK_START + timedelta(minutes=15)) == []
    assert _waiting_notifications() == 0


def test_a_member_removed_before_the_send_gets_none_of_the_projects_lines(build, clock, admin, mailbox):
    _bell_ready(build, admin)
    _line(build, clock, "ticket_comment", CLOCK_START)
    assert _compose(CLOCK_START + timedelta(minutes=15)) == 1
    with in_project(build.slug, proven("owner")) as ctx:
        workflows_members.remove_member(ctx, person_id("lina"), now=CLOCK_START + timedelta(minutes=15))
    assert _emailed(mailbox, CLOCK_START + timedelta(minutes=15)) == []
    assert _waiting_notifications() == 0


def test_notifications_turned_off_before_the_send_remove_the_message(build, clock, admin, mailbox):
    _bell_ready(build, admin)
    _line(build, clock, "ticket_comment", CLOCK_START)
    assert _compose(CLOCK_START + timedelta(minutes=15)) == 1
    commands_identity.turn_notifications_email(_account().email_off_token, False)
    assert _emailed(mailbox, CLOCK_START + timedelta(minutes=15)) == []
    assert _waiting_notifications() == 0


# Mutation: drop `skip_locked=True` from `due_accounts`; the second run waits on the first's accounts, then queues a
# second message, and the test fails on [1, 1].
def test_two_scans_at_once_queue_one_message(build, clock, admin, monkeypatch):
    _bell_ready(build, admin)
    _line(build, clock, "ticket_comment", CLOCK_START)

    def hold(pause):
        due = bell_engine.due_accounts

        def held(session, since, now):
            found = due(session, since, now)
            pause()
            return found

        monkeypatch.setattr(bell_engine, "due_accounts", held)

    results = twice_at_once(lambda: _compose(CLOCK_START + timedelta(minutes=15)), hold, 0)
    assert sorted(results) == [0, 1]
    assert _waiting_notifications() == 1


def test_lines_past_the_ones_read_are_counted_in_the_tool(build, clock, admin, mailbox, monkeypatch):
    _bell_ready(build, admin)
    monkeypatch.setattr(bell_engine, "LINES_READ", 2)
    first = _line(build, clock, "ticket_comment", CLOCK_START)
    _line(build, clock, "ticket_closed", CLOCK_START + timedelta(minutes=1))
    _line(build, clock, "ticket_paused", CLOCK_START + timedelta(minutes=2))
    _compose(CLOCK_START + timedelta(minutes=15))
    [(subject, plain, _html)] = _emailed(mailbox, CLOCK_START + timedelta(minutes=15))
    assert subject == "3 new notifications"
    assert "And 1 more in the tool" in plain and first not in plain


def test_a_scan_queues_at_most_its_share_and_the_next_scan_the_rest(build, clock, admin, monkeypatch):
    _bell_ready(build, admin)
    build.person("omar", "tester")
    build.account("omar")
    _line(build, clock, "ticket_comment", CLOCK_START, reader="lina")
    _line(build, clock, "ticket_comment", CLOCK_START, reader="omar")
    monkeypatch.setattr(bell_engine, "NOTIFICATION_MESSAGES_A_SCAN", 1)
    assert _compose(CLOCK_START + timedelta(minutes=15)) == 1
    assert _compose(CLOCK_START + timedelta(minutes=16)) == 1
    assert _compose(CLOCK_START + timedelta(minutes=17)) == 0


def test_the_turn_off_link_turns_them_off_and_on_with_no_sign_in(build, admin):
    _bell_ready(build, admin)
    token = _account().email_off_token
    assert commands_identity.turn_notifications_email(token, False) == EmailOffOut(email="lina@example.com", on=False)
    assert workflows_accounts.me(proven("lina")).notify_every is None
    assert commands_identity.turn_notifications_email(token, True).on is True
    assert workflows_accounts.me(proven("lina")).notify_every == 15
    assert refused(commands_identity.turn_notifications_email, "no-such-token", False).code == "EMAIL_OFF_LINK_INVALID"


def test_the_message_is_in_the_readers_language_and_zone(build, clock, admin, mailbox):
    _bell_ready(build, admin)
    build.profile("lina", name="lina", lang="ar", stall_days=7, time_zone="Asia/Tokyo")
    code = _line(build, clock, "ticket_closed", CLOCK_START)
    _compose(CLOCK_START + timedelta(minutes=15))
    [(subject, plain, _html)] = _emailed(mailbox, CLOCK_START + timedelta(minutes=15))
    assert subject == "تنبيه جديد واحد"
    # 09:00 UTC is 18:00 in Tokyo
    assert "18:00" in plain and "09:00" not in plain
    assert bell_word("bell.ticketClosed", "ar", code=code) in plain
