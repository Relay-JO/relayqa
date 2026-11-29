"""The messages' words and head drawn from values, and a password the mail server's login cannot write."""
import pytest

from app.identity import mail
from app.infrastructure import message_body
from app.infrastructure.message_body import Body, account_message


def test_a_password_smtp_cannot_write_is_a_failed_send_with_its_reason(monkeypatch):
    class AsciiLogin:
        """Stand in for smtplib.SMTP, which writes a login in ASCII."""

        def __init__(self, *_args, **_kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def login(self, _user, password):
            password.encode("ascii")

    monkeypatch.setattr(mail.smtplib, "SMTP", AsciiLogin)
    values = mail.ServerValues("smtp.example.com", 25, "none", "qa", "كلمة", "qa@example.com", "https://qa.example.com")
    with pytest.raises(mail.MailError, match="UnicodeEncodeError"):
        mail.SmtpSender().send(values, mail.envelope(values, "a@example.com", "s", "<p>x</p>", "x"))


def test_a_messages_head_draws_the_first_part_plain_and_the_second_in_the_accent():
    # the two parts are web/src/lib/product.json's, so the head keeps its two tones for a name of one word
    drawn = account_message("en", "Sara", Body(title="T", paragraphs=["p"]), "why", "https://qa.example.com")
    assert f'>Relay<span style="color:{message_body.GREEN_LIGHT}">QA</span></span>' in drawn.html
    assert drawn.plain.startswith("RelayQA")


def test_a_messages_head_puts_the_tool_at_the_start_and_the_reader_at_the_end():
    body = Body(title="T", paragraphs=["p"])
    arabic = account_message("ar", "Sara", body, "why", "https://qa.example.com").html
    english = account_message("en", "Sara", body, "why", "https://qa.example.com").html
    assert arabic.index('align="right"') < arabic.index('align="left"')
    assert english.index('align="left"') < english.index('align="right"')


def test_a_name_in_a_message_is_escaped_and_the_arabic_message_reads_right_to_left():
    drawn = account_message("ar", "<b>Sara</b>", Body(title="<i>T</i>", paragraphs=["a & b"], button="Open",
                                                      link="https://qa.example.com/x?a=1&b=2"),
                            "why", "https://qa.example.com")
    assert "<b>Sara" not in drawn.html and "&lt;b&gt;Sara" in drawn.html and "<i>T" not in drawn.html
    assert 'dir="rtl"' in drawn.html and 'href="https://qa.example.com/x?a=1&amp;b=2"' in drawn.html
    assert "Open: https://qa.example.com/x?a=1&b=2" in drawn.plain and "qa.example.com" in drawn.plain.split("--")[1]
