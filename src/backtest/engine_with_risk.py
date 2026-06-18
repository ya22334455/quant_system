import pandas as pd
from typing import Dict, Optional

# Handle loguru import gracefully
try:
    from loguru import logger
except ImportError:
    class MockLogger:
        def info(self, msg): print(f"[INFO] {msg}")
        def warning(self, msg): print(f"[WARN] {msg}")
        def error(self, msg): print(f"[ERR] {msg}")
    logger = MockLogger()

from src.data.database import Database
from src.backtest.broker import Portfolio
from src.backtest.performance import PerformanceMetrics
from src.risk.risk_manager import RiskManager, RiskAction


class RiskAwareBacktestEngine:
    """Backtesting engine with risk management"""

    def __init__(self, db_path: str, config: dict = None):
        self.db_path = db_path
        self.config = config or {}
        self.initial_cash = self.config.get('start_capital', 100000)
        self.portfolio = Portfolio(self.initial_cash, self.config.get('trading', {}))
        self.risk_manager = RiskManager(self.config.get('risk', {}))
        self.daily_snapshots = []
        self.signals = {}
        self.peak_value = self.initial_cash
        self.risk_events = []

    def load_signals_from_db(self, start_date: str, end_date: str):
        """Load all signals from database"""
        db = Database(self.db_path)
        db.connect()

        query = """
            SELECT trade_date, code, signal, reason, score, strategy
            FROM signal_daily
            WHERE trade_date >= ? AND trade_date <= ?
            ORDER BY trade_date, code
        """

        df = pd.read_sql_query(query, db.conn, params=(start_date, end_date))
        db.close()

        for date, group in df.groupby('trade_date'):
            self.signals[date] = group.to_dict('records')

        logger.info(f"Loaded signals for {len(self.signals)} dates")
        return self.signals

    def load_price_data(self, start_date: str, end_date: str) -> pd.DataFrame:
        """Load price data from database"""
        db = Database(self.db_path)
        db.connect()

        query = """
            SELECT ed.trade_date, ed.code, ed.close,
                   fd.ma20, fd.ma60, fd.return_20
            FROM etf_daily ed
            LEFT JOIN factor_daily fd ON ed.trade_date = fd.trade_date AND ed.code = fd.code
            WHERE ed.trade_date >= ? AND ed.trade_date <= ?
            ORDER BY ed.trade_date, ed.code
        """

        df = pd.read_sql_query(query, db.conn, params=(start_date, end_date))
        db.close()

        logger.info(f"Loaded price data: {len(df)} records")
        return df

    def run_backtest(self, start_date: str, end_date: str) -> Dict:
        """Run backtest with risk management"""
        logger.info("=" * 70)
        logger.info(f"Starting Risk-Aware Backtest: {start_date} ~ {end_date}")
        logger.info("=" * 70)

        # Load data
        self.load_signals_from_db(start_date, end_date)
        price_data = self.load_price_data(start_date, end_date)

        if price_data.empty:
            logger.warning("No price data available")
            return {}

        dates = sorted(price_data['trade_date'].unique())
        logger.info(f"Trading dates: {len(dates)}")

        trade_count = 0
        signal_blocked = 0

        # Process each date
        for date in dates:
            day_prices = price_data[price_data['trade_date'] == date]
            price_dict = dict(zip(day_prices['code'], day_prices['close']))

            # Update portfolio prices
            self.portfolio.update_prices(price_dict)

            portfolio_value = self.portfolio.get_portfolio_value()
            self.peak_value = max(self.peak_value, portfolio_value)

            # Check portfolio health
            portfolio_health = self.risk_manager.check_portfolio_health(
                portfolio_value, self.initial_cash, self.peak_value, date
            )

            if portfolio_health['action'] == 'halt':
                logger.error(f"Trading halted on {date}: {portfolio_health['reason']}")
                # Record halt but continue to show final state
                self._record_snapshot(date, "HALTED")
                continue

            # Check position health for all open positions
            for code, pos in list(self.portfolio.positions.items()):
                if pos.quantity > 0:
                    current_price = price_dict.get(code, pos.market_value / pos.quantity if pos.quantity > 0 else 0)
                    pos_health = self.risk_manager.check_position_health(pos, current_price, date)

                    if pos_health['action'] == 'stop_loss':
                        try:
                            self.portfolio.sell(date, code, current_price, pos.quantity,
                                              f"Stop-loss: {pos_health['reason']}")
                            trade_count += 1
                            logger.info(f"Stop-loss triggered for {code} on {date}")
                        except Exception as e:
                            logger.warning(f"Failed to execute stop-loss for {code}: {str(e)}")

                    elif pos_health['action'] == 'take_profit':
                        try:
                            self.portfolio.sell(date, code, current_price, pos.quantity,
                                              f"Take-profit: {pos_health['reason']}")
                            trade_count += 1
                            logger.info(f"Take-profit executed for {code} on {date}")
                        except Exception as e:
                            logger.warning(f"Failed to execute take-profit for {code}: {str(e)}")

            # Execute signals
            if date in self.signals:
                signals = self.signals[date]
                for signal in signals:
                    signal['date'] = date
                    signal['price'] = price_dict.get(signal['code'], 0)
                    signal['ma20'] = price_data[(price_data['trade_date'] == date) &
                                               (price_data['code'] == signal['code'])]['ma20'].values
                    signal['ma20'] = signal['ma20'][0] if len(signal['ma20']) > 0 else 0

                    # Check if signal is allowed
                    action, reason = self.risk_manager.check_signal_allowed(
                        signal, portfolio_value, self.portfolio
                    )

                    if action == RiskAction.BLOCK:
                        logger.warning(f"Signal blocked for {signal['code']}: {reason}")
                        signal_blocked += 1
                        continue

                    # Execute signal
                    try:
                        self._execute_signal(date, signal, price_dict)
                        trade_count += 1
                    except Exception as e:
                        logger.warning(f"Signal execution error: {str(e)}")

            # Record daily snapshot
            self._record_snapshot(date)

        logger.info(f"Total trades executed: {trade_count}")
        logger.info(f"Total signals blocked: {signal_blocked}")

        # Calculate metrics
        daily_df = pd.DataFrame(self.daily_snapshots)
        metrics = PerformanceMetrics.calculate_all_metrics(daily_df, self.config)

        results = {
            'daily_values': daily_df,
            'trades': self.portfolio.to_dataframe(),
            'metrics': metrics,
            'initial_cash': self.initial_cash,
            'final_value': self.portfolio.get_portfolio_value(),
            'trade_count': trade_count,
            'signal_blocked': signal_blocked,
            'risk_events': self.risk_manager.get_events_df(),
        }

        logger.info(f"\n{PerformanceMetrics.format_metrics(metrics)}")
        logger.info("=" * 70)
        logger.info("Backtest Complete (with Risk Management)")
        logger.info("=" * 70)

        return results

    def _execute_signal(self, date: str, signal: Dict, price_dict: Dict):
        """Execute a signal"""
        code = signal['code']
        signal_type = signal['signal']
        reason = signal.get('reason', '')
        price = price_dict.get(code, 0)

        if price <= 0:
            return

        if signal_type == 'BUY':
            buy_amount = self.initial_cash * 0.1
            quantity = buy_amount / price

            if code in self.portfolio.positions and self.portfolio.positions[code].quantity > 0:
                return

            self.portfolio.buy(date, code, price, quantity, reason)
            logger.info(f"BUY {quantity:.2f} @ {price:.2f}")

        elif signal_type == 'SELL':
            if code in self.portfolio.positions:
                pos = self.portfolio.positions[code]
                if pos.quantity > 0:
                    self.portfolio.sell(date, code, price, pos.quantity, reason)
                    logger.info(f"SELL {pos.quantity:.2f} @ {price:.2f}")

    def _record_snapshot(self, date: str, status: str = "NORMAL"):
        """Record daily snapshot"""
        snapshot = self.portfolio.get_daily_snapshot(date)
        snapshot['status'] = status
        self.daily_snapshots.append(snapshot)

    def generate_report(self, results: Dict) -> str:
        """Generate backtest report with risk info"""
        if not results:
            return "No results available"

        lines = []
        lines.append("\n" + "=" * 70)
        lines.append("RISK-AWARE BACKTEST REPORT")
        lines.append("=" * 70)

        metrics = results.get('metrics', {})
        lines.append(PerformanceMetrics.format_metrics(metrics))

        # Risk summary
        lines.append("\n[Risk Management Summary]")
        lines.append(f"  Signals Blocked:       {results.get('signal_blocked', 0):>10}")
        lines.append(f"  Circuit Breaker:       {('YES' if self.risk_manager.circuit_breaker_triggered else 'NO'):>10}")

        # Events summary
        risk_events = results.get('risk_events')
        if risk_events is not None and not risk_events.empty:
            lines.append(f"  Total Risk Events:     {len(risk_events):>10}")

            error_count = len(risk_events[risk_events['severity'] == 'ERROR'])
            warn_count = len(risk_events[risk_events['severity'] == 'WARN'])

            lines.append(f"  Errors:                {error_count:>10}")
            lines.append(f"  Warnings:              {warn_count:>10}")

        # Trade summary
        trades_df = results.get('trades')
        if trades_df is not None and not trades_df.empty:
            lines.append(f"\n[Trade Summary]")
            lines.append(f"  Total Trades:          {len(trades_df):>10}")

            stop_loss = trades_df[trades_df['reason'].str.contains('Stop-loss', na=False, case=False)]
            take_profit = trades_df[trades_df['reason'].str.contains('Take-profit', na=False, case=False)]

            lines.append(f"  Stop-Loss Triggered:   {len(stop_loss):>10}")
            lines.append(f"  Take-Profit Executed:  {len(take_profit):>10}")

        # Final results
        lines.append(f"\n[Final Results]")
        lines.append(f"  Initial Capital:       {results.get('initial_cash', 0):>10,.2f}")
        lines.append(f"  Final Value:           {results.get('final_value', 0):>10,.2f}")
        lines.append(f"  Total P&L:             {(results.get('final_value', 0) - results.get('initial_cash', 0)):>10,.2f}")

        lines.append("\n" + "=" * 70)

        return "\n".join(lines)
