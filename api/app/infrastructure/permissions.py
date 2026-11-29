"""The permissions table: the roles' rights in code, one row for each command and each ticket action.

`PERMISSIONS` is the one answer to "who may do this". Every command asks `require`: a read first, a write once it holds
the project's write lock, on the roles read under it (`InProject.roles_under_lock`); the lifecycle asks it for
every row of a ticket's transitions, so no engine compares a role by hand. A new command or a new ticket action needs
its row, and `tests/pure/test_permissions.py` fails by name when it has none. The table is assembled: the rows here are
the shared ones and those of the modules not yet in a package of their own, and a module's package adds its own rows
(`app/<module>/permissions.py`) when the composition root hands them in.
"""
from dataclasses import dataclass
from functools import cache
from typing import Protocol

from app.infrastructure.assembly import Assembled
from app.infrastructure.catalog import ROLE_CODES
from app.infrastructure.errors import DomainError


class AskingPerson(Protocol):
    """Who asks the policy, as it reads them: a person's kind and admin mark.

    The policy is below the module that owns people, so it names what it reads rather than import the row; a caller
    passes the person it holds.
    """

    kind: str
    is_admin: bool


# The kinds of person a row names. A command is not always inside a project, so not every row has roles.
OPEN = "open"  # no identity: the first run, sign-in, the server's own jobs
ANY_PERSON = "any_person"  # a signed-in person, human or agent, for what they belong to: the list of their projects
ANY_ACCOUNT = "any_account"  # a signed-in human, for what belongs to them and to no project
ANY_AGENT = "any_agent"  # a signed-in agent, for its own work across the projects it belongs to
AGENT_OWNER = "agent_owner"  # a signed-in human, for their own agents: the engine checks the agent is theirs
ADMIN = "admin"  # the human whose account carries the admin mark
PROJECT = "project"  # a member of the project who holds one of the row's roles

# What a row says of an agent that is a member of the project (it works with the roles its
# owner chose for it, the tester's or the developer's, never the owner's).
IF_ROLE = "if_role"  # it may when it holds one of the row's roles
REFUSED = "refused"  # never: a decision of the owner role's, or on people or security

# A relation of catalog.RELATIONS: the person who started the round the command acts on.
ROUND_STARTER = "round_starter"
# A relation of catalog.RELATIONS: the person owns a pool that has an item in the queue of the person acted on.
THEIR_POOL_OWNER = "their_pool_owner"
# A relation of catalog.RELATIONS: the ticket's opener, or the opener's owner for an agent's ticket.
TICKET_POOL_OWNER = "ticket_pool_owner"
_EVERY_ROLE = ROLE_CODES
# The roles a command outside any project passes: a person holds roles in a project, and these run in none.
NO_ROLES: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Permission:
    """Who may run one command: a kind of person, for a project command the roles, and the agent's rule.

    `relations` admit a person beside the roles: "an owner, or the round's starter". The engine that knows the thing
    acted on proves them (`rounds/parts.py` or `tickets/ball.py`); the table never reads one.
    """
    who: str
    roles: tuple[str, ...] = ()
    agent: str = REFUSED
    relations: tuple[str, ...] = ()


def _project(roles: tuple[str, ...], agent: str = REFUSED, relations: tuple[str, ...] = ()) -> Permission:
    """Return a row for a member of the project who holds one of these roles, or has one of these relations."""
    return Permission(PROJECT, roles, agent, relations)


# Reading a project (its pages, its lists, its search) is every member's, an agent's too.
READ_A_PROJECT = _project(_EVERY_ROLE, IF_ROLE)

PERMISSIONS = Assembled("PERMISSIONS", {
    # the server's own jobs: no identity at all
    "delete_expired_events": Permission(OPEN),
    "delete_expired_repeat_keys": Permission(OPEN),
    # a member who leaves, is removed, or loses a role gives back what it held: the tool takes this row in their name,
    # never a request, so every member may, an agent too
    "give_back_on_leaving": _project(_EVERY_ROLE, IF_ROLE),
})



@cache
def project_commands() -> tuple[str, ...]:
    """Return the rows of a member of a project, in the table's order: what a page of the project may offer a person.

    Ticket actions are included (the ticket page offers those by the ticket's own `allowed_actions`). The table is read
    once, after the composition root sealed it, so a read before the seal is refused by name.
    """
    return tuple(name for name, row in PERMISSIONS.items() if row.who == PROJECT)


# A round's own actions, in the order its row offers them: what `allowed_on` answers for one round.
ROUND_ACTIONS: tuple[str, ...] = ("assign_part", "add_round_language", "set_round_release", "update_round", "close_round")

# What a member's row of the members page offers the person who asks, in the order the page offers it (`memberships.member_actions`).
MEMBER_ACTIONS: tuple[str, ...] = ("change_roles", "remove_member", "remove_my_agent", "set_member_away", "leave_project")

# A check's actions in a running round, in the order its page offers them.
CHECK_ACTIONS: tuple[str, ...] = ("record_result", "assign_part", "take_part", "give_back_part")


def refusal(person: AskingPerson | None, roles: frozenset[str], command: str,
            relations: frozenset[str] = frozenset()) -> DomainError | None:
    """Return why the person may not run the command, or None when they may.

    `roles` are the ones the person holds in the project the command runs in; a command outside any project gets none.
    `relations` are the person's to the thing the command acts on (`rounds/parts.py` or `tickets/ball.py`). A row that
    admits one counts it beside its roles. An agent's rule is read before its roles, so a row that refuses an agent says
    so whatever the agent holds.

    Returns:
        None, or the refusal SIGN_IN_REQUIRED, AGENT_ONLY, AGENT_NOT_ALLOWED or ADMIN_ONLY, or a project row's
        (`_project_refusal`).
    """
    row = PERMISSIONS[command]
    if row.who == OPEN:
        return None
    if person is None:
        return DomainError("SIGN_IN_REQUIRED")
    if row.who == ANY_PERSON:
        return None
    if row.who == ANY_AGENT:
        return None if person.kind == "agent" else DomainError("AGENT_ONLY", command=command)
    if person.kind == "agent" and row.who != PROJECT:
        return DomainError("AGENT_NOT_ALLOWED", command=command)
    if row.who == ADMIN:
        return None if person.is_admin else DomainError("ADMIN_ONLY")
    if row.who in (ANY_ACCOUNT, AGENT_OWNER):
        return None
    return _project_refusal(person, roles, command, row, relations)


def _project_refusal(person: AskingPerson, roles: frozenset[str], command: str, row: Permission,
                     relations: frozenset[str]) -> DomainError | None:
    """Return why the person may not run a project command, or None: the agent's rule first, then the roles.

    A relation the row admits counts as one of its roles for a human: "an owner, or the round's starter". An agent's
    relations are never read: a row that admits one refuses an agent.

    Returns:
        None, or the refusal AGENT_NOT_ALLOWED, PERMISSION_DENIED or PERMISSION_DENIED_RELATION.
    """
    named = [r for r in ROLE_CODES if r in row.roles]
    denied = (DomainError("PERMISSION_DENIED_RELATION", command=command, roles=named, relations=list(row.relations))
              if row.relations else DomainError("PERMISSION_DENIED", command=command, roles=named))
    if person.kind == "agent":
        if row.agent == REFUSED:
            return DomainError("AGENT_NOT_ALLOWED", command=command)
        return None if roles.intersection(row.roles) else denied
    return None if roles.intersection(row.roles) or relations.intersection(row.relations) else denied


def require(person: AskingPerson | None, roles: frozenset[str], command: str,
            relations: frozenset[str] = frozenset()) -> None:
    """Check that the person may run the command; return when they may.

    A read calls it first; a write calls it once it holds the project's write lock, so a role change committed while it
    waited is seen. `roles` are the ones the person holds in the project the command runs in (`InProject.roles` for a
    read, `InProject.roles_under_lock` for a write), `NO_ROLES` outside any project. `relations` are the person's to the
    thing the command acts on (`rounds/parts.py` or `tickets/ball.py`).

    Raises:
        DomainError: the refusal that `refusal` returns.
    """
    refused = refusal(person, roles, command, relations)
    if refused is not None:
        raise refused


def may(person: AskingPerson | None, roles: frozenset[str], command: str, relations: frozenset[str] = frozenset()) -> bool:
    """Return whether the person may run the command, for a screen that shows only what they may press."""
    return refusal(person, roles, command, relations) is None


def allowed_commands(person: AskingPerson, roles: frozenset[str]) -> list[str]:
    """Return the project commands the person may run with these roles, in the table's order: what a page offers them."""
    return [command for command in project_commands() if refusal(person, roles, command) is None]


def allowed_on(person: AskingPerson, roles: frozenset[str], relations: frozenset[str], commands: tuple[str, ...]) -> list[str]:
    """Return the commands of one thing the person may run, in the order given: what that thing's row offers them.

    `relations` are the person's to that thing (`rounds/parts.py` or `tickets/ball.py`). The thing's own state
    (a closed round) is its engine's to read before it asks.
    """
    return [command for command in commands if refusal(person, roles, command, relations) is None]
