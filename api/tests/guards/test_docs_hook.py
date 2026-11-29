# A commit that touches a document runs the language guards before it is written, so a document cannot carry an
# Arabic quote past them when the docs-only rule is skipped. One tool, tools/docs_guards.py, decides and runs; the pre-commit hook calls it.
import importlib.util
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("docs_guards", ROOT / "tools" / "docs_guards.py")
docs_guards = importlib.util.module_from_spec(spec)
spec.loader.exec_module(docs_guards)


def test_a_commit_that_touches_a_document_is_checked_by_the_language_guards():
    assert docs_guards.touches_docs(["README.md"])
    assert docs_guards.touches_docs(["api/app/infrastructure/catalog.py", ".scratch/example-set/notes.txt"])
    # the twin: a commit of code alone runs nothing here
    assert not docs_guards.touches_docs(["api/app/infrastructure/catalog.py", "web/src/modules/checks/pages/CheckPage.tsx"])


def test_a_staged_document_with_an_arabic_name_is_read_whole(tmp_path):
    # git quotes a name outside ASCII in its plain list ("\330\247.md"); the tool reads the -z list, which never does
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / "ملاحظات.md").write_text("x", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    assert docs_guards.staged_paths(tmp_path) == ["ملاحظات.md"]


def test_the_pre_commit_hook_calls_the_tool():
    hook = (ROOT / ".githooks" / "pre-commit").read_text(encoding="utf-8")
    assert "tools/docs_guards.py" in hook


def test_the_tools_guards_are_the_ones_contributing_names_for_docs_only():
    text = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    (line,) = [p for p in text.split("\n- ") if p.startswith("**Docs only**")]
    named = re.findall(r"`(?:tests/guards/)?(test_\w+\.py)`", line)
    assert named, "the docs-only line names no guard"
    assert [Path(g).name for g in docs_guards.GUARDS] == named
    assert all((ROOT / "api" / guard).is_file() for guard in docs_guards.GUARDS), "the hook names a guard that is not there"
