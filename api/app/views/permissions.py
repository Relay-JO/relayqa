"""The read side's permission rows: the pages and reads a person, an account or an agent opens.

The composition root hands these rows to the assembled table before sealing it.
"""
from app.infrastructure.catalog import OWNER_ROLE, ROLE_CODES
from app.infrastructure.permissions import ANY_ACCOUNT, ANY_AGENT, ANY_PERSON, PROJECT, READ_A_PROJECT, Permission

PERMISSIONS: dict[str, Permission] = {
    # an agent lists the projects it belongs to (the plugin's tools read it); "Reading a project is every member's"
    "project_list": Permission(ANY_PERSON),
    "my_projects": Permission(ANY_ACCOUNT),
    "my_tasks": Permission(ANY_ACCOUNT),  # "My tasks": a human's own
    "agent_tasks": Permission(ANY_AGENT),  # "What do I have?": an agent's own line at the start of its session
    "home": Permission(ANY_ACCOUNT),  # "Home": a human's own
    "lookups": Permission(ANY_ACCOUNT),  # the catalog's names, shared by every project
    "my_sign_ins": Permission(ANY_ACCOUNT),  # "Read the security log": own sign-ins
    "my_notifications": Permission(ANY_ACCOUNT),  # the bell
    "project_security_log": Permission(PROJECT, (OWNER_ROLE,)),  # "Read the security log": the project's
    "member_list": READ_A_PROJECT,
    "bootstrap": READ_A_PROJECT,
    "counts": READ_A_PROJECT,
    "tile_card": READ_A_PROJECT,
    "tile_page": READ_A_PROJECT,
    "project_settings": READ_A_PROJECT,
    "release_list": READ_A_PROJECT,
    "release_rounds": READ_A_PROJECT,
    "release_page": READ_A_PROJECT,
    "round_page": READ_A_PROJECT,
    "check_page": READ_A_PROJECT,
    "check_history": READ_A_PROJECT,
    "check_read": READ_A_PROJECT,
    "search": READ_A_PROJECT,
    "compare": READ_A_PROJECT,
    "node_page": READ_A_PROJECT,
    "place_checks": READ_A_PROJECT,
    "place_closed_tickets": READ_A_PROJECT,
    "library": READ_A_PROJECT,
    "draft_review": Permission(PROJECT, ROLE_CODES),
}
