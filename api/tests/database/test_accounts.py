"""What the database stores for setup codes, accounts and sessions."""
import hashlib
from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.infrastructure import config
from app.infrastructure.catalog import STALE_DAYS
from app.identity import commands as commands_identity
from tests.account_confirmations import (CLOCK_START, change_email_and_send, confirm_one_address_at_once,
                                         confirm_token_in, request_two_email_changes, unrelated_confirmation_violation)
from tests.account_snapshot import accounts_admin, accounts_admin_snapshot, database_template
from tests.build import PASSWORD, Build, set_mail_server
from tests.commands.conftest import proved, refused


def test_setup_code_is_made_at_start_and_only_its_hash_is_stored(raw_db, capsys):
    commands_identity.make_setup_code()
    code = config.setup_code_file().read_text(encoding="utf-8").strip()
    typed = code.replace("-", "")
    assert len(typed) == 20 and code in capsys.readouterr().out  # printed in the server console
    stored = raw_db.execute(text("SELECT code_hash FROM setup_codes")).scalars().all()
    assert stored == [hashlib.sha256(typed.encode()).hexdigest()]


def test_setup_code_is_deleted_once_the_admin_exists(raw_db):
    Build("alpha").admin()
    assert not config.setup_code_file().exists()
    assert raw_db.execute(text("SELECT count(*) FROM setup_codes")).scalar_one() == 0
    commands_identity.make_setup_code()  # a later server start
    assert not config.setup_code_file().exists()
    raw_db.rollback()
    assert raw_db.execute(text("SELECT count(*) FROM setup_codes")).scalar_one() == 0


# Mutation: in accounts.setup_code, leave the row once an account exists; the row stays after startup.
def test_a_start_after_the_admin_deletes_a_code_left_behind(raw_db):
    Build("alpha").admin()
    # This is the leftover from an earlier setup. Normal first run deletes it in the same transaction.
    raw_db.execute(text("INSERT INTO setup_codes (code_hash, created_at) VALUES (:hash, :now)"),
                   {"hash": "0" * 64, "now": CLOCK_START})
    raw_db.commit()
    commands_identity.make_setup_code()
    assert raw_db.execute(text("SELECT count(*) FROM setup_codes")).scalar_one() == 0


def test_password_is_stored_hashed(build, raw_db):
    build.admin()
    build.newcomer("tester")
    hashes = raw_db.execute(text("SELECT password_hash FROM accounts ORDER BY id")).scalars().all()
    assert len(hashes) == 2
    assert hashes[0].startswith("scrypt$n=16384,r=8,p=1$")  # the stored form names its parameters
    assert PASSWORD not in hashes[0] and hashlib.sha256(PASSWORD.encode()).hexdigest() not in hashes[0]
    everything = raw_db.execute(text("SELECT string_agg(a::text, ' ') FROM accounts a")).scalar_one()
    assert PASSWORD not in everything
    # Two accounts with one password have distinct salts.
    assert len(set(hashes)) == 2


def test_the_session_is_stored_as_a_hash(raw_db):
    build = Build("alpha")
    build.admin()
    token = build.sign_in("root@example.com", PASSWORD, now=CLOCK_START).token
    stored = hashlib.sha256(token.encode()).hexdigest()
    assert raw_db.execute(text("SELECT id FROM sessions WHERE created_at = :opened"), {"opened": CLOCK_START}).scalars().all() == [
        stored]
    # A copy of the database, such as a backup, cannot open a session.
    assert refused(proved, stored, now=CLOCK_START).code == "SIGN_IN_REQUIRED"
    assert proved(token, now=CLOCK_START).session_id == stored


def test_sign_out_keeps_the_ended_session_row(raw_db):
    build = Build("alpha")
    build.admin()
    opened = build.sign_in("root@example.com", PASSWORD, now=CLOCK_START)
    proof = proved(opened.token, now=CLOCK_START)
    commands_identity.sign_out(proof, now=CLOCK_START)
    ended = raw_db.execute(text("SELECT ended_at FROM sessions WHERE id = :id"),
                           {"id": proof.session_id}).scalar_one()
    assert ended == CLOCK_START


def test_a_use_renews_the_session_at_most_once_a_minute(raw_db):
    build = Build("alpha")
    build.admin()
    token = build.sign_in("root@example.com", PASSWORD, now=CLOCK_START).token
    last_used = text("SELECT last_used_at, expires_at FROM sessions WHERE created_at = :opened").bindparams(opened=CLOCK_START)
    proved(token, now=CLOCK_START + timedelta(seconds=59))
    assert raw_db.execute(last_used).one() == (CLOCK_START, CLOCK_START + timedelta(days=30))
    raw_db.rollback()
    renewed = CLOCK_START + timedelta(seconds=60)
    proved(token, now=renewed)
    assert raw_db.execute(last_used).one() == (renewed, renewed + timedelta(days=30))


def test_the_column_and_the_catalog_agree(raw_db):
    # The migration's server default and catalog.STALE_DAYS name one number; a change to one alone fails here.
    default = raw_db.execute(text(
        "SELECT column_default FROM information_schema.columns WHERE table_name = 'accounts' AND column_name = "
        "'stall_days'")).scalar_one()
    assert int(default.split("::")[0].strip("'")) == STALE_DAYS


def test_two_email_changes_store_one_cancelled_and_one_confirmed_link(accounts_admin, mailbox, monkeypatch, raw_db):
    _, second = request_two_email_changes(accounts_admin, mailbox, monkeypatch)
    commands_identity.confirm_email(second, now=CLOCK_START + timedelta(minutes=2))
    stored = raw_db.execute(text(
        "SELECT cancelled_at IS NOT NULL, confirmed_at IS NOT NULL FROM email_confirmations ORDER BY id")).all()
    assert stored == [(True, False), (False, True)]


def test_a_race_for_one_email_stores_one_confirmed_link(build, accounts_admin, mailbox, monkeypatch, raw_db):
    confirm_one_address_at_once(build, accounts_admin, mailbox, monkeypatch)
    stored = raw_db.execute(text(
        "SELECT confirmed_at IS NOT NULL FROM email_confirmations ORDER BY confirmed_at NULLS LAST")).scalars().all()
    assert stored == [True, False]


def test_an_unrelated_violation_leaves_the_confirmation_waiting(accounts_admin, mailbox, monkeypatch, raw_db):
    set_mail_server(accounts_admin)
    change_email_and_send(accounts_admin, "wanted@example.com")
    token = confirm_token_in(mailbox.to("wanted@example.com")[0])
    with unrelated_confirmation_violation(monkeypatch), pytest.raises(IntegrityError):
        commands_identity.confirm_email(token, now=CLOCK_START)
    stored = raw_db.execute(text("SELECT confirmed_at FROM email_confirmations")).scalars().all()
    assert stored == [None]
