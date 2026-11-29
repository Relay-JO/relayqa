"""Workflows' permission rows: who may run each workflow command, a command that needs several modules.

A row lives with the module that owns the decision it states; the check writes' row is checks'. The composition root
hands these to the assembled `PERMISSIONS`; this file imports infrastructure and checks' rows alone, so it can be read
before the table is sealed.
"""
from app.checks.permissions import WRITE_A_CHECK
from app.infrastructure.catalog import OWNER_ROLE, ROLE_CODES, TESTER_ROLE
from app.infrastructure.permissions import (
    ANY_ACCOUNT,
    IF_ROLE,
    OPEN,
    PROJECT,
    ROUND_STARTER,
    THEIR_POOL_OWNER,
    Permission,
)

_OWNERS = Permission(PROJECT, (OWNER_ROLE,))
# Every role of the project, never an agent.
_MEMBERS = Permission(PROJECT, ROLE_CODES)


def _owners_or(relation: str) -> Permission:
    """Return a row for the project's owners, and for a member with this relation to what the command acts on."""
    return Permission(PROJECT, (OWNER_ROLE,), relations=(relation,))


PERMISSIONS: dict[str, Permission] = {
    # ── outside any project ──
    # the first run and sign-in: no identity yet
    "create_admin": Permission(OPEN),
    "sign_in": Permission(OPEN),
    # the server's messages' two workflows: no person runs them
    "compose_notification_messages": Permission(OPEN),
    "send_messages": Permission(OPEN),
    # "Create a project (and become its first owner)": any account, never an agent
    "create_project": Permission(ANY_ACCOUNT),
    # a person's own profile and own sign-ins: the human who is signed in
    "me": Permission(ANY_ACCOUNT),
    "update_profile": Permission(ANY_ACCOUNT),
    "set_browser_zone": Permission(ANY_ACCOUNT),
    "change_email": Permission(ANY_ACCOUNT),
    "cancel_email_change": Permission(ANY_ACCOUNT),
    "set_notify_every": Permission(ANY_ACCOUNT),
    # a person who cannot sign in uses a reset link, and open sign-up and a sign-up link create an account: no identity
    # yet
    "use_reset_link": Permission(OPEN),
    "sign_up": Permission(OPEN),
    "sign_up_by_link": Permission(OPEN),
    # an account is made from an invitation link by a person who has none yet
    "accept_invitation_with_account": Permission(OPEN),
    "read_notifications": Permission(ANY_ACCOUNT),
    # ── inside a project ──
    # "Change the project's settings (its environments and product languages)": the owner's, never an agent's
    "add_environment": _OWNERS,
    "rename_environment": _OWNERS,
    "move_environment": _OWNERS,
    "set_environment_active": _OWNERS,
    "add_product_language": _OWNERS,
    "rename_product_language": _OWNERS,
    "move_product_language": _OWNERS,
    "set_product_language_active": _OWNERS,
    "delete_product_language": _OWNERS,
    # "Create a release, give its readiness verdict, and mark it released": the owner's, never an agent's
    "create_release": _OWNERS,
    "update_release": _OWNERS,
    "give_verdict": _OWNERS,
    "mark_released": _OWNERS,
    # "Grant roles, change or remove them": the owner's, never an agent's. An owner's roles are that owner's alone: the
    # commands judge it.
    "change_roles": _OWNERS,
    "remove_member": _OWNERS,
    # a member leaves by themself
    "leave_project": _MEMBERS,
    # "Set away a person who left with no warning": an owner, or the owner of a pool with work in their queue
    # (a round's or a ticket's)
    "set_member_away": _owners_or(THEIR_POOL_OWNER),
    # "Write a check (enters as a draft)"
    "create_check": WRITE_A_CHECK,
    "create_checks": WRITE_A_CHECK,  # Many at once, the same row
    # A person answers their own agents' drafts; the agent never does
    "accept_drafts": _MEMBERS,
    "edit_and_accept_draft": _MEMBERS,
    "update_check": WRITE_A_CHECK,
    "rewrite_unclear_check": WRITE_A_CHECK,  # An edit that must change the text
    "set_check_active": WRITE_A_CHECK,
    "set_node_active": WRITE_A_CHECK,
    # "Close a round": an owner, or the round's starter
    "close_round": _owners_or(ROUND_STARTER),
    # "Record a result in a round": the tester, an agent that holds the tester role too
    "record_result": Permission(PROJECT, (TESTER_ROLE,), IF_ROLE),
}
