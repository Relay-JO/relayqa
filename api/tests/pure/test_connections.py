"""The server's connections: one for each worker thread."""
import anyio

from app.infrastructure import db


async def _worker_threads() -> int:
    return anyio.to_thread.current_default_thread_limiter().total_tokens


def test_the_server_keeps_a_connection_for_each_worker_thread():
    assert db.CONNECTIONS_KEPT + db.CONNECTIONS_MORE == anyio.run(_worker_threads)
