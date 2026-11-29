# Every commit of a pull request is signed off by its author (DCO): tools/dco.py is the rule, CI's `dco` job runs it.
import importlib.util
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("dco", ROOT / "tools" / "dco.py")
dco = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dco)


def test_a_commit_signed_off_by_its_author_passes():
    assert not dco.missing_sign_off("Laith Nasser", "laith@example.com",
                                    "docs: x\n\nGenerated-By: Claude Opus 5.5\nSigned-off-by: Laith Nasser <laith@example.com>\n")


def test_a_commit_with_no_sign_off_is_caught():
    # the twin of the one above: the same message without its last line
    assert dco.missing_sign_off("Laith Nasser", "laith@example.com", "docs: x\n\nGenerated-By: Claude Opus 5.5\n")


def test_a_sign_off_by_someone_else_is_caught():
    assert dco.missing_sign_off("Laith Nasser", "laith@example.com",
                                "docs: x\n\nSigned-off-by: Omar Khalil <omar@example.com>\n")


def test_unsigned_reads_the_commits_between_two_shas(tmp_path):
    # a guard proves it read something: one signed and one unsigned commit in a repo of its own
    def git(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=tmp_path, capture_output=True, text=True, encoding="utf-8",
                              check=True).stdout.strip()

    git("init", "-q")
    git("config", "user.name", "Laith Nasser")
    git("config", "user.email", "laith@example.com")
    git("config", "commit.gpgsign", "false")
    git("commit", "--allow-empty", "-q", "-m", "docs: base")
    base = git("rev-parse", "HEAD")
    git("commit", "--allow-empty", "-q", "-s", "-m", "docs: signed")
    git("commit", "--allow-empty", "-q", "-m", "docs: unsigned")
    unsigned_sha = git("rev-parse", "--short=7", "HEAD")

    found = dco.unsigned(base, "HEAD", cwd=tmp_path)

    assert len(found) == 1
    assert found[0].startswith(unsigned_sha)
