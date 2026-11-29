"""Projects' permission rows: who may run each command of `projects/commands.py`.

A row lives with the module that owns the decision it states. The composition root hands these to the assembled
`PERMISSIONS`; this file imports infrastructure alone, so it can be read before the table is sealed.
"""
from app.infrastructure.catalog import OWNER_ROLE, ROLE_CODES
from app.infrastructure.permissions import (
    ANY_ACCOUNT,
    ANY_PERSON,
    AGENT_OWNER,
    IF_ROLE,
    OPEN,
    PROJECT,
    Permission,
)

_OWNERS = Permission(PROJECT, (OWNER_ROLE,))
# Every role of the project; an agent that holds one of them.
_MEMBERS = Permission(PROJECT, ROLE_CODES, IF_ROLE)

PERMISSIONS: dict[str, Permission] = {
    # an entry's keyed write runs in the world of the project it writes in
    # opening a project's frame keeps it as the person's last project; an agent has no account, so the command keeps
    # nothing for it and refuses nothing
    "remember_last_project": Permission(ANY_PERSON),
    # a human's own agents: the engine checks the agent is theirs
    "my_agents": Permission(ANY_ACCOUNT),
    "create_agent": Permission(ANY_ACCOUNT),
    "rename_agent": Permission(AGENT_OWNER),
    "set_agent_drafts": Permission(AGENT_OWNER),
    "create_token": Permission(AGENT_OWNER),
    "revoke_token": Permission(AGENT_OWNER),
    "retire_agent": Permission(AGENT_OWNER),
    # an invitation link is read by a person who has no account yet; every other answer to an invitation or an owner
    # grant is the invited person's own, a human signed in
    "read_invitation": Permission(OPEN),
    "accept_invitation": Permission(ANY_ACCOUNT),
    "decline_invitation": Permission(ANY_ACCOUNT),
    "my_invitations": Permission(ANY_ACCOUNT),
    "accept_owner_grant": Permission(ANY_ACCOUNT),
    "decline_owner_grant": Permission(ANY_ACCOUNT),
    "update_project": _OWNERS,  # the owner's lines: the project's own settings
    "delete_environment": _OWNERS,
    # "Invite members": the owner's, never an agent's. The owner role is given by an owner grant, and an owner's roles
    # are that owner's alone: the commands judge those two.
    "invite": _OWNERS,
    "invite_by_link": _OWNERS,
    "cancel_invitation": _OWNERS,
    "pending_invitations": _OWNERS,
    "grant_owner": _OWNERS,
    "cancel_owner_grant": _OWNERS,
    # a human adds and removes their own agents, which never do it themselves
    "add_my_agent": Permission(PROJECT, ROLE_CODES),
    "remove_my_agent": Permission(PROJECT, ROLE_CODES),
    # "Set themself available or away": every member; an agent has no state: it follows its owner's
    "set_my_state": Permission(PROJECT, ROLE_CODES),
    # an attachment is read by every member, an agent that holds a role too, and uploaded by the same
    "attachment_file": _MEMBERS,
    "upload": _MEMBERS,
}
