"""Paper trading transaction endpoints."""
from typing import Annotated

from fastapi import APIRouter, Query

from api.db import query

router = APIRouter()


@router.get("")
def get_trades(limit: Annotated[int, Query(ge=1, le=500)] = 50):
    """Return recent paper trading records in descending date order."""
    return query("""
        SELECT date, code, signal, quantity, price, amount,
               commission, execution_status, notes
        FROM paper_trading_log
        ORDER BY date DESC, id DESC
        LIMIT ?
    """, (limit,))
