"""
Paper Trading Simulator
Simulates trading execution without real money
"""
import pandas as pd
from typing import Dict, List
from datetime import datetime

try:
    from loguru import logger
except ImportError:
    class MockLogger:
        def info(self, msg): print(f"[INFO] {msg}")
        def warning(self, msg): print(f"[WARN] {msg}")
        def error(self, msg): print(f"[ERR] {msg}")
    logger = MockLogger()

from src.data.database import Database
from src.execution.trading_plan import TradingOrder, TradingPlan
from src.execution.position_tracker import ExecutionRecord


class PaperTradingSimulator:
    """Simulates trading on paper account"""

    def __init__(self, db_path: str, initial_capital: float = 100000):
        self.db_path = db_path
        self.initial_capital = initial_capital
        self.cash = initial_capital
        self.positions: Dict[str, Dict] = {}  # {code: {qty, avg_price, ...}}
        self.execution_history: List[ExecutionRecord] = []
        self.daily_snapshots: List[Dict] = []

        self._ensure_tables()

    def _ensure_tables(self):
        """Ensure paper trading tables exist"""
        db = Database(self.db_path)
        db.connect()

        db.execute("""
            CREATE TABLE IF NOT EXISTS paper_trading_log (
                id INTEGER PRIMARY KEY,
                date TEXT,
                code TEXT,
                signal TEXT,
                quantity REAL,
                price REAL,
                amount REAL,
                commission REAL,
                execution_status TEXT,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS paper_trading_snapshot (
                id INTEGER PRIMARY KEY,
                date TEXT UNIQUE,
                cash REAL,
                positions_value REAL,
                total_value REAL,
                total_pnl REAL,
                total_pnl_pct REAL,
                num_positions INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        db.commit()
        db.close()

    def execute_plan(self, plan: TradingPlan, prices: Dict[str, float]) -> Dict:
        """Execute trading plan on paper account"""
        logger.info(f"Executing paper trading plan for {plan.date}")

        results = {
            'date': plan.date,
            'orders_processed': 0,
            'orders_executed': 0,
            'orders_failed': 0,
            'total_commission': 0,
            'cash_change': 0
        }

        for order in plan.orders:
            try:
                price = prices.get(order.code, order.price)
                if price <= 0:
                    price = order.price

                if order.signal_type == 'BUY':
                    success, commission = self._execute_buy(plan.date, order, price)
                elif order.signal_type == 'SELL':
                    success, commission = self._execute_sell(plan.date, order, price)
                else:
                    success = False
                    commission = 0

                results['orders_processed'] += 1
                if success:
                    results['orders_executed'] += 1
                    results['total_commission'] += commission
                else:
                    results['orders_failed'] += 1

            except Exception as e:
                logger.error(f"Failed to execute order for {order.code}: {str(e)}")
                results['orders_failed'] += 1

        # Record daily snapshot
        self._record_daily_snapshot(plan.date)

        logger.info(f"Paper trading executed: {results['orders_executed']}/{results['orders_processed']} orders")
        return results

    def _execute_buy(self, date: str, order: TradingOrder, price: float) -> tuple:
        """Execute BUY order on paper account"""
        amount = order.quantity * price
        commission_rate = 0.0005  # 0.05%
        commission = amount * commission_rate

        # Check sufficient cash
        if self.cash < amount + commission:
            logger.warning(f"Insufficient cash for {order.code}: need {amount + commission:.2f}, have {self.cash:.2f}")
            return False, 0

        # Execute
        self.cash -= (amount + commission)

        if order.code in self.positions:
            # Add to existing position
            pos = self.positions[order.code]
            total_qty = pos['quantity'] + order.quantity
            total_cost = pos['quantity'] * pos['avg_price'] + amount
            new_avg_price = total_cost / total_qty if total_qty > 0 else price

            pos['quantity'] = total_qty
            pos['avg_price'] = new_avg_price
        else:
            # New position
            self.positions[order.code] = {
                'quantity': order.quantity,
                'avg_price': price,
                'entry_date': date,
                'entry_price': price
            }

        # Record
        self._record_trade(date, order.code, 'BUY', order.quantity, price,
                          commission, 'EXECUTED', order.reason)

        logger.info(f"[PAPER] BUY {order.code}: {order.quantity:.2f} @ {price:.2f}, "
                   f"commission: {commission:.2f}")

        return True, commission

    def _execute_sell(self, date: str, order: TradingOrder, price: float) -> tuple:
        """Execute SELL order on paper account"""
        if order.code not in self.positions:
            logger.warning(f"No position {order.code} to sell")
            return False, 0

        pos = self.positions[order.code]
        if pos['quantity'] < order.quantity:
            logger.warning(f"Insufficient quantity for {order.code}: "
                          f"have {pos['quantity']}, want to sell {order.quantity}")
            # Partial execution
            sell_qty = pos['quantity']
        else:
            sell_qty = order.quantity

        amount = sell_qty * price
        commission_rate = 0.0005  # 0.05%
        commission = amount * commission_rate

        # Execute
        self.cash += (amount - commission)
        pos['quantity'] -= sell_qty

        # Remove if empty
        if pos['quantity'] <= 0:
            del self.positions[order.code]

        # Record
        status = 'EXECUTED' if sell_qty == order.quantity else 'PARTIAL'
        self._record_trade(date, order.code, 'SELL', sell_qty, price,
                          commission, status, order.reason)

        logger.info(f"[PAPER] SELL {order.code}: {sell_qty:.2f} @ {price:.2f}, "
                   f"commission: {commission:.2f}")

        return True, commission

    def _record_trade(self, date: str, code: str, signal: str, quantity: float,
                     price: float, commission: float, status: str, reason: str):
        """Record trade in database"""
        db = Database(self.db_path)
        db.connect()

        db.execute("""
            INSERT INTO paper_trading_log
            (date, code, signal, quantity, price, amount, commission, execution_status, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            date, code, signal, quantity, price, quantity * price,
            commission, status, reason
        ))

        db.commit()
        db.close()

    def _record_daily_snapshot(self, date: str):
        """Record daily portfolio snapshot"""
        # Calculate positions value
        positions_value = 0
        db = Database(self.db_path)
        db.connect()

        for code, pos in self.positions.items():
            # Get latest price
            price_query = """
                SELECT close FROM etf_daily
                WHERE code = ? AND trade_date <= ?
                ORDER BY trade_date DESC LIMIT 1
            """
            cursor = db.execute(price_query, (code, date))
            result = cursor.fetchone() if hasattr(cursor, 'fetchone') else None
            current_price = result[0] if result else pos['avg_price']
            positions_value += pos['quantity'] * current_price

        db.close()

        total_value = self.cash + positions_value
        total_pnl = total_value - self.initial_capital
        total_pnl_pct = total_pnl / self.initial_capital if self.initial_capital > 0 else 0

        db = Database(self.db_path)
        db.connect()

        db.execute("""
            INSERT OR REPLACE INTO paper_trading_snapshot
            (date, cash, positions_value, total_value, total_pnl, total_pnl_pct, num_positions)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            date, self.cash, positions_value, total_value,
            total_pnl, total_pnl_pct, len(self.positions)
        ))

        db.commit()
        db.close()

        self.daily_snapshots.append({
            'date': date,
            'cash': self.cash,
            'positions_value': positions_value,
            'total_value': total_value,
            'total_pnl': total_pnl,
            'total_pnl_pct': total_pnl_pct,
            'num_positions': len(self.positions)
        })

    def get_paper_trading_summary(self) -> Dict:
        """Get paper trading account summary"""
        positions_value = sum(pos['quantity'] * pos.get('avg_price', 0)
                             for pos in self.positions.values())
        total_value = self.cash + positions_value
        total_pnl = total_value - self.initial_capital
        total_pnl_pct = total_pnl / self.initial_capital if self.initial_capital > 0 else 0

        return {
            'initial_capital': self.initial_capital,
            'cash': self.cash,
            'positions_value': positions_value,
            'total_value': total_value,
            'total_pnl': total_pnl,
            'total_pnl_pct': total_pnl_pct,
            'num_positions': len(self.positions),
            'positions': self.positions
        }

    def generate_report(self) -> str:
        """Generate paper trading report"""
        summary = self.get_paper_trading_summary()

        lines = []
        lines.append("=" * 70)
        lines.append("PAPER TRADING ACCOUNT REPORT")
        lines.append("=" * 70)

        lines.append(f"\n[Account Summary]")
        lines.append(f"  Initial Capital:        {summary['initial_capital']:>15,.2f}")
        lines.append(f"  Current Cash:           {summary['cash']:>15,.2f}")
        lines.append(f"  Positions Value:        {summary['positions_value']:>15,.2f}")
        lines.append(f"  Total Value:            {summary['total_value']:>15,.2f}")
        lines.append(f"  Total P&L:              {summary['total_pnl']:>15,.2f}")
        lines.append(f"  Total P&L %:            {summary['total_pnl_pct']:>15.2%}")
        lines.append(f"  Open Positions:         {summary['num_positions']:>15}")

        if summary['positions']:
            lines.append(f"\n[Open Positions]")
            for code, pos in summary['positions'].items():
                lines.append(f"  {code:8} | Qty: {pos['quantity']:8.2f} | "
                           f"Avg: {pos['avg_price']:7.2f}")

        lines.append("\n" + "=" * 70)
        return "\n".join(lines)
