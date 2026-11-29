# The code is written in English (ticket i18n 06, CONTRIBUTING.md). Arabic lives in a few named places only: the server's
# language files (catalog.py, i18n.py, errors.py), the values frozen in migrations, test fixtures, and the UI's ar.ts files. A
# comment is never one of them, in any file. The UI's product code has its own stricter guard (noArabicInCode.test.ts);
# this one covers everything else: api/, tools/, the web config, and the comments in web tests.
import fnmatch
import io
import re
import subprocess
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ARABIC = re.compile("[؀-ۿݐ-ݿࢠ-ࣿﭐ-﷿ﹰ-﻿]")
SKIP = {".venv", "node_modules", "__pycache__", "dist"}
STRING_TOKENS = {tokenize.STRING} | {getattr(tokenize, name) for name in ("FSTRING_MIDDLE", "TSTRING_MIDDLE")
                                     if hasattr(tokenize, name)}


def _sources(*patterns: str) -> list[Path]:
    return sorted(p for pattern in patterns for p in ROOT.glob(pattern) if not SKIP & set(p.parts))


def _arabic_strings_allowed(path: Path) -> bool:
    # a server file whose strings may hold Arabic is one the list below allows: one list, read twice
    return _arabic_allowed(path.relative_to(ROOT).as_posix())


def _python_leaks(path: Path) -> list[str]:
    leaks = []
    for tok in tokenize.generate_tokens(io.StringIO(path.read_text(encoding="utf-8")).readline):
        is_comment = tok.type == tokenize.COMMENT
        if (is_comment or (tok.type in STRING_TOKENS and not _arabic_strings_allowed(path))) and ARABIC.search(tok.string):
            leaks.append(f"{path.relative_to(ROOT).as_posix()}:{tok.start[0]} {'comment' if is_comment else 'string'}")
    return leaks


def _ts_comments(text: str) -> list[tuple[int, str]]:
    # a small scanner: skips quoted and template strings so "//" inside a url or a fixture is not read as a comment
    comments, i, line, n = [], 0, 1, len(text)
    while i < n:
        c = text[i]
        if c in "'\"`":
            i += 1
            while i < n and text[i] != c:
                if text[i] == "\\":
                    i += 1
                elif text[i] == "\n":
                    line += 1
                i += 1
        elif text.startswith("//", i):
            end = text.find("\n", i)
            end = n if end == -1 else end
            comments.append((line, text[i:end]))
            i = end
            continue
        elif text.startswith("/*", i):
            end = text.find("*/", i)
            end = n if end == -1 else end + 2
            comments.append((line, text[i:end]))
            line += text.count("\n", i, end)
            i = end
            continue
        elif c == "\n":
            line += 1
        i += 1
    return comments


def test_reads_the_sources():
    # a glob that matched nothing would pass for the wrong reason
    python = [p.relative_to(ROOT).as_posix() for p in _sources("api/**/*.py", "tools/*.py")]
    assert {"api/app/workflows/routes.py", "api/alembic/env.py", "tools/admin_path.py"} <= set(python)
    assert len(_sources("web/src/**/*.test.ts*")) > 5


def test_no_arabic_comment_anywhere_and_no_arabic_string_outside_the_language_files():
    leaks = [leak for p in _sources("api/**/*.py", "tools/*.py") for leak in _python_leaks(p)]
    assert not leaks, leaks


def test_no_arabic_comment_in_web_tests_fixtures_or_config():
    files = _sources("web/src/**/*.test.ts", "web/src/**/*.test.tsx", "web/src/test/*.ts", "web/src/test/*.tsx",
                     "web/*.ts")
    leaks = [f"{p.relative_to(ROOT).as_posix()}:{n}" for p in files
             for n, comment in _ts_comments(p.read_text(encoding="utf-8")) if ARABIC.search(comment)]
    assert not leaks, leaks


# Every other file is in English (CONTRIBUTING.md § Language). The language files are allowed by their name, so a new
# module's `i18n/ar.ts` and `copy.py` need no edit here; any other place joins by editing the list, with a reason.
ALLOWED_ARABIC = {
    "README.ar.md": "the Arabic README",
    "README.md": "the link to the Arabic README",
    "docs/ar/*": "the docs site in Arabic: its teaching pages and its menu",
    "docs/diagrams/workflow.ar.html": "the one source of the Arabic diagrams",
    ".scratch/*": "the work docs, which quote the owner's Arabic words and the Arabic copy they settle; the "
               "public clone leaves the folder out",
    "web/src/i18n/ar.ts": "the Arabic UI copy",
    "web/src/modules/*/i18n/ar.ts": "a module's share of the Arabic UI copy",
    "web/src/i18n/bell.json": "the Arabic words of the bell's lines, which the server's messages say too",
    "api/app/infrastructure/catalog.py": "the server's language files",
    "api/app/infrastructure/i18n.py": "the server's language files",
    "api/app/infrastructure/errors.py": "the server's language files",
    "api/app/*/copy.py": "a module's share of the server's language files",
    "api/alembic/versions/*": "values frozen in a migration",
    "api/tests/*": "test data: the tool's users write in Arabic and the tests prove it works",
    "web/src/*.test.*": "test data",
    "web/src/test/*": "test data",
    "CONTEXT.md": "the glossary's Arabic terms",
    "plugin/*": "the trigger phrases of a skill; the review limits Arabic there to them",
}


def _tracked_and_new_files() -> list[str]:
    out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=ROOT,
                         capture_output=True, text=True, check=True).stdout
    return sorted(f for f in out.splitlines() if (ROOT / f).is_file())


def _arabic_allowed(rel: str) -> bool:
    return any(fnmatch.fnmatch(rel, pattern) for pattern in ALLOWED_ARABIC)


def test_no_arabic_in_any_file_outside_the_closed_list():
    files = _tracked_and_new_files()
    assert len(files) > 100
    leaks = []
    for rel in files:
        try:
            text = (ROOT / rel).read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue  # an image or another binary file
        if ARABIC.search(text) and not _arabic_allowed(rel):
            leaks.append(rel)
    assert not leaks, "Arabic outside the places CONTRIBUTING.md allows:\n" + "\n".join(leaks)
