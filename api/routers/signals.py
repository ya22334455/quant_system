"""Strategy signal endpoints."""
from typing import Annotated

from fastapi import APIRouter, Query

from api.db import query, today_str

router = APIRouter()

SIGNAL_COLUMNS = "code, signal, reason, score, strategy, trade_date"


@router.get("")
def get_signals(
    trade_date: Annotated[str | None, Query(pattern=r"^\d{4}-\d{2}-\d{2}$")] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
):
    """Return strategy signals for a date, falling back to the latest available date."""
    target_date = trade_date or today_str()
    rows = query(f"""
        SELECT {SIGNAL_COLUMNS}
        FROM signal_daily
        WHERE trade_date = ?
        ORDER BY score DESC
        LIMIT ?
    """, (target_date, limit))

    if rows or trade_date:
        return rows

    return query(f"""
        SELECT {SIGNAL_COLUMNS}
        FROM signal_daily
        WHERE trade_date = (SELECT MAX(trade_date) FROM signal_daily)
        ORDER BY score DESC
        LIMIT ?
    """, (limit,))
