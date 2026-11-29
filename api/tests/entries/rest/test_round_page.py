"""What the round page's routes add: the bounds of a tile window's query."""
from app.infrastructure.catalog import TILES_PAGE_MAX
from tests.entries.conftest import OWNER


def test_a_tile_window_asks_at_most_two_hundred(build, client):
    section = build.section(checks=("Name",))
    build.round()
    url = f"/api/p/{build.slug}/nodes/{section.id}/tiles"
    assert client.get(f"{url}?limit={TILES_PAGE_MAX + 1}", headers=OWNER).status_code == 422
    assert client.get(f"{url}?limit={TILES_PAGE_MAX}", headers=OWNER).status_code == 200  # the twin
