"""Name the code of `app/` that a run of the old tests reached and a run of their rewrite did not.

Each run is a coverage.py JSON report made with branch coverage (`--cov=app --cov-branch --cov-report=json:<file>`).
A line the old run reached and the new one did not prints as `path:line`, a branch as `path:from->to`; the tool exits
1 when it prints any. A path is read with forward slashes, so a report made on Windows
compares with one made on Linux. Python standard library only.

Usage, from `api/`:
    python ../tools/coverage_kept.py BEFORE.json AFTER.json
"""
import json
import sys
from pathlib import Path


def reached(report: dict) -> set[str]:
    """Return every line and branch the report's run reached, each as `path:line` or `path:from->to`.

    Raises:
        ValueError: for a report made without branch coverage, which would compare its lines alone.
    """
    if not report.get("meta", {}).get("branch_coverage"):
        raise ValueError("the report holds no branches: run pytest with --cov-branch")
    places = set()
    for path, measured in report["files"].items():
        name = path.replace("\\", "/")
        places.update(f"{name}:{line}" for line in measured["executed_lines"])
        places.update(f"{name}:{start}->{end}" for start, end in measured["executed_branches"])
    return places


def lost(before: dict, after: dict) -> list[str]:
    """Return what `before`'s run reached and `after`'s did not, by path, then line."""
    return sorted(reached(before) - reached(after), key=_place)


def _place(item: str) -> tuple[str, int, int]:
    """Return the sort key of a place: its path, its line as a number, then a branch's end."""
    path, _, where = item.rpartition(":")
    start, _, end = where.partition("->")
    return path, int(start), int(end or 0)


def main(argv: list[str]) -> int:
    """Print each place the second report no longer reaches, one a line; return 1 when there is any, 2 on bad usage."""
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    before, after = (json.loads(Path(name).read_text(encoding="utf-8")) for name in argv)
    missing = lost(before, after)
    for item in missing:
        print(item)
    print(f"{len(missing)} lost of {len(reached(before))} reached before", file=sys.stderr)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
