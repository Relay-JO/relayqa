"""The first run, sign-in, sessions and a person's account, through the commands."""
import re
import threading
from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.infrastructure import catalog, config
from app.identity import commands as commands_identity
from app.admin import commands as commands_admin
from app.projects import commands as commands_projects
from app.projects.world import in_project
from app.identity.proven import person_of_session
from app.infrastructure.sessions import outside_projects
from app.workflows import mail as workflows_mail
from app.identity.shapes import SignedIn
from app.infrastructure.errors import DomainError
from app.identity.shapes import BrowserZoneIn, EmailChange, FirstRunIn, NewPasswordIn, ProfileUpdate, SignIn
from app.admin.shapes import EmailOnIn, SuspendIn
from app.identity.shapes import PasswordChange, ResetRequestIn
from app.identity import accounts as engine_accounts
from app.infrastructure.credentials import token_hash
from tests.account_confirmations import (CLOCK_START, SARA_EMAIL, change_email_and_send, confirm_one_address_at_once,
                                         confirm_token_in, overlapping_email_commands, request_two_email_changes,
                                         unrelated_confirmation_violation)
from tests.account_snapshot import OMAR_EMAIL, accounts_admin, accounts_admin_snapshot, database_template
from tests.build import PASSWORD, Build, person_id, proven, set_mail_server
from tests.commands.conftest import logged_details, proved, refused, twice_at_once
from app.views import commands as commands_views
from app.workflows import members as workflows_members
from app.workflows import accounts as workflows_accounts

NEW_PASSWORD = "another password"


def _setup_code() -> str:
    """Read the setup code the command kept in the data folder."""
    return config.setup_code_file().read_text(encoding="utf-8").strip()


def _first_run(**fields) -> FirstRunIn:
    """Return the first-run input with the code of this test's tool."""
    return FirstRunIn(**{"setup_code": _setup_code(), "name": "Omar", "email": OMAR_EMAIL,
                         "password": PASSWORD, **fields})


def _profile(**fields) -> ProfileUpdate:
    """Return the profile input with Omar's defaults for the preferences the test does not change."""
    return ProfileUpdate(**{"name": "Omar", "lang": "en", "stall_days": catalog.STALE_DAYS,
                            "time_zone": None, **fields})


@pytest.fixture
def reset_account(accounts_admin):
    """Give Sara an account that can receive a reset link."""
    build = Build("alpha")
    build.person("sara", name="Sara")
    build.account("sara")
    return proven("sara")


@pytest.fixture
def lock_test_passwords(monkeypatch):
    """Use valid lower-cost scrypt hashes in tests that repeat sign-in to check the lock counter.

    The database test for password storage checks the product's default parameters and salts.
    """
    monkeypatch.setattr(engine_accounts, "SCRYPT_N", 2**10)


@pytest.fixture
def lock_test_admin(database, lock_test_passwords):
    """Build an admin whose password can be checked repeatedly in a lock test."""
    return Build("alpha").admin("Omar", OMAR_EMAIL)


def test_the_setup_code_is_issued_until_the_admin_exists(database):
    assert not config.setup_code_file().exists()
    commands_identity.make_setup_code()
    first = _setup_code()
    commands_identity.make_setup_code()
    assert _setup_code() == first  # a restart keeps the code
    workflows_accounts.create_admin(_first_run(), "en")
    commands_identity.make_setup_code()
    assert not config.setup_code_file().exists()


def test_the_first_run_state_follows_the_database(accounts_admin):
    assert commands_identity.first_run_state().state == "done"


def test_a_tool_that_holds_a_project_and_no_account_creates_the_admin(build):
    # The claim of a migrated owner went with the version-1 import. Mutation: first_run_state answers
    # "claim_owner" again when a project exists; this test fails by name.
    assert commands_identity.first_run_state().state == "create_admin"
    admin = build.admin()
    assert workflows_accounts.me(admin).is_admin


def test_a_fresh_database_creates_the_admin(database):
    # A fresh database holds no people at all (the baseline): the first run creates the first one.
    assert commands_identity.first_run_state().state == "create_admin"
    commands_identity.make_setup_code()
    created = workflows_accounts.create_admin(_first_run(), "ar", now=CLOCK_START)
    assert (created.me.name, created.me.lang, created.me.is_admin) == ("Omar", "ar", True)


@pytest.mark.parametrize("with_project", [False, True], ids=["empty", "with-project"])
@pytest.mark.parametrize("wrong_code", ["unrelated", "last-letter"])
def test_first_run_refuses_without_the_setup_code(database, with_project, wrong_code):
    if with_project:
        Build("alpha").project("alpha", alone=True)
    commands_identity.make_setup_code()
    code = _setup_code()
    other_letter = "A" if code[-1] != "A" else "B"
    wrong = {"unrelated": "AAAA-BBBB-CCCC-DDDD-EEEE", "last-letter": code[:-1] + other_letter}[wrong_code]
    failure = refused(workflows_accounts.create_admin, _first_run(setup_code=wrong), "en", now=CLOCK_START)
    assert (failure.status, failure.code) == (403, "SETUP_CODE_INVALID")
    assert commands_identity.first_run_state().state == "create_admin"
    # The same form succeeds with the right code, even when typed without dashes and in lower case.
    typed = code.replace("-", "").lower()
    assert workflows_accounts.create_admin(_first_run(setup_code=typed), "en", now=CLOCK_START).me.is_admin


def test_a_start_before_the_admin_exists_keeps_its_code(database):
    # The twin of the startup cleanup: without an account, a later start keeps the code already printed.
    commands_identity.make_setup_code()
    first = _setup_code()
    commands_identity.make_setup_code()
    assert _setup_code() == first
    assert workflows_accounts.create_admin(_first_run(setup_code=first), "en").me.is_admin


def test_two_first_runs_at_once_make_one_admin(database, monkeypatch):
    # Both calls have the right code; the second waits at FIRST_RUN_LOCK before reading the first-run state.
    commands_identity.make_setup_code()
    data = _first_run()
    read = engine_accounts.first_run_state

    def hold(pause):
        def paused(session):
            state = read(session)
            pause()
            return state

        monkeypatch.setattr(engine_accounts, "first_run_state", paused)

    # Each contender needs a distinct email so the unique constraint cannot substitute for the first-run lock.
    def distinct_attempt():
        email = f"{threading.current_thread().name}@example.com"
        try:
            return workflows_accounts.create_admin(data.model_copy(update={"email": email}), "en", now=CLOCK_START)
        except DomainError as failure:
            return failure

    created, rejected = twice_at_once(distinct_attempt, hold, engine_accounts.FIRST_RUN_LOCK)
    assert isinstance(created, SignedIn), created
    assert created.me.is_admin
    assert isinstance(rejected, DomainError) and rejected.code == "FIRST_RUN_DONE"
    listed = commands_admin.admin_accounts(proved(created.token, now=CLOCK_START), now=CLOCK_START).accounts
    assert [account.email for account in listed] == [created.me.email]


def test_creating_the_admin_signs_them_in(database):
    commands_identity.make_setup_code()
    created = workflows_accounts.create_admin(_first_run(), "en", now=CLOCK_START)
    assert created.me.is_admin and created.me.email == OMAR_EMAIL
    assert workflows_accounts.me(proved(created.token, now=CLOCK_START)) == created.me


def test_a_session_proves_its_person_with_the_id_of_the_session(accounts_admin):
    signed_in = Build("alpha").sign_in(OMAR_EMAIL, PASSWORD, now=CLOCK_START)
    shown = person_of_session(signed_in.token, ip="203.0.113.7", lang="ar", now=CLOCK_START)
    assert (shown.person_id, shown.ip, shown.lang) == (signed_in.me.id, "203.0.113.7", "ar")
    # The id is the stored hash, never the cookie's value.
    assert shown.session_id == token_hash(signed_in.token) != signed_in.token


def test_sign_in_opens_another_session(accounts_admin):
    build = Build("alpha")
    existing = build.sign_in(OMAR_EMAIL, PASSWORD, now=CLOCK_START)
    opened = workflows_accounts.sign_in(SignIn(email=OMAR_EMAIL, password=PASSWORD), now=CLOCK_START)
    assert opened.token != existing.token and opened.me == existing.me


def test_sign_out_ends_only_its_session(accounts_admin):
    build = Build("alpha")
    existing = build.sign_in(OMAR_EMAIL, PASSWORD, now=CLOCK_START)
    opened = build.sign_in(OMAR_EMAIL, PASSWORD, now=CLOCK_START)
    commands_identity.sign_out(proved(opened.token, now=CLOCK_START), now=CLOCK_START)
    assert refused(proved, opened.token, now=CLOCK_START).code == "SIGN_IN_REQUIRED"
    assert workflows_accounts.me(proved(existing.token, now=CLOCK_START)) == existing.me


def test_a_person_changes_their_own_profile(accounts_admin):
    changed = workflows_accounts.update_profile(accounts_admin, _profile(name="  Omar K  ", lang="ar"))
    assert (changed.name, changed.lang) == ("Omar K", "ar")


def test_a_blank_name_is_refused(accounts_admin):
    failure = refused(workflows_accounts.update_profile, accounts_admin, _profile(name="   "))
    assert failure.code == "PERSON_NAME_REQUIRED"
    assert workflows_accounts.me(accounts_admin).name == "Omar"


def test_a_person_changes_their_own_email(accounts_admin):
    workflows_accounts.update_profile(accounts_admin, _profile(lang="ar"))
    changed = workflows_accounts.change_email(
        accounts_admin, EmailChange(email="Omar.K@example.com", current_password=PASSWORD), now=CLOCK_START)
    assert (changed.email, changed.lang) == ("omar.k@example.com", "ar")
    assert refused(workflows_accounts.sign_in, SignIn(email=OMAR_EMAIL, password=PASSWORD), now=CLOCK_START).code == (
        "SIGN_IN_FAILED")
    assert Build("alpha").sign_in(changed.email, PASSWORD, now=CLOCK_START).me == changed


def test_a_person_changes_their_own_password(accounts_admin):
    current = Build("alpha").sign_in(OMAR_EMAIL, PASSWORD, now=CLOCK_START)
    commands_identity.change_password(proved(current.token, now=CLOCK_START),
                                     PasswordChange(current_password=PASSWORD, new_password=NEW_PASSWORD), now=CLOCK_START)
    assert refused(workflows_accounts.sign_in, SignIn(email=OMAR_EMAIL, password=PASSWORD), now=CLOCK_START).code == (
        "SIGN_IN_FAILED")
    assert Build("alpha").sign_in(OMAR_EMAIL, NEW_PASSWORD, now=CLOCK_START).me == current.me
    assert proved(current.token, now=CLOCK_START).person_id == current.me.id


def test_me_counts_the_projects_and_the_agents_the_person_holds(build, accounts_admin):
    before = workflows_accounts.me(accounts_admin)
    assert (before.projects, before.agents) == (0, 0)
    belongs = [build.project(slug, alone=True, who=before.key) for slug in ("beta", "gamma")]
    build.person(before.key, "tester")
    with in_project(build.slug, proven("owner")) as ctx:
        workflows_members.remove_member(ctx, before.id)
    build.agent(before.key, name="Scout")
    retired = build.agent(before.key, name="Runner")
    commands_projects.retire_agent(accounts_admin, person_id(retired))
    shown = workflows_accounts.me(accounts_admin)
    assert (shown.projects, shown.agents) == (len(belongs), 1)


def test_the_session_names_the_tools_address_once_tool_settings_holds_it(accounts_admin):
    assert workflows_accounts.me(accounts_admin).tool_address is None
    set_mail_server(accounts_admin, on=False)
    assert workflows_accounts.me(accounts_admin).tool_address == "https://qa.example.com"


@pytest.mark.parametrize("out_of_range", [0, 31])
def test_a_stall_of_0_or_31_days_is_refused_with_its_own_code(accounts_admin, out_of_range):
    failure = refused(workflows_accounts.update_profile, accounts_admin, _profile(stall_days=out_of_range))
    assert (failure.code, failure.status) == ("STALL_DAYS_OUT_OF_RANGE", 422)
    assert failure.message("en") == "Write a number from 1 to 30"
    assert workflows_accounts.me(accounts_admin).stall_days == catalog.STALE_DAYS


@pytest.mark.parametrize("edge", [1, 30])
def test_the_edges_of_the_stall_range_are_kept(accounts_admin, edge):
    assert workflows_accounts.update_profile(accounts_admin, _profile(stall_days=edge)).stall_days == edge


def test_an_automatic_zone_follows_the_browser(accounts_admin):
    before = workflows_accounts.me(accounts_admin)
    assert (before.time_zone, before.time_zone_picked) == ("UTC", False)
    changed = workflows_accounts.set_browser_zone(accounts_admin, BrowserZoneIn(time_zone="Africa/Cairo"))
    assert changed.time_zone == "Africa/Cairo"


def test_a_picked_zone_stays_until_set_back_to_automatic(accounts_admin):
    picked = workflows_accounts.update_profile(accounts_admin, _profile(time_zone="Asia/Dubai"))
    assert (picked.time_zone, picked.time_zone_picked) == ("Asia/Dubai", True)
    assert workflows_accounts.set_browser_zone(accounts_admin, BrowserZoneIn(time_zone="Africa/Cairo")).time_zone == (
        "Asia/Dubai")
    automatic = workflows_accounts.update_profile(accounts_admin, _profile())
    assert (automatic.time_zone, automatic.time_zone_picked) == ("Asia/Dubai", False)
    assert workflows_accounts.set_browser_zone(accounts_admin, BrowserZoneIn(time_zone="Africa/Cairo")).time_zone == (
        "Africa/Cairo")


def test_an_unknown_zone_is_refused_and_changes_nothing(accounts_admin):
    failure = refused(workflows_accounts.update_profile, accounts_admin,
                      _profile(stall_days=9, time_zone="Mars/Olympus"))
    assert failure.code == "TIME_ZONE_UNKNOWN"
    kept = workflows_accounts.me(accounts_admin)
    assert (kept.stall_days, kept.time_zone, kept.time_zone_picked) == (catalog.STALE_DAYS, "UTC", False)


def test_short_password_is_refused(database):
    commands_identity.make_setup_code()
    failure = refused(workflows_accounts.create_admin, _first_run(password="1234567"), "en", now=CLOCK_START)
    assert (failure.status, failure.code, failure.params) == (422, "PASSWORD_TOO_SHORT", {"minimum": 8})
    assert commands_identity.first_run_state().state == "create_admin"


def test_an_eight_character_password_is_accepted(database):
    commands_identity.make_setup_code()
    assert workflows_accounts.create_admin(_first_run(password="12345678"), "en", now=CLOCK_START).me.is_admin


def test_email_is_one_account_in_any_letter_size(accounts_admin):
    opened = workflows_accounts.sign_in(SignIn(email="  Omar@Example.COM ", password=PASSWORD), now=CLOCK_START)
    assert opened.me.email == OMAR_EMAIL


def test_admin_is_locked_after_five_failures(lock_test_admin):
    wrong = SignIn(email=OMAR_EMAIL, password="wrong")
    attempts = [refused(workflows_accounts.sign_in, wrong, now=CLOCK_START) for _ in range(4)]
    fifth = refused(workflows_accounts.sign_in, wrong, now=CLOCK_START)
    assert [attempt.code for attempt in attempts] == ["SIGN_IN_FAILED"] * 4
    assert (fifth.code, fifth.params["minutes"]) == ("SIGN_IN_LOCKED", 15)
    # The right password is refused during the lock, with the minutes left.
    later = CLOCK_START + timedelta(minutes=5, seconds=1)
    right = SignIn(email=OMAR_EMAIL, password=PASSWORD)
    locked = refused(workflows_accounts.sign_in, right, now=later)
    assert (locked.code, locked.params["minutes"], locked.status) == ("SIGN_IN_LOCKED", 10, 429)
    assert locked.message("en") == ("This account is locked for 15 minutes after 5 failed sign-ins. "
                                    "Try again in 10 minutes")
    assert Build("alpha").sign_in(OMAR_EMAIL, PASSWORD, now=CLOCK_START + timedelta(minutes=15)).me.is_admin


def test_a_right_sign_in_clears_the_admins_failures(lock_test_admin):
    wrong = SignIn(email=OMAR_EMAIL, password="wrong")
    for _ in range(4):
        refused(workflows_accounts.sign_in, wrong, now=CLOCK_START)
    workflows_accounts.sign_in(SignIn(email=OMAR_EMAIL, password=PASSWORD), now=CLOCK_START)
    after = [refused(workflows_accounts.sign_in, wrong, now=CLOCK_START).code for _ in range(4)]
    assert after == ["SIGN_IN_FAILED"] * 4


def test_a_member_is_never_locked(build, lock_test_passwords):
    build.newcomer("tester", email=SARA_EMAIL, now=CLOCK_START)
    wrong = SignIn(email=SARA_EMAIL, password="wrong")
    failures = [refused(workflows_accounts.sign_in, wrong, now=CLOCK_START).code for _ in range(10)]
    opened = workflows_accounts.sign_in(SignIn(email=SARA_EMAIL, password=PASSWORD), now=CLOCK_START)
    assert failures == ["SIGN_IN_FAILED"] * 10
    assert (opened.me.email, opened.me.is_admin) == (SARA_EMAIL, False)


ADDRESS = "203.0.113.7"
ANOTHER_ADDRESS = "198.51.100.9"


def _sara_with_ten_failures_from(build, address):
    """Return the admin and Sara's sign-in, after ten wrong passwords from the address, one every 2 seconds from the clock's start."""
    admin = build.admin()
    build.person("sara", "tester", name="Sara")
    build.account("sara", PASSWORD)
    for second in range(0, 20, 2):
        failed = refused(build.sign_in, SARA_EMAIL, "wrong", ip=address, now=CLOCK_START + timedelta(seconds=second))
        assert failed.code == "SIGN_IN_FAILED"
    return admin


def _failures_logged_from(admin, address):
    """Return how many failed sign-ins the security log holds from the address."""
    return len([e for e in commands_admin.admin_security_log(admin).events
                if e.event_type == "sign_in_failed" and e.ip == address])


# Mutation: remove the check from `identity/accounts.sign_in`, and the eleventh is checked; the first assertion goes red.
def test_behind_a_trusted_proxy_the_eleventh_failed_sign_in_from_an_address_in_a_minute_is_paused(
        build, lock_test_passwords, monkeypatch):
    monkeypatch.setenv("RELAYQA_TRUSTED_PROXY", "1")
    admin = _sara_with_ten_failures_from(build, ADDRESS)
    soon = CLOCK_START + timedelta(seconds=30)
    paused = refused(build.sign_in, SARA_EMAIL, PASSWORD, ip=ADDRESS, now=soon)
    assert (paused.code, paused.status) == ("SIGN_IN_ADDRESS_PAUSED", 429)
    # a pause writes no row, so it does not prolong itself: mutation, log it as `sign_in_failed`, and the count is 11
    assert _failures_logged_from(admin, ADDRESS) == 10
    # the twin: another address signs in at the same moment, and the same one once the oldest failure is 61 seconds old
    assert build.sign_in(SARA_EMAIL, PASSWORD, ip=ANOTHER_ADDRESS, now=soon).me.email == SARA_EMAIL
    assert build.sign_in(SARA_EMAIL, PASSWORD, ip=ADDRESS, now=CLOCK_START + timedelta(seconds=61)).me.email == SARA_EMAIL


# Attempts on a locked account count too: the admin's lock logs the fifth attempt and each after it as `sign_in_locked`.
# Mutation: cut `catalog.SIGN_IN_FAILURE_TYPES` to `sign_in_failed` alone; the eleventh answers SIGN_IN_LOCKED, and this goes red.
def test_attempts_on_a_locked_account_count_toward_the_address_limit(lock_test_admin, monkeypatch):
    monkeypatch.setenv("RELAYQA_TRUSTED_PROXY", "1")
    wrong = SignIn(email=OMAR_EMAIL, password="wrong")
    for _ in range(10):  # 4 failures, then the lock's own refusals: 10 rows of the log, from one address
        refused(workflows_accounts.sign_in, wrong, ip=ADDRESS, now=CLOCK_START)
    paused = refused(workflows_accounts.sign_in, wrong, ip=ADDRESS, now=CLOCK_START + timedelta(seconds=10))
    assert paused.code == "SIGN_IN_ADDRESS_PAUSED"


# Mutation: remove the trusted-proxy condition from `identity/accounts.sign_in`, and the right password is refused.
def test_with_no_trusted_proxy_ten_failures_from_an_address_pause_nothing(build, lock_test_passwords, monkeypatch):
    monkeypatch.delenv("RELAYQA_TRUSTED_PROXY", raising=False)
    _sara_with_ten_failures_from(build, ADDRESS)
    opened = build.sign_in(SARA_EMAIL, PASSWORD, ip=ADDRESS, now=CLOCK_START + timedelta(seconds=30))
    assert opened.me.email == SARA_EMAIL


def test_password_change_ends_the_other_sessions(build, accounts_admin):
    # Mutation: skip the ending in change_password; the second session still answers.
    first = build.sign_in(OMAR_EMAIL, PASSWORD, now=CLOCK_START).token
    second = build.sign_in(OMAR_EMAIL, PASSWORD, now=CLOCK_START).token
    other = build.newcomer("tester", email=SARA_EMAIL, now=CLOCK_START)
    assert len({first, second, other.token}) == 3
    assert proved(second, now=CLOCK_START).person_id == accounts_admin.person_id
    assert proved(other.token, now=CLOCK_START).person_id == other.me.id
    commands_identity.change_password(proved(first, now=CLOCK_START),
                                     PasswordChange(current_password=PASSWORD, new_password=NEW_PASSWORD), now=CLOCK_START)
    assert build.sign_in(OMAR_EMAIL, NEW_PASSWORD, now=CLOCK_START).me.email == OMAR_EMAIL
    assert refused(proved, second, now=CLOCK_START).code == "SIGN_IN_REQUIRED"
    assert proved(first, now=CLOCK_START).person_id == accounts_admin.person_id
    assert proved(other.token, now=CLOCK_START).person_id == other.me.id


def test_session_expires_after_30_days_without_use(accounts_admin):
    token = Build("alpha").sign_in(OMAR_EMAIL, PASSWORD, now=CLOCK_START).token
    almost = CLOCK_START + timedelta(days=30) - timedelta(seconds=1)
    assert workflows_accounts.me(proved(token, now=almost)).email == OMAR_EMAIL
    # That use renewed it: 30 days run from the last use, not from sign-in.
    assert workflows_accounts.me(proved(token, now=almost + timedelta(days=29))).email == OMAR_EMAIL
    expired = almost + timedelta(days=59)
    assert refused(proved, token, now=expired).code == "SIGN_IN_REQUIRED"


def _sessions_left() -> int:
    """Return how many sessions the table holds, whatever their state."""
    with outside_projects() as session:
        return session.execute(text("SELECT count(*) FROM sessions")).scalar_one()


def test_the_daily_job_deletes_the_ended_and_the_expired_sessions_and_keeps_the_live_one(build, accounts_admin):
    # Mutations: in `accounts.delete_ended`, drop the `ended_at` condition (the job
    # deletes 1, not 2), and drop the `expires_at` one (the same).
    live = build.sign_in(OMAR_EMAIL, PASSWORD, now=CLOCK_START).token
    ended = build.sign_in(OMAR_EMAIL, PASSWORD, now=CLOCK_START).token
    commands_identity.sign_out(proved(ended, now=CLOCK_START), now=CLOCK_START)
    expired = build.sign_in(OMAR_EMAIL, PASSWORD, now=CLOCK_START - timedelta(days=31)).token
    opened = _sessions_left()  # the fixture's own sessions are live
    assert commands_identity.delete_ended_sessions(now=CLOCK_START) == 2
    assert _sessions_left() == opened - 2
    assert proved(live, now=CLOCK_START).person_id == accounts_admin.person_id
    assert refused(proved, ended, now=CLOCK_START).code == "SIGN_IN_REQUIRED"
    assert refused(proved, expired, now=CLOCK_START).code == "SIGN_IN_REQUIRED"
    assert commands_identity.delete_ended_sessions(now=CLOCK_START) == 0


def test_email_change_needs_the_current_password(accounts_admin):
    failure = refused(workflows_accounts.change_email, accounts_admin,
                      EmailChange(email="omar.k@example.com", current_password="not it"), now=CLOCK_START)
    assert (failure.status, failure.code) == (403, "PASSWORD_WRONG")
    assert workflows_accounts.me(accounts_admin).email == OMAR_EMAIL


def test_an_email_is_one_account(accounts_admin, reset_account):
    failure = refused(workflows_accounts.change_email, accounts_admin,
                      EmailChange(email="SARA@example.com", current_password=PASSWORD), now=CLOCK_START)
    assert (failure.status, failure.code) == (409, "EMAIL_TAKEN")
    assert workflows_accounts.me(accounts_admin).email == OMAR_EMAIL


def test_an_invalid_email_is_refused(accounts_admin):
    failure = refused(workflows_accounts.change_email, accounts_admin,
                      EmailChange(email="not-an-email", current_password=PASSWORD), now=CLOCK_START)
    assert failure.code == "EMAIL_INVALID"


def test_two_people_may_share_a_name(accounts_admin):
    build = Build("alpha")
    build.person("sara", name="سارة")
    build.account("sara")
    renamed = workflows_accounts.update_profile(accounts_admin, _profile(name="سارة"))
    listed = commands_admin.admin_accounts(accounts_admin).accounts
    assert renamed.name == "سارة"
    assert {account.email for account in listed if account.name == "سارة"} == {OMAR_EMAIL, SARA_EMAIL}


def test_language_follows_the_account(accounts_admin):
    assert workflows_accounts.me(accounts_admin).lang == "en"
    workflows_accounts.update_profile(accounts_admin, _profile(lang="ar"))
    opened = workflows_accounts.sign_in(SignIn(email=OMAR_EMAIL, password=PASSWORD), now=CLOCK_START)
    assert opened.me.lang == "ar"
    assert workflows_accounts.me(proved(opened.token, now=CLOCK_START)).lang == "ar"


def test_the_stall_days_default_to_no_activity(accounts_admin):
    assert workflows_accounts.me(accounts_admin).stall_days == catalog.STALE_DAYS


def test_a_person_sets_their_stall_days(accounts_admin):
    changed = workflows_accounts.update_profile(accounts_admin, _profile(stall_days=3))
    assert changed.stall_days == workflows_accounts.me(accounts_admin).stall_days == 3


def test_password_change_needs_the_current_password(accounts_admin):
    failure = refused(commands_identity.change_password, accounts_admin,
                      PasswordChange(current_password="not it", new_password=NEW_PASSWORD), now=CLOCK_START)
    assert (failure.status, failure.code) == (403, "PASSWORD_WRONG")


def test_a_password_change_refuses_a_short_password(accounts_admin):
    failure = refused(commands_identity.change_password, accounts_admin,
                      PasswordChange(current_password=PASSWORD, new_password="short"), now=CLOCK_START)
    assert (failure.status, failure.code) == (422, "PASSWORD_TOO_SHORT")


# Mutation: `setup_code` returns the kept code without its row; the file keeps the stale one, which create_admin refuses.
def test_a_setup_code_no_row_holds_is_replaced(database):
    stale = "-".join(["ABCD"] * (engine_accounts.SETUP_CODE_LENGTH // 4))
    config.setup_code_file().parent.mkdir(parents=True, exist_ok=True)
    config.setup_code_file().write_text(stale + "\n", encoding="utf-8")
    commands_identity.make_setup_code()
    assert config.setup_code_file().read_text(encoding="utf-8").strip() != stale
    assert workflows_accounts.create_admin(_first_run(), "en").me.is_admin


# Mutations: `setup_code` ignores the kept code, or `make_setup_code` writes the file after its commit; the
# two starts print two codes, and the first is refused.
def test_two_starts_at_once_print_one_code_that_works(database, monkeypatch, capsys):
    make = engine_accounts.setup_code
    setup_path = config.setup_code_file()
    write = type(setup_path).write_text
    backends = {}

    def write_while_locked(path, *args, **kwargs):
        if path == setup_path:
            with outside_projects() as session:
                held = session.scalar(text(
                    "SELECT EXISTS (SELECT FROM pg_locks WHERE locktype = 'advisory' AND objid = :key "
                    "AND pid = :pid AND granted)"),
                    {"key": engine_accounts.FIRST_RUN_LOCK, "pid": backends[threading.current_thread().name]})
            assert held, "the first run unlocked before it wrote the setup code"
        return write(path, *args, **kwargs)

    monkeypatch.setattr(type(setup_path), "write_text", write_while_locked)

    def hold(pause):
        # the first start pauses inside the lock, before it makes the code
        def paused(session, kept):
            backends[threading.current_thread().name] = session.scalar(text("SELECT pg_backend_pid()"))
            pause()
            return make(session, kept)
        monkeypatch.setattr(engine_accounts, "setup_code", paused)

    twice_at_once(commands_identity.make_setup_code, hold, engine_accounts.FIRST_RUN_LOCK)
    printed = re.findall(r"the setup code is (\S+)", capsys.readouterr().out)
    assert len(printed) == 2 and printed[0] == printed[1], printed
    assert config.setup_code_file().read_text(encoding="utf-8").strip() == printed[0]
    assert workflows_accounts.create_admin(_first_run(), "en").me.is_admin


def _ask_reset(at=CLOCK_START, email=SARA_EMAIL):
    """Ask for a reset link at this moment, then let the job send what waits."""
    commands_identity.ask_reset_link(ResetRequestIn(email=email), now=at)
    workflows_mail.send_messages(now=at)


def _token_in(message) -> str:
    """Return the reset link's token a message carries."""
    return re.search(r"https://qa\.example\.com/reset/([\w-]+)", message.get_body(("html",)).get_content()).group(1)


def _admin_lines(admin) -> list[str]:
    """Return the kinds of the admin's notifications."""
    return [line.kind for line in commands_views.my_notifications(admin, now=CLOCK_START).notifications]


# Mutation: `ask_reset_link` drops the `mail.is_on` branch; the request waits for the admin and no message goes.
def test_with_email_a_reset_link_goes_to_the_person_and_no_admin_is_told(accounts_admin, reset_account, mailbox):
    admin = accounts_admin
    set_mail_server(admin)
    _ask_reset()
    [message] = mailbox.to(SARA_EMAIL)
    assert message["Subject"] == "A link to change your password"
    assert commands_identity.read_reset_link(_token_in(message), now=CLOCK_START).email == SARA_EMAIL
    assert _admin_lines(admin) == []
    assert logged_details(admin, "reset_link_asked") == [SARA_EMAIL]


def test_each_request_sends_a_new_link_and_ends_the_earlier_one(accounts_admin, reset_account, mailbox):
    admin = accounts_admin
    set_mail_server(admin)
    _ask_reset()
    _ask_reset(CLOCK_START + timedelta(minutes=1))
    first, second = mailbox.to(SARA_EMAIL)
    later = CLOCK_START + timedelta(minutes=2)
    with pytest.raises(DomainError) as refused:
        commands_identity.read_reset_link(_token_in(first), now=later)
    assert (refused.value.code, refused.value.params["by_email"]) == ("RESET_LINK_INVALID", True)
    with pytest.raises(DomainError) as refused:
        workflows_accounts.use_reset_link(_token_in(first), NewPasswordIn(password="another password"), now=later)
    assert refused.value.params["by_email"] is True
    assert commands_identity.read_reset_link(_token_in(second), now=later).email == SARA_EMAIL


def test_a_fourth_request_in_an_hour_sends_nothing(accounts_admin, reset_account, mailbox):
    admin = accounts_admin
    set_mail_server(admin)
    for minutes in range(4):
        _ask_reset(CLOCK_START + timedelta(minutes=minutes))
    assert len(mailbox.to(SARA_EMAIL)) == 3
    assert logged_details(admin, "reset_link_asked")[-1] == f"{SARA_EMAIL} · over the limit"
    _ask_reset(CLOCK_START + timedelta(minutes=61))
    assert len(mailbox.to(SARA_EMAIL)) == 4  # the twin: the first request left the hour


def test_a_suspended_account_is_sent_no_reset_link(accounts_admin, reset_account, mailbox):
    admin = accounts_admin
    set_mail_server(admin)
    commands_admin.suspend_account(admin, reset_account.person_id, SuspendIn())
    _ask_reset()
    assert mailbox.to(SARA_EMAIL) == []
    assert logged_details(admin, "reset_link_asked") == [f"{SARA_EMAIL} · suspended"]


# Mutation: `_send_reset_link` records every request; anyone who knows an address fills the log, which keeps a row 90 days.
def test_a_request_that_sends_nothing_is_recorded_once_an_hour(accounts_admin, reset_account, mailbox):
    admin = accounts_admin
    set_mail_server(admin)
    for minutes in range(6):
        _ask_reset(CLOCK_START + timedelta(minutes=minutes))
    assert logged_details(admin, "reset_link_asked") == [SARA_EMAIL] * 3 + [f"{SARA_EMAIL} · over the limit"]
    commands_admin.suspend_account(admin, reset_account.person_id, SuspendIn())
    _ask_reset(CLOCK_START + timedelta(minutes=30))
    assert len(logged_details(admin, "reset_link_asked")) == 4
    _ask_reset(CLOCK_START + timedelta(minutes=64))
    assert logged_details(admin, "reset_link_asked")[4:] == [f"{SARA_EMAIL} · suspended"]  # the twin: the hour has passed


def test_the_reset_message_says_how_long_the_link_works(accounts_admin, reset_account, mailbox, monkeypatch):
    admin = accounts_admin
    set_mail_server(admin)
    monkeypatch.setattr(commands_identity, "RESET_HOURS", 7)
    _ask_reset()
    assert "for 7 hours" in mailbox.to(SARA_EMAIL)[0].get_body(("plain",)).get_content()


def test_with_email_off_the_request_waits_for_the_admin(accounts_admin, reset_account, mailbox):
    admin = accounts_admin
    set_mail_server(admin, on=False)
    _ask_reset()
    assert mailbox.to(SARA_EMAIL) == []
    assert _admin_lines(admin) == ["reset_link_asked"]


def test_the_reset_message_is_in_the_readers_language(accounts_admin, reset_account, mailbox):
    admin = accounts_admin
    set_mail_server(admin)
    workflows_accounts.update_profile(reset_account, _profile(name="Sara", lang="ar"))
    _ask_reset()
    assert mailbox.to(SARA_EMAIL)[0]["Subject"] == "رابط لتغيير كلمة مرورك"


def test_the_first_run_state_says_whether_email_is_on(accounts_admin):
    admin = accounts_admin
    assert commands_identity.first_run_state().email_on is False
    set_mail_server(admin)
    assert commands_identity.first_run_state().email_on is True


# ── a changed email is confirmed ──

def _security_types(admin) -> list[str]:
    """Return the types the admin reads in the security log, oldest first."""
    return [entry.event_type for entry in reversed(commands_admin.admin_security_log(admin).events)]


def _refusal_of(token, at=CLOCK_START) -> str:
    """Return the refusal's code of a confirmation link used at this moment."""
    with pytest.raises(DomainError) as refused:
        commands_identity.confirm_email(token, now=at)
    return refused.value.code


def test_with_email_a_new_email_waits_for_its_link(accounts_admin, mailbox):
    admin = accounts_admin
    set_mail_server(admin)
    changed = change_email_and_send(admin, "omar.k@example.com")
    assert (changed.email, changed.email_waiting.email) == (OMAR_EMAIL, "omar.k@example.com")
    [message] = mailbox.to("omar.k@example.com")
    assert "/confirm-email/" in message.get_body(("html",)).get_content()
    assert workflows_accounts.me(admin).email == OMAR_EMAIL
    assert "email_change_asked" in _security_types(admin)


def test_the_link_makes_the_new_email_the_accounts_and_tells_the_old_address(accounts_admin, mailbox):
    admin = accounts_admin
    set_mail_server(admin)
    change_email_and_send(admin, "omar.k@example.com")
    token = confirm_token_in(mailbox.to("omar.k@example.com")[0])
    later = CLOCK_START + timedelta(minutes=5)
    assert commands_identity.confirm_email(token, now=later).email == "omar.k@example.com"
    workflows_mail.send_messages(now=later)
    me = workflows_accounts.me(admin)
    assert (me.email, me.email_waiting) == ("omar.k@example.com", None)
    [told] = mailbox.to(OMAR_EMAIL)
    assert told["Subject"] == "Your account's email changed"
    assert "omar.k@example.com today at 09:05" in told.get_body(("plain",)).get_content()
    assert _security_types(admin)[-1] == "email_changed"


# Mutation: `confirm` drops `found.confirmed_at = now`; the second use changes the email again.
def test_a_confirmation_link_works_once_and_24_hours(accounts_admin, mailbox):
    admin = accounts_admin
    set_mail_server(admin)
    change_email_and_send(admin, "omar.k@example.com")
    token = confirm_token_in(mailbox.to("omar.k@example.com")[0])
    commands_identity.confirm_email(token, now=CLOCK_START)
    assert _refusal_of(token) == "EMAIL_CONFIRMATION_INVALID"
    change_email_and_send(admin, "omar.2@example.com", password=PASSWORD)
    late = confirm_token_in(mailbox.to("omar.2@example.com")[0])
    assert _refusal_of(late, CLOCK_START + timedelta(hours=24, seconds=1)) == "EMAIL_CONFIRMATION_INVALID"
    assert workflows_accounts.me(admin).email == "omar.k@example.com"


def test_a_new_change_cancels_the_one_before(accounts_admin, mailbox):
    admin = accounts_admin
    set_mail_server(admin)
    change_email_and_send(admin, "first@example.com")
    change_email_and_send(admin, "second@example.com", CLOCK_START + timedelta(minutes=1))
    assert _refusal_of(confirm_token_in(mailbox.to("first@example.com")[0])) == "EMAIL_CONFIRMATION_INVALID"
    second = confirm_token_in(mailbox.to("second@example.com")[0])
    assert commands_identity.confirm_email(second, now=CLOCK_START + timedelta(minutes=2)).email == "second@example.com"


def test_the_person_cancels_the_change(accounts_admin, mailbox):
    admin = accounts_admin
    set_mail_server(admin)
    change_email_and_send(admin, "omar.k@example.com")
    assert workflows_accounts.cancel_email_change(admin, now=CLOCK_START).email_waiting is None
    assert _refusal_of(confirm_token_in(mailbox.to("omar.k@example.com")[0])) == "EMAIL_CONFIRMATION_INVALID"
    assert _security_types(admin)[-1] == "email_change_cancelled"


def test_an_address_taken_since_is_refused_at_the_confirmation(build, accounts_admin, mailbox):
    admin = accounts_admin
    admin = accounts_admin
    set_mail_server(admin)
    sara = build.newcomer("tester", name="Sara", email=SARA_EMAIL, now=CLOCK_START)
    sara_id = sara.me.id
    change_email_and_send(admin, "wanted@example.com")
    change_email_and_send(proven(sara_id), "wanted@example.com")
    first, second = mailbox.to("wanted@example.com")
    commands_identity.confirm_email(confirm_token_in(first), now=CLOCK_START)
    assert _refusal_of(confirm_token_in(second)) == "EMAIL_TAKEN"
    assert workflows_accounts.me(proven(sara_id)).email == SARA_EMAIL


def test_with_email_off_the_email_changes_at_once(accounts_admin, mailbox):
    admin = accounts_admin
    set_mail_server(admin, on=False)
    changed = change_email_and_send(admin, "omar.k@example.com")
    assert (changed.email, changed.email_waiting) == ("omar.k@example.com", None)
    assert mailbox.sent == []


# Mutation: `change_email` drops the cancel of the change at once; the link that waited makes x@ the email after y@.
def test_a_change_at_once_cancels_the_change_that_waits(accounts_admin, mailbox):
    admin = accounts_admin
    set_mail_server(admin)
    change_email_and_send(admin, "x@example.com")
    token = confirm_token_in(mailbox.to("x@example.com")[0])
    commands_admin.set_email_on(admin, EmailOnIn(on=False))
    change_email_and_send(admin, "y@example.com", CLOCK_START + timedelta(minutes=1))
    assert workflows_accounts.me(admin).email == "y@example.com"
    assert "email_change_cancelled" in _security_types(admin)
    assert _refusal_of(token, CLOCK_START + timedelta(minutes=2)) == "EMAIL_CONFIRMATION_INVALID"
    assert workflows_accounts.me(admin).email == "y@example.com"


# Mutation: use an unlocked account in `change_email`; both requests leave a live confirmation.
def test_concurrent_email_changes_keep_only_the_last_link(accounts_admin, mailbox, monkeypatch):
    admin = accounts_admin
    first, second = request_two_email_changes(admin, mailbox, monkeypatch)
    assert _refusal_of(first) == "EMAIL_CONFIRMATION_INVALID"
    assert commands_identity.confirm_email(second, now=CLOCK_START + timedelta(minutes=2)).email == "second@example.com"
    assert _security_types(admin).count("email_changed") == 1


def test_a_confirmation_waits_for_a_cancellation_and_reads_it_again(accounts_admin, mailbox, monkeypatch):
    admin = accounts_admin
    set_mail_server(admin)
    change_email_and_send(admin, "wanted@example.com")
    token = confirm_token_in(mailbox.to("wanted@example.com")[0])
    cancelled, refused = overlapping_email_commands(
        lambda: workflows_accounts.cancel_email_change(admin, now=CLOCK_START), lambda: _refusal_of(token), monkeypatch)
    assert cancelled.email_waiting is None
    assert refused == "EMAIL_CONFIRMATION_INVALID"
    assert workflows_accounts.me(admin).email == OMAR_EMAIL


def test_concurrent_uses_of_one_confirmation_work_once(accounts_admin, mailbox, monkeypatch):
    admin = accounts_admin
    set_mail_server(admin)
    change_email_and_send(admin, "wanted@example.com")
    token = confirm_token_in(mailbox.to("wanted@example.com")[0])
    confirmed, refused = overlapping_email_commands(
        lambda: commands_identity.confirm_email(token, now=CLOCK_START), lambda: _refusal_of(token), monkeypatch,
        pause_in="require_free_email")
    assert confirmed.email == "wanted@example.com"
    assert refused == "EMAIL_CONFIRMATION_INVALID"
    assert _security_types(admin).count("email_changed") == 1


# Mutation: re-raise the email's unique violation; the losing confirmation leaks IntegrityError.
def test_concurrent_confirmations_of_one_address_answer_email_taken(build, accounts_admin, mailbox, monkeypatch):
    admin = accounts_admin
    answers, sara_id = confirm_one_address_at_once(build, admin, mailbox, monkeypatch)
    assert sorted(answers) == ["EMAIL_TAKEN", "wanted@example.com"]
    assert _security_types(admin).count("email_changed") == 1
    emails = {workflows_accounts.me(who).email for who in (admin, proven(sara_id))}
    assert "wanted@example.com" in emails
    assert len(emails & {OMAR_EMAIL, SARA_EMAIL}) == 1


def test_confirmation_does_not_translate_an_unrelated_unique_violation(accounts_admin, mailbox, monkeypatch):
    set_mail_server(accounts_admin)
    change_email_and_send(accounts_admin, "wanted@example.com")
    token = confirm_token_in(mailbox.to("wanted@example.com")[0])
    with unrelated_confirmation_violation(monkeypatch), pytest.raises(IntegrityError) as failure:
        commands_identity.confirm_email(token, now=CLOCK_START)
    assert failure.value.orig.diag.constraint_name == "uq_email_confirmations_token_hash"
    assert workflows_accounts.me(accounts_admin).email == OMAR_EMAIL
    assert commands_identity.confirm_email(token, now=CLOCK_START).email == "wanted@example.com"
