"""
Trading Plan Generator
Generates daily trading plans based on signals with execution details
"""
import pandas as pd
from typing import Dict, List, Optional
from dataclasses import dataclass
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


def _safe_price(value) -> float:
    """将可能为 None/NaN 的价格 (LEFT JOIN 未命中时出现) 安全转为 float, 无效则返回 0.0"""
    if value is None or pd.isna(value):
        return 0.0
    return float(value)


@dataclass
class TradingOrder:
    """Single trading order"""
    date: str
    code: str
    signal_type: str  # BUY, SELL, HOLD
    quantity: float
    price: float
    reason: str
    urgency: str  # NORMAL, URGENT, CANCEL
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None


@dataclass
class TradingPlan:
    """Daily trading plan"""
    date: str
    orders: List[TradingOrder]
    total_buy_amount: float = 0.0
    total_sell_amount: float = 0.0
    net_cash_change: float = 0.0
    risk_level: str = "NORMAL"  # LOW, NORMAL, HIGH
    notes: str = ""


class TradingPlanGenerator:
    """Generates daily trading plans from signals"""

    def __init__(self, db_path: str, config: dict = None):
        self.db_path = db_path
        self.config = config or {}
        self.initial_capital = self.config.get('start_capital', 100000)
        self.position_size = self.config.get('trading', {}).get('position_size', 0.10)

    def load_today_signals(self, date: str) -> pd.DataFrame:
        """Load today's signals from database"""
        db = Database(self.db_path)
        db.connect()

        query = """
            SELECT sd.trade_date, sd.code, sd.signal, sd.reason, sd.score, sd.strategy,
                   ed.close, fd.ma20
            FROM signal_daily sd
            LEFT JOIN etf_daily ed ON sd.trade_date = ed.trade_date AND sd.code = ed.code
            LEFT JOIN factor_daily fd ON sd.trade_date = fd.trade_date AND sd.code = fd.code
            WHERE sd.trade_date = ?
            ORDER BY sd.score DESC
        """

        df = pd.read_sql_query(query, db.conn, params=(date,))
        db.close()

        return df

    def load_current_positions(self) -> Dict:
        """Load current open positions from database"""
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
        db.close()

        positions = {}
        for _, row in df.iterrows():
            positions[row['code']] = {
                'quantity': row['net_qty'],
                'avg_price': row['avg_price'],
                'last_date': row['last_date']
            }

        return positions

    def generate_daily_plan(self, date: str, portfolio_value: float = None) -> TradingPlan:
        """
        Generate daily trading plan

        Parameters:
            date: Trading date (YYYY-MM-DD)
            portfolio_value: Current portfolio value (default: initial_capital)

        Returns:
            TradingPlan object with orders for the day
        """
        if portfolio_value is None:
            portfolio_value = self.initial_capital

        logger.info(f"Generating trading plan for {date}")

        # Load signals and positions
        signals = self.load_today_signals(date)
        positions = self.load_current_positions()

        orders: List[TradingOrder] = []
        total_buy = 0.0
        total_sell = 0.0

        if signals.empty:
            logger.warning(f"No signals for {date}")
            plan = TradingPlan(
                date=date,
                orders=[],
                risk_level="LOW",
                notes="No trading signals"
            )
            return plan

        # Process BUY signals
        buy_signals = signals[signals['signal'] == 'BUY']
        for _, row in buy_signals.iterrows():
            code = row['code']

            # Skip if already holding
            if code in positions:
                logger.warning(f"Already holding {code}, skipping buy signal")
                continue

            # Calculate position size
            buy_amount = portfolio_value * self.position_size
            price = _safe_price(row.get('close'))
            if price <= 0:
                price = _safe_price(row.get('ma20'))  # Fallback to MA20
            if price <= 0:
                logger.warning(f"No valid price for {code} on {date}, skipping buy")
                continue

            quantity = buy_amount / price

            # Get risk levels from config
            risk_config = self.config.get('risk', {})
            stop_loss_pct = risk_config.get('single_loss_limit', 0.08)
            take_profit_pct = risk_config.get('single_profit_target', 0.20)

            stop_loss = price * (1 - stop_loss_pct)
            take_profit = price * (1 + take_profit_pct)

            order = TradingOrder(
                date=date,
                code=code,
                signal_type='BUY',
                quantity=quantity,
                price=price,
                reason=row.get('reason', 'Strategy signal'),
                urgency='NORMAL',
                stop_loss=stop_loss,
                take_profit=take_profit
            )

            orders.append(order)
            total_buy += buy_amount

            logger.info(f"[BUY] {code}: {quantity:.2f} shares @ {price:.2f}")

        # Process SELL signals
        sell_signals = signals[signals['signal'] == 'SELL']
        for _, row in sell_signals.iterrows():
            code = row['code']

            if code not in positions:
                logger.warning(f"No position {code} to sell")
                continue

            pos = positions[code]
            quantity = pos['quantity']
            price = _safe_price(row.get('close'))
            if price <= 0:
                price = _safe_price(row.get('ma20'))
            if price <= 0:
                logger.warning(f"No valid price for {code} on {date}, skipping sell")
                continue

            order = TradingOrder(
                date=date,
                code=code,
                signal_type='SELL',
                quantity=quantity,
                price=price,
                reason=row.get('reason', 'Strategy signal'),
                urgency='NORMAL'
            )

            orders.append(order)
            total_sell += quantity * price

            logger.info(f"[SELL] {code}: {quantity:.2f} shares @ {price:.2f}")

        # Determine risk level
        total_position = total_buy / portfolio_value if portfolio_value > 0 else 0
        if total_position > 0.30:
            risk_level = "HIGH"
        elif total_position > 0.15:
            risk_level = "NORMAL"
        else:
            risk_level = "LOW"

        net_cash = total_sell - total_buy

        plan = TradingPlan(
            date=date,
            orders=orders,
            total_buy_amount=total_buy,
            total_sell_amount=total_sell,
            net_cash_change=net_cash,
            risk_level=risk_level,
            notes=f"{len(orders)} orders generated"
        )

        logger.info(f"Plan complete: {len(orders)} orders, Risk={risk_level}")
        return plan

    def export_plan_to_csv(self, plan: TradingPlan, output_path: str):
        """Export trading plan to CSV"""
        if not plan.orders:
            logger.warning(f"Empty plan for {plan.date}, skipping export")
            return

        data = []
        for order in plan.orders:
            data.append({
                'date': order.date,
                'code': order.code,
                'signal': order.signal_type,
                'quantity': order.quantity,
                'price': order.price,
                'amount': order.quantity * order.price,
                'stop_loss': order.stop_loss,
                'take_profit': order.take_profit,
                'reason': order.reason,
                'urgency': order.urgency
            })

        df = pd.DataFrame(data)
        df.to_csv(output_path, index=False, encoding='utf-8')
        logger.info(f"Plan exported to {output_path}")

    def export_plan_summary(self, plan: TradingPlan) -> str:
        """Generate text summary of trading plan"""
        lines = []
        lines.append("=" * 70)
        lines.append(f"DAILY TRADING PLAN - {plan.date}")
        lines.append("=" * 70)

        lines.append(f"\n[Summary]")
        lines.append(f"  Total Orders:           {len(plan.orders):>10}")
        lines.append(f"  Buy Orders:             {len([o for o in plan.orders if o.signal_type == 'BUY']):>10}")
        lines.append(f"  Sell Orders:            {len([o for o in plan.orders if o.signal_type == 'SELL']):>10}")
        lines.append(f"  Total Buy Amount:       {plan.total_buy_amount:>10,.2f}")
        lines.append(f"  Total Sell Amount:      {plan.total_sell_amount:>10,.2f}")
        lines.append(f"  Net Cash Change:        {plan.net_cash_change:>10,.2f}")
        lines.append(f"  Risk Level:             {plan.risk_level:>10}")

        if plan.orders:
            lines.append(f"\n[Orders]")
            for order in plan.orders:
                lines.append(f"  {order.date} | {order.code} | {order.signal_type:4} | "
                           f"{order.quantity:8.2f} @ {order.price:7.2f} | {order.reason}")

        lines.append("\n" + "=" * 70)
        return "\n".join(lines)
