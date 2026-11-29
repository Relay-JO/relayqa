"""The tool's commands.

Run inside the container (docker compose exec app python -m app.cli …) or from api/ with RELAYQA_DATABASE_URL set. Every command
prints what it did, and exits 1 with the reason when it refuses.
"""
import argparse
import base64
import json
import secrets
import sys
import zipfile
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text

from app import composition as composition  # first: it seals the tables the files below read
from app.infrastructure import config
from app.infrastructure.addresses import address_of
from app.infrastructure.catalog import RESET_HOURS, TOOL_NAME
from app.infrastructure.config import API_ROOT
from app.infrastructure.db import dispose_engines, new_session
from app.infrastructure.errors import DomainError
from app.infrastructure.migrate import migrate
from app.infrastructure.sessions import across_projects
from app.projects.world import InProject, in_project, project_snapshot
from app.identity.proven import ProvenPerson, person_of_session
from app.identity import commands as commands_identity
from app.admin import commands as commands_admin
from app.projects import commands as commands_projects
from app.checks import commands as commands_checks
from app.rounds import commands as commands_rounds
from app.rounds.shapes import RoundCreate
from app.tickets import commands as commands_tickets
from app.tickets.shapes import TicketCreate
from app.identity.shapes import FirstRunIn, InvitationAccountIn
from app.checks.shapes import (
    CheckBatch,
    CheckCreate,
    NodeCreate,
    PrerequisiteIn,
    StepIn,
)
from app.releases.shapes import ReleaseIn
from app.projects.shapes import AgentName, EnvironmentIn, InviteByLinkIn, ProjectCreate
from app.transfer import reconciliation, transfer
from app.workflows import checks as workflows_checks
from app.workflows import settings as workflows_settings
from app.workflows import releases as workflows_releases
from app.workflows import projects as workflows_projects
from app.workflows import accounts as workflows_accounts

DATA_FILE = "project.json"
ATTACHMENTS_PREFIX = "attachments/"


def _export(slug: str, out: Path) -> int:
    """Write the project as one zip file, print what it holds, and return the exit code."""
    try:
        with project_snapshot(slug) as session:
            data, paths = transfer.export_project(session, slug)
    except transfer.ExportInconsistentError as inconsistent:
        print(f"export failed, no file was written ({len(inconsistent.errors)}):", file=sys.stderr)
        for reason in inconsistent.errors:
            print(f"  {reason}", file=sys.stderr)
        return 1
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(DATA_FILE, json.dumps(data, ensure_ascii=False, indent=1).encode("utf-8"))
            for path in paths:
                archive.write(path, ATTACHMENTS_PREFIX + path.name)
    except OSError as error:
        out.unlink(missing_ok=True)
        print(f"export failed: {error}", file=sys.stderr)
        return 1
    print(f"exported {slug} to {out}")
    for name, rows in data["tables"].items():
        print(f"  {name}: {len(rows)}")
    print(f"  attachment files: {len(paths)}")
    return 0


def _import(source: Path, slug: str | None) -> int:
    """Create a project from a zip file, print what it holds, and return the exit code.

    Nothing is left behind when it fails: not in the database, and not in the attachments folder.
    """
    try:
        archive = zipfile.ZipFile(source)
        data = json.loads(archive.read(DATA_FILE).decode("utf-8"))
    except (OSError, KeyError, ValueError, zipfile.BadZipFile) as error:
        print(f"cannot read {source} as a project export: {error}", file=sys.stderr)
        return 1
    with archive:
        project = data.get("project") if isinstance(data, dict) else None
        slug = slug or (project.get("slug") if isinstance(project, dict) else None) or ""
        written = False
        session = new_session()
        try:
            report = transfer.import_project(session, data, lambda name: archive.read(ATTACHMENTS_PREFIX + name), slug)
            written = True
            session.commit()
        except transfer.ImportRefusedError as refused:
            session.rollback()
            print(f"import refused, nothing was written ({len(refused.errors)}):", file=sys.stderr)
            for reason in refused.errors:
                print(f"  {reason}", file=sys.stderr)
            return 1
        except Exception as error:
            session.rollback()
            if written:
                transfer.discard_attachments(slug)
            print(f"import failed, nothing was written: {type(error).__name__}: {error}", file=sys.stderr)
            return 1
        finally:
            session.close()
    print(f"imported {report.slug} from {source}")
    for name, rows in report.rows.items():
        print(f"  {name}: {rows}")
    print(f"  attachment files: {report.attachments}")
    return 0


def _schema() -> int:
    """Print the migration revisions as one line of JSON: the code's head, every known one, and the database's current one."""
    cfg = Config(str(API_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(API_ROOT / "alembic"))
    scripts = ScriptDirectory.from_config(cfg)
    with new_session() as session:
        current = session.execute(text("SELECT version_num FROM alembic_version")).scalar()
    known = [script.revision for script in scripts.walk_revisions()][::-1]
    print(json.dumps({"head": scripts.get_current_head(), "known": known, "current": current}))
    return 0


def _admin(email: str) -> int:
    """Give the admin mark to the account of this email, print a one-time reset link for it, and return the exit code.

    The admin's way back: a forgotten password with the admin's own email, a handover with another account's.
    """
    recovered = commands_identity.recover_admin(email)
    print(f"the admin is {recovered.email}")
    print(f"a one-time reset link, valid {RESET_HOURS} hours: add this path to the tool's address")
    print(f"  {address_of('', 'resetByLink', token=recovered.token)}")
    return 0


DEMO_SLUG = "demo-shop"
# The demo's checks, per branch of its one section: (check type, element, action, expected).
DEMO_CHECKS = {
    "Cart": [
        ("display", "Cart total", "Add two items to the cart", "The total is the sum of both prices"),
        ("input", "Quantity field", "Type 0", "The quantity is refused with a message"),
        ("boundary", "Quantity field", "Type 99, then 100", "99 is accepted; 100 is refused"),
        ("behavior", "Remove button", "Remove the only item", "The cart says it is empty"),
    ],
    "Payment": [
        ("required", "Card number", "Press Pay with the card number empty", "The payment is refused and the field is marked"),
        ("input", "Expiry date", "Type a month that has passed", "The card is refused as expired"),
        ("effect", "Pay button", "Pay with a valid card", "The order page opens with an order number"),
        ("protection", "Pay button", "Press Pay twice quickly", "One order is made"),
    ],
}


# A 1x1 PNG: the image of the demo's bug.
DEMO_IMAGE = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")


def _holds_projects() -> bool:
    """Return whether the database holds a project; a database the tool never migrated holds none."""
    with new_session() as session:
        if session.execute(text("SELECT to_regclass('projects')")).scalar() is None:
            return False
        return bool(session.execute(text("SELECT EXISTS (SELECT 1 FROM projects)")).scalar())


def _demo_owner(password: str) -> ProvenPerson:
    """Create the admin by the first run's own command, and return them as the proven person of their session."""
    commands_identity.make_setup_code()
    code = config.setup_code_file().read_text(encoding="utf-8").strip()
    signed = workflows_accounts.create_admin(
        FirstRunIn(setup_code=code, name="Demo owner", email="owner@demo.local", password=password), "en")
    return person_of_session(signed.token, ip=None, lang="en")


def _demo_tree(ctx: InProject) -> None:
    """Create the section "Checkout", its two branches, and the checks of each branch in one batch."""
    section = commands_checks.create_node(ctx, NodeCreate(title="Checkout", code_prefix="CHK"))
    commands_checks.add_prerequisite(ctx, section.id, PrerequisiteIn(title="A shopper who is signed in"))
    for title, rows in DEMO_CHECKS.items():
        branch = commands_checks.create_node(ctx, NodeCreate(parent_id=section.id, title=title))
        workflows_checks.create_checks(ctx, CheckBatch(checks=[
            CheckCreate(node_id=branch.id, check_type=check_type, element=element,
                        steps=[StepIn(action=action, expected=expected)])
            for check_type, element, action, expected in rows]))


def _demo_work(ctx: InProject, environment_id: int) -> None:
    """Start a round on the checks, and open a bug with an image: what the MCP reference's examples read."""
    commands_rounds.start_rounds(ctx, RoundCreate(name="Checkout", build="1.0.0", environment_ids=[environment_id]))
    image = commands_projects.upload(ctx, DEMO_IMAGE, "image/png", "cart-total.png")
    commands_tickets.create_ticket(ctx, TicketCreate(
        kind="bug", title="The cart total ignores the second item", severity="major", check_code="CHK-001",
        steps_to_reproduce="Add two items to the cart and read the total.", attachment_ids=[image.id]))


def _build_demo() -> tuple[dict[str, str], dict[str, str]]:
    """Create the demo project, its people and its agents through the tool's commands; return the passwords and the tokens.

    Each command saves on its own, so a failure leaves what the commands before it saved.
    """
    passwords = {"owner@demo.local": secrets.token_urlsafe(12), "tester@demo.local": secrets.token_urlsafe(12)}
    owner = _demo_owner(passwords["owner@demo.local"])
    workflows_projects.create_project(owner, ProjectCreate(slug=DEMO_SLUG, name="Demo shop"))
    with in_project(DEMO_SLUG, owner) as ctx:
        link = commands_projects.invite_by_link(ctx, InviteByLinkIn(roles=["tester"])).token
    workflows_accounts.accept_invitation_with_account(
        link, InvitationAccountIn(name="Demo tester", email="tester@demo.local", password=passwords["tester@demo.local"]),
        "en")
    tokens = {}
    for name, role in (("Tester-bot", "tester"), ("Fixer-bot", "developer")):
        agent = commands_projects.create_agent(owner, AgentName(name=name))
        tokens[f"{name} ({role})"] = commands_projects.create_token(owner, agent.id).token
        with in_project(DEMO_SLUG, owner) as ctx:
            commands_projects.add_my_agent(ctx, agent.id, [role])
    with in_project(DEMO_SLUG, owner) as ctx:
        environment = workflows_settings.add_environment(ctx, EnvironmentIn(name="Chrome"))
        workflows_releases.create_release(ctx, ReleaseIn(name="1.0"))
        _demo_tree(ctx)
        _demo_work(ctx, environment.id)
    return passwords, tokens


def _demo() -> int:
    """Fill a fresh tool with the demo project, print its people's passwords and its agents' tokens once, and return the exit code.

    A database that holds a project is refused before anything is written, the migrations included. A build that fails
    halfway says so: the database then holds part of the demo, which the next run refuses.
    """
    if _holds_projects():
        print("This database holds projects: the demo is built in a fresh tool", file=sys.stderr)
        return 1
    migrate()
    try:
        passwords, tokens = _build_demo()
    except Exception:
        print("the demo stopped half built: start demo-db again from nothing (CONTRIBUTING.md § Set up for development)", file=sys.stderr)
        raise
    print(f"the demo project is ready: {DEMO_SLUG}; each password and token shows this once")
    for email, password in passwords.items():
        print(f"  {email}  password {password}")
    for agent, token in tokens.items():
        print(f"  {agent}  token {token}")
    # The connection line itself is in plugin/README.md: only the two entries name the credentials header.
    print("Connect an agent: set RELAYQA_URL=<address> and RELAYQA_TOKEN=<token>, then add the plugin (plugin/README.md)")
    return 0


def _rebuild_state(check: bool) -> int:
    """Compare the stored state, balances and stability patterns with the history; write them again unless `check`.

    `check` changes nothing: it reads them on one snapshot, prints how many rows of each differ, and returns 1 when any
    does. The rebuild holds every project's write lock, and prints how many differed before it.
    """
    with across_projects(snapshot=check) as session:
        found = {store: len(rows) for store, rows in reconciliation.differences(session).items()}
        if not check:
            reconciliation.rebuild(session)
    counts = f"{found['states']} states, {found['balances']} balances and {found['patterns']} patterns"
    if check:
        print(f"differ from the history: {counts}")
        return 1 if any(found.values()) else 0
    print(f"rebuilt: {counts} differed from the history")
    return 0


def _abandoned_attachments(remove: bool) -> int:
    """Print every abandoned attachment and their total; with `remove`, remove them, rows and files."""
    found = commands_admin.abandoned_attachments()
    for a in found:
        print(f"{a.project_slug}\t{a.id}\t{a.size_bytes}\t{a.created_at:%Y-%m-%d}\t{a.original_name or ''}")
    print(f"{len(found)} abandoned, {sum(a.size_bytes for a in found)} bytes")
    if remove:
        print(f"removed: {commands_admin.remove_abandoned_attachments()}")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Run one command and return its exit code: 0 when it did its job, 1 when it refused."""
    parser = argparse.ArgumentParser(prog="python -m app.cli", description=f"{TOOL_NAME} commands")
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser("export", help="write a whole project as one zip file")
    export.add_argument("slug")
    export.add_argument("out", type=Path)
    import_ = commands.add_parser("import", help="create a new project from a zip file written by export")
    import_.add_argument("source", type=Path)
    import_.add_argument("--slug", help="the new project's slug; the slug in the file when omitted")
    commands.add_parser("schema", help="print the migration revisions the code knows and the database is at")
    admin = commands.add_parser("admin", help="give the admin mark to an account and print a reset link for it")
    admin.add_argument("email", help="the email of the account that becomes the admin, or is the admin already")
    commands.add_parser("demo", help="fill a fresh tool with the demo project")
    rebuild = commands.add_parser("rebuild-state", help="write the stored state, the balances and the stability "
                                                        "patterns again from the history, and print what differed")
    rebuild.add_argument("--check", action="store_true",
                         help="print what differs and change nothing; exit 1 when any does")
    abandoned = commands.add_parser("abandoned-attachments", help="list the attachments nothing links 7 days on; "
                                                               "with --remove, remove them")
    abandoned.add_argument("--remove", action="store_true", help="remove the listed attachments, rows and files")
    args = parser.parse_args(argv)
    try:
        if args.command == "schema":
            return _schema()
        if args.command == "admin":
            return _admin(args.email)
        if args.command == "demo":
            return _demo()
        if args.command == "rebuild-state":
            return _rebuild_state(args.check)
        if args.command == "abandoned-attachments":
            return _abandoned_attachments(args.remove)
        return _export(args.slug, args.out) if args.command == "export" else _import(args.source, args.slug)
    except DomainError as error:
        print(error.message("en"), file=sys.stderr)
        return 1
    finally:
        dispose_engines()


if __name__ == "__main__":
    sys.exit(main())
