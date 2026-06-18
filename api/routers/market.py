"""Market data endpoints."""
from typing import Annotated

from fastapi import APIRouter, Query

from api.db import INDEX_NAMES, query

router = APIRouter()

DEFAULT_INDEX_CODES = tuple(INDEX_NAMES.keys())


@router.get("/indices")
def get_indices(
    codes: Annotated[list[str] | None, Query(description="Index codes to return")] = None,
):
    """Return the latest quote for configured index codes."""
    selected_codes = tuple(codes or DEFAULT_INDEX_CODES)
    if not selected_codes:
        return []

    placeholders = ",".join("?" for _ in selected_codes)

    rows = query(f"""
        SELECT i.code, i.name, i.close, i.pct_chg, i.trade_date
        FROM index_daily i
        INNER JOIN (
            SELECT code, MAX(trade_date) AS trade_date
            FROM index_daily
            WHERE code IN ({placeholders})
            GROUP BY code
        ) m ON i.code = m.code AND i.trade_date = m.trade_date
        ORDER BY i.code
    """, selected_codes)

    for row in rows:
        if not row.get("name"):
            row["name"] = INDEX_NAMES.get(row["code"], row["code"])
    return rows
