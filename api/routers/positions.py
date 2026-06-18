"""Current position endpoints."""
from fastapi import APIRouter

from api.db import query, table_exists

router = APIRouter()


def _positions_from_snapshot():
    return query("""
        WITH latest_position_date AS (
            SELECT MAX(trade_date) AS trade_date
            FROM position_daily
        ),
        latest_price AS (
            SELECT e.code, e.close
            FROM etf_daily e
            INNER JOIN (
                SELECT code, MAX(trade_date) AS trade_date
                FROM etf_daily
                GROUP BY code
            ) m ON e.code = m.code AND e.trade_date = m.trade_date
        )
        SELECT
            p.code,
            p.quantity AS qty,
            p.avg_price,
            COALESCE(lp.close, p.avg_price) AS cur_price,
            COALESCE(p.quantity * lp.close, p.market_value, p.quantity * p.avg_price) AS market_value,
            COALESCE(p.quantity * lp.close, p.market_value, p.quantity * p.avg_price)
                - (p.quantity * p.avg_price) AS pnl,
            CASE
                WHEN p.quantity * p.avg_price = 0 THEN 0
                ELSE (
                    COALESCE(p.quantity * lp.close, p.market_value, p.quantity * p.avg_price)
                    - (p.quantity * p.avg_price)
                ) / (p.quantity * p.avg_price)
            END AS pnl_pct
        FROM position_daily p
        INNER JOIN latest_position_date d ON p.trade_date = d.trade_date
        LEFT JOIN latest_price lp ON p.code = lp.code
        WHERE p.quantity > 0
        ORDER BY market_value DESC
    """)


def _positions_from_trades():
    return query("""
        WITH holdings AS (
            SELECT
                code,
                SUM(CASE WHEN signal = 'BUY' THEN quantity ELSE -quantity END) AS qty,
                CASE
                    WHEN SUM(CASE WHEN signal = 'BUY' THEN quantity ELSE 0 END) = 0 THEN 0
                    ELSE SUM(CASE WHEN signal = 'BUY' THEN amount ELSE 0 END)
                         / SUM(CASE WHEN signal = 'BUY' THEN quantity ELSE 0 END)
                END AS avg_price
            FROM paper_trading_log
            WHERE execution_status = 'EXECUTED'
            GROUP BY code
            HAVING qty > 0
        ),
        latest_price AS (
            SELECT e.code, e.close
            FROM etf_daily e
            INNER JOIN (
                SELECT code, MAX(trade_date) AS trade_date
                FROM etf_daily
                GROUP BY code
            ) m ON e.code = m.code AND e.trade_date = m.trade_date
        )
        SELECT
            h.code,
            h.qty,
            h.avg_price,
            COALESCE(lp.close, h.avg_price) AS cur_price,
            h.qty * COALESCE(lp.close, h.avg_price) AS market_value,
            h.qty * (COALESCE(lp.close, h.avg_price) - h.avg_price) AS pnl,
            CASE
                WHEN h.avg_price = 0 THEN 0
                ELSE (COALESCE(lp.close, h.avg_price) - h.avg_price) / h.avg_price
            END AS pnl_pct
        FROM holdings h
        LEFT JOIN latest_price lp ON h.code = lp.code
        ORDER BY market_value DESC
    """)


@router.get("")
def get_positions():
    """Return current open positions with latest market value and floating PnL."""
    if table_exists("position_daily"):
        rows = _positions_from_snapshot()
        if rows:
            return rows
    return _positions_from_trades()
