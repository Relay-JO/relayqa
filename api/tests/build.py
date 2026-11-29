"""The one way a test builds its data: each method one command, as the person the product lets run it.

A method opens the command's own world and commits, as a request does, so the state is posted as on any write and the
state check holds. It answers the command's answer: a test reads `.id` and `.code`. Defaults are what a test does not
read. Nothing joins this file without a docstring that says what it builds and its test in
tests/commands/test_build.py. Beside it sit the reads more than one folder of tests needs:
`proven`, `person_id`, `attachment_answer`, `attachment_files` and `set_mail_server`.
"""
from collections.abc import Sequence
from datetime import date, datetime

from sqlalchemy import select

from app.infrastructure import config
from app.identity.proven import ProvenPerson, person_of_session
from app.projects.world import InProject, answer_once, in_project
from app.infrastructure.sessions import across_projects, outside_projects
from app.identity import commands as commands_identity
from app.admin import commands as commands_admin
from app.projects import commands as commands_projects
from app.workflows import settings as workflows_settings
from app.rounds import commands as commands_rounds
from app.workflows import accounts as workflows_accounts
from app.workflows import projects as workflows_projects
from app.tickets import commands as commands_tickets
from app.checks import commands as commands_checks
from app.identity.shapes import SignedIn
from app.infrastructure.db import utcnow
from app.infrastructure.errors import DomainError
from app.identity.models import Account, Person
from app.projects.registry import project_id_for
from app.checks.shapes import CheckBatch
from app.projects.shapes import EnvironmentIn, ProductLanguageIn, ProjectCreate, RolesIn
from app.admin.shapes import EmailOnIn, ResetLinkOut, SignUpLinkMade, ToolSettings
from app.views.shapes import EnvironmentOut, ProductLanguageOut, ReleasePage, ResultRecorded
from app.tickets.shapes import TicketAction, TicketCreate, TicketOut
from app.rounds.shapes import PartAssign, PartGiveBack, PartIn, ResultIn, RoundCreate, RoundOut, RoundScopeIn
from app.checks.shapes import (
    CheckCreate,
    CheckOut,
    CheckUpdate,
    NodeCreate,
    NodeOut,
    PrerequisiteIn,
    StepIn,
)
from app.releases.shapes import ReleaseIn, VerdictIn
from app.projects.shapes import (
    AgentDrafts,
    AgentName,
    AgentOut,
    InvitationLinkOut,
    InviteByLinkIn,
    InviteIn,
    ProjectUpdate,
)
from app.identity.shapes import FirstRunIn, InvitationAccountIn, MailServerIn, MeOut, ProfileUpdate, SignIn
from app.projects import memberships
from app.identity.accounts import hash_password
from app.views import commands as commands_views
from app.workflows import members as workflows_members
from app.workflows import checks as workflows_checks
from app.workflows import record_result as workflows_record_result
from app.workflows import releases as workflows_releases
from app.workflows import rounds as workflows_rounds

# The key of the test people's agent: the owner's agent, as the migrated developer is on the real tool.
AGENT_KEY = "developer"

# The people a test project starts with: (key, name, roles in the project). The owner decides and checks, the
# developer, a human, fixes, and the agent is the owner's, a developer too: each holds what the tests name them for, so
# a refusal by role can be proven. A test that needs another person adds them with `build.person`.
PEOPLE = (("owner", "ليث", ("owner", "tester")), ("dev", "المبرمج", ("developer",)),
          (AGENT_KEY, "المطوّر", ("developer",)))

# The defaults a test does not read: what a section, a branch or a check holds when a test names nothing, and the
# ticket's own two.
SECTION_TITLE = "المستخدمون"     # a section's title
BRANCH_TITLE = "شاشة"            # a branch's title
CHECK_ELEMENT = "كلمة المرور"    # a check's element
CHECK_ACTION = "اكتب 3 أحرف"     # a check's action
CHECK_EXPECTED = "رسالة رفض"     # a check's expected result
TICKET_TITLE = "لا يحفظ"         # tests/entries/mcp_door/test_door.py's title
TICKET_STEPS = "1. افتح الشاشة"  # tests/entries/mcp_door/test_door.py's steps_to_reproduce
AGENT_TEXT = "نصّ الوكيل"  # tests/commands/test_pools.py's _agent_starts' body: an agent's act needs a text
PREREQUISITE_TITLE = "حساب تجريبي"  # tests/entries/mcp_door/test_door.py::test_an_agent_ticks_a_prerequisite's title
PRODUCT_LANGUAGE = "العربية"     # the first language the product-language results tests add (`langs`)

# The id no person has: a world opened for it is a world opened for nobody.
NO_PERSON_ID = 0

# The password of the accounts `Build.admin` and `Build.newcomer` make.
PASSWORD = "correct horse battery"

# A 1x1 image: the smallest file the attachments accept.
PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82")


def add_person(key: str, name: str) -> int:
    """Add a person with this key unless one exists, and return their id. A fresh database holds no people.

    The agent's key is added as the agent of the person "owner", who is added first when missing; every other key is a
    human.
    """
    from sqlalchemy import select

    from app.infrastructure.sessions import outside_projects
    from app.identity.models import Person

    owner_id = add_person("owner", "ليث") if key == AGENT_KEY else None
    with outside_projects() as session:
        person = session.scalar(select(Person).where(Person.key == key))
        if person is None:
            person = Person(key=key, name=name, kind="agent" if owner_id else "human", owner_id=owner_id)
            session.add(person)
            session.flush()
        return person.id


def person_id(key: str | None) -> int:
    """Return the id of the person with this key, or NO_PERSON_ID for no key and for a key no person has.

    An entry proves who the request is (`deps.who`) and hands the command a proven person; a test names the person by
    their key.
    """
    if key is None:
        return NO_PERSON_ID
    with outside_projects() as session:
        return session.scalar(select(Person.id).where(Person.key == key)) or NO_PERSON_ID


def _synthetic_write(ctx: InProject, key: str) -> int:
    """Stand in for a write: answer the key's length, so a test keeps a repeat key without any rule's help."""
    return len(key)


def proven(who="owner", *, ip=None, lang="en", session_id=None) -> ProvenPerson:
    """Return a proven person for a test, made with no entry and no session.

    `who` is a person's key, a person's id, or None for nobody: a proven person whose id no person has.
    """
    return ProvenPerson(who if isinstance(who, int) else person_id(who), session_id, ip, lang)


def attachment_answer(slug: str, attachment_id: int) -> str:
    """Return "served" when the project's owner finds the attachment, else the code the refusal carries."""
    try:
        with in_project(slug, proven("owner")) as ctx:
            commands_projects.attachment_file(ctx, attachment_id)
    except DomainError as refusal:
        return refusal.code
    return "served"


def attachment_files(slug: str) -> list[str]:
    """Return the names of the files the project's attachments folder holds, sorted."""
    return sorted(path.name for path in config.project_attachments_dir(slug).glob("*"))


def set_mail_server(admin: ProvenPerson, *, on: bool = True, address: str = "https://qa.example.com",
                    now: datetime | None = None) -> None:
    """Save a mail server as the admin, and turn email on unless told not to, at `now` when given."""
    commands_admin.save_mail_server(admin, MailServerIn(tool_address=address, host="smtp.example.com", port=587,
                                                        security="starttls", user_name="qa", password="secret",
                                                        sender="qa@example.com"))
    if on:
        commands_admin.set_email_on(admin, EmailOnIn(on=True), now=now)


def new_project(slug: str, name: str) -> None:
    """Create a project as the owner of PEOPLE, leave the owner their roles, then give each other person theirs.

    The owner's roles are set first: the agents of a human who loses a role lose it too, so the owner's agent set
    after would lose its developer role.
    """
    ids = {key: add_person(key, person) for key, person, _roles in PEOPLE}
    (owner_key, _name, owner_roles), *others = PEOPLE
    owner = proven(ids[owner_key])
    workflows_projects.create_project(owner, ProjectCreate(slug=slug, name=name))
    with in_project(slug, owner) as ctx:
        workflows_members.change_roles(ctx, ids[owner_key], RolesIn(roles=list(owner_roles)))
    with across_projects() as session:
        project_id = project_id_for(session, slug)
        for key, _name, roles in others:
            memberships.add_member(session, project_id, ids[key], roles)


class Build:
    """Build a test's data in one project, each method one command (the module's table)."""

    def __init__(self, slug: str):
        """Bind the build to the project with this slug."""
        self.slug = slug

    def _as(self, who: str):
        """Open the project's world for the person with this key: the command's own transaction."""
        return in_project(self.slug, proven(who))

    def section(self, title: str = SECTION_TITLE, prefix: str = "USR", *, checks: Sequence[str] = (),
                who: str = "dev") -> NodeOut:
        """Create a section at the tree's top as the person, with a check for each element named."""
        with self._as(who) as ctx:
            node = commands_checks.create_node(ctx, NodeCreate(title=title, code_prefix=prefix))
        for element in checks:
            self.check(node.id, element)
        return node

    def branch(self, parent: int, title: str = BRANCH_TITLE, *, checks: Sequence[str] = (), **fields) -> NodeOut:
        """Create a branch under the parent as the developer, with a check for each element named.

        `fields` are the rest of `NodeCreate` (`description`, `position`).
        """
        with self._as("dev") as ctx:
            node = commands_checks.create_node(ctx, NodeCreate(parent_id=parent, title=title, **fields))
        for element in checks:
            self.check(node.id, element)
        return node

    def node_active(self, node: int, active: bool, *, who: str = "dev") -> NodeOut:
        """Turn the section or branch on or off as the person."""
        with self._as(who) as ctx:
            return workflows_checks.set_node_active(ctx, node, active)

    def check(self, node: int, element: str = CHECK_ELEMENT, *, action: str = CHECK_ACTION,
              expected: str = CHECK_EXPECTED, check_type: str = "boundary", steps: Sequence[StepIn] = (),
              who: str = "dev", **fields) -> CheckOut:
        """Write a check at the node as the person: its `steps`, or one step of `action` and `expected`.

        `fields` are the rest of `CheckCreate` (`languages`, `product_language_ids`, `check_kind`).
        """
        data = CheckCreate(node_id=node, element=element, check_type=check_type,
                           steps=list(steps) or [StepIn(action=action, expected=expected)], **fields)
        with self._as(who) as ctx:
            return workflows_checks.create_check(ctx, data)

    def checks(self, node: int, *elements: str, action: str = CHECK_ACTION, expected: str = CHECK_EXPECTED,
               who: str = "dev", **fields) -> list[CheckOut]:
        """Write a check an element at the node in one batch as the person; an agent with drafts on drafts them.

        `fields` are the rest of `CheckCreate`.
        """
        return self.batch(*[(node, element) for element in elements], action=action, expected=expected, who=who,
                          **fields)

    def batch(self, *placed: tuple[int, str], action: str = CHECK_ACTION, expected: str = CHECK_EXPECTED,
              who: str = "dev", **fields) -> list[CheckOut]:
        """Write a check a (node, element) pair in one batch as the person, the nodes of any place; answer them in order.

        An agent with drafts on drafts them. `fields` are the rest of `CheckCreate`.
        """
        steps = [StepIn(action=action, expected=expected)]
        data = CheckBatch(checks=[CheckCreate(node_id=node, element=element, check_type="boundary", steps=steps,
                                              **fields) for node, element in placed])
        with self._as(who) as ctx:
            return workflows_checks.create_checks(ctx, data)

    def edit_check(self, code: str, *, who: str = "dev", **fields) -> CheckOut:
        """Edit the check as the person; `fields` are `CheckUpdate`'s. A changed text is a new version."""
        with self._as(who) as ctx:
            return workflows_checks.update_check(ctx, code, CheckUpdate(**fields))

    def check_active(self, code: str, active: bool, *, who: str = "dev") -> CheckOut:
        """Turn the check on or off as the person."""
        with self._as(who) as ctx:
            return workflows_checks.set_check_active(ctx, code, active)

    def person(self, key: str, *roles: str, name: str | None = None) -> int:
        """Add a human with this key, a member of the project with these roles when any; answer their id."""
        person = add_person(key, name or key)
        if roles:
            with across_projects() as session:
                memberships.add_member(session, project_id_for(session, self.slug), person, roles)
        return person

    def account(self, key: str, password: str | None = None) -> int:
        """Give the person with this key an account unless they have one; answer its id.

        A human signs in with an account, and the reads of their own (My projects, Home, My account) read it. The tool
        makes an account with a new person alone (the first run, a sign-up, an invitation), so the row is written here,
        an exception testing.md § 3 names. Its password is no password, unless the test gives one to sign in with.
        """
        with outside_projects() as session:
            person = session.scalar(select(Person.id).where(Person.key == key))
            account = session.scalar(select(Account).where(Account.person_id == person))
            if account is None:
                account = Account(person_id=person, email=f"{key}@example.com", lang="en", created_at=utcnow(),
                                  password_hash=hash_password(password) if password else "-")
                session.add(account)
                session.flush()
            return account.id

    def agent(self, owner: str, *roles: str, name: str = "Claude") -> str:
        """Create an agent of the owner's, a member with these roles when any (roles the owner holds); answer its key."""
        made = commands_projects.create_agent(proven(owner), AgentName(name=name))
        if roles:
            with self._as(owner) as ctx:
                commands_projects.add_my_agent(ctx, made.id, list(roles))
        with outside_projects() as session:
            return session.scalar(select(Person.key).where(Person.id == made.id))

    def add_agent(self, agent: str = AGENT_KEY, *roles: str) -> None:
        """Add the agent with this key to the project with these roles, as its owner: the owner holds the roles too."""
        agent_id, owner_id = self._agent_and_owner(agent)
        with in_project(self.slug, proven(owner_id)) as ctx:
            commands_projects.add_my_agent(ctx, agent_id, list(roles))

    def token(self, agent: str = AGENT_KEY) -> str:
        """Issue the agent with this key a new agent token as its owner, which revokes the one it held; answer the token.

        The owner needs an account (`build.account`) for the door to prove the token.
        """
        agent_id, owner_id = self._agent_and_owner(agent)
        return commands_projects.create_token(proven(owner_id), agent_id).token

    def revoke_token(self, agent: str = AGENT_KEY) -> AgentOut:
        """Revoke the agent's token as its owner; an agent that holds none stays as it is."""
        agent_id, owner_id = self._agent_and_owner(agent)
        return commands_projects.revoke_token(proven(owner_id), agent_id)

    def admin(self, name: str = "Root", email: str = "root@example.com") -> ProvenPerson:
        """Run the tool's first run, and answer its admin, signed in. The tool must hold no account yet."""
        commands_identity.make_setup_code()
        code = config.setup_code_file().read_text(encoding="utf-8").strip()
        signed = workflows_accounts.create_admin(FirstRunIn(setup_code=code, name=name, email=email,
                                                           password=PASSWORD), "en")
        return person_of_session(signed.token, ip=None, lang="en")

    def mail_server(self, admin: ProvenPerson | None = None, *, on: bool = True) -> ToolSettings:
        """Save a mail server as the admin, and turn email on unless told not to; answer the tool's settings.

        With no admin given, the tool's first run makes one (`admin`), so the tool must hold no account yet.
        """
        admin = admin or self.admin()
        set_mail_server(admin, on=on)
        return commands_admin.tool_settings(admin)

    def project(self, slug: str, name: str | None = None, *, alone: bool = False, who: str = "owner") -> "Build":
        """Create another project as alpha is made, with the people of PEOPLE; answer a build bound to it.

        With `alone`, the person `who` makes it and is its only member: the other people of PEOPLE exist, and are none
        of its.
        """
        if alone:
            for key, person, _roles in PEOPLE:
                add_person(key, person)
            workflows_projects.create_project(proven(who), ProjectCreate(slug=slug, name=name or slug))
        else:
            new_project(slug, name or slug)
        return Build(slug)

    def roles(self, key: str, *roles: str) -> None:
        """Set the roles the member with this key holds, as the project's owner."""
        with self._as("owner") as ctx:
            workflows_members.change_roles(ctx, person_id(key), RolesIn(roles=list(roles)))

    def invite(self, email: str, *roles: str, now: datetime | None = None) -> int:
        """Invite the person whose account has this email, with these roles, as the owner, at `now` when given; answer its id."""
        with self._as("owner") as ctx:
            return commands_projects.invite(ctx, InviteIn(email=email, roles=list(roles)), now=now).id

    def invite_link(self, *roles: str, now: datetime | None = None) -> InvitationLinkOut:
        """Make an invitation link with these roles (tester when none) as the owner, at `now` when given; answer it."""
        with self._as("owner") as ctx:
            return commands_projects.invite_by_link(ctx, InviteByLinkIn(roles=list(roles or ["tester"])), now=now)

    def newcomer(self, *roles: str, name: str = "Newcomer", email: str = "newcomer@example.com",
                 now: datetime | None = None) -> SignedIn:
        """Let a person with no account join by a new link with these roles, at `now` when given; answer their session.

        The account's password is PASSWORD, so a test signs in with it.
        """
        link = self.invite_link(*roles, now=now)
        return workflows_accounts.accept_invitation_with_account(
            link.token, InvitationAccountIn(name=name, email=email, password=PASSWORD), "en", now=now)

    def grant_owner(self, member: int) -> int:
        """Offer the member with this id the owner role, as the owner; answer the grant's id."""
        with self._as("owner") as ctx:
            return commands_projects.grant_owner(ctx, member).id

    def repeat_key(self, key: str, *, who: str = AGENT_KEY) -> int:
        """Keep a repeat key for the person, its write a stand-in that answers the key's length; answer it."""
        with self._as(who) as ctx:
            return answer_once(ctx, key, int, _synthetic_write, key)

    def sign_in(self, email: str, password: str, *, ip: str | None = None, now: datetime | None = None) -> SignedIn:
        """Sign in with the email and password at `now`, when given; answer the session opened."""
        return workflows_accounts.sign_in(SignIn(email=email, password=password), ip=ip, now=now)

    def sign_up_link(self, *, who: str) -> SignUpLinkMade:
        """Make a sign-up link as the admin with this key."""
        return commands_admin.make_sign_up_link(proven(who))

    def reset_link(self, person: int, *, who: str) -> ResetLinkOut:
        """Give the person with this id a reset link, as the admin with this key."""
        return commands_admin.give_reset_link(proven(who), person)

    def profile(self, key: str, **fields) -> MeOut:
        """Change the person's own profile; `fields` are `ProfileUpdate`'s. The person gets an account first."""
        self.account(key)
        return workflows_accounts.update_profile(proven(key), ProfileUpdate(**fields))

    def link_repo(self, url: str | None) -> None:
        """Set the link of the project's code repo, as its owner."""
        with self._as("owner") as ctx:
            commands_projects.update_project(ctx, ProjectUpdate(repo_url=url))

    def environment(self, name: str = "Chrome") -> int:
        """Add an environment to the project as its owner; answer its id."""
        with self._as("owner") as ctx:
            return workflows_settings.add_environment(ctx, EnvironmentIn(name=name)).id

    def environment_active(self, environment: int, active: bool) -> EnvironmentOut:
        """Turn the environment on or off as the project's owner."""
        with self._as("owner") as ctx:
            return workflows_settings.set_environment_active(ctx, environment, active)

    def product_language(self, name: str = PRODUCT_LANGUAGE) -> int:
        """Add a product language to the project as its owner; answer its id."""
        with self._as("owner") as ctx:
            return workflows_settings.add_product_language(ctx, ProductLanguageIn(name=name)).id

    def product_language_active(self, language: int, active: bool) -> ProductLanguageOut:
        """Turn the product language on or off as the project's owner."""
        with self._as("owner") as ctx:
            return workflows_settings.set_product_language_active(ctx, language, active)

    def release(self, name: str = "2.4", *, target_date: date | None = None) -> int:
        """Create a release as the project's owner, with its target date when given; answer its id."""
        with self._as("owner") as ctx:
            return workflows_releases.create_release(ctx, ReleaseIn(name=name, target_date=target_date)).id

    def verdict(self, release: int, verdict: str = "ready", reason: str | None = None) -> ReleasePage:
        """Give the release its readiness verdict as the project's owner."""
        with self._as("owner") as ctx:
            return workflows_releases.give_verdict(ctx, release, VerdictIn(verdict=verdict, reason=reason))

    def mark_released(self, release: int) -> ReleasePage:
        """Mark the release released as the project's owner: its rounds closed and its verdict "ready"."""
        with self._as("owner") as ctx:
            return workflows_releases.mark_released(ctx, release)

    def prerequisite(self, node: int, title: str = PREREQUISITE_TITLE, *, location: str | None = None) -> int:
        """Write a prerequisite on the node as the developer, with its location when given; answer its id."""
        with self._as("dev") as ctx:
            return commands_checks.add_prerequisite(ctx, node, PrerequisiteIn(title=title, location=location)).id

    def root_prerequisite(self, title: str = PREREQUISITE_TITLE, *, location: str | None = None) -> int:
        """Write a prerequisite of the project's own, which reaches every place, as the developer; answer its id."""
        with self._as("dev") as ctx:
            return commands_checks.add_root_prerequisite(ctx, PrerequisiteIn(title=title, location=location)).id

    def prerequisite_active(self, prerequisite: int, active: bool) -> None:
        """Turn the prerequisite on or off as the developer."""
        with self._as("dev") as ctx:
            commands_checks.set_prerequisite_active(ctx, prerequisite, active)

    def rounds(self, *, environments: Sequence[int] = (), build: str | None = None,
               scope: RoundScopeIn | None = None, release: int | None = None, name: str | None = None,
               note: str | None = None, who: str = "owner") -> list[RoundOut]:
        """Start rounds as the person, one an environment named (one with none named), with the note when given."""
        data = RoundCreate(name=name, note=note, environment_ids=list(environments), build=build, release_id=release,
                           scope=scope or RoundScopeIn())
        with self._as(who) as ctx:
            return commands_rounds.start_rounds(ctx, data)

    def round(self, *, environments: Sequence[int] = (), build: str | None = None,
              scope: RoundScopeIn | None = None, release: int | None = None, name: str | None = None,
              note: str | None = None, who: str = "owner") -> RoundOut:
        """Start exactly one round as the person, with the note when given, and answer it."""
        started = self.rounds(environments=environments, build=build, scope=scope, release=release, name=name,
                              note=note, who=who)
        assert len(started) == 1, f"build.round started {len(started)} rounds: name one environment at most"
        return started[0]

    def take(self, round_id: int, code: str | None = None, *, node: int | None = None, who: str = "owner") -> RoundOut:
        """Take one check or one place of the round into the person's queue, or the whole round with neither."""
        with self._as(who) as ctx:
            return commands_rounds.take_part(ctx, round_id, PartIn(check_code=code, node_id=node))

    def give_back(self, round_id: int, code: str | None = None, *, node: int | None = None, reason: str = "x",
                  who: str = "owner") -> RoundOut:
        """Give back a check or a place of the person's queue to the round's pool, with a reason."""
        with self._as(who) as ctx:
            return commands_rounds.give_back_part(ctx, round_id, PartGiveBack(check_code=code, node_id=node,
                                                                              reason=reason))

    def assign(self, round_id: int, person: int, code: str | None = None, *, node: int | None = None,
               who: str = "owner") -> RoundOut:
        """Assign a check or a place of the round to the person with this id."""
        with self._as(who) as ctx:
            return commands_rounds.assign_part(ctx, round_id, PartAssign(check_code=code, node_id=node,
                                                                         person_id=person))

    def enter(self, round_id: int, *, who: str = "owner") -> RoundOut:
        """Put the round in the person's view."""
        with self._as(who) as ctx:
            return commands_rounds.enter_round(ctx, round_id)

    def result(self, round_id: int, code: str, result: str = "pass", *, who: str = "owner", **fields) -> ResultRecorded:
        """Record a result as the person, taking the check first when it is not in their queue."""
        data = ResultIn(result=result, **fields)
        try:
            with self._as(who) as ctx:
                return workflows_record_result.record_result(ctx, round_id, code, data)
        except DomainError as refusal:
            if refusal.code != "CHECK_NOT_TAKEN":
                raise
        self.take(round_id, code, who=who)
        with self._as(who) as ctx:
            return workflows_record_result.record_result(ctx, round_id, code, data)

    def close(self, round_id: int, *, who: str = "owner") -> RoundOut:
        """Close the round as the person."""
        with self._as(who) as ctx:
            return workflows_rounds.close_round(ctx, round_id)

    def tick(self, round_id: int, prerequisite: int, ticked: bool = True, *, who: str = "owner") -> None:
        """Tick or untick the prerequisite in the round as the person."""
        with self._as(who) as ctx:
            commands_rounds.tick_prerequisite(ctx, round_id, prerequisite, ticked)

    def ticket(self, *, kind: str = "bug", title: str = TICKET_TITLE, node: int | None = None, check: str | None = None,
               severity: str = "major", steps: str = TICKET_STEPS, who: str = "owner", **fields) -> str:
        """Open a ticket by hand as the person; a bug carries its steps. Answer its code."""
        bug = {"steps_to_reproduce": steps} if kind == "bug" else {}
        data = TicketCreate(kind=kind, title=title, severity=severity, node_id=node, check_code=check, **bug, **fields)
        with self._as(who) as ctx:
            return commands_tickets.create_ticket(ctx, data).code

    def act(self, code: str, action: str, *, who: str = "dev", **fields) -> TicketOut:
        """Take an action on the ticket as the person; `fields` are what the action carries."""
        with self._as(who) as ctx:
            return commands_tickets.act_on_ticket(ctx, code, TicketAction(action=action, **fields))

    def mark_ready(self, code: str, *, who: str = AGENT_KEY, commit_ref: str = "abc", body: str = AGENT_TEXT) -> TicketOut:
        """Mark the ticket ready for its retest as the person, once they have read it.

        An agent's ready is refused while the ticket holds an event it has not read; a person's read writes nothing.
        """
        with self._as(who) as ctx:
            commands_tickets.ticket_read(ctx, code)
        return self.act(code, "ready_for_retest", who=who, commit_ref=commit_ref, body=body)

    def drafts_on(self, agent: str = AGENT_KEY) -> AgentOut:
        """Turn the agent's draft setting on as its owner."""
        return self._set_drafts(agent, True)

    def drafts_off(self, agent: str = AGENT_KEY) -> AgentOut:
        """Turn the agent's draft setting off as its owner."""
        return self._set_drafts(agent, False)

    def waiting_drafts(self, node: int) -> dict:
        """Write four waiting batches of one draft each by the owner's agent at the node; answer the ids they name.

        The agent's drafts are on for the four writes alone: left on, a check the agent writes would be a draft.
        """
        self.drafts_on()
        ids = [self.checks(node, f"Draft {n}", action="Open", expected="Visible", who=AGENT_KEY)[0].draft_id
               for n in range(4)]
        self.drafts_off()
        self.account("owner")  # the bell is read by a person with an account
        (newest, *_older) = [line.facts.batch_id for line in
                             commands_views.my_notifications(proven("owner")).notifications
                             if line.kind == "drafts_written"]
        return dict(draft_accept=ids[0], draft_edit=ids[1], draft_reject=ids[2], draft_batch=newest)

    def _agent_and_owner(self, agent: str) -> tuple[int, int]:
        """Return the id of the agent with this key and the id of its owner."""
        with outside_projects() as session:
            made = session.scalar(select(Person).where(Person.key == agent))
            return made.id, made.owner_id

    def _set_drafts(self, agent: str, on: bool) -> AgentOut:
        """Set the draft setting of the agent with this key, as its owner."""
        agent_id, owner_id = self._agent_and_owner(agent)
        return commands_projects.set_agent_drafts(proven(owner_id), agent_id, AgentDrafts(on=on))

    def attachment(self, name: str = "synthetic.png", content: bytes = PNG, *, who: str = "owner") -> int:
        """Upload a file as the person; answer its id."""
        with self._as(who) as ctx:
            return commands_projects.upload(ctx, content, "image/png", name).id
