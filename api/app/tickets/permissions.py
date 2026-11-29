"""Tickets’ permission rows for reading, opening and acting on a ticket, and for the server’s scan of agents’ stalls.

The composition root hands these rows to the assembled table before sealing it.
"""
from app.infrastructure.catalog import DEVELOPER_ROLE, OWNER_ROLE, ROLE_CODES, TESTER_ROLE
from app.infrastructure.permissions import IF_ROLE, OPEN, PROJECT, READ_A_PROJECT, TICKET_POOL_OWNER, Permission

PERMISSIONS: dict[str, Permission] = {
    # the server's own scan: no person runs it
    "tell_agent_stalls": Permission(OPEN),
    "set_fixer_does_not_judge": Permission(PROJECT, (OWNER_ROLE,)),
    "ticket_page": READ_A_PROJECT,
    "follow_ticket": READ_A_PROJECT,  # Whoever reads a ticket may follow it, with no comment
    "unfollow_ticket": READ_A_PROJECT,  # Whoever reads a ticket may stop following it
    "ticket_read": READ_A_PROJECT,
    "ticket_list": READ_A_PROJECT,
    "board": READ_A_PROJECT,
    "closed_tickets": READ_A_PROJECT,
    # "Open a ticket, and set the severity": every role, an agent that holds a role too
    "create_ticket": Permission(PROJECT, ROLE_CODES, IF_ROLE),
    # the command only lets a member in: what an action needs is the action's own row, below
    "act_on_ticket": Permission(PROJECT, ROLE_CODES, IF_ROLE),
    # ── the ticket's actions: each row of `transitions.TRANSITIONS` names one of these. An agent never runs `assign`,
    # `give_back`, `close`, `defer`, `reopen` or `set_priority` ──
    # "Ask for information, or comment": every role, an agent too
    "comment": Permission(PROJECT, ROLE_CODES, IF_ROLE),
    "request_info": Permission(PROJECT, ROLE_CODES, IF_ROLE),
    # "Start a ticket, mark it ready": the developer, an agent that holds the role
    "start_fix": Permission(PROJECT, (DEVELOPER_ROLE,), IF_ROLE),
    "ready_for_retest": Permission(PROJECT, (DEVELOPER_ROLE,), IF_ROLE),
    # "Pause a ticket in progress, and resume it": its holder, a developer; an agent that holds the role
    "pause": Permission(PROJECT, (DEVELOPER_ROLE,), IF_ROLE),
    "resume": Permission(PROJECT, (DEVELOPER_ROLE,), IF_ROLE),
    # "Assign a ticket from a ticket pool": an owner, or the pool's owner; never an agent
    "assign": Permission(PROJECT, (OWNER_ROLE,), relations=(TICKET_POOL_OWNER,)),
    # "Take, for themself, a ticket that no one holds or that waits in an away person's queue": the developer
    "take": Permission(PROJECT, (DEVELOPER_ROLE,), IF_ROLE),
    # "Give it back with a written reason": the assignee, a developer; never an agent, which comments and leaves the
    # give back to its owner
    "give_back": Permission(PROJECT, (DEVELOPER_ROLE,)),
    # "Product verdict: intended behaviour, duplicate, won't fix, deferred": the owner, never an agent. The close is
    # the owner's too, and so is the reopening that takes a verdict back.
    "close": Permission(PROJECT, (OWNER_ROLE,)),
    "defer": Permission(PROJECT, (OWNER_ROLE,)),
    "reopen": Permission(PROJECT, (OWNER_ROLE,)),
    "set_priority": Permission(PROJECT, (OWNER_ROLE,)),  # "Set the priority"
    "set_severity": Permission(PROJECT, ROLE_CODES, IF_ROLE),  # "Open a ticket, and set the severity"
    # "Retest verdict: fixed or not fixed, done or not done": the tester whose queue holds the retest (the lock); an agent that holds the tester role too
    "retest_verdict": Permission(PROJECT, (TESTER_ROLE,), IF_ROLE),
}
