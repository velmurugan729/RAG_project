"""
db.py — Shared PostgreSQL connection pool for LawPilot AI
----------------------------------------------------
All modules import get_conn() / release_conn() from here.
"""

import os
from contextlib import contextmanager
import psycopg2
from psycopg2 import pool
from psycopg2.extras import RealDictCursor

_pool: pool.ThreadedConnectionPool | None = None


def _init_pool():
    global _pool
    if _pool is not None:
        return
    url = os.getenv("DATABASE_URL", "postgresql://LawPilot AI:LawPilot AI@localhost:5432/LawPilot AI")
    _pool = pool.ThreadedConnectionPool(minconn=1, maxconn=10, dsn=url)


@contextmanager
def get_conn():
    """Context manager: yields a psycopg2 connection, auto-returns to pool."""
    _init_pool()
    conn = _pool.getconn()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        _pool.putconn(conn)


def fetch_all(sql: str, params=()) -> list[dict]:
    with get_conn() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, params)
            return [dict(r) for r in cur.fetchall()]


def execute(sql: str, params=()):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)


def executemany(sql: str, params_list: list):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.executemany(sql, params_list)

