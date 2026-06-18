"""Risk and execution exception endpoints."""
from typing import Annotated

from fastapi import APIRouter, Query

from api.db import query, table_exists

router = APIRouter()


@router.get("/events")
def get_risk_events(limit: Annotated[int, Query(ge=1, le=200)] = 30):
    """Return non-normal execution events."""
    if not table_exists("execution_log"):
        return []

    return query("""
        SELECT date, code, planned_signal, planned_quantity, planned_price,
               actual_quantity, actual_price, execution_status, notes
        FROM execution_log
        WHERE COALESCE(execution_status, '') != 'EXECUTED'
        ORDER BY date DESC, id DESC
        LIMIT ?
    """, (limit,))
