"""SQLite access helpers for the quant API."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from threading import local
from typing import Any, Iterable

from fastapi import HTTPException

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "quant_system.db"

INDEX_NAMES = {
    "000300": "沪深300",
    "000905": "中证500",
    "000852": "中证1000",
    "399006": "创业板指",
}

_state = local()


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def get_conn() -> sqlite3.Connection:
    """Return one read-only SQLite connection per worker thread."""
    conn = getattr(_state, "conn", None)
    if conn is None:
        if not DB_PATH.exists():
            raise HTTPException(status_code=503, detail=f"Database not found: {DB_PATH}")
        conn = _connect()
        _state.conn = conn
    return conn


def close_conn() -> None:
    conn = getattr(_state, "conn", None)
    if conn is not None:
        conn.close()
        _state.conn = None


@contextmanager
def cursor():
    conn = get_conn()
    cur = conn.cursor()
    try:
        yield cur
    except sqlite3.Error as exc:
        raise HTTPException(status_code=500, detail=f"Database query failed: {exc}") from exc
    finally:
        cur.close()


def query(sql: str, params: Iterable[Any] = ()) -> list[dict[str, Any]]:
    with cursor() as cur:
        cur.execute(sql, tuple(params))
        return [dict(row) for row in cur.fetchall()]


def query_one(sql: str, params: Iterable[Any] = ()) -> dict[str, Any] | None:
    with cursor() as cur:
        cur.execute(sql, tuple(params))
        row = cur.fetchone()
        return dict(row) if row else None


def table_exists(name: str) -> bool:
    row = query_one(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ? LIMIT 1",
        (name,),
    )
    return row is not None


def today_str() -> str:
    return datetime.now().strftime("%Y-%m-%d")
