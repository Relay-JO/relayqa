"""No test reaches a mail server: the tests' mailbox is every test's sender."""
from app.identity import mail
from tests.mailbox import Mailbox


def test_no_test_reaches_a_mail_server():
    # Mutation: drop `autouse=True` from the `mailbox` fixture; the real sender stays, and this test goes red by name.
    assert isinstance(mail.current_sender(), Mailbox)
