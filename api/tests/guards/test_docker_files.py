# Docker files guard: reads Dockerfile, .dockerignore, the two compose files (deploy/compose.yaml, the tool an admin runs;
# compose.dev.yaml, a contributor's databases) and the requirements as text, with no YAML library and no Docker, and
# catches the mistakes that repeat: a secret in the image, a port open to the network, test tools in the runtime, a test
# database shared with the tool's, a published tool that builds from source, a proxy that rewrites the Host header. It
# also keeps the development server off the real database: a database of its own (compose.dev.yaml), and a server that
# refuses the real one's port when it comes from the .env file.
import re

import pytest

from app.infrastructure import config
from app.infrastructure.config import API_ROOT, REPO_ROOT

DEPLOY = REPO_ROOT / "deploy" / "compose.yaml"
DEV = REPO_ROOT / "compose.dev.yaml"


def _lines(path) -> list[str]:
    return path.read_text(encoding="utf-8").splitlines()


def _services(path) -> dict[str, list[str]]:
    """Cut a compose file into {service name: its lines}, at each `  name:` line under `services:`."""
    services: dict[str, list[str]] = {}
    current = None
    in_services = False
    for line in _lines(path):
        if line.startswith("services:"):
            in_services = True
        elif line and not line.startswith((" ", "#")):
            in_services = False
        elif in_services and line.startswith("  ") and not line.startswith("   ") and line.strip().endswith(":") \
                and not line.strip().startswith("#"):
            current = line.strip()[:-1]
            services[current] = []
        elif in_services and current is not None:
            services[current].append(line)
    return services


def _deploy() -> dict[str, list[str]]:
    services = _services(DEPLOY)
    assert {"db", "app", "backup", "caddy"} == services.keys(), f"deploy/compose.yaml services: {list(services)}"
    return services


def _dev() -> dict[str, list[str]]:
    services = _services(DEV)
    assert {"dev-db", "demo-db", "test-db", "mailpit"} == services.keys(), f"compose.dev.yaml services: {list(services)}"
    return services


def _text(lines: list[str]) -> str:
    return "\n".join(lines)


def test_the_image_never_takes_the_env_file_or_local_data():
    ignored = {line.strip() for line in _lines(REPO_ROOT / ".dockerignore")}
    assert {".env", "data", "api/.venv", "**/node_modules"} <= ignored


def _published_ports(lines: list[str]) -> list[str]:
    """Return the entries under a service's `ports:`, without their quotes."""
    ports = []
    in_ports = False
    for line in lines:
        if line.strip() == "ports:":
            in_ports = True
        elif in_ports and line.strip().startswith("- "):
            ports.append(line.strip()[2:].strip('"'))
        elif in_ports and not line.strip().startswith("#"):
            in_ports = False
    return ports


# What the one proxy of the profile `https` opens to the network: the web's two ports, and HTTP/3 on the second.
NETWORK_PORTS = {"80:80", "443:443", "443:443/udp"}


def test_a_port_open_to_the_network_is_a_port_of_the_profile_https_alone():
    # a port with no 127.0.0.1 in front is open to every interface; only the proxy a team opts into may open one, and
    # only 80 and 443, since a certificate for a public name needs them
    services = {**_deploy(), **_dev()}
    ports = {name: _published_ports(lines) for name, lines in services.items()}
    assert sum(len(published) for published in ports.values()) >= 6, ports
    failures = []
    for name, published in ports.items():
        opened = [port for port in published if not port.startswith("127.0.0.1:")]
        if opened and "profiles: [https]" not in _text(services[name]):
            failures.append(f"{name} opens {opened} to the network, outside the profile https")
        failures += [f"{name} opens {port} to the network" for port in opened if port not in NETWORK_PORTS]
    assert failures == []
    assert set(ports["caddy"]) == NETWORK_PORTS


def test_the_proxy_keeps_the_host_and_forwards_to_the_app():
    # the tool's origin rule compares a write's Origin with its Host: a proxy that rewrites Host refuses every write
    caddy = _text(_deploy()["caddy"])
    assert '"reverse-proxy"' in caddy and '"app:8765"' in caddy
    assert "change-host-header" not in caddy
    # an empty name must serve nothing in clear: without the scheme, Caddy would proxy plain HTTP on port 80
    assert '"https://${RELAYQA_DOMAIN:-}"' in caddy


def test_no_password_is_written_in_compose():
    passwords = []
    for path in (DEPLOY, DEV):
        for line in _lines(path):
            text = line.strip()
            if text.startswith(("POSTGRES_PASSWORD:", "PGPASSWORD:", "RELAYQA_TEST_DB_PASSWORD")):
                passwords.append(text)
    assert len(passwords) >= 4, passwords
    assert [p for p in passwords if not p.split(":", 1)[1].strip().startswith("${")] == []


def test_the_runtime_needs_no_test_tools():
    runtime = (API_ROOT / "requirements.txt").read_text(encoding="utf-8")
    assert "fastapi" in runtime
    for tool in ("pytest", "httpx", "ruff"):
        assert tool not in runtime
    assert _lines(API_ROOT / "requirements-dev.txt")[0] == "-r requirements.txt"


def _pins(path) -> dict[str, str]:
    """Return {package name: version} of each `name==version` line, the name lowercase with `_` as `-`, extras dropped."""
    pins = {}
    for line in _lines(path):
        found = re.match(r"^([A-Za-z0-9_.-]+)(?:\[[^\]]*\])?==([^\s;\\]+)", line)
        if found:
            pins[found.group(1).lower().replace("_", "-")] = found.group(2)
    return pins


def test_the_lock_holds_every_pin_of_the_requirements():
    # The image installs the lock alone, and CI and a contributor install requirements.txt: a pin changed in one and
    # not the other ships an image no test ran. Mutation: change fastapi's version in requirements.txt; this fails
    # naming it.
    wanted = _pins(API_ROOT / "requirements.txt")
    locked = _pins(API_ROOT / "requirements.lock")
    assert "fastapi" in wanted and len(locked) > len(wanted), (wanted, len(locked))
    assert {name: (version, locked.get(name)) for name, version in wanted.items() if locked.get(name) != version} == {}


def test_the_admins_compose_runs_a_published_image_and_starts_no_tool_by_itself():
    services = _deploy()
    app = _text(services["app"])
    assert "image: ${RELAYQA_IMAGE:?" in app and "${RELAYQA_VERSION:?" in app
    assert "build:" not in _text(services["db"]) + app + _text(services["backup"])
    assert "profiles: [tools]" in _text(services["backup"])
    assert "ports:" not in _text(services["db"])


def test_the_test_database_shares_nothing_with_the_tools_database():
    test_db = _text(_dev()["test-db"])
    assert "RELAYQA_TEST_DB_PORT" in test_db
    assert "testdata:" in test_db
    assert "RELAYQA_TEST_DB_USER" in test_db and "RELAYQA_TEST_DB_PASSWORD" in test_db
    assert "POSTGRES_USER}" not in test_db and "pgdata" not in test_db
    for name, lines in _deploy().items():
        text = _text(lines)
        assert "RELAYQA_TEST_" not in text and "testdata" not in text, name
    # its volume keeps the name the kept large project is on, whichever file holds the service
    assert re.search(r"^  testdata:\n    name: relayqa_testdata$", DEV.read_text(encoding="utf-8"), re.MULTILINE)


def test_only_the_test_database_gives_up_durability():
    # `test-db` runs without disk sync to make the tests fast; the same flags on `db` would lose an admin's data in a crash
    flags = ("fsync", "synchronous_commit", "full_page_writes")
    assert "fsync=off" in _text(_dev()["test-db"])
    for name, lines in _deploy().items():
        assert [flag for flag in flags if flag in _text(lines)] == [], name


def _env_example() -> dict[str, str]:
    """Return the keys of .env.example."""
    pairs = (line.split("=", 1) for line in _lines(REPO_ROOT / ".env.example") if "=" in line and not line.startswith("#"))
    return {key.strip(): value.strip() for key, value in pairs}


def test_the_development_database_shares_nothing_with_the_tools_database():
    dev = _dev()
    dev_db, demo_db = _text(dev["dev-db"]), _text(dev["demo-db"])
    assert "name: relayqa-dev" in DEV.read_text(encoding="utf-8")
    assert "devdata:" in dev_db
    assert "RELAYQA_DEV_DB_PORT" in dev_db and "RELAYQA_DEV_DB_USER" in dev_db and "RELAYQA_DEV_DB_PASSWORD" in dev_db
    for text in (dev_db, demo_db):
        assert '"127.0.0.1:' in text
        assert "POSTGRES_USER}" not in text and "POSTGRES_PASSWORD}" not in text and "pgdata" not in text
        assert "RELAYQA_TEST_" not in text and "testdata" not in text
    # and the url a new clone copies points the development server at dev-db, not at a tool that holds real data
    env = _env_example()
    real_port = config.REAL_DB_DEFAULT_PORT
    assert len({real_port, env["RELAYQA_TEST_DB_PORT"], env["RELAYQA_DEV_DB_PORT"]}) == 3
    url = env["RELAYQA_DATABASE_URL"]
    assert f"//{env['RELAYQA_DEV_DB_USER']}:{env['RELAYQA_DEV_DB_PASSWORD']}@127.0.0.1:{env['RELAYQA_DEV_DB_PORT']}/" in url
    assert not re.search(rf":{real_port}/", url)


@pytest.fixture
def env_file(tmp_path, monkeypatch):
    """Return a writer of a .env file read in place of the repo's, with RELAYQA_DATABASE_URL not yet in the environment."""
    monkeypatch.delenv("RELAYQA_DATABASE_URL")
    monkeypatch.setattr(config, "_FROM_ENV_FILE", {})

    def write(*lines: str) -> None:
        path = tmp_path / ".env"
        path.write_text("\n".join(lines), encoding="utf-8")
        monkeypatch.setattr(config, "REPO_ROOT", tmp_path)

    yield write
    monkeypatch.delenv("RELAYQA_DATABASE_URL", raising=False)


def test_the_server_refuses_the_real_database_from_the_env_file(env_file, monkeypatch):
    # The development server migrates the database it points at on start: an .env that still carries the real one's
    # port must stop it before any connection. Whether RELAYQA_DB_PORT is the default or moved.
    monkeypatch.delenv("RELAYQA_DB_PORT", raising=False)
    env_file("RELAYQA_DATABASE_URL=postgresql+psycopg://relayqa:x@127.0.0.1:55432/relayqa")
    with pytest.raises(RuntimeError, match="port 55432, the real database's"):
        config.database_url()
    with pytest.raises(RuntimeError, match="real database's"):  # a second call does not slip through
        config.database_url()


def test_the_server_refuses_a_moved_real_port_from_the_env_file(env_file, monkeypatch):
    monkeypatch.setenv("RELAYQA_DB_PORT", "6000")
    env_file("RELAYQA_DATABASE_URL=postgresql+psycopg://relayqa:x@127.0.0.1:6000/relayqa")
    with pytest.raises(RuntimeError, match="port 6000"):
        config.database_url()


def test_the_server_takes_the_development_database_from_the_env_file(env_file, monkeypatch):
    # the twin: the same file with the development port goes through
    monkeypatch.delenv("RELAYQA_DB_PORT", raising=False)
    env_file("RELAYQA_DATABASE_URL=postgresql+psycopg://relayqa_dev:x@127.0.0.1:55434/relayqa_dev")
    assert config.database_url().endswith(":55434/relayqa_dev")


def test_the_server_trusts_a_url_set_in_the_environment(env_file, monkeypatch):
    # Docker gives the real tool its url in the environment, at the database's own port inside the network; and a
    # person who sets the variable by hand has said which database they mean
    monkeypatch.delenv("RELAYQA_DB_PORT", raising=False)
    env_file("RELAYQA_DATABASE_URL=postgresql+psycopg://relayqa_dev:x@127.0.0.1:55434/relayqa_dev")
    monkeypatch.setenv("RELAYQA_DATABASE_URL", "postgresql+psycopg://relayqa:x@127.0.0.1:55432/relayqa")
    assert config.database_url().endswith(":55432/relayqa")
