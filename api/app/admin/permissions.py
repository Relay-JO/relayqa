"""The admin panel's permission rows: the admin's alone, and the two commands no person runs.

The composition root hands these rows to the assembled table before sealing it.
"""
from app.infrastructure.permissions import ADMIN, OPEN, Permission

PERMISSIONS: dict[str, Permission] = {
    # "Open or close sign-up, suspend or reactivate an account, give a password-reset link", "Remove a suspended
    # account from all projects" and "Name a new owner for a project with no active owner": the admin's, with the reads
    # those acts need (ADR 0006). The admin mark gives no role in any project.
    "admin_accounts": Permission(ADMIN),
    "suspend_account": Permission(ADMIN),
    "reactivate_account": Permission(ADMIN),
    "remove_from_all_projects": Permission(ADMIN),
    "memberships_of": Permission(ADMIN),
    "give_reset_link": Permission(ADMIN),
    "projects_overview": Permission(ADMIN),
    "owner_candidates": Permission(ADMIN),
    "name_owner": Permission(ADMIN),
    "tool_settings": Permission(ADMIN),
    "set_open_sign_up": Permission(ADMIN),
    "save_mail_server": Permission(ADMIN),
    "set_email_on": Permission(ADMIN),
    "send_test_message": Permission(ADMIN),
    # "Make or cancel a sign-up link": the admin's alone, since a person with no project is the tool's concern
    "make_sign_up_link": Permission(ADMIN),
    "sign_up_links": Permission(ADMIN),
    "cancel_sign_up_link": Permission(ADMIN),
    "admin_security_log": Permission(ADMIN),  # "Read the security log": all of it
    # The server's removal and the owner's command on the server: no person runs them.
    "remove_abandoned_attachments": Permission(OPEN),
    "abandoned_attachments": Permission(OPEN),
}
