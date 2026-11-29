"""Run the language guards before a commit that touches a document (CONTRIBUTING.md § Before a merge, docs only).

The `.githooks/pre-commit` hook calls it; `api/tests/guards/test_docs_hook.py` checks it decides right and runs the guards
CONTRIBUTING names. The guards read the working tree, so a document left unstaged is read too. Python standard
library only.

Usage (the hook calls it with no arguments):
    python tools/docs_guards.py
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# The guards a document can break, in CONTRIBUTING.md's order; a test checks they match its docs-only line.
GUARDS = ("tests/guards/test_english_code.py", "tests/guards/test_glossary_copy.py")


def touches_docs(paths: list[str]) -> bool:
    """Return whether a commit of these paths touches a document: a Markdown file or anything under `.scratch/`."""
    return any(p.endswith(".md") or p.startswith(".scratch/") for p in paths)


def staged_paths(cwd: Path) -> list[str]:
    """Return the paths staged in the repository at `cwd`.

    Read from git's NUL-separated list: the plain one quotes a name outside ASCII, and splits on no space.
    """
    out = subprocess.run(["git", "diff", "--cached", "--name-only", "-z"], capture_output=True, check=True, cwd=cwd)
    return [p for p in out.stdout.decode("utf-8").split("\0") if p]


def main() -> int:
    """Run the guards when the staged paths touch a document, and return their exit code."""
    if not touches_docs(staged_paths(ROOT)):
        return 0
    print("pre-commit: a document is staged; running the language guards", file=sys.stderr)
    # a folder of its own: pytest's shared one under the temp folder can be refused on Windows
    base = tempfile.mkdtemp(prefix="docs-guards-")
    try:
        code = subprocess.run([sys.executable, "-m", "pytest", "-q", "-n", "0", "-p", "no:cacheprovider",
                               "--basetemp", base, *GUARDS], cwd=ROOT / "api").returncode
    finally:
        shutil.rmtree(base, ignore_errors=True)
    if code:
        print("pre-commit: refused; fix what the guards name (CONTRIBUTING.md § Language)", file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
