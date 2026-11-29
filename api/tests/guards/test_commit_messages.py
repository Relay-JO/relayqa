# Every commit message follows CONTRIBUTING.md § Commit messages. One validator, tools/commit_message.py, serves the
# commit-msg hook and CI's `message` job, which checks the squash commit's message; the cases here hold its clauses.
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("commit_message", ROOT / "tools" / "commit_message.py")
commit_message = importlib.util.module_from_spec(spec)
spec.loader.exec_module(commit_message)
problems = commit_message.problems

AUTHOR = "abcd <abcd@example.com>"
HUMAN = "Co-Authored-By: Laith Nasser <laith@example.com>"
AGENT = "Generated-By: Claude Opus 5.5"


def _message(header: str, *paragraphs: str) -> str:
    return "\n\n".join((header, *paragraphs)) + "\n"


VALID = [
    _message("docs: the commit message format"),
    _message("docs(contributing): the commit message format", AGENT),
    _message("fix(web): the round report counts partial checks", "A partial check counted as passed.",
             HUMAN + "\n" + AGENT),
    _message("feat(api): the tickets page", "Owners asked to see what is being built.", HUMAN),
    _message("feat(api): the tickets page", "Owners asked to see what is being built.",
             HUMAN + "\nCo-Authored-By: Omar Khalil <omar@example.com>"),
    _message("docs: the commit message format", AGENT + "\nSigned-off-by: " + AUTHOR),
    _message("refactor: rename Check in the server", AGENT) + "# Please enter the message\n#\n",
]

# Each broken message beside the exact line the validator gives for it: the twin of a valid one, one clause broken.
BROKEN = [
    ("", ["the message is empty"]),
    (_message("Update the docs"),
     ["the first line is '<type>(<scope>): <summary>'"]),
    (_message("style: the commit message format"),
     ["the type 'style' is not one of: feat, fix, refactor, test, docs, chore"]),
    (_message("docs(phase-2): the commit message format"),
     ["the scope 'phase-2' is not one of: " + ", ".join(commit_message.SCOPES)]),
    (_message("docs(prd): the commit message format"),
     ["the scope 'prd' is not one of: " + ", ".join(commit_message.SCOPES)]),
    (_message("docs: The commit message format"), ["the summary starts with a lower-case letter"]),
    (_message("docs: the commit message format."), ["the summary has no full stop at the end"]),
    (_message("docs: " + "x" * 73), ["the summary is at most 72 characters, not 73"]),
    ("docs: the commit message format\n" + AGENT + "\n", ["a blank line follows the first line"]),
    (_message("fix(web): the round report counts partial checks", AGENT),
     ["a 'fix' commit has a body that says why"]),
    (_message("feat: the tickets page"), ["a 'feat' commit has a body that says why"]),
    (_message("docs: the commit message format", "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"),
     ["'Co-Authored-By:' names a human; the agent goes in 'Generated-By:'"]),
    (_message("docs: the commit message format", "Co-Authored-By: " + AUTHOR),
     ["'Co-Authored-By:' names another human, not the commit's author"]),
    (_message("docs: the commit message format", "Co-Authored-By: Laith"),
     ["'Co-Authored-By:' is 'Name <email>'"]),
    (_message("docs: the commit message format", HUMAN, AGENT),
     ["'Co-Authored-By:' appears only in the last paragraph"]),
    (_message("docs: the commit message format", AGENT + "\n" + HUMAN),
     ["the trailers come in this order: Co-Authored-By, Generated-By, Signed-off-by"]),
    (_message("docs: the commit message format", "Signed-off-by: " + AUTHOR + "\n" + AGENT),
     ["the trailers come in this order: Co-Authored-By, Generated-By, Signed-off-by"]),
    (_message("docs: the commit message format", AGENT + "\nGenerated-By: Claude Sonnet 5.5"),
     ["'Generated-By:' comes once"]),
    (_message("docs: the commit message format", "Refs: example-set 03"),
     ["the trailer 'Refs:' is not one of: Co-Authored-By, Generated-By, Signed-off-by"]),
    (_message("docs: the commit message format", "Generated-By: "), ["'Generated-By:' names the agent"]),
    (_message("docs: the commit message format", "Signed-off-by: Laith"),
     ["'Signed-off-by:' is 'Name <email>'"]),
    (_message("Merge main into docs/example-set-tickets: example-set 09"),
     ["the first line is '<type>(<scope>): <summary>'"]),
    (_message("Merge docs/commit-messages: the commit message format"),
     ["the first line is '<type>(<scope>): <summary>'"]),
    (_message('Revert "docs: the commit message format"', "This reverts commit b9c4d86."),
     ["the first line is '<type>(<scope>): <summary>'"]),
]


@pytest.mark.parametrize("message", VALID)
def test_a_valid_message_has_no_problem(message):
    assert problems(message, AUTHOR) == []


@pytest.mark.parametrize(("message", "expected"), BROKEN)
def test_a_broken_message_is_refused_by_the_clause_it_breaks(message, expected):
    assert problems(message, AUTHOR) == expected


def test_the_author_as_co_author_is_caught_only_by_the_author():
    # the twin of the author case above: the same line is valid for someone else's commit
    message = _message("docs: the commit message format", "Co-Authored-By: " + AUTHOR)
    assert problems(message, "Laith Nasser <laith@example.com>") == []


def test_the_commit_msg_hook_calls_the_validator():
    hook = (ROOT / ".githooks" / "commit-msg").read_text(encoding="utf-8")
    assert '"$root/tools/commit_message.py" "$1"' in hook
