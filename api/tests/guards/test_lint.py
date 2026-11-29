"""Run ruff's McCabe complexity rule over the Python sources; the threshold is set in ruff.toml.

It protects `.claude/rules/architecture.md` § Complexity: no function grows past what one reader holds at once.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _ruff(*args: str) -> subprocess.CompletedProcess:
    """Run ruff from the repo root, where ruff.toml lives."""
    return subprocess.run([sys.executable, "-m", "ruff", *args], cwd=ROOT, capture_output=True, text=True)


def test_ruff_reads_the_sources():
    # a config whose `include` matched nothing would pass for the wrong reason
    files = _ruff("check", "--show-files").stdout.splitlines()
    assert len(files) > 20
    assert not [f for f in files if "alembic" in f]


def test_ruff_finds_no_function_above_the_complexity_limit():
    # Mutation: write a function with 11 branches in api/app; this names its file and line. `N` and `D` stay in
    # ruff.toml for the editor and are not run here: a name or a docstring is held by the review.
    result = _ruff("check", "--select", "C90", "--output-format=concise")
    assert result.returncode == 0, result.stdout + result.stderr
