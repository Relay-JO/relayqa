"""Where the tool's settings come from: the database url (RELAYQA_DATABASE_URL) and the folder for the files (RELAYQA_DATA_DIR).

The database holds every project. The files that stay on disk, the attachments, live in one folder per project under
RELAYQA_DATA_DIR.
"""
import os
import re
from pathlib import Path

API_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = API_ROOT.parent
WEB_DIST_DIR = REPO_ROOT / "web" / "dist"

# The size cap of a pasted attachment, in MB: the refusals name it. A full high-resolution screenshot is far below it.
MAX_ATTACHMENT_MEGABYTES = 10
MAX_ATTACHMENT_BYTES = MAX_ATTACHMENT_MEGABYTES * 1024 * 1024
# The most any request's body may hold (`app.body_limit`): one attachment and its form's boundary and headers. A file of
# 10 MB adds 170 bytes as a form, 420 with a file name of 255 characters; 64 KiB leaves the room, so a file just past
# the cap still reaches its own refusal, ATTACHMENT_TOO_LARGE.
MAX_BODY_BYTES = MAX_ATTACHMENT_BYTES + 64 * 1024
ALLOWED_ATTACHMENT_TYPES = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "image/gif": ".gif"}

# The port a tool from before 1.0.0 published its database on, and a `db` published by hand still may: a development
# or test url that names it points at real data, and the refusals stop it.
REAL_DB_DEFAULT_PORT = "55432"

# A project id's shortest and longest: every place that bounds one (the path, a body, the column, the refusal) reads them.
SLUG_MIN, SLUG_MAX = 2, 40
# The project id in the path and the url: lowercase letters, digits and a dash, so it cannot leave the data folder.
SLUG_PATTERN = re.compile(rf"^[a-z0-9][a-z0-9-]{{{SLUG_MIN - 1},{SLUG_MAX - 1}}}$")


def data_dir() -> Path:
    """Return the root folder of every project's data."""
    return Path(os.environ.get("RELAYQA_DATA_DIR", REPO_ROOT / "data"))


def projects_dir() -> Path:
    """Return the folder that holds one folder per project."""
    return data_dir() / "projects"


def project_dir(slug: str) -> Path:
    """Return one project's folder.

    Raises:
        ValueError: when the project id is not a valid slug.
    """
    if not SLUG_PATTERN.match(slug):
        raise ValueError(f"invalid project slug: {slug!r}")
    return projects_dir() / slug


def project_attachments_dir(slug: str) -> Path:
    """Return the project's attachments folder."""
    return project_dir(slug) / "attachments"


def trusted_proxy() -> bool:
    """Return whether a proxy the tool trusts sits in front of it: the setting RELAYQA_TRUSTED_PROXY, "1" or "true".

    Only then is the client's address read from X-Forwarded-For; otherwise any requester could write the address the
    security log records.
    """
    return os.environ.get("RELAYQA_TRUSTED_PROXY", "").strip().lower() in ("1", "true", "yes")


def setup_code_file() -> Path:
    """Return the file that holds the first run's setup code, the one copy of it besides the server's console."""
    return data_dir() / "setup-code.txt"


# What load_env_file put into the environment, as {key: value}: it tells a value of the .env file from one Docker or
# the shell set.
_FROM_ENV_FILE: dict[str, str] = {}


def load_env_file(env_file: Path | None = None) -> None:
    """Read the repo's .env into the environment, for the keys the environment does not already have.

    A variable set by Docker or the shell always wins.
    """
    env_file = env_file or REPO_ROOT / ".env"
    if not env_file.is_file():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = (part.strip() for part in line.split("=", 1))
        if key not in os.environ:
            os.environ[key] = _FROM_ENV_FILE[key] = value


def database_url() -> str:
    """Return the server's database url, from RELAYQA_DATABASE_URL.

    A url that comes from the .env file is the development server's, and must not be the real database's: the server
    migrates what it points at on every start. Docker gives the real tool its url in the environment, which is trusted.

    Raises:
        RuntimeError: when the variable is missing, or when the .env file points it at the port of `db`.
    """
    load_env_file()
    url = os.environ.get("RELAYQA_DATABASE_URL", "").strip()
    if not url:
        raise RuntimeError("RELAYQA_DATABASE_URL is not set: copy .env.example to .env, or set it in the environment")
    real_port = os.environ.get("RELAYQA_DB_PORT", REAL_DB_DEFAULT_PORT)
    if _FROM_ENV_FILE.get("RELAYQA_DATABASE_URL") == url and re.search(rf":{real_port}/", url):
        raise RuntimeError(f"RELAYQA_DATABASE_URL in .env points at port {real_port}, the real database's: the development "
                           "server runs on dev-db (compose.dev.yaml, RELAYQA_DEV_DB_PORT). See CONTRIBUTING.md § Set up for development")
    return url
