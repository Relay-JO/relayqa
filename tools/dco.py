"""Check that every commit of a pull request is signed off by its author (DCO).

CI's `dco` job runs it on the pull request's commits; `api/tests/guards/test_dco.py` checks its rule. A commit is signed off
when its message's last paragraph holds `Signed-off-by: <its author's name> <its author's email>`, the line
`git commit -s` writes. Python standard library only.

Usage:
    python tools/dco.py <base-sha> <head-sha>
"""
import subprocess
import sys
from pathlib import Path

# One commit as git prints it: hash, author name, author email, message, each ended by a NUL.
LOG_FORMAT = "%H%x00%an%x00%ae%x00%B%x00"


def missing_sign_off(author_name: str, author_email: str, message: str) -> bool:
    """Return whether the message lacks its author's sign-off line."""
    wanted = f"Signed-off-by: {author_name} <{author_email}>".lower()
    return wanted not in (line.strip().lower() for line in message.splitlines())


def unsigned(base: str, head: str, cwd: Path | None = None) -> list[str]:
    """Return one line per commit between base and head that its author did not sign off.

    Args:
        cwd: the repository to read; the current directory when None.
    """
    log = subprocess.run(["git", "log", f"--format={LOG_FORMAT}", f"{base}..{head}"], capture_output=True,
                         text=True, encoding="utf-8", check=True, cwd=cwd).stdout
    fields = log.lstrip("\n").split("\x00")[:-1]
    found = []
    for i in range(0, len(fields), 4):
        sha, name, email, message = fields[i].strip(), fields[i + 1], fields[i + 2], fields[i + 3]
        if missing_sign_off(name, email, message):
            found.append(f"{sha[:7]} has no 'Signed-off-by: {name} <{email}>'; amend it with: git commit --amend -s")
    return found


def main(base: str, head: str) -> int:
    """Print each unsigned commit, and return 1 when there is one."""
    found = unsigned(base, head)
    for line in found:
        print(line, file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
