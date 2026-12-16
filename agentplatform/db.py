from contextlib import contextmanager

from pgvector.psycopg import register_vector
from psycopg_pool import ConnectionPool

from .config import settings

_pools: dict[str, ConnectionPool] = {}


def _configure(conn):
    register_vector(conn)


def pool(url: str) -> ConnectionPool:
    if url not in _pools:
        _pools[url] = ConnectionPool(url, min_size=1, max_size=10, configure=_configure, open=True)
    return _pools[url]


@contextmanager
def as_groups(groups: list[str] | tuple[str, ...], user: str = ""):
    """A reader connection whose row-level security sees exactly these groups (and this user's own
    rows), for one transaction. Settings are transaction-local, so a pooled connection keeps nothing."""
    with pool(settings.reader_database_url).connection() as conn, conn.transaction():
        conn.execute(
            "SELECT set_config('app.groups', %s, true), set_config('app.user', %s, true)",
            (",".join(groups), user),
        )
        yield conn
