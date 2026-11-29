"""Rounds’ permission rows for reading and acting on a round and its parts.

The composition root hands these rows to the assembled table before sealing it.
"""
from app.infrastructure.catalog import OWNER_ROLE, TESTER_ROLE
from app.infrastructure.permissions import IF_ROLE, PROJECT, READ_A_PROJECT, ROUND_STARTER, Permission

# A running round's corrections (its release, its build, its languages): the owner and the tester, and no agent:
# they change what the round's results mean.
_ROUND = Permission(PROJECT, (OWNER_ROLE, TESTER_ROLE))
# "Start a round", "Tick a prerequisite": the owner and the tester, an agent that holds the tester role.
_START_A_ROUND = Permission(PROJECT, (OWNER_ROLE, TESTER_ROLE), IF_ROLE)

PERMISSIONS: dict[str, Permission] = {
    "next_check": READ_A_PROJECT,
    "unclear_queue": READ_A_PROJECT,
    "round_list": READ_A_PROJECT,
    # "Reading a project is every member's": entering a round chooses what one reads
    "enter_round": READ_A_PROJECT,
    "leave_round": READ_A_PROJECT,
    "round_sections": READ_A_PROJECT,
    "section_checks": READ_A_PROJECT,
    "start_rounds": _START_A_ROUND,  # "Create a round and assign its parts"
    # "Assign a round's parts or checks to testers": an owner, or the round's starter
    "assign_part": Permission(PROJECT, (OWNER_ROLE,), relations=(ROUND_STARTER,)),
    # "Take, for themself, a part or a check of a round that no one holds": the tester (an owner takes as a tester)
    "take_part": Permission(PROJECT, (TESTER_ROLE,), IF_ROLE),
    # "Give back with a written reason": the holder, a tester; the engine checks they hold it
    "give_back_part": Permission(PROJECT, (TESTER_ROLE,)),
    "set_round_release": _ROUND,  # a running round's release is corrected by whoever starts it
    "update_round": _ROUND,  # and so are its name and its build
    "add_round_language": _ROUND,  # a language joins a running round by whoever starts rounds
    "preview_round_language": _ROUND,  # the question before it
    "tick_prerequisite": _START_A_ROUND,
}
