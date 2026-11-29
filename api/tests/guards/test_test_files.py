"""The rules about the test files themselves: who imports what.

It protects the product's tests from a guard's change: what both read lives in `tests/app_source.py`.
"""
import ast
from pathlib import Path

TESTS = Path(__file__).resolve().parents[1]


def _importers(files: list[Path], package: str) -> list[str]:
    """Return the files, relative to tests/, that import the package or a module of it."""
    importers = []
    for path in files:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module, *(f"{node.module}.{a.name}" for a in node.names)]  # `from tests import old`
            else:
                continue
            if any(n == package or n.startswith(f"{package}.") for n in names):
                importers.append(path.relative_to(TESTS).as_posix())
    return importers


def test_no_test_outside_the_guards_imports_a_guard():
    # Mutation: import tests.guards.test_architecture in tests/commands/conftest.py; this names the file. A product
    # test that imports a guard breaks when the guard changes; what both read lives in tests/app_source.py.
    others = [p for p in sorted(TESTS.rglob("*.py")) if "guards" not in p.relative_to(TESTS).parts]
    assert len(others) >= 40, "the guard found no test"
    assert _importers(others, "tests.guards") == []

