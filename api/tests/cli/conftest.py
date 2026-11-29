"""The CLI tests' fixture: run `app.cli.main` as a person types it, with no app."""
import pytest

from app import cli


@pytest.fixture
def run_cli(database, capsys):
    """Return a way to run the CLI with these arguments; it answers (exit code, what it printed)."""
    def run(*args) -> tuple[int, str]:
        code = cli.main([str(arg) for arg in args])
        printed = capsys.readouterr()
        return code, printed.out + printed.err
    return run
