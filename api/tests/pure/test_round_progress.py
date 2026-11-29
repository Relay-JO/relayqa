"""Round progress computed from values: what a read of no round or no check answers."""
from app.rounds.progress import tiles_of


def test_no_round_or_no_check_asked_is_no_tile_and_no_read():
    assert (tiles_of(None, [], []), tiles_of(None, [1], [])) == ({}, {})
