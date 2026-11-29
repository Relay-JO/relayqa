"""Identity's permission rows: who may run each command of `identity/commands.py`.

A row lives with the module that owns the decision it states. The composition root hands these to the assembled
`PERMISSIONS`; this file imports infrastructure alone, so it can be read before the table is sealed.
"""
from app.infrastructure.permissions import ANY_ACCOUNT, OPEN, Permission

PERMISSIONS: dict[str, Permission] = {
    # the first run, the setup code and the server's own jobs: no identity yet, or none at all
    "first_run_state": Permission(OPEN),
    "make_setup_code": Permission(OPEN),
    # ending a session is the act of the human it belongs to: the command takes the proven person and ends the
    # session that proved them
    "sign_out": Permission(ANY_ACCOUNT),
    # the server's messages' jobs and the health check's count: no person runs them
    "delete_old_failures": Permission(OPEN),
    # the server's daily job: no person runs it
    "delete_ended_sessions": Permission(OPEN),
    "message_health": Permission(OPEN),
    "change_password": Permission(ANY_ACCOUNT),
    # a person who cannot sign in asks for a reset link and reads it, and a new email's link is followed with no
    # sign-in: no identity yet. The server's own command gives the admin their way back: whoever holds the server holds
    # the tool.
    "ask_reset_link": Permission(OPEN),
    "read_reset_link": Permission(OPEN),
    "confirm_email": Permission(OPEN),
    # a turn-off link only turns its account's notifications email off and on, so it asks no sign-in
    "turn_notifications_email": Permission(OPEN),
    # a sign-up link is read by a person who has no account yet
    "read_sign_up_link": Permission(OPEN),
    "recover_admin": Permission(OPEN),
}
