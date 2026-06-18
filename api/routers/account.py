"""Account snapshot and latest account summary endpoints."""
from fastapi import APIRouter

from api.db import query, query_one

router = APIRouter()

SNAPSHOT_COLUMNS = """
    date, cash, positions_value, total_value,
    total_pnl, total_pnl_pct, num_positions
"""


@router.get("/snapshot")
def get_snapshot():
    """Return account value snapshots in ascending date order."""
    return query(f"""
        SELECT {SNAPSHOT_COLUMNS}
        FROM paper_trading_snapshot
        ORDER BY date
    """)


@router.get("/summary")
def get_summary():
    """Return the latest account summary."""
    row = query_one(f"""
        SELECT {SNAPSHOT_COLUMNS}
        FROM paper_trading_snapshot
        ORDER BY date DESC
        LIMIT 1
    """)
    return row or {}
