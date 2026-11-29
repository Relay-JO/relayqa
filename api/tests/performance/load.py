"""The load test: how many people and agents one server holds on the large project, at level 3 (testing.md § 9).

It copies the kept large project, makes its people and agents through the commands, starts the server as the image
starts it (`uvicorn app.main:app`, on a free port of 127.0.0.1, with `--processes` workers), and raises a load over
HTTP: 10 people and 4 agents, then 10 and 4 more every STEP_SECONDS, up to 100 and 40. A person opens a page of the
budget's list every 10 s, saves a result every 30 s and reads the bell every 30 s; an agent calls a tool through
/mcp every 3 s, one call in five a write. A step holds when every p95 is within its target and no request failed,
and breaks when a request failed or a p95 passed BREAK_MS; the run goes on past a step that does not hold and stops at
the first that breaks. It is read, not gated: a program, not a pytest test.

Run it from api/: `.venv/Scripts/python -m tests.performance.load` (or `--processes 2`).

The request limit's measure: `--step 30 12` holds one step of 30 people and 12 agents for STEP_SECONDS;
`--agent-in-a-loop` adds one agent that calls a read tool again as soon as each answer comes, never pausing; and
`--agent-limit N` starts the one process with an agent's request limit of N. The loop's requests are left out of the
step's times and failures: its line says how many were answered and how many refused.
"""
from app import composition as composition  # first: it seals the tables the files below read

import argparse
import asyncio
import logging
import math
import os
import random
import socket
import subprocess
import sys
import tempfile
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

import httpx
from sqlalchemy import func, select

from app.infrastructure import request_limit
from tests import pg
from tests.build import PASSWORD, Build, add_person
from tests.performance import kept
from tests.performance.large_project import SLUG, TESTERS
from tests.performance.large_project import build as build_large
from tests.performance.test_budget import _paths

PEOPLE_STEP, AGENTS_STEP = 10, 4  # in steps to one server's target, 50 people and 20 agents
MOST_PEOPLE, MOST_AGENTS = 100, 40  # twice that target: the large project's 100 branches, one person each
STEP_SECONDS = 60
PAGE_EVERY, SAVE_EVERY, BELL_EVERY, TOOL_EVERY = 10, 30, 30, 3  # seconds
WRITE_EVERY = 5  # an agent's fifth call is a write
# The p95 each kind of request keeps, in ms: a page or the bell, a save; an agent's read, its write.
TARGETS = {"page": 300, "save": 200, "agent read": 300, "agent write": 200}
# A p95 past this, in ms, breaks its step: where a person notices the wait.
BREAK_MS = 1000
# A step whose client loop lags past this at p95 measured the client, not the server.
CLIENT_LAG_MS = 50
LAG_TICK = 0.05  # seconds the lag probe sleeps
# The checks of the fresh round each person and each agent's owner takes before the clock: more than a whole run saves.
PERSON_CHECKS, AGENT_CHECKS = 40, 100
NO_ANSWER_SECONDS = 30
SLOWEST_SHOWN = 8  # the pages and tools a step that does not hold names
SEED = 24
BELL = "/api/me/notifications"
DRAFTS = "GET /api/p/{slug}/drafts/{batch_id}"  # the one page of the budget's list the people have nothing to open
# Each read tool's arguments, by its name; `ids` fills them. The names must be the door's read tools (`_agent_reads`).
READ_ARGUMENTS = {"my_tasks": lambda ids: {},
                  "my_projects": lambda ids: {},
                  "read_tree": lambda ids: {"project": SLUG},
                  "read_check": lambda ids: {"project": SLUG, "code": ids["check"]},
                  "search": lambda ids: {"project": SLUG, "words": "login"},
                  "project_settings": lambda ids: {"project": SLUG},
                  "unclear_checks": lambda ids: {"project": SLUG},
                  "rounds": lambda ids: {"project": SLUG},
                  "enter_round": lambda ids: {"project": SLUG, "round_id": ids["fresh"]},
                  "read_ticket": lambda ids: {"project": SLUG, "code": "BUG-001"},
                  "ticket_pool": lambda ids: {"project": SLUG}}
NO_ATTACHMENT = "read_image"  # the one read tool left out: the large project holds no attachment to read
# The kind of the agent in a loop's requests: never a kind of TARGETS, so its 429s fail no step.
LOOP = "agent in a loop"
# The server of one process with an agent's request limit of its own: the limit is the first argument.
LIMITED_SERVER = ("import sys, uvicorn; from app.infrastructure import request_limit; "
                  "request_limit.AGENT_LIMIT = int(sys.argv.pop(1)); sys.exit(uvicorn.main())")
# The client lets go of an idle connection before the server's 5 s (uvicorn's `timeout_keep_alive`) closes it, so a
# request never meets a connection the server is closing.
KEEP_ALIVE_SECONDS = 4


def _agent_reads() -> list[tuple[str, object]]:
    """Return the door's read tools with their arguments; stop when READ_ARGUMENTS names other tools than the door."""
    from app.mcp_entry import build

    reads = {tool.name for tool in asyncio.run(build().list_tools()) if tool.annotations.read_only_hint}
    logging.getLogger("httpx").setLevel(logging.WARNING)  # the door turns logging on: no line a request in the table
    differ = (reads - {NO_ATTACHMENT}) ^ set(READ_ARGUMENTS)
    if differ:
        raise SystemExit(f"READ_ARGUMENTS and the door's read tools differ: {sorted(differ)}")
    return sorted(READ_ARGUMENTS.items())


def _client(base: str) -> httpx.AsyncClient:
    """Return a client of the server that lets go of an idle connection before the server does."""
    return httpx.AsyncClient(base_url=base, timeout=NO_ANSWER_SECONDS,
                             limits=httpx.Limits(keepalive_expiry=KEEP_ALIVE_SECONDS))


@dataclass
class Sent:
    """One request: the step it was sent in, its kind, who sent it, its time from send to whole answer, its failure."""
    step: int
    kind: str
    by_agent: bool
    what: str
    ms: float = 0.0
    failure: str | None = None


@dataclass
class Load:
    """What the client holds while it runs: the step, every request sent, the tasks still waiting, the lag."""
    base: str
    ids: dict
    pages: list[str]
    reads: list[tuple[str, object]]
    step: int = 0
    sent: list[Sent] = field(default_factory=list)
    waiting: dict[int, set] = field(default_factory=dict)
    lags: dict[int, list[float]] = field(default_factory=dict)
    rng: random.Random = field(default_factory=lambda: random.Random(SEED))
    stopped: bool = False


def _p95(values: list[float]) -> float | None:
    """Return the 95th percentile, as the budget reads it; None for no value."""
    return sorted(values)[math.ceil(0.95 * len(values)) - 1] if values else None


def _free_port() -> int:
    """Return a port of 127.0.0.1 nothing listens on now."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def _prepared(admin: str) -> tuple[str, str, dict]:
    """Return the copy's name and url and the kept project's ids, the copy made and its people made.

    The kept project is reused, upgraded or built by kept.py, from this process's migrated template as a test run does.
    """
    from app.infrastructure import migrate
    from app.infrastructure.db import dispose_engines

    migrate.upgrade_to_head(pg.create_template(admin))
    dispose_engines()
    ids = kept.kept(admin, build_large, kept.build_key())
    name, url = pg.clone(admin, kept.KEPT)
    os.environ["RELAYQA_DATABASE_URL"] = url
    try:
        ids = {**ids, **_people_and_agents(ids)}
    except BaseException:
        pg.drop(admin, name)  # a setup that stopped leaves no copy; after a run, main drops it
        raise
    finally:
        dispose_engines()  # the server opens its own connections
    return name, url, ids


def _people_and_agents(ids: dict) -> dict:
    """Make MOST_PEOPLE testers with accounts and MOST_AGENTS agents with tokens; answer each one's checks.

    As a team shares out a round, person n takes the n-th branch of the fresh round, one place by one press; the agent
    of person n records in that branch, since an agent records in its owner's queue. Each passes its branch's checks
    with no result, field or scenario as the branch holds them: PERSON_CHECKS for the person and AGENT_CHECKS for the
    agent, more than a whole run saves.
    The large project holds TESTERS testers already.
    """
    from app.checks.models import Check, CheckVersion, Node, Step
    from app.identity.proven import ProvenPerson
    from app.projects.world import in_project
    from app.rounds import commands as rounds_commands
    from app.rounds.models import Result
    from app.rounds.shapes import PartIn

    large = Build(SLUG)
    keys = [f"tester{n:02d}" for n in range(1, MOST_PEOPLE + 1)]
    for number, key in enumerate(keys, 1):
        if number > TESTERS:
            large.person(key, "tester")
        large.account(key, PASSWORD)
    with in_project(SLUG, ProvenPerson(ids["owner"], None, None, "en")) as ctx:
        branches = list(ctx.session.scalars(select(Node.id).where(Node.project_id == ctx.project_id,
                                                                  Node.parent_id.is_not(None)).order_by(Node.path)))
        if len(branches) < MOST_PEOPLE:
            raise SystemExit(f"the large project has {len(branches)} branches, one for each of {MOST_PEOPLE} people")
        codes = {}
        steps = (select(func.count(Step.id)).join(CheckVersion, CheckVersion.id == Step.check_version_id)
                 .where(CheckVersion.check_id == Check.id, CheckVersion.version == Check.current_version)
                 .scalar_subquery())
        for code, kind, step_count, node_id in ctx.session.execute(
                select(Check.code, Check.check_kind, steps, Check.node_id).where(
                    Check.is_active, Check.node_id.in_(branches[:MOST_PEOPLE]),
                    Check.id.not_in(select(Result.check_id).where(Result.round_id == ids["fresh"])))
                .order_by(Check.sort_order, Check.id)):
            # a scenario's pass names each step's, as the UI sends it
            passed = [{"step_no": n, "result": "pass"} for n in range(1, step_count + 1)] if kind == "scenario" else []
            codes.setdefault(node_id, deque()).append((code, passed))
    people, agents = [], []
    for number, (key, branch) in enumerate(zip(keys, branches), 1):
        own = codes.get(branch, deque())
        if len(own) < PERSON_CHECKS + (AGENT_CHECKS if number <= MOST_AGENTS else 0):
            raise SystemExit(f"branch {branch} holds {len(own)} checks with no result: too few for {key}")
        with in_project(SLUG, ProvenPerson(add_person(key, key), None, None, "en")) as ctx:
            rounds_commands.take_part(ctx, ids["fresh"], PartIn(node_id=branch))
        people.append({"email": f"{key}@example.com", "codes": deque(own.popleft() for _ in range(PERSON_CHECKS))})
        if number <= MOST_AGENTS:
            agent = large.agent(key, "tester", name=f"Agent {number}")
            agents.append({"token": large.token(agent), "codes": deque(own.popleft() for _ in range(AGENT_CHECKS))})
    return {"people": people, "agents": agents}


def _started(url: str, data_dir: str, processes: int, agent_limit: int | None) -> tuple[subprocess.Popen, str]:
    """Start the server as the image starts it, on the copy and a data folder of its own; answer it and its address.

    With `agent_limit`, the one process counts each agent's requests against that limit instead of the module's.
    """
    port = _free_port()
    env = {**os.environ, "RELAYQA_DATABASE_URL": url, "RELAYQA_DATA_DIR": data_dir}
    launcher = [sys.executable, "-m", "uvicorn"] if agent_limit is None else [sys.executable, "-c", LIMITED_SERVER,
                                                                               str(agent_limit)]
    command = [*launcher, "app.main:app", "--host", "127.0.0.1", "--port", str(port)]
    if processes > 1:
        command += ["--workers", str(processes)]
    server = subprocess.Popen(command, cwd=Path(__file__).resolve().parents[2], env=env,
                              stdout=open(Path(data_dir) / "server.log", "w"), stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{port}"
    for _ in range(120):
        try:
            if httpx.get(f"{base}/api/health", timeout=1).status_code == 200:
                return server, base
        except httpx.HTTPError:
            pass
        if server.poll() is not None:
            break
        time.sleep(0.5)
    _stop(server)
    raise SystemExit(f"the server did not start: see {Path(data_dir) / 'server.log'}")


def _stop(server: subprocess.Popen) -> None:
    """Stop the server and the processes it started."""
    if sys.platform == "win32":  # terminate() ends the parent alone, and its workers would hold the copy
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(server.pid)], capture_output=True)
    else:
        server.terminate()
    server.wait(timeout=30)


async def _timed(load: Load, kind: str, by_agent: bool, what: str, send) -> None:
    """Send one request through `send`, and keep its time and its failure under the step it was sent in."""
    record = Sent(load.step, kind, by_agent, what)
    load.sent.append(record)
    started = time.perf_counter()
    try:
        record.failure = await send()
    except httpx.HTTPError as error:
        record.failure = f"no answer: {type(error).__name__}"
    record.ms = (time.perf_counter() - started) * 1000


def _spawn(load: Load, kind: str, by_agent: bool, what: str, send) -> None:
    """Send a request without waiting for it, so a slow answer never delays the next one; `what` names its page or tool."""
    task = asyncio.create_task(_timed(load, kind, by_agent, what, send))
    load.waiting.setdefault(load.step, set()).add(task)


async def _every(load: Load, period: float, act) -> None:
    """Call `act` every `period` seconds, the first at a random moment of the first period."""
    moment = time.perf_counter() + load.rng.uniform(0, period)
    while not load.stopped:
        await asyncio.sleep(max(0.0, moment - time.perf_counter()))
        if load.stopped:
            return
        act()
        moment += period


def _failure(answer: httpx.Response) -> str | None:
    """Return why a REST answer failed: a status of 400 or more."""
    return f"{answer.status_code} {answer.request.method} {answer.request.url.path}" if answer.status_code >= 400 else None


async def _signed_in(base: str, person: dict) -> httpx.AsyncClient:
    """Sign the person in over HTTP, as a browser does, and answer their client."""
    client = _client(base)
    signed = await client.post("/api/sign-in", json={"email": person["email"], "password": PASSWORD})
    if signed.status_code != 200:
        raise SystemExit(f"{person['email']} could not sign in: {signed.status_code} {signed.text[:200]}")
    client.headers["Cookie"] = f"qa_session={signed.cookies['qa_session']}"
    return client


def _person(load: Load, person: dict, client: httpx.AsyncClient) -> list:
    """Answer the loops of a signed-in person's pages, saves and bell."""
    fresh, language = load.ids["fresh"], load.ids["language"]

    async def page(path):
        return _failure(await client.get(path))

    async def bell():
        return _failure(await client.get(BELL))

    async def save():
        code, steps = person["codes"].popleft()
        return _failure(await client.put(f"/api/p/{SLUG}/rounds/{fresh}/results/{code}",
                                         json={"result": "pass", "product_language_id": language, "steps": steps},
                                         headers={"Repeat-Key": uuid.uuid4().hex}))

    def open_page():
        path = load.rng.choice(load.pages)
        _spawn(load, "page", False, path, lambda: page(path))

    return [_every(load, PAGE_EVERY, open_page),
            _every(load, BELL_EVERY, lambda: _spawn(load, "page", False, BELL, bell)),
            _every(load, SAVE_EVERY, lambda: _spawn(load, "save", False, "save", save))]


def _agent(load: Load, agent: dict, client: httpx.AsyncClient):
    """Answer the loop of the agent's tool calls through /mcp: reads drawn from the door's, every fifth a write."""
    headers = {"Authorization": f"Bearer {agent['token']}", "Accept": "application/json, text/event-stream"}
    calls = [load.rng.randrange(WRITE_EVERY)]

    async def call(tool: str, arguments: dict) -> str | None:
        answer = await client.post("/mcp", headers=headers, json={
            "jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": arguments}})
        if answer.status_code >= 400:
            return f"{answer.status_code} {tool}"
        body = answer.json()
        if "error" in body or body.get("result", {}).get("isError"):
            return f"{tool}: {str(body.get('error') or body['result'].get('content'))[:160]}"
        return None

    def act():
        calls[0] += 1
        if calls[0] % WRITE_EVERY == 0:
            code, steps = agent["codes"].popleft()
            arguments = {"project": SLUG, "round_id": load.ids["fresh"], "code": code,
                         "result": {"result": "pass", "product_language_id": load.ids["language"], "steps": steps},
                         "repeat_key": uuid.uuid4().hex}
            _spawn(load, "agent write", True, "record_result", lambda: call("record_result", arguments))
        else:
            tool, arguments = load.rng.choice(load.reads)
            _spawn(load, "agent read", True, tool, lambda: call(tool, arguments(load.ids)))

    return _every(load, TOOL_EVERY, act)


async def _in_a_loop(load: Load, agent: dict, client: httpx.AsyncClient) -> None:
    """Call a read tool through /mcp as soon as the last call answered, until the run stops: an agent caught in a loop."""
    headers = {"Authorization": f"Bearer {agent['token']}", "Accept": "application/json, text/event-stream"}
    while not load.stopped:
        tool, arguments = load.rng.choice(load.reads)

        async def call(tool=tool, arguments=arguments) -> str | None:
            answer = await client.post("/mcp", headers=headers, json={
                "jsonrpc": "2.0", "id": 1, "method": "tools/call",
                "params": {"name": tool, "arguments": arguments(load.ids)}})
            return f"{answer.status_code}" if answer.status_code >= 400 else None
        await _timed(load, LOOP, True, tool, call)


def _loop_line(sent: list[Sent]) -> str:
    """Return the line of the agent in a loop's requests of a step: answered, refused by the limit, failed otherwise."""
    loop = [one for one in sent if one.kind == LOOP]
    if not loop:
        return ""
    refused = sum(one.failure == "429" for one in loop)
    other = sum(bool(one.failure) and one.failure != "429" for one in loop)
    return f"\n    the agent in a loop: {len(loop) - refused - other} answered, {refused} refused (429), {other} failed"


async def _lag(load: Load) -> None:
    """Measure how late the client's own loop wakes, under the step it wakes in."""
    while not load.stopped:
        started = time.perf_counter()
        await asyncio.sleep(LAG_TICK)
        load.lags.setdefault(load.step, []).append((time.perf_counter() - started - LAG_TICK) * 1000)


def _row(load: Load, step: int, people: int, agents: int) -> tuple[str, bool, bool, bool]:
    """Return the step's line of the table, whether it holds, whether it breaks, and whether the client bound it."""
    in_step = [one for one in load.sent if one.step == step]
    sent = [one for one in in_step if one.kind != LOOP]
    times = {kind: _p95([one.ms for one in sent if one.kind == kind]) for kind in TARGETS}
    failed = [one.failure for one in sent if one.failure]
    lag = _p95(load.lags.get(step, [])) or 0.0
    by_people = sum(not one.by_agent for one in sent) / STEP_SECONDS
    by_agents = sum(one.by_agent for one in sent) / STEP_SECONDS
    client_bound = lag > CLIENT_LAG_MS
    holds = not failed and all(times[kind] is None or times[kind] <= TARGETS[kind] for kind in TARGETS)
    breaks = bool(failed) or any(times[kind] is not None and times[kind] > BREAK_MS for kind in TARGETS)
    shown = " | ".join("-" if times[kind] is None else f"{times[kind]:.0f} ms" for kind in TARGETS)
    verdict = "client-bound" if client_bound else "yes" if holds else "breaks" if breaks else "no"
    line = (f"| {people} | {agents} | {by_people:.1f} | {by_agents:.1f} | {shown} | {len(failed)} | {lag:.0f} ms"
            f" | {verdict} |")
    line += _loop_line(in_step)
    if failed:
        line += "\n    failures, the first five: " + "; ".join(failed[:5])
    if not holds:
        by_what: dict[str, list[float]] = {}
        for one in sent:
            by_what.setdefault(one.what, []).append(one.ms)
        slowest = sorted(by_what.items(), key=lambda item: -_p95(item[1]))[:SLOWEST_SHOWN]
        line += "\n    the slowest, p95 (sent): " + "; ".join(f"{what} {_p95(times):.0f} ms ({len(times)})"
                                                         for what, times in slowest)
    return line, holds, breaks, client_bound


async def _run(base: str, ids: dict, pages: list[str], reads: list[tuple[str, object]], only: int | None = None,
               in_a_loop: bool = False) -> str:
    """Raise the load step by step until a step breaks; print each step's line and answer the verdict.

    The verdict names the last step up to which every step held its targets, the last step before the break, and the
    step that broke, or that the last step ran without a break. `only` holds the step of that index alone, its people
    and agents all from its start; `in_a_loop` adds the last agent of the list, calling in a loop from the first step.
    """
    load = Load(base, ids, pages, reads)
    clients = [await _signed_in(base, person) for person in ids["people"]]  # every person, before the clock starts
    print("| people | agents | people req/s | agents req/s | page p95 | save p95 | agent read p95 | agent write p95"
          " | failed | client lag p95 | holds |\n|---|---|---|---|---|---|---|---|---|---|---|", flush=True)
    loops = [asyncio.create_task(_lag(load))]
    agents_client = _client(base)
    first = only or 0
    last = len(range(PEOPLE_STEP, MOST_PEOPLE + 1, PEOPLE_STEP)) if only is None else only + 1
    if in_a_loop:
        loops.append(asyncio.create_task(_in_a_loop(load, ids["agents"][-1], agents_client)))
    verdict = {"held": "no step", "before the break": "no step", "broke": "none, the last step ran without a break"}

    async def judged(step: int) -> bool:
        """Close the step, print its line, move the verdict; answer whether the run stops."""
        people, agents = PEOPLE_STEP * (step + 1), AGENTS_STEP * (step + 1)
        line, holds, breaks, client_bound = await _closed(load, step, people, agents)
        print(line, flush=True)
        named = f"{people} people and {agents} agents"
        if client_bound or breaks:
            verdict["broke"] = f"{named} ({'the client bound it' if client_bound else 'it breaks'})"
            return True
        if holds and verdict["held"] == verdict["before the break"]:
            verdict["held"] = named
        verdict["before the break"] = named
        return False

    for step in range(first, last):
        load.step = step
        people, agents = PEOPLE_STEP * (step + 1), AGENTS_STEP * (step + 1)
        new_people, new_agents = (0, 0) if step == first else (people - PEOPLE_STEP, agents - AGENTS_STEP)
        for person, client in zip(ids["people"][new_people:people], clients[new_people:people]):
            loops += [asyncio.create_task(loop) for loop in _person(load, person, client)]
        loops += [asyncio.create_task(_agent(load, agent, agents_client)) for agent in ids["agents"][new_agents:agents]]
        began = time.perf_counter()
        if step > first and await judged(step - 1):
            break
        await asyncio.sleep(max(0.0, STEP_SECONDS - (time.perf_counter() - began)))
    else:
        load.step += 1
        await judged(last - 1)
    load.stopped = True
    for loop in loops:
        loop.cancel()
    await asyncio.gather(*loops, return_exceptions=True)
    for client in [*clients, agents_client]:
        await client.aclose()
    return "; ".join(f"{name}: {named}" for name, named in verdict.items())


async def _closed(load: Load, step: int, people: int, agents: int) -> tuple[str, bool, bool, bool]:
    """Wait for the step's last answers, then answer its line."""
    await asyncio.gather(*load.waiting.pop(step, set()))
    return _row(load, step, people, agents)


def _people_pages(base: str, ids: dict) -> list[str]:
    """Return the budget's pages a tester opens: each sent once as a tester, the ones their role refuses left out.

    The list is the budget's own (`test_budget._paths`); a refusal is a 403, so a page that answers anything else
    stays, and a 404 fails its step. The drafts page is left out by name: it reviews a batch the person's own agent
    wrote, and these people's agents write none.
    """
    with httpx.Client(base_url=base, timeout=NO_ANSWER_SECONDS) as client:
        client.post("/api/sign-in", json={"email": ids["people"][0]["email"], "password": PASSWORD})
        listed = _paths({**ids, "batch": 0})
        paths = sorted({path for read, path in listed.items() if read != DRAFTS})
        refused = [path for path in paths if client.get(path).status_code == 403]
    print(f"the pages a tester opens: {len(paths) - len(refused)} of the budget's {len(paths)};"
          f" refused by the role: {', '.join(refused) or 'none'}", flush=True)
    return [path for path in paths if path not in refused]


def _step_index(step: list[int] | None) -> int | None:
    """Return the index in the rise of a step named by its people and agents; stop when the rise holds no such step."""
    if step is None:
        return None
    people, agents = step
    index = people // PEOPLE_STEP - 1
    if people % PEOPLE_STEP or agents != AGENTS_STEP * (index + 1) or not 0 <= index < MOST_PEOPLE // PEOPLE_STEP:
        raise SystemExit(f"the rise holds no step of {people} people and {agents} agents: steps are "
                         f"{PEOPLE_STEP} people and {AGENTS_STEP} agents each")
    return index


def main() -> None:
    """Copy the kept project, start the server on it, run the load, print the table, and drop the copy."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--processes", type=int, default=1, help="the server's processes (uvicorn --workers)")
    parser.add_argument("--step", type=int, nargs=2, metavar=("PEOPLE", "AGENTS"),
                        help="hold this one step of the rise, its people and agents all at once")
    parser.add_argument("--agent-in-a-loop", action="store_true", help="add an agent that calls with no pause")
    parser.add_argument("--agent-limit", type=int, help="an agent's request limit for the run, with one process")
    arguments = parser.parse_args()
    processes, only = arguments.processes, _step_index(arguments.step)
    if arguments.agent_in_a_loop and only is None:
        raise SystemExit("--agent-in-a-loop needs --step: the rise to its last step starts the loop's agent too")
    if arguments.agent_limit is not None and processes != 1:
        raise SystemExit("--agent-limit sets the limit of one process: its workers would count by the module's")
    admin = pg.admin_url()
    reads = _agent_reads()
    name, url, ids = _prepared(admin)
    try:
        with tempfile.TemporaryDirectory(prefix="relayqa-load-") as data_dir:
            server, base = _started(url, data_dir, processes, arguments.agent_limit)
            try:
                pages = _people_pages(base, ids)
                limit = arguments.agent_limit or request_limit.AGENT_LIMIT
                print(f"\none server, {processes} process(es), {base}, an agent's limit of {limit} a minute"
                      f"{', an agent in a loop' if arguments.agent_in_a_loop else ''}:", flush=True)
                print(asyncio.run(_run(base, ids, pages, reads, only, arguments.agent_in_a_loop)), flush=True)
            finally:
                _stop(server)
                log = (Path(data_dir) / "server.log").read_text(encoding="utf-8", errors="replace")
                errors = [line for line in log.splitlines() if "Traceback" in line or "ERROR" in line]
                print(f"the server's log: {len(errors)} error lines" + "".join(f"\n  {e}" for e in errors[:10]))
    finally:
        pg.drop(admin, name)
        pg.drop(admin, pg.TEMPLATE)
        pg.release_process()


if __name__ == "__main__":
    main()
