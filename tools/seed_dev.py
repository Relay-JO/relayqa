"""Seed the development database with a small simulation: one project, six people, two releases and four rounds.

Run it from the repo root with the development server up (`CONTRIBUTING.md § Set up for development`):

    api/.venv/Scripts/python tools/seed_dev.py            # makes the project `sim`
    api/.venv/Scripts/python tools/seed_dev.py --slug lab # another slug

It refuses to run on any database but the development one (`relayqa_dev` on port 55434), and it never touches a project that
exists. The people sign in with the password printed at the end. Everything but the people's accounts goes through the
server's own routes, so each rule of the tool applies to the seed as it applies to a person.

What it makes: 5 sections with 12 branches and about 60 checks; release 2.5 (two closed rounds, a "ready" verdict, marked
released) and release 2.6 (two rounds that run at once, on two environments, partly done); tickets opened by the failed
checks, some fixed and retested between the two rounds of 2.5 so the report shows fixes and regressions.
"""
import argparse
import os
import random
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "api"))

SERVER = "http://localhost:8766"
PASSWORD = "sim-pass-2026"
DEV_DATABASE = "127.0.0.1:55434/relayqa_dev"

# key, name, email, roles in the project
PEOPLE = [
    ("lina", "Lina Saad", "lina@sim.test", ("owner", "developer", "tester")),
    ("karim", "Karim Nasser", "karim@sim.test", ("developer",)),
    ("hala", "Hala Mansour", "hala@sim.test", ("developer",)),
    ("yousef", "Yousef Amin", "yousef@sim.test", ("tester",)),
    ("rana", "Rana Fakhoury", "rana@sim.test", ("tester",)),
    ("tarek", "Tarek Said", "tarek@sim.test", ("tester",)),
]
TESTERS = ["yousef", "rana", "tarek", "lina"]
DEVELOPERS = ["karim", "hala"]

# section title, prefix, then its branches
TREE = [
    ("Sales", "SAL", ["Checkout", "Returns", "Discounts"]),
    ("Inventory", "INV", ["Stock count", "Transfers", "Suppliers"]),
    ("Customers", "CUS", ["Profiles", "Loyalty"]),
    ("Reports", "RPT", ["Daily report", "Taxes"]),
    ("Settings", "SET", ["Printers", "Users"]),
]
ASPECTS = [
    ("required", "{} · required fields left empty"),
    ("boundary", "{} · longest value the field takes"),
    ("input", "{} · a wrong format is refused"),
    ("behavior", "{} · cancel halfway keeps nothing"),
    ("display", "{} · numbers read in the right order"),
    ("permission", "{} · a cashier cannot reach it"),
]


class Person:
    """A signed-in person of the simulation: a client with their session, and the id the project knows them by."""

    def __init__(self, key: str, name: str, email: str, roles: tuple[str, ...]):
        """Hold the person's key, name, email and roles, with a client of their own that has no session yet."""
        self.key, self.name, self.email, self.roles = key, name, email, roles
        self.client = httpx.Client(base_url=SERVER, timeout=30)
        self.id = 0

    def sign_in(self) -> None:
        """Open a session; the cookie stays in the client."""
        answer = self.client.post("/api/sign-in", json={"email": self.email, "password": PASSWORD})
        answer.raise_for_status()


def refuse_unless_development() -> None:
    """Stop the run unless the database the app would use is the development one."""
    from app.infrastructure.config import database_url

    url = str(database_url())
    if DEV_DATABASE not in url:
        sys.exit(f"refused: this seed runs on the development database ({DEV_DATABASE}) only")


def make_accounts() -> dict[str, Person]:
    """Create the people's accounts in the database (the sign-up routes are closed), and return them by key."""
    from sqlalchemy import select

    from app.infrastructure.sessions import outside_projects
    from app.infrastructure.db import utcnow
    from app.identity.models import Account
    from app.identity import accounts

    people = {key: Person(key, name, email, roles) for key, name, email, roles in PEOPLE}
    with outside_projects() as session:
        for person in people.values():
            account = session.scalar(select(Account).where(Account.email == person.email))
            if account is None:
                account = accounts.create_human_account(session, person.name, person.email, PASSWORD, "en", utcnow())
            person.id = account.person_id
    return people


def join(slug: str, people: dict[str, Person]) -> None:
    """Make everyone but the creator a member of the project, with the roles they hold."""
    from app.infrastructure.sessions import across_projects
    from app.projects.registry import project_id_for
    from app.projects import memberships

    with across_projects() as session:
        project_id = project_id_for(session, slug)
        for person in people.values():
            if person.key != "lina":
                memberships.add_member(session, project_id, person.id, person.roles)


class Seed:
    """One run: the project's address, its people and what was made so far."""

    def __init__(self, slug: str, people: dict[str, Person]):
        """Hold the project's slug and people; the dice are seeded, so a run makes the same simulation."""
        self.slug, self.people = slug, people
        self.random = random.Random(2026)
        self.checks: list[tuple[str, int]] = []  # (code, section id), in tree order
        self.sections: list[int] = []

    def call(self, who: str, method: str, path: str, body=None, ok=(200, 201, 204)):
        """Send a request to the project as this person; return the answer's JSON, or None when it was refused."""
        answer = self.people[who].client.request(method, f"/api/p/{self.slug}{path}", json=body)
        if answer.status_code not in ok:
            print(f"  ! {who} {method} {path} -> {answer.status_code} {answer.text[:140]}")
            return None
        return answer.json() if answer.content else {}

    def build_tree(self) -> None:
        """Make the sections, their branches and about 60 checks, as the developer."""
        for title, prefix, branches in TREE:
            section = self.call("lina", "POST", "/nodes", {"title": title, "code_prefix": prefix})
            self.sections.append(section["id"])
            for branch_title in branches:
                branch = self.call("lina", "POST", "/nodes", {"parent_id": section["id"], "title": branch_title})
                for check_type, text in ASPECTS:
                    made = self.call("lina", "POST", "/checks", {
                        "node_id": branch["id"], "check_type": check_type, "element": text.format(branch_title),
                        "steps": [{"action": f"Open {branch_title} and try it", "expected": "The tool behaves as the field says"}]})
                    self.checks.append((made["code"], section["id"]))
        print(f"  tree: {len(self.sections)} sections, {len(self.checks)} checks")

    def assign(self, round_id: int, share: dict[str, list[int]]) -> None:
        """The round's starter hands each section to a tester; a section in no list stays in the round's pool."""
        for tester, sections in share.items():
            for section_id in sections:
                self.call("lina", "POST", f"/rounds/{round_id}/parts/assign", {"node_id": section_id, "person_id": self.people[tester].id})

    def holder_of(self, section_id: int, share: dict[str, list[int]]) -> str | None:
        """Return the tester holding a section in this share, or None."""
        return next((t for t, sections in share.items() if section_id in sections), None)

    def dice(self, code: str, fixed: bool, broken: bool, can_block: bool, fail_rate: float, before: str | None) -> str:
        """Pick a check's result: a fixed check passes, a broken one fails, a check that failed before mostly fails again."""
        roll = self.random.random()
        if fixed:
            return "pass"
        if broken or (before in ("fail", "note") and roll < 0.85) or roll < fail_rate:
            return "fail"
        if roll < fail_rate + 0.04:
            return "note"
        if roll < fail_rate + 0.055 and can_block:
            return "blocked"
        return "na" if roll < fail_rate + 0.07 else "pass"

    def record(self, round_id: int, share: dict[str, list[int]], fraction: float, fail_rate: float,
               fixed: set[str] = frozenset(), broken: set[str] = frozenset(), previous: dict[str, str] | None = None) -> dict:
        """Record results in a round for the checks of the sections the testers hold; return what each check got.

        `fraction` is how much of each tester's work is done. A check in `fixed` passes, one in `broken` fails, the rest
        follow the dice: mostly pass, `fail_rate` fail, some notes, one blocked, a few not applicable.
        """
        got: dict[str, str] = {}
        first_bug = None
        for code, section_id in self.checks:
            tester = self.holder_of(section_id, share)
            if tester is None or self.random.random() > fraction:
                continue
            result = self.dice(code, code in fixed, code in broken, bool(first_bug), fail_rate, (previous or {}).get(code))
            body: dict = {"result": result}
            if result == "fail":
                body.update(severity=self.random.choice(["minor", "major", "major", "blocker"]), note=f"{code} fails in this build")
            if result == "note":
                body.update(severity="minor", ticket_kind="enhancement", note=f"{code} works but reads badly")
            if result == "blocked":
                body.update(blocked_by=first_bug, note="Waiting for the fix of the ticket above")
            saved = self.call(tester, "PUT", f"/rounds/{round_id}/results/{code}", body)
            if saved is None:
                continue
            got[code] = result
            if result == "fail" and first_bug is None:
                first_bug = next((c["code"] for c in saved["ticket_changes"] if c["change"] == "opened"), None)
        return got

    def fix_tickets(self, share: float, build: str) -> set[str]:
        """Developers take, fix and mark ready a share of the open bugs; their testers give the verdict. Return the fixed checks."""
        bugs = self.call("lina", "GET", "/tickets?kind=bug&status=open&scope=all")
        rows = (bugs or {}).get("rows", [])
        fixed: set[str] = set()
        for row in rows:
            if self.random.random() > share:
                continue
            developer = self.random.choice(DEVELOPERS)
            code = row["code"]
            if self.call(developer, "POST", f"/tickets/{code}/actions", {"action": "take"}) is None:
                continue
            self.call(developer, "POST", f"/tickets/{code}/actions", {"action": "start_fix"})
            self.call(developer, "POST", f"/tickets/{code}/actions", {"action": "ready_for_retest", "commit_ref": f"{self.random.getrandbits(32):08x}"})
            detail = self.call("lina", "GET", f"/tickets/{code}")
            ball = ((detail or {}).get("ball") or {}).get("people") or []
            tester = next((k for k, p in self.people.items() if p.id in ball), "lina")
            if self.call(tester, "POST", f"/tickets/{code}/actions", {"action": "fixed", "build": build}) is not None and row.get("check_code"):
                fixed.add(row["check_code"])
        return fixed


def main() -> None:
    """Make the simulation."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--slug", default="sim")
    args = parser.parse_args()
    os.chdir(ROOT / "api")
    from app import composition  # noqa: F401 — an entry imports it first: it seals the tables the app's files read

    refuse_unless_development()
    people = make_accounts()
    for person in people.values():
        person.sign_in()
    seed = Seed(args.slug, people)
    exists = people["lina"].client.get(f"/api/p/{args.slug}/bootstrap")
    if exists.status_code == 200:
        sys.exit(f"refused: the project {args.slug} exists; nothing was changed")
    created = people["lina"].client.post("/api/projects", json={"slug": args.slug, "name": "Simulation", "description": "Seeded for the report and the comparison"})
    created.raise_for_status()
    join(args.slug, people)
    print(f"project {args.slug} made")

    environments = {name: seed.call("lina", "POST", "/environments", {"name": name})["id"] for name in ("Windows 11", "Windows 10", "Ubuntu 24")}
    r25 = seed.call("lina", "POST", "/releases", {"name": "2.5"})
    r26 = seed.call("lina", "POST", "/releases", {"name": "2.6"})
    seed.build_tree()

    # round 1 of 2.5: every section shared out over the testers, every check recorded, a few failing
    share = {"yousef": seed.sections[0:1], "rana": seed.sections[1:2], "tarek": seed.sections[2:4], "lina": seed.sections[4:5]}
    first = seed.call("lina", "POST", "/rounds", {"release_id": r25["id"], "build": "2.5.0-rc1", "environment_ids": [environments["Windows 11"]]})[0]
    seed.assign(first["id"], share)
    got1 = seed.record(first["id"], share, 1.0, 0.10)
    seed.call("lina", "POST", f"/rounds/{first['id']}/close")
    print(f"  round 1: {len(got1)} results")

    # between the rounds: most bugs are fixed and retested
    fixed = seed.fix_tickets(0.7, "2.5.0-rc2")
    print(f"  fixed {len(fixed)} checks")

    # round 2 of 2.5, same environment: the fixed pass, the rest mostly fail again, two that passed now fail
    passed = [c for c, r in got1.items() if r == "pass"]
    broken = set(seed.random.sample(passed, 3))
    second = seed.call("lina", "POST", "/rounds", {"release_id": r25["id"], "build": "2.5.0-rc2", "environment_ids": [environments["Windows 11"]]})[0]
    seed.assign(second["id"], share)
    seed.record(second["id"], share, 1.0, 0.02, fixed=fixed, broken=broken, previous=got1)
    seed.call("lina", "POST", f"/rounds/{second['id']}/close")
    seed.call("lina", "POST", f"/releases/{r25['id']}/verdict", {"verdict": "ready"})
    seed.call("lina", "POST", f"/releases/{r25['id']}/release")
    print("  release 2.5 marked released")

    # release 2.6: two rounds at once on two environments, each partly done by a different mix of testers
    rounds = seed.call("lina", "POST", "/rounds", {"release_id": r26["id"], "build": "2.6.0-b1",
                                                   "environment_ids": [environments["Windows 10"], environments["Ubuntu 24"]]})
    win10, ubuntu = rounds
    seed.assign(win10["id"], {"yousef": seed.sections[0:2], "rana": seed.sections[2:3], "tarek": seed.sections[3:4]})
    seed.record(win10["id"], {"yousef": seed.sections[0:2], "rana": seed.sections[2:3], "tarek": seed.sections[3:4]}, 0.75, 0.09)
    seed.assign(ubuntu["id"], {"rana": seed.sections[0:1], "lina": seed.sections[1:3]})
    seed.record(ubuntu["id"], {"rana": seed.sections[0:1], "lina": seed.sections[1:3]}, 0.5, 0.12)
    print("done")
    print(f"sign in at http://localhost:5180 as lina@sim.test (owner), karim@sim.test or hala@sim.test (developers),")
    print(f"yousef@sim.test, rana@sim.test, tarek@sim.test (testers); password: {PASSWORD}")


if __name__ == "__main__":
    main()
