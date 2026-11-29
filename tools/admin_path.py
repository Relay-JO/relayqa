"""Walk the admin's path on the system it runs on, against an image: install the tool by the install script as a user's
line runs it, refuse a second install, back it up, change a row, restore, and read the old row back, refuse a backup
whose dump or attachments are cut and keep the data it had, update to a second
tag of the image, stop an update at an image that does not exist, refuse an update while the tool is not healthy, see an
update to a version that does not start go back by itself with every write kept, and one whose migration ran before it
failed go back to the previous schema and data, and one whose `compose.yaml` Compose refuses go back to the previous
files, restore a backup into a second tool installed fresh, find no link's
secret in the app's log, see a large body refused with no session, and open the tool over HTTPS behind Caddy on
`localhost`: a certificate of Caddy's own root, a `Secure` cookie, a write that carries the page's `Origin`, the limit
of failed sign-ins by address, and the client's address in the security log. The install, the backup, the restore and
the update print no line of Docker's progress when they succeed.

The walk runs in compose projects, ports and folders of its own, and removes only those. It runs the install script
and the host script the system uses (`install.ps1` and `relayqa.cmd` on Windows, `install.sh` and `relayqa.sh`
elsewhere), so one walk proves the scripts of both systems. The install and the update read a local archive of
`deploy/` and the image named, not GitHub. Each step prints, and the first one that fails ends the walk with exit code 1.
The steps over HTTPS need ports 80 and 443 free on the machine, and stop, naming the port, before they change `.env`.

Usage:
    python tools/admin_path.py IMAGE:TAG        # for example relayqa:path, after `docker build -t relayqa:path .`
"""
import codecs
import errno
import http.client
import io
import json
import os
import re
import secrets
import shutil
import socket
import ssl
import stat
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOST_SCRIPT = "relayqa.cmd" if os.name == "nt" else "relayqa.sh"
DEMO_NAME = "Demo shop"
NEWER_REVISION = "9999_from_a_newer_tool"
# A manifest value that would run `touch` if a script put it into shell arithmetic.
PLANTED_COMMAND = "x[$(touch /backups/planted)]"
# A file only the second archive holds: the swap moved it into the folder.
UPDATE_MARKER = "update-marker.txt"
MATCH_LINE = "the restored counts match the backup"
NOTHING_CHANGED = "the backup could not be restored; nothing was changed"
# Where a restore builds the backup's attachments beside the tool's (deploy/backup.sh: INCOMING_FILES).
INCOMING_FILES = "/data/.restore"
# The setup code's form: 5 groups of 4 from the alphabet with no look-alikes (identity/accounts.py: SETUP_CODE_ALPHABET).
SETUP_CODE = re.compile(r"\b[A-HJKMNP-Z2-9]{4}(?:-[A-HJKMNP-Z2-9]{4}){4}\b")
# What a command that succeeded never prints: a line of Docker's progress, PostgreSQL's notices, or PowerShell's error
# block.
NOISE = re.compile(r"^\s*(?:(?:Container|Network|Volume|Image) |NOTICE:)|CategoryInfo", re.MULTILINE)
# The one line a failed update ends with, once the previous version runs again.
WENT_BACK = "{failed} did not start; RelayQA runs {previous} again, with your data as it was"
# A file only a failing update's archive holds, and the line it adds to `compose.yaml`: both gone after the way back.
FAILED_MARKER = "failed-marker.txt"
FAILED_COMPOSE_LINE = b"\n# a newer tool version's file\n"
# A line Compose refuses on this tool: the newer `compose.yaml` needs a setting `.env` does not hold.
UNSET_SETTING_LINE = b"\nx-newer: ${RELAYQA_NEWER_SETTING:?set RELAYQA_NEWER_SETTING in .env}\n"
# The migration of a newer tool version: it adds a table and changes a row, and says in the app's log that it ran.
MIGRATION_SAID = "walk: the newer tool's migration ran"
MIGRATION = f'''"""walk: a migration of a newer tool version"""
from alembic import op

revision = "9998_walk"
down_revision = "{{head}}"


def upgrade() -> None:
    op.execute("CREATE TABLE walk_migrated (id int)")
    op.execute("UPDATE projects SET name = 'Renamed by the newer tool' WHERE slug = 'demo-shop'")
    print({MIGRATION_SAID!r}, flush=True)
'''
# The migration image's health check: it waits for the server to answer, so the migration has run, then fails.
FAIL_ONCE_UP = '''import time
import urllib.request

while True:
    try:
        urllib.request.urlopen("http://127.0.0.1:8765/api/health", timeout=2)
        break
    except OSError:
        time.sleep(0.2)
raise SystemExit(1)
'''
# The demo's owner is the tool's first admin; its password shows once, in the demo's output.
DEMO_OWNER = "owner@demo.local"
DEMO_OWNER_PASSWORD = re.compile(rf"{re.escape(DEMO_OWNER)}\s+password (\S+)")
PASSWORD_LINE = re.compile(r"^POSTGRES_PASSWORD=([A-Za-z0-9]{32})$", re.MULTILINE)
# The three lines an admin adds to `.env` to open the tool over HTTPS ("Run the tool" § Reach from the network), with a
# name only this machine resolves.
HTTPS_NAME = "localhost"
HTTPS_ENV_LINES = ("COMPOSE_PROFILES=https", f"RELAYQA_DOMAIN={HTTPS_NAME}", "RELAYQA_TRUSTED_PROXY=1")
# Where Caddy keeps its own authority's root: the command of "Run the tool" § Reach from the network copies it from there.
CADDY_ROOT = "/data/caddy/pki/authorities/local/root.crt"
# The failed sign-ins one address makes before the server pauses it (identity/accounts.py: ADDRESS_LIMIT).
ADDRESS_LIMIT = 10
# An upload's declared size, past the body limit (infrastructure/config.py: MAX_BODY_BYTES).
LARGE_UPLOAD_BYTES = 50 * 1024 * 1024


class StepFailed(Exception):
    """A step of the walk did not end as the admin's path says it does."""


class Walk:
    """One tool in a folder of its own: its compose project, its port, and the commands an admin types in it."""

    def __init__(self, image: str, folder: Path):
        """Pick the walk's project and port, and pack `deploy/` into the archive the install reads."""
        name, _, version = image.rpartition(":")
        if not name:
            raise StepFailed(f"name the image with its tag, as image:tag; got {image!r}")
        self.folder = folder
        self.image, self.version = name, version
        self.next_tag = ""   # the second tag of the image, set by the update step
        self.root = folder / "root.crt"   # Caddy's root certificate, copied out by the first HTTPS step
        self.cookie = ""     # the first admin's session cookie, from the HTTPS sign-in
        self.password = ""   # the first admin's password: the demo owner's, printed by the install step
        self.project = f"relayqa-path-{secrets.token_hex(3)}"
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.refuse_a_taken_project()
        self.archive = folder.parent / "relayqa-deploy.tar.gz"
        with tarfile.open(self.archive, "w:gz") as pack:
            pack.add(ROOT / "deploy", arcname=".")

    def refuse_a_taken_project(self) -> None:
        """Stop when a container already carries this walk's compose project name: the walk touches only its own."""
        taken = self.run(["docker", "ps", "-a", "-q", "--filter", f"label=com.docker.compose.project={self.project}"],
                         cwd=ROOT)
        if taken.stdout.strip():
            raise StepFailed(f"the compose project {self.project} is taken by another container; run again")

    @staticmethod
    def run(command: list[str], cwd: Path, env: dict[str, str] | None = None,
            piped_text: str | None = None) -> subprocess.CompletedProcess:
        """Run a command with no input, or with `piped_text` on its standard input, and return its output and error in one text."""
        feed = {"stdin": subprocess.DEVNULL} if piped_text is None else {"input": piped_text}
        return subprocess.run(command, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                              encoding="utf-8", errors="replace", check=False, **feed)

    def install(self) -> subprocess.CompletedProcess:
        """Run the install script as a user's line runs it, with this walk's folder, image, port and project.

        On Windows the script's text goes into `iex`, as `irm <address> | iex` does; elsewhere it is fed to `sh` on its
        standard input, as `curl <address> | sh` does. `iex` ends with 0 whatever the script said, so the Windows line
        then exits with `$LASTEXITCODE`, which a refusal sets.
        """
        env = {**os.environ, "RELAYQA_ARCHIVE": str(self.archive), "RELAYQA_IMAGE": self.image,
               "RELAYQA_VERSION": self.version, "RELAYQA_DIR": str(self.folder), "RELAYQA_PORT": str(self.port),
               "COMPOSE_PROJECT_NAME": self.project, "RELAYQA_NO_BROWSER": "1"}
        if os.name == "nt":
            quoted = str(ROOT / "install.ps1").replace("'", "''")
            line = f"Get-Content -Raw -LiteralPath '{quoted}' | iex; exit $LASTEXITCODE"
            return self.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", line], cwd=ROOT, env=env)
        return self.run(["sh"], cwd=ROOT, env=env, piped_text=(ROOT / "install.sh").read_text(encoding="utf-8"))

    def compose(self, *args: str) -> str:
        """Run `docker compose` in the folder, and return its output.

        Raises:
            StepFailed: with the output, when the command fails.
        """
        done = self.run(["docker", "compose", "-p", self.project, *args], cwd=self.folder)
        if done.returncode != 0:
            raise StepFailed(f"docker compose {' '.join(args[:2])} exited {done.returncode}:\n{done.stdout}")
        return done.stdout

    def host(self, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
        """Run the host script the way an admin types it, in the folder."""
        return self.run([str(self.folder / HOST_SCRIPT), *args], cwd=self.folder, env=env)

    def update(self, version: str, archive: Path | None = None) -> subprocess.CompletedProcess:
        """Run `update` to a tool version, reading a local archive (this walk's `deploy/` by default) in place of GitHub's."""
        return self.host("update", version, env={**os.environ, "RELAYQA_ARCHIVE": str(archive or self.archive)})

    def failing_archive(self, compose_line: bytes = FAILED_COMPOSE_LINE, name: str = "") -> Path:
        """Pack `deploy/` as a newer tool version could change it: a line more in `compose.yaml`, and a new file.

        Args:
            name: a project name the archive's `compose.yaml` takes in place of the product's.
        """
        failing = self.folder.parent / "relayqa-deploy-failing.tar.gz"
        with tarfile.open(failing, "w:gz") as pack:
            for source in sorted((ROOT / "deploy").iterdir()):
                data = source.read_bytes()
                if source.name == "compose.yaml":
                    data = (named_compose(data, name) if name else data) + compose_line
                add_member(pack, source.name, data, source.stat().st_mode)
            add_member(pack, FAILED_MARKER, b"moved by the failed update")
        return failing

    def build_image(self, tag: str, health: str, files: dict[str, tuple[str, str]] | None = None) -> None:
        """Build a tag of the image on the second tag, with another health check and the files given.

        Args:
            health: the `HEALTHCHECK` line of the new image.
            files: for each file name in the build's folder, its path in the image and its text.
        """
        context = self.folder.parent / f"image-{tag}"
        context.mkdir()
        lines = [f"FROM {self.image}:{self.next_tag}"]
        for name, (target, text) in (files or {}).items():
            (context / name).write_text(text, encoding="utf-8", newline="\n")
            lines.append(f"COPY {name} {target}")
        (context / "Dockerfile").write_text("\n".join([*lines, health, ""]), encoding="utf-8", newline="\n")
        built = self.run(["docker", "build", "-q", "-t", f"{self.image}:{tag}", "."], cwd=context)
        expect(built.returncode == 0, f"could not build the image {tag}", built.stdout)

    def newer_archive(self) -> Path:
        """Pack `deploy/` again with a marker file, a planted `.env` and a planted backup, as a newer tool version could."""
        newer = self.folder.parent / "relayqa-deploy-newer.tar.gz"
        with tarfile.open(newer, "w:gz") as pack:
            pack.add(ROOT / "deploy", arcname=".")
            for name, text in ((UPDATE_MARKER, "moved by the update"), (".env", "POSTGRES_PASSWORD=planted"),
                               ("backups/planted.tar", "planted")):
                data = text.encode("utf-8")
                member = tarfile.TarInfo(name)
                member.size = len(data)
                pack.addfile(member, io.BytesIO(data))
        return newer

    def set_env_version(self, version: str) -> None:
        """Name a tool version in the folder's `.env`, as an admin's editor does."""
        env_file = self.folder / ".env"
        text = env_file.read_text(encoding="utf-8")
        changed = re.sub(r"^RELAYQA_VERSION=.*$", f"RELAYQA_VERSION={version}", text, flags=re.MULTILINE)
        env_file.write_bytes(changed.encode("utf-8"))

    def app_state(self) -> str:
        """Return what `update` reads of the `app` container: its state and its health."""
        return self.compose("ps", "app", "--format", "{{.State}}|{{.Health}}").strip()

    def folder_files(self) -> dict[str, bytes]:
        """Return what the tool's folder holds beside `.env` and `backups/`: each file's bytes, and each folder's name."""
        return {path.name: path.read_bytes() if path.is_file() else b"a folder"
                for path in self.folder.iterdir() if path.name not in (".env", "backups")}

    def counts(self) -> str:
        """Return every project's counts, by the query a backup's manifest is made with."""
        return self.sql((ROOT / "deploy" / "backup-counts.sql").read_text(encoding="utf-8"))

    def as_it_is(self) -> dict[str, object]:
        """Return what a failed update promises to leave as it was: the folder, `.env`, the version and the data."""
        return {"the folder's files": self.folder_files(), ".env": (self.folder / ".env").read_bytes(),
                "the running image": self.running_image(),
                "the schema's revision": self.sql("SELECT version_num FROM alembic_version"),
                "the project's name": self.sql("SELECT name FROM projects WHERE slug = 'demo-shop'"),
                "the projects' counts": self.counts(), "the attachments": self.attachment_hashes()}

    def env_version(self) -> str:
        """Return the `RELAYQA_VERSION` the folder's `.env` names."""
        return re.search(r"^RELAYQA_VERSION=(.*)$", (self.folder / ".env").read_text(encoding="utf-8"), re.MULTILINE).group(1).strip()

    def running_image(self) -> str:
        """Return the image the running `app` container was made from."""
        return self.compose("ps", "app", "--format", "{{.Image}}").strip()

    def sql(self, statement: str) -> str:
        """Run one statement in the database, and return its single answer."""
        return self.compose("exec", "-T", "db", "psql", "-U", "relayqa", "-d", "relayqa", "-tA", "-c", statement).strip()

    def https(self, method: str, path: str, body: dict | None = None) -> tuple[int, str, dict]:
        """Call the tool over HTTPS at the walk's name, and return (status, Set-Cookie, body).

        The certificate and the name are always verified against the walk's copy of Caddy's root, as a browser does. A
        call carries the page's `Origin` and the session cookie once the walk holds one.
        """
        context = ssl.create_default_context(cafile=str(self.root))
        connection = http.client.HTTPSConnection(HTTPS_NAME, 443, context=context, timeout=30)
        headers = {"Content-Type": "application/json", "Origin": f"https://{HTTPS_NAME}"}
        if self.cookie:
            headers["Cookie"] = self.cookie
        try:
            connection.request(method, path, json.dumps(body) if body is not None else None, headers)
            answer = connection.getresponse()
            raw = answer.read().decode("utf-8")
            return answer.status, answer.getheader("Set-Cookie") or "", (json.loads(raw) if raw else {})
        finally:
            connection.close()

    def post_json(self, method: str, path: str, body: dict, cookie: str = "") -> tuple[int, str, dict]:
        """Send a JSON body over plain HTTP on the walk's port, as the tool's page does, and return (status, Set-Cookie, body)."""
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        headers = {"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{self.port}", "Cookie": cookie}
        try:
            connection.request(method, path, json.dumps(body), headers)
            answer = connection.getresponse()
            raw = answer.read().decode("utf-8")
            return answer.status, answer.getheader("Set-Cookie") or "", (json.loads(raw) if raw else {})
        finally:
            connection.close()

    def http(self, method: str, path: str, headers: dict[str, str] | None = None) -> tuple[int, dict]:
        """Call the tool over plain HTTP on the walk's port, sending headers alone, and return (status, the JSON body or {}).

        A `Content-Length` in `headers` declares a body the call never sends: an answer that comes back was given before
        the server read a byte of it.
        """
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        try:
            connection.putrequest(method, path)
            for name, value in (headers or {}).items():
                connection.putheader(name, value)
            connection.endheaders()
            answer = connection.getresponse()
            raw = answer.read().decode("utf-8")
            json_body = answer.getheader("Content-Type", "").startswith("application/json")
            return answer.status, (json.loads(raw) if raw and json_body else {})
        finally:
            connection.close()

    def attachment_hashes(self) -> str:
        """Return the hash and path of every file under the projects' folder, as the running app sees them."""
        return self.compose("exec", "-T", "app", "sh", "-c",
                            "find /data/projects -type f -exec sha256sum {} + | sort").strip()

    def on_files_volume(self, path: str) -> bool:
        """Return whether a path exists on the attachments' volume."""
        return self.run(["docker", "compose", "-p", self.project, "run", "--rm", "-T", "--entrypoint", "test", "backup",
                         "-e", path], cwd=self.folder).returncode == 0

    def backups(self) -> list[Path]:
        """Return the backup files the tool's folder holds."""
        return sorted((self.folder / "backups").glob("relayqa-backup-*.tar"))

    def remove(self) -> None:
        """Remove this walk's containers and volumes, and nothing else; an install that never made its folder started none."""
        if not self.folder.exists():
            return
        subprocess.run(["docker", "compose", "-p", self.project, "down", "-v"], cwd=self.folder, stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)


def expect(condition: bool, said: str, output: str = "") -> None:
    """Raise a failed step with what the admin's path promised, and the output that broke the promise."""
    if not condition:
        raise StepFailed(f"{said}\n{output}".rstrip())


def expect_plain(done: subprocess.CompletedProcess) -> None:
    """Expect a command's output to hold no line of Docker's progress, no notice and no PowerShell error block."""
    expect(NOISE.search(done.stdout) is None, "the output holds Docker's progress, a notice or an error block", done.stdout)


def add_member(pack: tarfile.TarFile, name: str, data: bytes, mode: int = 0o644) -> None:
    """Add a file of these bytes to an archive."""
    member = tarfile.TarInfo(name)
    member.size, member.mode = len(data), mode
    pack.addfile(member, io.BytesIO(data))


def named_compose(data: bytes, name: str) -> bytes:
    """Return the product's `compose.yaml` under another project name, written in the file as the product writes its own."""
    changed = data.replace(b"\nname: relayqa", f"\nname: {name}".encode(), 1)
    expect(changed != data, "compose.yaml names no project where the walk reads it")
    return changed


class ProfileWriter(threading.Thread):
    """Rename the first admin through the running tool, again and again, until the tool stops answering.

    `acked` is the number in the last name the server answered 200 to: a write the tool took.
    """

    def __init__(self, walk: Walk):
        """Sign the first admin in and take the first write, so the writer starts on a tool that answers."""
        super().__init__(daemon=True)
        self.walk, self.acked, self.ended = walk, 0, ""
        status, cookie, self.me = walk.post_json("POST", "/api/sign-in", {"email": DEMO_OWNER, "password": walk.password})
        expect(status == 200, f"the writer's sign-in answered {status}: {self.me}")
        self.cookie = cookie.split(";", 1)[0]
        status = self.write(1)
        expect(status == 200, f"the writer's first write answered {status}")
        self.acked = 1

    def write(self, number: int) -> int:
        """Name the admin with a number, and return the answer's status."""
        body = {"name": f"walk write {number}", "lang": self.me["lang"], "stall_days": self.me["stall_days"],
                "time_zone": None}
        return self.walk.post_json("PUT", "/api/me/profile", body, self.cookie)[0]

    def run(self) -> None:
        """Write the next number until a write fails, and keep why in `ended`."""
        while not self.ended:
            try:
                status = self.write(self.acked + 1)
            except (OSError, http.client.HTTPException) as refused:
                self.ended = repr(refused)
                return
            if status != 200:
                self.ended = f"status {status}"
                return
            self.acked += 1
            time.sleep(0.05)


def with_member(source: Path, target: Path, name: str, change: Callable[[bytes], bytes]) -> None:
    """Write a copy of a backup whose member `name` is what `change` makes of it, every other member as it was."""
    with tarfile.open(source) as original, tarfile.open(target, "w") as copy:
        for member in original.getmembers():
            data = original.extractfile(member).read()
            if member.name == name:
                data = change(data)
            member.size = len(data)
            copy.addfile(member, io.BytesIO(data))


def with_manifest(source: Path, target: Path, **changes: str) -> None:
    """Write a copy of a backup whose manifest carries other values."""
    def changed(data: bytes) -> bytes:
        return json.dumps({**json.loads(data), **changes}, indent=2).encode("utf-8")
    with_member(source, target, "manifest.json", changed)


def cut_short(data: bytes, name: str) -> bytes:
    """Return a backup's member cut so that something it holds is lost: in the middle of its largest file for a tar.

    Half of a small tar is often its zero padding alone, and a tar cut there is still whole.
    """
    if not name.endswith(".tar"):
        return data[:len(data) // 2]
    with tarfile.open(fileobj=io.BytesIO(data)) as inner:
        largest = max((m for m in inner.getmembers() if m.isfile()), key=lambda m: m.size)
    return data[:largest.offset_data + largest.size // 2]


def files_in(backup: Path) -> list[str]:
    """Return the names the backup's attachments' archive holds."""
    with tarfile.open(backup) as outer, tarfile.open(fileobj=outer.extractfile("files.tar")) as files:
        return files.getnames()


def install(walk: Walk) -> None:
    """Install by the script, expect the address, a setup code the server holds and a private `.env`, then fill the demo."""
    done = walk.install()
    expect(done.returncode == 0, f"the install exited {done.returncode}", done.stdout)
    expect_plain(done)
    expect(f"http://127.0.0.1:{walk.port}" in done.stdout, "the install did not print the tool's address", done.stdout)
    printed = SETUP_CODE.findall(done.stdout)
    expect(len(printed) == 1, "the install did not print one setup code", done.stdout)
    kept = walk.compose("exec", "-T", "app", "cat", "/data/setup-code.txt").strip()
    expect(printed[0] == kept, f"the printed setup code {printed[0]} is not the one the server kept", done.stdout)
    env_file = walk.folder / ".env"
    raw = env_file.read_bytes()
    expect(not raw.startswith(codecs.BOM_UTF8), ".env starts with a byte-order mark")
    password = PASSWORD_LINE.search(raw.decode("utf-8"))
    expect(password is not None, "POSTGRES_PASSWORD in .env is not 32 letters and digits")
    expect(password.group(1) not in done.stdout, "the install printed the database password", done.stdout)
    if os.name != "nt":
        mode = stat.S_IMODE(env_file.stat().st_mode)
        expect(mode == 0o600, f".env has mode {mode:o}, not 600")
    demo = walk.compose("exec", "-T", "app", "python", "-m", "app.cli", "demo")
    owner = DEMO_OWNER_PASSWORD.search(demo)
    expect(owner is not None, "the demo printed no password for its owner, the first admin", demo)
    walk.password = owner.group(1)
    expect(walk.sql("SELECT name FROM projects WHERE slug = 'demo-shop'") == DEMO_NAME, "the demo project is not in the tool")


def a_second_install_is_refused(walk: Walk) -> None:
    """Expect a second install into the same folder to stop, and to change neither `.env` nor the running containers."""
    env_before = (walk.folder / ".env").read_bytes()
    containers_before = walk.compose("ps", "-q")
    done = walk.install()
    expect(done.returncode != 0, "a second install exited 0", done.stdout)
    expect("installed in" in done.stdout and "already" in done.stdout, "the refusal does not say it is installed already",
           done.stdout)
    expect_plain(done)
    expect(len(done.stdout.strip().splitlines()) == 1, "the refusal is not one line", done.stdout)
    expect((walk.folder / ".env").read_bytes() == env_before, "a refused install changed .env")
    expect(walk.compose("ps", "-q") == containers_before, "a refused install changed the containers")


def back_up(walk: Walk) -> None:
    """Back up, and expect one file and the demo project's line."""
    done = walk.host("backup")
    expect(done.returncode == 0, f"backup exited {done.returncode}", done.stdout)
    expect(len(walk.backups()) == 1, "backup wrote no single file in backups/", done.stdout)
    expect("demo-shop" in done.stdout, "backup printed no line for demo-shop", done.stdout)
    expect_plain(done)


def restore_brings_the_name_back(walk: Walk) -> None:
    """Rename the project, restore the backup, and expect the old name, a second backup of what was there, and a match."""
    walk.sql("UPDATE projects SET name = 'Renamed by the walk' WHERE slug = 'demo-shop'")
    first = walk.backups()[0]
    done = walk.host("restore", os.path.join("backups", first.name), "--yes")
    expect(done.returncode == 0, f"restore exited {done.returncode}", done.stdout)
    expect(MATCH_LINE in done.stdout, "restore did not say the counts match", done.stdout)
    expect_plain(done)
    expect(walk.sql("SELECT name FROM projects WHERE slug = 'demo-shop'") == DEMO_NAME, "the old name did not come back")
    expect(len(walk.backups()) == 2, "restore did not back up what was there first", done.stdout)


def a_cut_backup_changes_nothing(walk: Walk, member: str) -> None:
    """Restore a copy of the backup whose `member` is cut, over a killed restore's leftover folder, and expect a refusal.

    The refusal is 2, the tool running, its name and its files as they were, no leftover, and a safety backup that holds
    none of the leftover.
    """
    walk.sql("UPDATE projects SET name = 'Renamed before a cut backup' WHERE slug = 'demo-shop'")
    files_before = walk.attachment_hashes()
    expect(bool(files_before), "the tool holds no attachment to compare")
    crafted = walk.folder / "backups" / f"relayqa-backup-cut-{member.replace('.', '-')}.tar"
    with_member(walk.backups()[0], crafted, member, lambda data: cut_short(data, member))
    walk.compose("run", "--rm", "-T", "--entrypoint", "sh", "backup", "-c",
                 f"mkdir -p {INCOMING_FILES}/projects && echo left > {INCOMING_FILES}/projects/left.txt")
    done = walk.host("restore", os.path.join("backups", crafted.name), "--yes")
    expect(done.returncode == 2, f"a backup with a cut {member} exited {done.returncode}, not 2", done.stdout)
    expect(NOTHING_CHANGED in done.stdout, "the refusal does not say nothing was changed", done.stdout)
    expect(walk.http("GET", "/api/health")[0] == 200, "the tool does not run after a refused restore", done.stdout)
    expect(walk.sql("SELECT name FROM projects WHERE slug = 'demo-shop'") == "Renamed before a cut backup",
           "a refused restore replaced the data")
    expect(walk.attachment_hashes() == files_before, "a refused restore changed the attachments")
    expect(walk.sql("SELECT count(*) FROM pg_database WHERE datname <> 'relayqa' AND datname LIKE 'relayqa%'") == "0",
           "a refused restore left its second database")
    expect(not walk.on_files_volume(INCOMING_FILES), f"a refused restore left {INCOMING_FILES}")
    safety = max(walk.backups(), key=lambda path: path.stat().st_mtime)
    expect(not any(name.startswith(f"./{INCOMING_FILES.rsplit('/', 1)[1]}") for name in files_in(safety)),
           f"the backup written over a leftover holds {INCOMING_FILES}")


def a_cut_dump_changes_nothing(walk: Walk) -> None:
    """Expect a backup whose database dump is cut to be refused, and to change nothing."""
    a_cut_backup_changes_nothing(walk, "db.dump")


def a_cut_files_archive_changes_nothing(walk: Walk) -> None:
    """Expect a backup whose attachments' archive is cut to be refused, and to change nothing."""
    a_cut_backup_changes_nothing(walk, "files.tar")


def a_missing_file_is_refused(walk: Walk) -> None:
    """Expect exit code 2 and the way to fix it, for a file that is not in backups/."""
    done = walk.host("restore", os.path.join("backups", "no-such.tar"))
    expect(done.returncode == 2, f"a missing file exited {done.returncode}, not 2", done.stdout)
    expect("put the file in backups/ first" in done.stdout, "the refusal does not say where the file goes", done.stdout)


def a_newer_backup_is_refused(walk: Walk) -> None:
    """Expect a backup from an unknown revision to be refused, and to replace and back up nothing."""
    walk.sql("UPDATE projects SET name = 'Renamed again' WHERE slug = 'demo-shop'")
    crafted = walk.folder / "backups" / "relayqa-backup-from-a-newer-tool.tar"
    with_manifest(walk.backups()[0], crafted, schema_revision=NEWER_REVISION)
    held = len(walk.backups())
    done = walk.host("restore", os.path.join("backups", crafted.name), "--yes")
    expect(done.returncode == 2, f"a newer backup exited {done.returncode}, not 2", done.stdout)
    expect(walk.sql("SELECT name FROM projects WHERE slug = 'demo-shop'") == "Renamed again", "a refused restore replaced the data")
    expect(len(walk.backups()) == held, "a refused restore wrote a backup", done.stdout)


def a_planted_manifest_runs_nothing(walk: Walk) -> None:
    """Expect a manifest whose PostgreSQL version holds a shell command to be refused with 2, the command unrun."""
    crafted = walk.folder / "backups" / "relayqa-backup-planted.tar"
    with_manifest(walk.backups()[0], crafted, postgres_server_version=PLANTED_COMMAND)
    done = walk.host("restore", os.path.join("backups", crafted.name), "--yes")
    expect(done.returncode == 2, f"a planted manifest exited {done.returncode}, not 2", done.stdout)
    expect(not (walk.folder / "backups" / "planted").exists(), "a command written in a manifest ran")


def an_update_to_a_second_tag_runs_it_and_backs_up(walk: Walk) -> None:
    """Update to a second tag of the same image, and expect a new backup, `.env` and the container on it, and the line.

    The health check still says the one tool version, since the image is the same: the tag is what changes. A second
    update to the same tag changes nothing and writes no backup.
    """
    walk.next_tag = f"{walk.version}-update"
    subprocess.run(["docker", "tag", f"{walk.image}:{walk.version}", f"{walk.image}:{walk.next_tag}"], check=True)
    held = {file.name for file in walk.backups()}
    done = walk.update(walk.next_tag, walk.newer_archive())
    expect(done.returncode == 0, f"update exited {done.returncode}", done.stdout)
    expect((walk.folder / UPDATE_MARKER).is_file(), "update did not move the new tool version's files into the folder", done.stdout)
    expect(not (walk.folder / "backups" / "planted.tar").exists(), "update let the archive write into backups/", done.stdout)
    expect(not (walk.folder / ".update").exists(), "update left .update/ in the folder", done.stdout)
    expect(len(walk.backups()) == len(held) + 1, "update wrote no new file in backups/", done.stdout)
    expect(walk.env_version() == walk.next_tag, ".env does not name the new tool version", done.stdout)
    expect(walk.running_image() == f"{walk.image}:{walk.next_tag}", "the container does not run the new tag", done.stdout)
    raw = (walk.folder / ".env").read_bytes()
    expect(not raw.startswith(codecs.BOM_UTF8), "update put a byte-order mark in .env")
    expect(PASSWORD_LINE.search(raw.decode("utf-8")) is not None, "update changed a line of .env besides the version")
    if os.name != "nt":
        mode = stat.S_IMODE((walk.folder / ".env").stat().st_mode)
        expect(mode == 0o600, f"update left .env with mode {mode:o}, not 600")
    expect(f"updated from {walk.version}; the server runs " in done.stdout, "update did not say what runs now", done.stdout)
    expect_plain(done)
    again = walk.update(walk.next_tag)
    expect(again.returncode == 0 and f"{walk.next_tag} runs already" in again.stdout, "a second update did not say it runs already",
           again.stdout)
    expect(len(walk.backups()) == len(held) + 1, "an update to what runs wrote a backup", again.stdout)


def a_version_with_no_image_changes_nothing(walk: Walk) -> None:
    """Update to a tool version with no image, and expect exit 1 before anything changes: no backup, `.env` as it was."""
    held = {file.name for file in walk.backups()}
    env_before = (walk.folder / ".env").read_bytes()
    done = walk.update("no-such-version")
    expect(done.returncode == 1, f"an update to a version with no image exited {done.returncode}, not 1", done.stdout)
    expect("Nothing was changed" in done.stdout, "the refusal does not say nothing was changed", done.stdout)
    expect({file.name for file in walk.backups()} == held, "an update that stopped at the image wrote a backup", done.stdout)
    expect((walk.folder / ".env").read_bytes() == env_before, "an update that stopped at the image changed .env", done.stdout)
    expect(not (walk.folder / ".update").exists(), "an update that stopped at the image left .update/", done.stdout)
    expect(walk.running_image() == f"{walk.image}:{walk.next_tag}", "an update that stopped at the image changed the container", done.stdout)


def an_update_while_the_tool_is_not_healthy_is_refused(walk: Walk) -> None:
    """Start a version that is not healthy yet by hand, and expect `update` to refuse with 2 in one line, changing nothing.

    The state is `running|starting`, which a server between two restarts also shows: an update accepted there would back
    up and swap over a tool that does not run well.
    """
    starting = f"{walk.next_tag}-starting"
    walk.build_image(starting, "HEALTHCHECK --interval=1s --start-period=600s CMD false")
    walk.set_env_version(starting)
    try:
        walk.compose("up", "-d", "app")
        state = ""
        for _ in range(30):
            state = walk.app_state()
            if state == "running|starting":
                break
            time.sleep(1)
        expect(state == "running|starting", f"the app reads {state!r}, not running|starting")
        held = {file.name for file in walk.backups()}
        env_before = (walk.folder / ".env").read_bytes()
        container = walk.compose("ps", "-q", "app")
        done = walk.update(walk.version)
        expect(done.returncode == 2, f"an update of a tool that is not healthy exited {done.returncode}, not 2", done.stdout)
        expect(len(done.stdout.strip().splitlines()) == 1 and "docker compose logs app" in done.stdout,
               "the refusal is not one line naming the app's log", done.stdout)
        expect({file.name for file in walk.backups()} == held, "a refused update wrote a backup", done.stdout)
        expect((walk.folder / ".env").read_bytes() == env_before, "a refused update changed .env", done.stdout)
        expect(walk.compose("ps", "-q", "app") == container, "a refused update changed the container", done.stdout)
    finally:
        walk.set_env_version(walk.next_tag)
        walk.compose("up", "-d", "--wait", "app")


def expect_gone_back(walk: Walk, done: subprocess.CompletedProcess, failed: str, before: dict[str, object]) -> None:
    """Expect a failed update to end with 1 and its one line, and to leave all `before` holds, the tool healthy."""
    expect(done.returncode == 1, f"a failed update exited {done.returncode}, not 1", done.stdout)
    line = WENT_BACK.format(failed=failed, previous=walk.next_tag)
    expect(done.stdout.strip().splitlines()[-1] == line, f"the failed update does not end with {line!r}", done.stdout)
    expect(walk.app_state() == "running|healthy", f"after the way back the app reads {walk.app_state()!r}", done.stdout)
    after = walk.as_it_is()
    for what, value in before.items():
        expect(after[what] == value, f"after the way back, {what} changed: {after[what]!r:.300}", done.stdout)


def a_version_that_does_not_start_goes_back_by_itself(walk: Walk) -> None:
    """Update to an image that never turns healthy, while a writer writes, and expect the tool back as it was.

    The way back needs no hand step: the previous files, `.env`, the version and the data, from the backup the update
    wrote, which holds every write the tool answered 200 to.
    """
    broken = f"{walk.next_tag}-broken"
    walk.build_image(broken, "HEALTHCHECK --interval=1s --retries=1 CMD false")
    before = walk.as_it_is()
    held = {file.name for file in walk.backups()}
    writer = ProfileWriter(walk)
    writer.start()
    done = walk.update(broken, walk.failing_archive())
    writer.join(timeout=60)
    expect(not writer.is_alive(), "the writer still writes: the update never stopped the app", done.stdout)
    expect_gone_back(walk, done, broken, before)
    expect(len({file.name for file in walk.backups()} - held) == 1, "the failed update wrote no backup", done.stdout)
    stored = walk.sql(f"SELECT name FROM people WHERE id = {int(writer.me['id'])}")
    expect(stored.startswith("walk write ") and int(stored.rsplit(" ", 1)[1]) >= writer.acked,
           f"the tool answered 200 to 'walk write {writer.acked}', and after the way back holds {stored!r}", done.stdout)


def a_failed_update_after_a_migration_goes_back(walk: Walk) -> None:
    """Update to a version that runs a migration and never turns healthy, and expect the previous schema and data."""
    schema = walk.compose("exec", "-T", "app", "python", "-m", "app.cli", "schema")
    head = json.loads(schema.strip().splitlines()[-1])["head"]
    migrated = f"{walk.next_tag}-migrated"
    walk.build_image(migrated, 'HEALTHCHECK --interval=1s --timeout=60s --retries=1 CMD ["python", "/app/fail_once_up.py"]',
                     {"9998_walk.py": ("/app/api/alembic/versions/9998_walk.py", MIGRATION.format(head=head)),
                      "fail_once_up.py": ("/app/fail_once_up.py", FAIL_ONCE_UP)})
    before = walk.as_it_is()
    done = walk.update(migrated, walk.failing_archive())
    expect(MIGRATION_SAID in done.stdout, "the failed update shows no line of the migration in the app's log", done.stdout)
    expect_gone_back(walk, done, migrated, before)
    expect(walk.sql("SELECT to_regclass('walk_migrated') IS NULL") == "t", "the newer tool's table is still there",
           done.stdout)


def a_failed_update_whose_compose_file_is_refused_goes_back(walk: Walk) -> None:
    """Update to a version whose `compose.yaml` needs a setting `.env` lacks, and expect the tool back as it was.

    No command of Compose runs on that file, so the previous files must return before one is typed. A default install
    names its project in `compose.yaml`, not in `.env`: with the name in `.env`, Compose stops a service of a file it
    refuses, and the step would prove nothing. So for this step the walk's project is named as a default install names
    its own.
    """
    env_file, compose_file = walk.folder / ".env", walk.folder / "compose.yaml"
    env_kept, compose_kept = env_file.read_bytes(), compose_file.read_bytes()
    compose_file.write_bytes(named_compose(compose_kept, walk.project))
    env_file.write_bytes(re.sub(rb"(?m)^COMPOSE_PROJECT_NAME=.*\n", b"", env_kept))
    try:
        before = walk.as_it_is()
        done = walk.update(walk.version, walk.failing_archive(UNSET_SETTING_LINE, walk.project))
        expect_gone_back(walk, done, walk.version, before)
    finally:
        env_file.write_bytes(env_kept)
        compose_file.write_bytes(compose_kept)


def a_backup_restores_into_a_fresh_install(walk: Walk) -> None:
    """Restore this tool's backup into a second tool installed fresh, and expect its counts and attachments equal.

    The move to a new machine after a failed disk: the second tool has a folder, a project and a port of its own.
    """
    done = walk.host("backup")
    expect(done.returncode == 0, f"backup exited {done.returncode}", done.stdout)
    newest = max(walk.backups(), key=lambda path: path.stat().st_mtime)
    second = Walk(f"{walk.image}:{walk.version}", walk.folder.parent / "second")
    try:
        installed = second.install()
        expect(installed.returncode == 0, f"the second install exited {installed.returncode}", installed.stdout)
        (second.folder / "backups").mkdir(exist_ok=True)
        shutil.copy(newest, second.folder / "backups" / newest.name)
        restored = second.host("restore", os.path.join("backups", newest.name), "--yes")
        expect(restored.returncode == 0, f"restore into a fresh install exited {restored.returncode}", restored.stdout)
        expect(MATCH_LINE in restored.stdout, "restore did not say the counts match", restored.stdout)
        expect_plain(restored)
        counts = walk.counts()
        expect("demo-shop" in counts and second.counts() == counts,
               f"the counts differ: {second.counts()} and {counts}", restored.stdout)
        files = walk.attachment_hashes()
        expect(bool(files), "the tool holds no attachment to compare")
        expect(second.attachment_hashes() == files, "the second tool's attachments differ", restored.stdout)
    finally:
        second.remove()


def no_link_secret_reaches_the_apps_log(walk: Walk) -> None:
    """Open a reset link's page and its API with a marker in the link, and expect no line of the app's log to hold it."""
    marker = secrets.token_hex(16)
    for path in (f"/reset/{marker}", f"/api/reset-links/{marker}"):
        status, _ = walk.http("GET", path)
        expect(status < 500, f"GET {path} answered {status}")
    logged = walk.compose("logs", "app")
    expect(marker not in logged, "the app's log holds a reset link's secret", logged)


def a_large_body_is_refused_with_no_session(walk: Walk) -> None:
    """Declare an upload of LARGE_UPLOAD_BYTES with no session, and expect REQUEST_TOO_LARGE before a byte is sent.

    Without the body limit the server reads the whole form to its temporary disk before the route refuses
    SIGN_IN_REQUIRED; the call sends no byte of the body, so the server waits and the call times out.
    """
    try:
        status, refused = walk.http("POST", "/api/p/demo/attachments", {
            "Content-Type": "multipart/form-data; boundary=x", "Content-Length": str(LARGE_UPLOAD_BYTES)})
    except TimeoutError:
        raise StepFailed(f"an upload of {LARGE_UPLOAD_BYTES} bytes with no session got no answer: the server waits to "
                         "read the body before it refuses") from None
    expect(status == 413 and refused.get("code") == "REQUEST_TOO_LARGE",
           f"an upload of {LARGE_UPLOAD_BYTES} bytes with no session answered {status}, not REQUEST_TOO_LARGE: {refused}")


def port_is_free(port: int) -> bool:
    """Return whether no program on this machine listens on a port on every interface, as Caddy's published port would.

    Only a port in use counts as taken: a user with no right to listen below 1024 (CI's runner) gets another error, and
    Docker publishes the port as its own, so that user's refusal says nothing of the port.
    """
    with socket.socket() as probe:
        try:
            probe.bind(("0.0.0.0", port))
        except OSError as refused:
            return refused.errno != errno.EADDRINUSE
    return True


def caddy_opens_the_tool_over_https(walk: Walk) -> None:
    """Add the three lines to `.env`, start Caddy, copy its root out as "Run the tool" says, and expect HTTPS to verify.

    Every call of the walk verifies the certificate and the name against that root, as a browser does: a certificate it
    does not sign makes the call raise, and the walk fail.
    """
    for port in (80, 443):
        expect(port_is_free(port), f"port {port} is taken on this machine: free it for Caddy, then run the walk again")
    env_file = walk.folder / ".env"
    kept = env_file.read_bytes()
    gap = b"" if kept.endswith(b"\n") else b"\n"
    env_file.write_bytes(kept + gap + "".join(f"{line}\n" for line in HTTPS_ENV_LINES).encode("utf-8"))
    walk.compose("up", "-d", "--wait")
    copied = ""
    for _ in range(30):
        done = walk.run(["docker", "compose", "-p", walk.project, "cp", f"caddy:{CADDY_ROOT}", walk.root.name], cwd=walk.folder)
        copied = done.stdout
        if done.returncode == 0:
            break
        time.sleep(1)
    expect(walk.root.is_file(), "Caddy's root certificate did not copy out", copied)
    status, _, shown = walk.https("GET", "/api/first-run")
    expect(status == 200 and shown.get("state") == "done", f"first-run over HTTPS answered {status}: {shown}")


def the_first_admin_signs_in_over_https(walk: Walk) -> None:
    """Sign the first admin (the demo's owner) in over HTTPS, and expect a `Secure` cookie, and a write with the page's `Origin` to answer 200.

    The write answering 200 means Caddy passed `Host` unchanged: the tool refuses a write whose `Origin` is not its `Host`.
    """
    status, cookie, me = walk.https("POST", "/api/sign-in", {"email": DEMO_OWNER, "password": walk.password})
    expect(status == 200 and me.get("is_admin") is True, f"the first admin's sign-in over HTTPS answered {status}: {me}")
    expect("Secure" in cookie, f"the session cookie is not marked Secure: {cookie}")
    walk.cookie = cookie.split(";", 1)[0]
    status, _, changed = walk.https("PUT", "/api/me/profile", {
        "name": "Demo owner renamed", "lang": me["lang"], "stall_days": me["stall_days"], "time_zone": None})
    expect(status == 200 and changed.get("name") == "Demo owner renamed",
           f"a profile change with the page's Origin answered {status}, not 200: {changed}")


def the_address_limit_holds_and_the_log_holds_the_client(walk: Walk) -> None:
    """Fail `ADDRESS_LIMIT` sign-ins, expect the next one paused, and the log's last failure to hold another address than Caddy's.

    The failures use an email with no account: the admin's own account locks after 5 failures, which would answer
    SIGN_IN_LOCKED before the address reaches its limit.
    """
    for _ in range(ADDRESS_LIMIT):
        status, _, refused = walk.https("POST", "/api/sign-in", {"email": "nobody@walk.example.com", "password": "wrong"})
        expect(status == 401, f"a wrong sign-in answered {status}, not 401: {refused}")
    status, _, paused = walk.https("POST", "/api/sign-in", {"email": DEMO_OWNER, "password": walk.password})
    expect(status == 429 and paused.get("code") == "SIGN_IN_ADDRESS_PAUSED",
           f"the sign-in after {ADDRESS_LIMIT} failures answered {status}, not SIGN_IN_ADDRESS_PAUSED: {paused}")
    logged = walk.sql("SELECT ip FROM security_events WHERE event_type = 'sign_in_failed' ORDER BY at DESC, id DESC LIMIT 1")
    caddy_id = walk.compose("ps", "-q", "caddy").strip()
    caddy_at = walk.run(["docker", "inspect", "-f", "{{range .NetworkSettings.Networks}}{{.IPAddress}} {{end}}", caddy_id],
                        cwd=walk.folder).stdout.split()
    expect(bool(logged) and logged not in caddy_at, f"the security log holds {logged!r}; Caddy's own address is {caddy_at}")


STEPS = [
    ("install the tool by the script and fill it with the demo project", install),
    ("a second install into the same folder is refused and changes nothing", a_second_install_is_refused),
    ("back up", back_up),
    ("change the project's name, restore, and read the old name back", restore_brings_the_name_back),
    ("a backup with a cut database dump is refused, the tool runs, and its data is as it was", a_cut_dump_changes_nothing),
    ("a backup with a cut attachments' archive is refused, the tool runs, and its files are as they were",
     a_cut_files_archive_changes_nothing),
    ("a restore of a file that is not in backups/ is refused with 2", a_missing_file_is_refused),
    ("a backup from a newer tool is refused and replaces nothing", a_newer_backup_is_refused),
    ("a command written in a manifest is refused, never run", a_planted_manifest_runs_nothing),
    ("update to a second tag: a backup, the new tag runs, the line says so", an_update_to_a_second_tag_runs_it_and_backs_up),
    ("update to a version with no image stops before anything changes", a_version_with_no_image_changes_nothing),
    ("update while the tool is not healthy is refused with 2 and changes nothing",
     an_update_while_the_tool_is_not_healthy_is_refused),
    ("update to a version that does not start goes back by itself, every write kept",
     a_version_that_does_not_start_goes_back_by_itself),
    ("a failed update after a migration goes back to the previous schema and data",
     a_failed_update_after_a_migration_goes_back),
    ("a failed update whose compose.yaml Compose refuses goes back to the previous files",
     a_failed_update_whose_compose_file_is_refused_goes_back),
    ("a backup restores into a second tool installed fresh: equal counts and attachments",
     a_backup_restores_into_a_fresh_install),
    ("a reset link opened leaves no trace of its secret in the app's log", no_link_secret_reaches_the_apps_log),
    ("an upload past the body limit is refused with no session, before its body is read", a_large_body_is_refused_with_no_session),
    ("Caddy opens the tool over HTTPS on localhost, and its certificate verifies against its root", caddy_opens_the_tool_over_https),
    ("the first admin signs in over HTTPS: a Secure cookie, and a write with the page's Origin passes",
     the_first_admin_signs_in_over_https),
    ("the eleventh failed sign-in from one address is paused, and the log holds the client's address",
     the_address_limit_holds_and_the_log_holds_the_client),
]


def main(argv: list[str]) -> int:
    """Walk the path against the image in `argv[0]`, and return the exit code: 0 when every step passed, 1 otherwise."""
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 1
    folder = Path(tempfile.mkdtemp(prefix="relayqa-path-"))
    walk = None
    started = time.monotonic()
    try:
        walk = Walk(argv[0], folder / "tool")
        print(f"the walk: {HOST_SCRIPT}, project {walk.project}, port {walk.port}, folder {walk.folder}")
        for number, (said, step) in enumerate(STEPS, 1):
            print(f"{number}. {said}", flush=True)
            step(walk)
        print(f"the admin's path passed in {time.monotonic() - started:.0f} s")
        return 0
    except (StepFailed, OSError) as failed:
        print(f"the admin's path failed: {failed}", file=sys.stderr)
        return 1
    finally:
        if walk:
            walk.remove()
        shutil.rmtree(folder, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
