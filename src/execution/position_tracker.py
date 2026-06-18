"""
Position Tracker
Tracks positions and compares theory vs actual P&L
"""
import pandas as pd
from typing import Dict, Optional
from dataclasses import dataclass

try:
    from loguru import logger
except ImportError:
    class MockLogger:
        def info(self, msg): print(f"[INFO] {msg}")
        def warning(self, msg): print(f"[WARN] {msg}")
        def error(self, msg): print(f"[ERR] {msg}")
    logger = MockLogger()

from src.data.database import Database


@dataclass
class PositionSnapshot:
    """Current position snapshot"""
    code: str
    quantity: float
    avg_price: float
    current_price: float
    market_value: float
    cost: float
    pnl: float
    pnl_pct: float
    days_held: int


@dataclass
class ExecutionRecord:
    """Record of actual execution vs plan"""
    date: str
    code: str
    planned_signal: str
    planned_quantity: float
    planned_price: float
    actual_quantity: float
    actual_price: float
    execution_status: str  # EXECUTED, PARTIAL, CANCELLED, PENDING
    notes: str = ""


class PositionTracker:
    """Tracks portfolio positions and execution results"""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self._ensure_tables()

    def _ensure_tables(self):
        """Ensure execution_log table exists"""
        db = Database(self.db_path)
        db.connect()
        db.execute("""
            CREATE TABLE IF NOT EXISTS execution_log (
                id INTEGER PRIMARY KEY,
                date TEXT,
                code TEXT,
                planned_signal TEXT,
                planned_quantity REAL,
                planned_price REAL,
                actual_quantity REAL,
                actual_price REAL,
                execution_status TEXT,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        db.commit()
        db.close()

    def get_current_positions(self, date: str = None) -> Dict[str, PositionSnapshot]:
        """Get all current open positions"""
        db = Database(self.db_path)
        db.connect()

        query = """
            SELECT code,
                   SUM(CASE WHEN side = 'BUY' THEN quantity ELSE -quantity END) as net_qty,
                   AVG(price) as avg_price,
                   MAX(trade_date) as last_date
            FROM trade_log
            GROUP BY code
            HAVING net_qty > 0
        """

        df = pd.read_sql_query(query, db.conn)

        # Get current prices (from latest available data)
        if date:
            price_query = """
                SELECT DISTINCT code, close as current_price
                FROM etf_daily
                WHERE trade_date <= ?
                ORDER BY trade_date DESC
            """
            prices_df = pd.read_sql_query(price_query, db.conn, params=(date,))
        else:
            price_query = """
                SELECT DISTINCT code, close as current_price
                FROM etf_daily
                ORDER BY trade_date DESC
            """
            prices_df = pd.read_sql_query(price_query, db.conn)

        price_dict = dict(zip(prices_df['code'], prices_df['current_price']))

        db.close()

        positions = {}
        for _, row in df.iterrows():
            code = row['code']
            current_price = price_dict.get(code, row['avg_price'])

            market_value = row['net_qty'] * current_price
            cost = row['net_qty'] * row['avg_price']
            pnl = market_value - cost
            pnl_pct = pnl / cost if cost > 0 else 0

            # Calculate days held
            from datetime import datetime
            if row['last_date']:
                days_held = (datetime.fromisoformat(date or '2026-06-05').date() -
                           datetime.fromisoformat(row['last_date']).date()).days
            else:
                days_held = 0

            positions[code] = PositionSnapshot(
                code=code,
                quantity=row['net_qty'],
                avg_price=row['avg_price'],
                current_price=current_price,
                market_value=market_value,
                cost=cost,
                pnl=pnl,
                pnl_pct=pnl_pct,
                days_held=days_held
            )

        return positions

    def get_portfolio_summary(self, date: str = None) -> Dict:
        """Get portfolio summary statistics"""
        positions = self.get_current_positions(date)

        total_market_value = sum(p.market_value for p in positions.values())
        total_cost = sum(p.cost for p in positions.values())
        total_pnl = sum(p.pnl for p in positions.values())
        total_pnl_pct = total_pnl / total_cost if total_cost > 0 else 0

        winning_positions = len([p for p in positions.values() if p.pnl > 0])
        losing_positions = len([p for p in positions.values() if p.pnl < 0])

        return {
            'num_positions': len(positions),
            'total_market_value': total_market_value,
            'total_cost': total_cost,
            'total_pnl': total_pnl,
            'total_pnl_pct': total_pnl_pct,
            'winning_positions': winning_positions,
            'losing_positions': losing_positions,
            'positions': positions
        }

    def record_execution(self, execution: ExecutionRecord):
        """Record actual execution result"""
        db = Database(self.db_path)
        db.connect()

        # Check if execution record table exists
        try:
            db.execute("""
                CREATE TABLE IF NOT EXISTS execution_log (
                    id INTEGER PRIMARY KEY,
                    date TEXT,
                    code TEXT,
                    planned_signal TEXT,
                    planned_quantity REAL,
                    planned_price REAL,
                    actual_quantity REAL,
                    actual_price REAL,
                    execution_status TEXT,
                    notes TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            db.execute("""
                INSERT INTO execution_log
                (date, code, planned_signal, planned_quantity, planned_price,
                 actual_quantity, actual_price, execution_status, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                execution.date,
                execution.code,
                execution.planned_signal,
                execution.planned_quantity,
                execution.planned_price,
                execution.actual_quantity,
                execution.actual_price,
                execution.execution_status,
                execution.notes
            ))

            db.commit()
            logger.info(f"Execution recorded: {execution.code} {execution.execution_status}")

        except Exception as e:
            logger.error(f"Failed to record execution: {str(e)}")

        finally:
            db.close()

    def get_execution_stats(self, start_date: str = None, end_date: str = None) -> Dict:
        """Get execution statistics over period"""
        db = Database(self.db_path)
        db.connect()

        query = "SELECT * FROM execution_log WHERE 1=1"
        params = []

        if start_date:
            query += " AND date >= ?"
            params.append(start_date)

        if end_date:
            query += " AND date <= ?"
            params.append(end_date)

        df = pd.read_sql_query(query, db.conn, params=params)
        db.close()

        if df.empty:
            return {
                'total_executions': 0,
                'execution_rate': 0,
                'avg_slippage': 0,
                'execution_by_status': {}
            }

        total = len(df)
        executed = len(df[df['execution_status'] == 'EXECUTED'])
        partial = len(df[df['execution_status'] == 'PARTIAL'])
        cancelled = len(df[df['execution_status'] == 'CANCELLED'])

        # Calculate slippage (actual price vs planned price)
        df['slippage'] = (df['actual_price'] - df['planned_price']) / df['planned_price']
        avg_slippage = df['slippage'].mean()

        return {
            'total_executions': total,
            'execution_rate': executed / total if total > 0 else 0,
            'executed': executed,
            'partial': partial,
            'cancelled': cancelled,
            'avg_slippage': avg_slippage,
            'execution_by_status': {
                'EXECUTED': executed,
                'PARTIAL': partial,
                'CANCELLED': cancelled,
                'PENDING': len(df[df['execution_status'] == 'PENDING'])
            }
        }

    def compare_theory_vs_actual(self, date: str = None) -> Dict:
        """Compare theoretical backtest P&L vs actual execution P&L"""
        db = Database(self.db_path)
        db.connect()

        # Get current positions (actual)
        positions = self.get_current_positions(date)
        actual_pnl = sum(p.pnl for p in positions.values())
        actual_pnl_pct = actual_pnl / sum(p.cost for p in positions.values()) \
                         if sum(p.cost for p in positions.values()) > 0 else 0

        # Get theoretical backtest P&L (daily_values table may not exist yet)
        theory_pnl = 0
        theory_pnl_pct = 0
        table_exists = db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='daily_values'"
        )
        if table_exists:
            query = """
                SELECT SUM(market_value - cost) as theory_pnl,
                       AVG((market_value - cost) / cost) as theory_pnl_pct
                FROM daily_values
                WHERE date = ?
            """
            result = db.execute(query, (date or '2026-06-05',))
            if result and result[0]:
                theory_pnl = result[0][0] if result[0][0] else 0
                theory_pnl_pct = result[0][1] if result[0][1] else 0
        db.close()

        variance = actual_pnl - theory_pnl
        variance_pct = actual_pnl_pct - theory_pnl_pct

        return {
            'theory_pnl': theory_pnl,
            'theory_pnl_pct': theory_pnl_pct,
            'actual_pnl': actual_pnl,
            'actual_pnl_pct': actual_pnl_pct,
            'variance': variance,
            'variance_pct': variance_pct,
            'variance_reason': 'Slippage, commission, execution timing'
        }

    def generate_position_report(self, date: str = None) -> str:
        """Generate position summary report"""
        summary = self.get_portfolio_summary(date)
        positions = summary.pop('positions')

        lines = []
        lines.append("=" * 70)
        lines.append(f"POSITION REPORT - {date or 'Current'}")
        lines.append("=" * 70)

        lines.append(f"\n[Portfolio Summary]")
        for key, value in summary.items():
            if isinstance(value, float):
                lines.append(f"  {key:25}: {value:>15,.2f}")
            else:
                lines.append(f"  {key:25}: {value:>15}")

        if positions:
            lines.append(f"\n[Open Positions]")
            for code, pos in positions.items():
                lines.append(f"  {code:8} | Qty: {pos.quantity:8.2f} | "
                           f"Avg: {pos.avg_price:7.2f} | Current: {pos.current_price:7.2f} | "
                           f"P&L: {pos.pnl:10,.2f} ({pos.pnl_pct:6.2%})")

        lines.append("\n" + "=" * 70)
        return "\n".join(lines)
