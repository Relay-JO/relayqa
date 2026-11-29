"""What REST adds to the messages: the health route counts the messages that wait and the ones that failed."""
from datetime import timedelta

from app.admin import commands as commands_admin
from app.workflows import mail as workflows_mail
from app.infrastructure.db import utcnow
from app.admin.shapes import EmailOnIn
from app.identity.shapes import MailServerIn


def test_the_health_check_counts_the_waiting_and_the_failed_messages(build, client, mailbox):
    admin = build.admin()
    commands_admin.save_mail_server(admin, MailServerIn(tool_address="https://qa.example.com", host="smtp.example.com",
                                                        port=587, security="starttls", user_name="qa",
                                                        password="secret", sender="qa@example.com"))
    commands_admin.set_email_on(admin, EmailOnIn(on=True))
    start = utcnow()
    build.invite("first@example.com", "tester", now=start)
    assert client.get("/api/health").json()["messages"] == {"waiting": 1, "failed": 0}
    mailbox.failure = "SMTPServerDisconnected"
    for at in (start, start + timedelta(minutes=1), start + timedelta(minutes=6)):
        workflows_mail.send_messages(now=at)
    build.invite("second@example.com", "tester", now=start + timedelta(hours=1))
    assert client.get("/api/health").json()["messages"] == {"waiting": 1, "failed": 1}
