import pandas as pd
import numpy as np
from typing import Dict, List, Optional
from datetime import datetime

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
from src.factors.technical import TechnicalFactors


class BacktestEngine:
    """Backtesting engine for strategy verification"""

    def __init__(self, db_path: str, config: dict = None):
        self.db_path = db_path
        self.config = config or {}
        self.initial_cash = self.config.get('start_capital', 100000)
        self.portfolio = Portfolio(self.initial_cash, self.config.get('trading', {}))
        self.daily_snapshots = []
        self.signals = {}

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

        # Group by date
        for date, group in df.groupby('trade_date'):
            self.signals[date] = group.to_dict('records')

        logger.info(f"Loaded signals for {len(self.signals)} dates")
        return self.signals

    def load_price_data(self, start_date: str, end_date: str) -> pd.DataFrame:
        """Load price data from database"""
        db = Database(self.db_path)
        db.connect()

        query = """
            SELECT trade_date, code, open, high, low, close, volume
            FROM etf_daily
            WHERE trade_date >= ? AND trade_date <= ?
            ORDER BY trade_date, code
        """

        df = pd.read_sql_query(query, db.conn, params=(start_date, end_date))
        db.close()

        logger.info(f"Loaded price data: {len(df)} records from {start_date} to {end_date}")
        return df

    def run_backtest(self, start_date: str, end_date: str) -> Dict:
        """
        Run complete backtest

        Parameters:
            start_date: Start date in YYYY-MM-DD format
            end_date: End date in YYYY-MM-DD format

        Returns:
            Backtest results dictionary
        """
        logger.info("=" * 70)
        logger.info(f"Starting Backtest: {start_date} ~ {end_date}")
        logger.info("=" * 70)

        # Load data
        self.load_signals_from_db(start_date, end_date)
        price_data = self.load_price_data(start_date, end_date)

        if price_data.empty:
            logger.warning("No price data available")
            return {}

        # Get all trading dates
        dates = sorted(price_data['trade_date'].unique())
        logger.info(f"Trading dates: {len(dates)}")

        trade_count = 0

        # Process each date
        for date in dates:
            day_prices = price_data[price_data['trade_date'] == date]
            price_dict = dict(zip(day_prices['code'], day_prices['close']))

            # Update portfolio prices
            self.portfolio.update_prices(price_dict)

            # Get signals for this date
            if date in self.signals:
                signals = self.signals[date]
                for signal in signals:
                    try:
                        self._execute_signal(date, signal, price_dict)
                        trade_count += 1
                    except Exception as e:
                        logger.warning(f"Signal execution error on {date}: {str(e)}")

            # Record daily snapshot
            snapshot = self.portfolio.get_daily_snapshot(date)
            self.daily_snapshots.append(snapshot)

        logger.info(f"Total trades executed: {trade_count}")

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
        }

        logger.info(f"\n{PerformanceMetrics.format_metrics(metrics)}")
        logger.info("=" * 70)
        logger.info("Backtest Complete")
        logger.info("=" * 70)

        return results

    def _execute_signal(self, date: str, signal: Dict, price_dict: Dict):
        """Execute a single signal"""
        code = signal['code']
        signal_type = signal['signal']
        reason = signal.get('reason', '')

        if code not in price_dict:
            logger.warning(f"No price data for {code} on {date}")
            return

        price = price_dict[code]

        if signal_type == 'BUY':
            # Determine buy quantity (fixed amount or percentage)
            buy_amount = self.config.get('trading', {}).get('start_capital', 100000) * 0.1  # 10% per position
            quantity = buy_amount / price

            # Check if already holding
            if code in self.portfolio.positions:
                pos = self.portfolio.positions[code]
                if pos.quantity > 0:
                    logger.warning(f"Already holding {code}, skip BUY")
                    return

            self.portfolio.buy(date, code, price, quantity, reason)
            logger.info(f"BUY {quantity:.2f} shares of {code} at {price:.2f} on {date}")

        elif signal_type == 'SELL':
            # Sell entire position
            if code in self.portfolio.positions:
                pos = self.portfolio.positions[code]
                if pos.quantity > 0:
                    self.portfolio.sell(date, code, price, pos.quantity, reason)
                    logger.info(f"SELL {pos.quantity:.2f} shares of {code} at {price:.2f} on {date}")
            else:
                logger.warning(f"No position {code} to sell")

    def generate_report(self, results: Dict) -> str:
        """Generate backtest report"""
        if not results:
            return "No results available"

        lines = []
        lines.append("\n" + "=" * 70)
        lines.append("BACKTEST REPORT")
        lines.append("=" * 70)

        metrics = results.get('metrics', {})
        lines.append(PerformanceMetrics.format_metrics(metrics))

        # Trade summary
        trades_df = results.get('trades')
        if trades_df is not None and not trades_df.empty:
            lines.append("\n[Trade Summary]")
            lines.append(f"  Total Trades:          {len(trades_df)}")

            buy_trades = trades_df[trades_df['side'] == 'BUY']
            sell_trades = trades_df[trades_df['side'] == 'SELL']

            lines.append(f"  Buy Trades:            {len(buy_trades)}")
            lines.append(f"  Sell Trades:           {len(sell_trades)}")

            if not buy_trades.empty:
                total_commission = buy_trades['commission'].sum() + sell_trades['commission'].sum()
                total_tax = sell_trades['tax'].sum()
                lines.append(f"  Total Commission:      {total_commission:>10.2f}")
                lines.append(f"  Total Tax:             {total_tax:>10.2f}")

        # Final results
        lines.append("\n[Final Results]")
        lines.append(f"  Initial Capital:       {results.get('initial_cash', 0):>10,.2f}")
        lines.append(f"  Final Value:           {results.get('final_value', 0):>10,.2f}")
        lines.append(f"  Total P&L:             {(results.get('final_value', 0) - results.get('initial_cash', 0)):>10,.2f}")

        lines.append("\n" + "=" * 70)

        return "\n".join(lines)
