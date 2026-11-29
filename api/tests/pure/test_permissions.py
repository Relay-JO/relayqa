"""The permissions table: one row for each command and each ticket action, a test of
every kind of row's refusal and of its positive twin, and the agent's limits. A test that calls a command by name lives
in tests/commands; these read the table directly."""
import pytest

from app.infrastructure import permissions
from app.infrastructure.catalog import ROLE_CODES
from app.tickets.transitions import TRANSITIONS
from app.infrastructure.i18n import LABELS
from app.identity.models import Person
from app.infrastructure.permissions import (
    ADMIN,
    AGENT_OWNER,
    ANY_ACCOUNT,
    ANY_AGENT,
    ANY_PERSON,
    IF_ROLE,
    OPEN,
    PERMISSIONS,
    PROJECT,
    REFUSED,
    allowed_commands,
    project_commands,
)
from tests.app_source import public_commands


def _person(kind: str = "human", *, admin: bool = False) -> Person:
    """Return a person that is not saved: the table reads their kind and their admin mark, nothing else."""
    return Person(key=kind, name=kind, kind=kind, is_admin=admin)


def _refusal(person, roles, command) -> str | None:
    """Return the code the table refuses with, or None when it admits."""
    refused = permissions.refusal(person, frozenset(roles), command)
    return refused.code if refused else None


def _rows(condition) -> list:
    """Return the commands whose row meets the condition, or one case that fails by name when no row does.

    A test over a kind of row asserts first that its case is a command: a kind no row holds is not skipped.
    """
    found = [name for name, row in PERMISSIONS.items() if condition(row)]
    return found or [pytest.param(None, id="no-row-of-this-kind")]


def _outside(row) -> list[str]:
    """Return the roles the row does not name."""
    return [role for role in ROLE_CODES if role not in row.roles]


def _named(row) -> list[str]:
    """Return the roles the row names, in the catalog's order: the order a refusal names them."""
    return [role for role in ROLE_CODES if role in row.roles]


# ── the table covers everything ──


def test_every_command_has_a_permission_row():
    commands = {name for _, name in public_commands()}
    # a ticket action names a lifecycle row; the row's command is what the table keys (the four verdicts share one)
    actions = {row.command for row in TRANSITIONS.values()}
    assert len(commands) > 40 and len(actions) >= 10, "the guard found almost no commands: it read the wrong thing"
    assert not (commands | actions) - set(PERMISSIONS), \
        f"commands and ticket actions with no row: {sorted((commands | actions) - set(PERMISSIONS))}"
    assert not set(PERMISSIONS) - (commands | actions), \
        f"rows for commands that no longer exist: {sorted(set(PERMISSIONS) - (commands | actions))}"


def test_every_command_has_a_name_in_both_languages():
    # a refusal names the command by this name: a command with none would show its code
    names = LABELS["commands"]
    assert not set(PERMISSIONS) - set(names), f"commands with no name: {sorted(set(PERMISSIONS) - set(names))}"
    assert [command for command in PERMISSIONS if not (names[command]["en"] and names[command]["ar"])] == []
    assert len({names[command]["en"] for command in PERMISSIONS}) == len(PERMISSIONS), "two commands share a name"


# ── every kind of row refuses, and its positive twin admits ──


@pytest.mark.parametrize("command", _rows(lambda row: row.who == OPEN))
def test_an_open_row_admits_everyone(command):
    assert command, "no row of this kind"
    # no identity is asked, so there is nothing to refuse: it admits no one in particular and everyone
    assert [_refusal(who, [], command) for who in (None, _person(), _person("agent"))] == [None, None, None]


@pytest.mark.parametrize("command", _rows(lambda row: row.who == ANY_PERSON))
def test_a_row_for_any_person_asks_a_sign_in_and_admits_a_human_and_an_agent(command):
    assert command, "no row of this kind"
    assert _refusal(None, [], command) == "SIGN_IN_REQUIRED"
    assert [_refusal(who, [], command) for who in (_person(), _person("agent"))] == [None, None]


@pytest.mark.parametrize("command", _rows(lambda row: row.who in (ANY_ACCOUNT, AGENT_OWNER)))
def test_a_row_for_an_account_asks_a_sign_in_and_admits_a_human_but_no_agent(command):
    assert command, "no row of this kind"
    assert _refusal(None, [], command) == "SIGN_IN_REQUIRED"
    assert _refusal(_person("agent"), list(ROLE_CODES), command) == "AGENT_NOT_ALLOWED"
    assert _refusal(_person(), [], command) is None


@pytest.mark.parametrize("command", _rows(lambda row: row.who == ANY_AGENT))
def test_a_row_for_any_agent_asks_a_sign_in_and_admits_an_agent_but_no_human(command):
    assert command, "no row of this kind"
    assert _refusal(None, [], command) == "SIGN_IN_REQUIRED"
    assert _refusal(_person(), [], command) == "AGENT_ONLY"
    assert _refusal(_person("agent"), [], command) is None


@pytest.mark.parametrize("command", _rows(lambda row: row.who == ADMIN))
def test_an_admin_row_admits_an_admin_alone(command):
    assert command, "no row of this kind"
    assert [_refusal(who, [], command) for who in (None, _person(), _person("agent"))] == [
        "SIGN_IN_REQUIRED", "ADMIN_ONLY", "AGENT_NOT_ALLOWED"]
    assert _refusal(_person(admin=True), [], command) is None


# ── a project row: the roles, the relations, and the agent's rule ──

PROJECT_ROWS = _rows(lambda row: row.who == PROJECT)
RELATION_ROWS = _rows(lambda row: row.who == PROJECT and row.relations)
REFUSED_ROWS = _rows(lambda row: row.who == PROJECT and row.agent == REFUSED)
IF_ROLE_ROWS = _rows(lambda row: row.who == PROJECT and row.agent == IF_ROLE)


@pytest.mark.parametrize("command", PROJECT_ROWS)
def test_a_project_row_names_a_role(command):
    assert command, "no row of this kind"
    assert PERMISSIONS[command].roles != ()


@pytest.mark.parametrize("command", PROJECT_ROWS)
def test_a_project_row_gives_an_agent_one_of_two_rules(command):
    assert command, "no row of this kind"
    assert PERMISSIONS[command].agent in (REFUSED, IF_ROLE)


@pytest.mark.parametrize("command", PROJECT_ROWS)
def test_a_project_row_asks_a_sign_in(command):
    assert command, "no row of this kind"
    assert _refusal(None, [], command) == "SIGN_IN_REQUIRED"


# Mutation: make `permissions.refusal` admit any human on a project row; this fails once a row.
@pytest.mark.parametrize("command", PROJECT_ROWS)
def test_a_project_row_refuses_a_human_with_none_of_its_roles_naming_the_command_and_the_roles(command):
    assert command, "no row of this kind"
    row = PERMISSIONS[command]
    # a human who holds roles the row does not name, or none at all (no role in the project), is refused
    refused = [permissions.refusal(_person(), frozenset(held), command) for held in (_outside(row), [])]
    assert {r.code if r else None for r in refused} <= {"PERMISSION_DENIED", "PERMISSION_DENIED_RELATION"}
    assert [(r.params["command"], r.params["roles"]) for r in refused] == [(command, _named(row))] * 2


@pytest.mark.parametrize("command", PROJECT_ROWS)
def test_each_role_of_a_project_row_admits_a_human(command):
    assert command, "no row of this kind"
    row = PERMISSIONS[command]
    assert [_refusal(_person(), [role], command) for role in row.roles] == [None] * len(row.roles)


@pytest.mark.parametrize("command", RELATION_ROWS)
def test_a_relation_admits_a_human_with_no_role_of_the_row(command):
    assert command, "no row of this kind"
    row = PERMISSIONS[command]
    admitted = [permissions.refusal(_person(), frozenset(_outside(row)), command, frozenset({relation}))
                for relation in row.relations]
    assert admitted == [None] * len(row.relations)


@pytest.mark.parametrize("command", RELATION_ROWS)
def test_a_row_with_relations_refuses_a_human_without_one_naming_them(command):
    assert command, "no row of this kind"
    row = PERMISSIONS[command]
    refused = permissions.refusal(_person(), frozenset(_outside(row)), command)
    assert (refused.code, refused.params["relations"]) == ("PERMISSION_DENIED_RELATION", list(row.relations))


@pytest.mark.parametrize("command", REFUSED_ROWS)
def test_an_agent_on_a_refused_row_is_refused_whatever_it_holds(command):
    assert command, "no row of this kind"
    assert _refusal(_person("agent"), list(ROLE_CODES), command) == "AGENT_NOT_ALLOWED"


@pytest.mark.parametrize("command", IF_ROLE_ROWS)
def test_an_agent_on_an_if_role_row_is_refused_without_the_role(command):
    assert command, "no row of this kind"
    row = PERMISSIONS[command]
    # an agent that holds other roles, and an agent that is no member
    assert [_refusal(_person("agent"), held, command) for held in (_outside(row), [])] == ["PERMISSION_DENIED"] * 2


@pytest.mark.parametrize("command", IF_ROLE_ROWS)
def test_an_agent_on_an_if_role_row_is_admitted_with_each_role(command):
    assert command, "no row of this kind"
    row = PERMISSIONS[command]
    assert [_refusal(_person("agent"), [role], command) for role in row.roles] == [None] * len(row.roles)


# ── the agent's table ──

# Each act of the agents' table, and the roles an agent must hold for it: none means never.
AGENT_TABLE = {
    # write a check, edit it, edit the tree, attach a file; rewrite an "unclear" check
    "create_check": {"tester", "developer"}, "update_check": {"tester", "developer"},
    "create_checks": {"tester", "developer"}, "rewrite_unclear_check": {"tester", "developer"},
    "set_check_active": {"tester", "developer"}, "create_node": {"tester", "developer"},
    "update_node": {"tester", "developer"}, "set_node_active": {"tester", "developer"},
    "add_prerequisite": {"tester", "developer"}, "add_root_prerequisite": {"tester", "developer"},
    "update_prerequisite": {"tester", "developer"}, "set_prerequisite_active": {"tester", "developer"},
    "upload": {"tester", "developer"},
    "start_rounds": {"tester"},
    "assign_part": set(),
    "take_part": {"tester"},
    "tick_prerequisite": {"tester"},
    "record_result": {"tester"},
    "close_round": set(),
    "create_ticket": {"tester", "developer"}, "set_severity": {"tester", "developer"},
    "take": {"developer"},
    "start_fix": {"developer"}, "ready_for_retest": {"developer"},
    "give_back": set(), "give_back_part": set(),
    "assign": set(),
    "comment": {"tester", "developer"}, "request_info": {"tester", "developer"},
    "retest_verdict": {"tester"},
    "set_priority": set(), "close": set(), "defer": set(), "reopen": set(),
    "create_release": set(), "update_release": set(), "give_verdict": set(), "mark_released": set(),
    "set_my_state": set(), "set_member_away": set(),
    # people, security, the project's settings
    "invite": set(), "change_roles": set(), "remove_member": set(), "grant_owner": set(), "leave_project": set(),
    "add_my_agent": set(), "add_environment": set(), "add_product_language": set(), "update_project": set(),
    "set_fixer_does_not_judge": set(),
}


def test_the_agents_table_names_every_act_it_governs():
    assert len(AGENT_TABLE) >= 45, "the golden table read too few acts"


# Mutation: let `start_rounds`' row admit an agent as a developer; this fails by its case.
@pytest.mark.parametrize("command", list(AGENT_TABLE))
def test_an_agent_may_do_what_its_roles_admit_and_nothing_of_the_owners(command):
    wanted = AGENT_TABLE[command]
    admitted = {role for role in ("tester", "developer") if _refusal(_person("agent"), [role], command) is None}
    assert admitted == wanted, command


@pytest.mark.parametrize("command", [command for command, wanted in AGENT_TABLE.items() if not wanted])
def test_an_agent_is_refused_an_act_no_role_admits_whatever_roles_it_holds(command):
    # the owner role never admits an agent to anything the table refuses it (it never holds one)
    assert _refusal(_person("agent"), list(ROLE_CODES), command) is not None


def test_a_row_with_a_relation_refuses_an_agent():
    # an agent's relations are never read: a row that admits one must refuse an agent by its rule
    with_relation = {name for name, row in PERMISSIONS.items() if row.relations}
    assert with_relation >= {"close_round", "assign_part", "assign", "set_member_away"}, "the guard read too few rows"
    assert not [name for name in with_relation if PERMISSIONS[name].agent != REFUSED]


# ── the refusal's words, and the commands a person may run ──


def test_a_relation_is_named_in_the_refusal_in_both_languages():
    refused = permissions.refusal(_person(), frozenset(["tester"]), "close_round")
    assert refused.message("en") == ("To close a round you need one of these roles in this project: Owner, or to be "
                                     "the round's starter")
    assert refused.message("ar") == "إغلاق جولة يحتاج أحد هذه الأدوار في هذا المشروع: مالك، أو أن تكون بادئ الجولة"


@pytest.mark.parametrize("roles", [{"owner"}, {"tester"}, {"developer"}, {"owner", "tester"}])
def test_the_allowed_commands_are_the_ones_not_refused(roles):
    assert len(project_commands()) > 50, "the guard read too few project commands"
    person = _person("human")
    allowed = allowed_commands(person, frozenset(roles))
    assert allowed == [c for c in project_commands() if permissions.refusal(person, frozenset(roles), c) is None]
    left = sorted(set(project_commands()) - set(allowed))
    assert [c for c in left if permissions.refusal(person, frozenset(roles), c) is None] == []


def test_the_refusal_names_the_command_and_the_roles_in_both_languages():
    refused = permissions.refusal(_person(), frozenset(["tester"]), "close")
    assert refused.message("en") == "To close you need one of these roles in this project: Owner"
    assert refused.message("ar") == "الإغلاق يحتاج أحد هذه الأدوار في هذا المشروع: مالك"
    # a command that is no ticket action is named too, never by its code
    edit = permissions.refusal(_person(), frozenset(), "update_node")
    assert edit.message("en").startswith("To edit a section or branch you need one of these roles")
    assert edit.message("ar").startswith("تعديل باب أو فرع يحتاج")
    both = permissions.refusal(_person(), frozenset(), "start_fix")
    assert both.params["roles"] == ["developer"]
