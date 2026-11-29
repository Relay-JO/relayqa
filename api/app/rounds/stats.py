"""Result counters rolled up the tree.

The counters themselves come from `progress`; this module sums a node's direct counters into its ancestors. The sum in
Python is deliberate: its input is one row per node (tens), not one row per result.
"""
from datetime import datetime, timezone

from app.checks.models import Node
from app.rounds.shapes import Counts
from app.checks.tree import path_ids


def to_utc(value) -> datetime | None:
    """Turn the value back into a UTC date.

    A value that came through a raw aggregate may be text or a naive date; a zone-aware one is converted.
    """
    if value is None:
        return None
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    return value.astimezone(timezone.utc) if value.tzinfo else value.replace(tzinfo=timezone.utc)


def add_counts(target: Counts, extra: Counts) -> None:
    """Add the addend's counters into the target."""
    for field in ("total", "tested", "passed", "failed", "noted", "na", "unclear", "blocked", "partial",
                  "open_tickets"):
        setattr(target, field, getattr(target, field) + getattr(extra, field))
    if extra.last_tested_at and (target.last_tested_at is None or extra.last_tested_at > target.last_tested_at):
        target.last_tested_at = extra.last_tested_at


def subtree_counts(nodes: list[Node], direct: dict[int, Counts]) -> dict[int, Counts]:
    """Return the counters of each node with its whole subtree, as {node_id: Counts}.

    A deactivated node does not count in its ancestors.
    """
    by_id = {n.id: n for n in nodes}
    rolled = {n.id: Counts() for n in nodes}
    for node in nodes:
        own = direct.get(node.id)
        if own is None:
            continue
        chain = path_ids(node.path)
        # A node counts in its ancestors only if its whole path is active.
        active_chain = all(by_id[i].is_active for i in chain if i in by_id)
        for ancestor_id in chain:
            if ancestor_id in rolled and (ancestor_id == node.id or active_chain):
                add_counts(rolled[ancestor_id], own)
    return rolled
