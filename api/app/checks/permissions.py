"""Checks' permission rows for the tree, prerequisites and rejecting waiting drafts."""
from app.infrastructure.catalog import ROLE_CODES
from app.infrastructure.permissions import IF_ROLE, PROJECT, Permission

# "Edit a check or stop it, edit the tree's nodes and their prerequisites": every role, an agent that
# holds the role. The commands that had no line of their own follow it.
WRITE_A_CHECK = Permission(PROJECT, ROLE_CODES, IF_ROLE)

PERMISSIONS: dict[str, Permission] = {
    # The person answers their own agents' waiting drafts.
    "reject_drafts": Permission(PROJECT, ROLE_CODES),
    "create_node": WRITE_A_CHECK,
    "update_node": WRITE_A_CHECK,
    "add_prerequisite": WRITE_A_CHECK,
    "add_root_prerequisite": WRITE_A_CHECK,
    "update_prerequisite": WRITE_A_CHECK,
    "set_prerequisite_active": WRITE_A_CHECK,
}
