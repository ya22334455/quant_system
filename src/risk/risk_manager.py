import pandas as pd
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

# Handle loguru import gracefully
try:
    from loguru import logger
except ImportError:
    class MockLogger:
        def info(self, msg): print(f"[INFO] {msg}")
        def warning(self, msg): print(f"[WARN] {msg}")
        def error(self, msg): print(f"[ERR] {msg}")
    logger = MockLogger()


class RiskAction(Enum):
    """Risk control actions"""
    ALLOW = "allow"
    WARN = "warn"
    REDUCE = "reduce"
    BLOCK = "block"


@dataclass
class RiskLimit:
    """Risk limit configuration"""
    single_position_max: float = 0.20  # 单票最大20%
    total_position_max: float = 0.90  # 总仓位最大90%
    single_loss_limit: float = 0.08  # 单笔亏损8%止损
    single_profit_target: float = 0.20  # 单笔盈利20%止盈
    max_drawdown_limit: float = 0.15  # 最大回撤15%
    min_ma20_distance: float = 0.98  # 价格最低距离MA20 98%


@dataclass
class RiskEvent:
    """Risk event record"""
    date: str
    code: str
    event_type: str  # position_limit, loss_stop, profit_take, drawdown, market_weak
    description: str
    action: str  # ALLOW, WARN, REDUCE, BLOCK
    severity: str  # INFO, WARN, ERROR


class RiskManager:
    """Manages risk controls for portfolio"""

    def __init__(self, config: dict = None):
        self.config = config or {}
        self.limits = RiskLimit(
            single_position_max=self.config.get('single_position_max', 0.20),
            total_position_max=self.config.get('total_position_max', 0.90),
            single_loss_limit=self.config.get('single_loss_limit', 0.08),
            single_profit_target=self.config.get('single_profit_target', 0.20),
            max_drawdown_limit=self.config.get('max_drawdown_limit', 0.15),
            min_ma20_distance=self.config.get('min_ma20_distance', 0.98),
        )
        self.events: List[RiskEvent] = []
        self.circuit_breaker_triggered = False
        self.circuit_breaker_reason = ""

    def check_signal_allowed(self, signal: Dict, portfolio_value: float, portfolio: object) -> Tuple[RiskAction, str]:
        """
        Check if signal is allowed under risk controls

        Parameters:
            signal: Buy/Sell signal dict {code, signal, ...}
            portfolio_value: Current portfolio value
            portfolio: Portfolio object

        Returns:
            (RiskAction, reason_string)
        """
        code = signal.get('code')
        signal_type = signal.get('signal')
        date = signal.get('date', '')

        # Check circuit breaker first
        if self.circuit_breaker_triggered:
            self._log_event(date, code, 'circuit_breaker',
                           f"Circuit breaker active: {self.circuit_breaker_reason}",
                           RiskAction.BLOCK, 'ERROR')
            return RiskAction.BLOCK, f"Circuit breaker: {self.circuit_breaker_reason}"

        # Buy signal checks
        if signal_type == 'BUY':
            return self._check_buy_signal(code, signal, portfolio_value, portfolio, date)

        # Sell signal checks
        elif signal_type == 'SELL':
            return self._check_sell_signal(code, signal, portfolio, date)

        return RiskAction.ALLOW, "Signal allowed"

    def _check_buy_signal(self, code: str, signal: Dict, portfolio_value: float, portfolio: object, date: str) -> Tuple[RiskAction, str]:
        """Check buy signal against risk limits"""
        reasons = []

        # 1. Check single position limit
        if code in portfolio.positions:
            pos = portfolio.positions[code]
            if pos.quantity > 0:
                reason = f"Already holding {code}"
                self._log_event(date, code, 'already_holding', reason, RiskAction.WARN, 'WARN')
                return RiskAction.WARN, reason

        # 2. Check market environment (price vs MA20)
        price = signal.get('price', 0)
        ma20 = signal.get('ma20', 0)

        if ma20 > 0 and price < ma20 * self.limits.min_ma20_distance:
            reason = f"Price {price:.2f} below MA20 limit {ma20 * self.limits.min_ma20_distance:.2f}"
            self._log_event(date, code, 'ma20_filter', reason, RiskAction.WARN, 'WARN')
            reasons.append(reason)

        # 3. Check position concentration (if we buy this, will it exceed limit?)
        # Assume buy amount is 10% of portfolio
        estimated_position_size = 0.10

        if estimated_position_size > self.limits.single_position_max:
            reason = f"Estimated position {estimated_position_size*100:.1f}% > limit {self.limits.single_position_max*100:.1f}%"
            self._log_event(date, code, 'single_limit', reason, RiskAction.REDUCE, 'WARN')
            reasons.append(reason)

        if reasons:
            return RiskAction.WARN, "; ".join(reasons)

        # 4. Check total position limit
        total_position_value = sum(pos.market_value for pos in portfolio.positions.values())
        current_utilization = total_position_value / portfolio_value if portfolio_value > 0 else 0

        if current_utilization + 0.10 > self.limits.total_position_max:
            reason = f"Would exceed total position limit: {(current_utilization + 0.10)*100:.1f}% > {self.limits.total_position_max*100:.1f}%"
            self._log_event(date, code, 'total_limit', reason, RiskAction.REDUCE, 'WARN')
            return RiskAction.REDUCE, reason

        self._log_event(date, code, 'buy_allowed', "Buy signal passed all checks", RiskAction.ALLOW, 'INFO')
        return RiskAction.ALLOW, "Buy allowed"

    def _check_sell_signal(self, code: str, signal: Dict, portfolio: object, date: str) -> Tuple[RiskAction, str]:
        """Check sell signal"""
        if code not in portfolio.positions:
            reason = f"No position {code} to sell"
            self._log_event(date, code, 'no_position', reason, RiskAction.WARN, 'WARN')
            return RiskAction.WARN, reason

        pos = portfolio.positions[code]
        if pos.quantity <= 0:
            reason = f"Position {code} already closed"
            self._log_event(date, code, 'position_closed', reason, RiskAction.WARN, 'WARN')
            return RiskAction.WARN, reason

        self._log_event(date, code, 'sell_allowed', "Sell signal allowed", RiskAction.ALLOW, 'INFO')
        return RiskAction.ALLOW, "Sell allowed"

    def check_position_health(self, position: object, current_price: float, date: str) -> Dict:
        """
        Check position health (stop-loss, take-profit, etc.)

        Returns:
            {action: 'hold'/'stop_loss'/'take_profit', reason: str}
        """
        code = position.code
        pnl_pct = position.pnl_pct

        # Stop-loss check
        if pnl_pct < -self.limits.single_loss_limit:
            reason = f"Loss {pnl_pct*100:.2f}% exceeded limit {-self.limits.single_loss_limit*100:.2f}%"
            self._log_event(date, code, 'stop_loss', reason, RiskAction.BLOCK, 'WARN')
            return {'action': 'stop_loss', 'reason': reason}

        # Take-profit check
        if pnl_pct > self.limits.single_profit_target:
            reason = f"Profit {pnl_pct*100:.2f}% reached target {self.limits.single_profit_target*100:.2f}%"
            self._log_event(date, code, 'take_profit', reason, RiskAction.BLOCK, 'INFO')
            return {'action': 'take_profit', 'reason': reason}

        return {'action': 'hold', 'reason': 'Position healthy'}

    def check_portfolio_health(self, portfolio_value: float, initial_value: float, peak_value: float, date: str) -> Dict:
        """
        Check portfolio health (max drawdown, etc.)

        Returns:
            {action: 'normal'/'warning'/'reduce'/'halt', reason: str}
        """
        drawdown = (portfolio_value - peak_value) / peak_value if peak_value > 0 else 0
        total_return = (portfolio_value - initial_value) / initial_value if initial_value > 0 else 0

        # Max drawdown check
        if abs(drawdown) > self.limits.max_drawdown_limit:
            reason = f"Max drawdown {abs(drawdown)*100:.2f}% exceeded limit {self.limits.max_drawdown_limit*100:.2f}%"
            self._log_event(date, 'PORTFOLIO', 'max_drawdown', reason, RiskAction.REDUCE, 'ERROR')

            # Trigger circuit breaker if very severe
            if abs(drawdown) > self.limits.max_drawdown_limit * 1.5:
                self.circuit_breaker_triggered = True
                self.circuit_breaker_reason = f"Severe drawdown {abs(drawdown)*100:.2f}%"
                return {'action': 'halt', 'reason': reason}

            return {'action': 'reduce', 'reason': reason}

        if abs(drawdown) > self.limits.max_drawdown_limit * 0.7:
            reason = f"Drawdown {abs(drawdown)*100:.2f}% approaching limit"
            self._log_event(date, 'PORTFOLIO', 'drawdown_warning', reason, RiskAction.WARN, 'WARN')
            return {'action': 'warning', 'reason': reason}

        return {'action': 'normal', 'reason': 'Portfolio healthy'}

    def check_market_environment(self, market_data: pd.Series, date: str) -> Dict:
        """
        Check market environment for trading appropriateness

        Returns:
            {is_favorable: bool, reason: str, strength: float}
        """
        if market_data.empty or market_data.iloc[0] is None:
            return {'is_favorable': True, 'reason': 'No market data', 'strength': 0.5}

        latest = market_data.iloc[-1]
        close = latest.get('close', 0)
        ma20 = latest.get('ma20', 0)
        ma60 = latest.get('ma60', 0)
        return_20 = latest.get('return_20', 0)

        reasons = []
        strength_score = 0.5  # Neutral default

        # Check MA alignment
        if close > ma20 > ma60 and ma20 > 0 and ma60 > 0:
            reasons.append("Strong uptrend (close > MA20 > MA60)")
            strength_score = 0.9
        elif close > ma20 and ma20 > 0:
            reasons.append("Above MA20")
            strength_score = 0.7
        elif close < ma20 and ma20 > 0:
            reasons.append("Below MA20 - caution")
            strength_score = 0.3
        else:
            reasons.append("Weak environment")
            strength_score = 0.2

        # Check momentum
        if return_20 > 0.1:
            reasons.append(f"Strong momentum (+{return_20*100:.1f}%)")
            strength_score = min(strength_score + 0.2, 1.0)
        elif return_20 < -0.1:
            reasons.append(f"Negative momentum ({return_20*100:.1f}%)")
            strength_score = max(strength_score - 0.2, 0.0)

        is_favorable = strength_score > 0.5

        self._log_event(date, 'MARKET', 'environment', "; ".join(reasons),
                       RiskAction.ALLOW if is_favorable else RiskAction.WARN, 'INFO')

        return {
            'is_favorable': is_favorable,
            'reason': "; ".join(reasons),
            'strength': strength_score,
        }

    def _log_event(self, date: str, code: str, event_type: str, description: str, action: RiskAction, severity: str):
        """Log a risk event"""
        event = RiskEvent(
            date=date,
            code=code,
            event_type=event_type,
            description=description,
            action=action.value,
            severity=severity,
        )
        self.events.append(event)

    def get_events_df(self) -> pd.DataFrame:
        """Get all events as DataFrame"""
        if not self.events:
            return pd.DataFrame()

        return pd.DataFrame([
            {
                'date': e.date,
                'code': e.code,
                'event_type': e.event_type,
                'description': e.description,
                'action': e.action,
                'severity': e.severity,
            }
            for e in self.events
        ])

    def get_daily_report(self, date: str) -> str:
        """Generate daily risk report"""
        day_events = [e for e in self.events if e.date == date]

        if not day_events:
            return f"No risk events on {date}"

        lines = []
        lines.append("=" * 70)
        lines.append(f"Daily Risk Report - {date}")
        lines.append("=" * 70)

        # Group by severity
        for severity in ['ERROR', 'WARN', 'INFO']:
            events = [e for e in day_events if e.severity == severity]
            if events:
                lines.append(f"\n[{severity}] ({len(events)} events)")
                for event in events:
                    lines.append(f"  {event.code:8} | {event.event_type:15} | {event.description}")

        lines.append("\n" + "=" * 70)
        return "\n".join(lines)

    def reset_circuit_breaker(self):
        """Reset circuit breaker (after manual intervention)"""
        self.circuit_breaker_triggered = False
        self.circuit_breaker_reason = ""
        logger.info("Circuit breaker reset")
