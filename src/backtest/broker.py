import pandas as pd
from typing import Dict, List, Optional
from dataclasses import dataclass
from datetime import datetime


@dataclass
class Order:
    """Order object"""
    date: str
    code: str
    side: str  # BUY, SELL
    price: float
    quantity: float
    reason: str = ""


@dataclass
class Trade:
    """Executed trade record"""
    date: str
    code: str
    side: str
    price: float
    quantity: float
    commission: float
    tax: float
    total_cost: float
    reason: str = ""


class Broker:
    """Simulates broker for order execution and cost calculation"""

    def __init__(self, config: dict = None):
        self.config = config or {}
        self.commission = self.config.get('commission', 0.0002)  # 万分之2
        self.tax = self.config.get('tax', 0.0005)  # 卖出印花税
        self.slippage = self.config.get('slippage', 0.001)  # 滑点

    def execute_order(self, order: Order, market_price: float) -> Optional[Trade]:
        """
        Execute order with slippage and costs

        Parameters:
            order: Order object
            market_price: Market price at execution time

        Returns:
            Trade object or None if execution failed
        """
        # Apply slippage
        if order.side == 'BUY':
            execution_price = market_price * (1 + self.slippage)
        else:  # SELL
            execution_price = market_price * (1 - self.slippage)

        # Calculate costs
        trade_value = execution_price * order.quantity

        # Commission on both sides
        commission = trade_value * self.commission

        # Tax only on sell
        tax = 0
        if order.side == 'SELL':
            tax = trade_value * self.tax

        # Total cost
        if order.side == 'BUY':
            total_cost = trade_value + commission
        else:  # SELL
            total_cost = trade_value - commission - tax

        trade = Trade(
            date=order.date,
            code=order.code,
            side=order.side,
            price=execution_price,
            quantity=order.quantity,
            commission=commission,
            tax=tax,
            total_cost=total_cost,
            reason=order.reason,
        )

        return trade

    def get_trade_cost(self, side: str, price: float, quantity: float) -> Dict[str, float]:
        """Get trade cost breakdown"""
        trade_value = price * quantity
        commission = trade_value * self.commission
        tax = trade_value * self.tax if side == 'SELL' else 0

        return {
            'trade_value': trade_value,
            'commission': commission,
            'tax': tax,
            'total_cost': commission + tax,
        }


class Position:
    """Represents a position in a single asset"""

    def __init__(self, code: str):
        self.code = code
        self.quantity = 0
        self.avg_price = 0
        self.market_value = 0
        self.pnl = 0
        self.pnl_pct = 0
        self.trades: List[Trade] = []

    def add_trade(self, trade: Trade):
        """Add a buy trade"""
        if trade.side != 'BUY':
            raise ValueError("Only BUY trades can be added to position")

        total_cost = trade.price * trade.quantity + trade.commission

        if self.quantity > 0:
            # Average cost
            self.avg_price = (self.avg_price * self.quantity + total_cost) / (self.quantity + trade.quantity)
        else:
            self.avg_price = total_cost / trade.quantity

        self.quantity += trade.quantity
        self.trades.append(trade)

    def remove_trade(self, trade: Trade) -> float:
        """Remove a sell trade, return proceeds"""
        if trade.side != 'SELL':
            raise ValueError("Only SELL trades can remove from position")

        if trade.quantity > self.quantity:
            raise ValueError(f"Cannot sell {trade.quantity}, only have {self.quantity}")

        self.quantity -= trade.quantity
        self.trades.append(trade)

        # Return proceeds after costs
        proceeds = trade.price * trade.quantity - trade.commission - trade.tax
        return proceeds

    def update_market_price(self, price: float):
        """Update position to current market price"""
        self.market_value = self.quantity * price

        if self.quantity > 0:
            cost_basis = self.quantity * self.avg_price
            self.pnl = self.market_value - cost_basis
            self.pnl_pct = self.pnl / cost_basis if cost_basis > 0 else 0
        else:
            self.pnl = 0
            self.pnl_pct = 0

    def close_position(self) -> Optional[Trade]:
        """Close entire position (for end-of-backtest cleanup)"""
        return None

    def to_dict(self) -> dict:
        """Convert to dict"""
        return {
            'code': self.code,
            'quantity': self.quantity,
            'avg_price': self.avg_price,
            'market_value': self.market_value,
            'pnl': self.pnl,
            'pnl_pct': self.pnl_pct,
        }


class Portfolio:
    """Portfolio manages multiple positions"""

    def __init__(self, initial_cash: float, config: dict = None):
        self.initial_cash = initial_cash
        self.cash = initial_cash
        self.positions: Dict[str, Position] = {}
        self.broker = Broker(config or {})
        self.trades: List[Trade] = []

    def buy(self, date: str, code: str, price: float, quantity: float, reason: str = "") -> Trade:
        """Execute buy order"""
        order = Order(date=date, code=code, side='BUY', price=price, quantity=quantity, reason=reason)
        trade = self.broker.execute_order(order, price)

        # Check cash
        if trade.total_cost > self.cash:
            raise ValueError(f"Insufficient cash: need {trade.total_cost}, have {self.cash}")

        # Add to portfolio
        self.cash -= trade.total_cost
        if code not in self.positions:
            self.positions[code] = Position(code)
        self.positions[code].add_trade(trade)
        self.trades.append(trade)

        return trade

    def sell(self, date: str, code: str, price: float, quantity: float = None, reason: str = "") -> Trade:
        """Execute sell order"""
        if code not in self.positions:
            raise ValueError(f"Position {code} not found")

        pos = self.positions[code]
        if quantity is None:
            quantity = pos.quantity

        if quantity > pos.quantity:
            raise ValueError(f"Cannot sell {quantity}, only have {pos.quantity}")

        order = Order(date=date, code=code, side='SELL', price=price, quantity=quantity, reason=reason)
        trade = self.broker.execute_order(order, price)

        # Sell
        proceeds = pos.remove_trade(trade)
        self.cash += proceeds
        self.trades.append(trade)

        return trade

    def get_portfolio_value(self) -> float:
        """Get total portfolio value (cash + positions)"""
        market_value = sum(pos.market_value for pos in self.positions.values())
        return self.cash + market_value

    def get_positions_value(self) -> float:
        """Get total positions value"""
        return sum(pos.market_value for pos in self.positions.values())

    def update_prices(self, price_dict: Dict[str, float]):
        """Update all positions to current market prices"""
        for code, pos in self.positions.items():
            if code in price_dict:
                pos.update_market_price(price_dict[code])

    def get_daily_snapshot(self, date: str) -> dict:
        """Get portfolio snapshot for a date"""
        positions_value = self.get_positions_value()
        portfolio_value = self.get_portfolio_value()

        return {
            'date': date,
            'cash': self.cash,
            'positions_value': positions_value,
            'portfolio_value': portfolio_value,
            'total_pnl': portfolio_value - self.initial_cash,
            'pnl_pct': (portfolio_value - self.initial_cash) / self.initial_cash if self.initial_cash > 0 else 0,
        }

    def to_dataframe(self) -> pd.DataFrame:
        """Convert all trades to DataFrame"""
        if not self.trades:
            return pd.DataFrame()

        return pd.DataFrame([
            {
                'date': t.date,
                'code': t.code,
                'side': t.side,
                'price': t.price,
                'quantity': t.quantity,
                'commission': t.commission,
                'tax': t.tax,
                'total_cost': t.total_cost,
                'reason': t.reason,
            }
            for t in self.trades
        ])
