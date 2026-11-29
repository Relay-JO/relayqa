"""Check a commit message against CONTRIBUTING.md § Commit messages.

One validator for two guards: the commit-msg hook in `.githooks/` refuses a message when it is written, and CI's
`message` job refuses a pull request whose squash commit's message breaks it. Python standard library only.
The trailer `Signed-off-by` is accepted here and required on a pull request's commits by `tools/dco.py`.

Usage (the hook calls it with the file git wrote the message to):
    python tools/commit_message.py .git/COMMIT_EDITMSG
"""
import re
import subprocess
import sys
from pathlib import Path

# The closed lists of CONTRIBUTING.md § Commit messages, kept here alone: the doc points at them. A type, and when it
# applies.
TYPES = {
    "feat": "new behaviour a human or an agent can see",
    "fix": "wrong behaviour made right",
    "refactor": "the code changes and the behaviour does not, renames included",
    "test": "tests or gates only",
    "docs": "documents only, such as the guide, the reference, the ADRs, the glossary and the READMEs",
    "chore": "tooling, dependencies and settings",
}
# The scopes, all optional: an area of the code, then a doc. A new scope joins by editing this list.
SCOPES = (
    "api", "web", "plugin", "tools", "i18n", "design-system", "gates", "deploy",
    "adr", "glossary", "readme", "contributing", "architecture", "guide", "reference",
)
NEEDS_BODY = ("feat", "fix")
# The addresses agents sign with. An agent is named by `Generated-By:`, never as a co-author. A closed list: a new agent
# joins it by editing it.
AGENT_EMAILS = ("noreply@anthropic.com",)
# The trailers, in the order they must come. `Signed-off-by` is last: `git commit -s` appends it (DCO).
TRAILERS = ("Co-Authored-By", "Generated-By", "Signed-off-by")
# A trailer that may come more than once: several humans can write one commit together, or carry it.
REPEATABLE = ("Co-Authored-By", "Signed-off-by")
SUMMARY_MAX = 72

HEADER = re.compile(r"^(?P<type>[a-z]+)(?:\((?P<scope>[^)]*)\))?: (?P<summary>.+)$")
TRAILER_LINE = re.compile(r"^(?P<token>[A-Za-z][A-Za-z-]*):(?: (?P<value>.*))?$")
PERSON = re.compile(r"^.+ <(?P<email>[^<>\s]+)>$")


def _lines(message: str) -> list[str]:
    """Return the message lines without git's `#` comments and without trailing blank lines."""
    lines = [line.rstrip() for line in message.splitlines() if not line.startswith("#")]
    while lines and not lines[-1]:
        lines.pop()
    return lines


def _paragraphs(lines: list[str]) -> list[list[str]]:
    """Split lines into paragraphs at blank lines."""
    paragraphs, current = [], []
    for line in lines:
        if line:
            current.append(line)
        elif current:
            paragraphs.append(current)
            current = []
    if current:
        paragraphs.append(current)
    return paragraphs


def _email(person: str) -> str | None:
    """Return the lower-case email of a `Name <email>` value, or None when the value has another shape."""
    match = PERSON.match(person.strip())
    return match["email"].lower() if match else None


def _summary_problems(summary: str) -> list[str]:
    """Return the problems of the summary: its case, its full stop and its length."""
    found = []
    if summary[0].isascii() and summary[0].isupper():
        found.append("the summary starts with a lower-case letter")
    if summary.endswith("."):
        found.append("the summary has no full stop at the end")
    if len(summary) > SUMMARY_MAX:
        found.append(f"the summary is at most {SUMMARY_MAX} characters, not {len(summary)}")
    return found


def _header_problems(header: str) -> tuple[list[str], str | None]:
    """Return the problems of the first line, and the commit type when the line has one."""
    match = HEADER.match(header)
    if not match:
        return ["the first line is '<type>(<scope>): <summary>'"], None
    kind, scope = match["type"], match["scope"]
    found = []
    if kind not in TYPES:
        found.append(f"the type '{kind}' is not one of: {', '.join(TYPES)}")
    if scope is not None and scope not in SCOPES:
        found.append(f"the scope '{scope}' is not one of: {', '.join(SCOPES)}")
    return found + _summary_problems(match["summary"]), kind


def _co_author_problems(value: str, author_email: str | None) -> list[str]:
    """Return the problems of one `Co-Authored-By:` value: its shape, an agent, or the author again."""
    email = _email(value)
    if email is None:
        return ["'Co-Authored-By:' is 'Name <email>'"]
    if email in AGENT_EMAILS:
        return ["'Co-Authored-By:' names a human; the agent goes in 'Generated-By:'"]
    if email == author_email:
        return ["'Co-Authored-By:' names another human, not the commit's author"]
    return []


def _value_problems(token: str, value: str, author_email: str | None) -> list[str]:
    """Return the problems of one trailer's value; a token with no rule of its own has none."""
    if token == "Co-Authored-By":
        return _co_author_problems(value, author_email)
    if token == "Generated-By" and not value.strip():
        return ["'Generated-By:' names the agent"]
    if token == "Signed-off-by" and _email(value) is None:
        return ["'Signed-off-by:' is 'Name <email>'"]
    return []


def _trailer_problems(trailers: list[tuple[str, str]], author_email: str | None) -> list[str]:
    """Return the problems of the trailer paragraph: unknown names, repeats, order and values."""
    found = []
    tokens = [token for token, _ in trailers]
    for token in tokens:
        if token not in TRAILERS:
            found.append(f"the trailer '{token}:' is not one of: {', '.join(TRAILERS)}")
    known = [token for token in tokens if token in TRAILERS]
    for token in TRAILERS:
        if token not in REPEATABLE and known.count(token) > 1:
            found.append(f"'{token}:' comes once")
    if known != sorted(known, key=TRAILERS.index):
        found.append(f"the trailers come in this order: {', '.join(TRAILERS)}")
    for token, value in trailers:
        found.extend(_value_problems(token, value, author_email))
    return found


def problems(message: str, author: str | None = None) -> list[str]:
    """Return one line per clause the message breaks, or an empty list for a valid message.

    Args:
        author: the commit's author as `Name <email>`; without it, a co-author naming the author is not caught.
    """
    lines = _lines(message)
    if not lines:
        return ["the message is empty"]
    found, kind = _header_problems(lines[0])
    if len(lines) > 1 and lines[1]:
        found.append("a blank line follows the first line")
    paragraphs = _paragraphs(lines[1:])
    last = paragraphs[-1] if paragraphs else []
    is_trailers = bool(last) and all(TRAILER_LINE.match(line) for line in last)
    trailers = [(m["token"], m["value"] or "") for m in map(TRAILER_LINE.match, last)] if is_trailers else []
    body = paragraphs[:-1] if is_trailers else paragraphs
    if kind in NEEDS_BODY and not body:
        found.append(f"a '{kind}' commit has a body that says why")
    co_authors = sum(1 for line in lines if line.lower().startswith("co-authored-by:"))
    if co_authors > sum(1 for token, _ in trailers if token == "Co-Authored-By"):
        found.append("'Co-Authored-By:' appears only in the last paragraph")
    return found + _trailer_problems(trailers, _email(author) if author else None)


def _author() -> str:
    """Return the author git will record for the commit being written, as `Name <email>`."""
    ident = subprocess.run(["git", "var", "GIT_AUTHOR_IDENT"], capture_output=True, text=True, check=True).stdout
    # GIT_AUTHOR_IDENT ends with the timestamp and the time zone: "Name <email> 1791529098 +0300".
    return ident.strip().rsplit(" ", 2)[0]


def main(path: str) -> int:
    """Print the problems of the message in the file, and return 1 when there are any."""
    found = problems(Path(path).read_text(encoding="utf-8", errors="replace"), _author())
    if found:
        print("Commit message refused (CONTRIBUTING.md § Commit messages):", file=sys.stderr)
        for line in found:
            print(f"  - {line}", file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
