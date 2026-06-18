import pandas as pd
import sqlite3
from datetime import datetime
from typing import List, Optional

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
from src.factors.technical import TechnicalFactors
from src.strategies.etf_rotation import ETFRotationStrategy
from src.strategies.trend_breakout import TrendBreakoutStrategy


class SignalGenerator:
    """Generate trading signals using strategies"""

    def __init__(self, db_path: str, config: dict = None):
        self.db = Database(db_path)
        self.config = config or {}
        self.etf_strategy = ETFRotationStrategy(self.config.get('etf_rotation', {}))
        self.trend_strategy = TrendBreakoutStrategy(self.config.get('trend_breakout', {}))

    def generate_daily_signals(self, trade_date: Optional[str] = None) -> pd.DataFrame:
        """
        Generate all signals for a specific date

        Parameters:
            trade_date: Date in YYYY-MM-DD format. If None, use latest date in database.

        Returns:
            DataFrame with columns: code, signal, reason, score for each strategy
        """
        # Get trade date
        if not trade_date:
            trade_date = self._get_latest_trade_date()
            if not trade_date:
                logger.warning("No data available in database")
                return pd.DataFrame()

        logger.info(f"Generating signals for {trade_date}")

        # Get ETF data with calculated factors
        etf_data = self._get_asset_data('etf_daily', trade_date)
        if etf_data.empty:
            logger.warning(f"No ETF data for {trade_date}")
        else:
            logger.info(f"Loaded {len(etf_data)} ETF codes")

        # Calculate factors
        etf_data = TechnicalFactors.calculate_factors(etf_data)

        # Get market environment (indices)
        market_data = self._get_asset_data('index_daily', None, limit_days=100)
        if not market_data.empty:
            market_data = TechnicalFactors.calculate_factors(market_data)
            market_data = market_data.sort_values('trade_date').groupby('code').tail(1)

        # Generate ETF rotation signals
        etf_signals = self.etf_strategy.generate_signals(etf_data, market_data)
        if not etf_signals.empty:
            etf_signals['strategy'] = 'ETF_Rotation'
            logger.info(f"Generated {len(etf_signals)} ETF signals")
        else:
            logger.warning("No ETF signals generated")

        # Combine all signals
        all_signals = etf_signals

        return all_signals

    def save_signals(self, signals: pd.DataFrame, trade_date: str):
        """Save signals to database"""
        if signals.empty:
            logger.warning("No signals to save")
            return 0

        self.db.connect()
        cursor = self.db.conn.cursor()

        data = [
            (trade_date, row['code'], row.get('strategy', 'unknown'),
             row.get('signal'), row.get('reason'), row.get('score', 0))
            for _, row in signals.iterrows()
        ]

        try:
            cursor.executemany(
                '''INSERT OR REPLACE INTO signal_daily
                   (trade_date, code, strategy, signal, reason, score)
                   VALUES (?, ?, ?, ?, ?, ?)''',
                data
            )
            self.db.conn.commit()
            logger.info(f"Saved {len(data)} signals to database")
            return len(data)
        except Exception as e:
            logger.error(f"Error saving signals: {str(e)}")
            return 0
        finally:
            self.db.close()

    def generate_signal_report(self, trade_date: Optional[str] = None) -> str:
        """Generate a text report of signals for the day"""
        if not trade_date:
            trade_date = self._get_latest_trade_date()

        self.db.connect()
        cursor = self.db.conn.cursor()

        # Get buy signals
        cursor.execute(
            '''SELECT code, strategy, reason, score FROM signal_daily
               WHERE trade_date = ? AND signal = 'BUY'
               ORDER BY score DESC''',
            (trade_date,)
        )
        buy_signals = cursor.fetchall()

        # Get sell signals
        cursor.execute(
            '''SELECT code, strategy, reason, score FROM signal_daily
               WHERE trade_date = ? AND signal = 'SELL'
               ORDER BY code''',
            (trade_date,)
        )
        sell_signals = cursor.fetchall()

        self.db.close()

        # Format report
        report = []
        report.append("=" * 70)
        report.append(f"Trading Signals Report - {trade_date}")
        report.append("=" * 70)

        report.append("\n[BUY SIGNALS]")
        if buy_signals:
            for code, strategy, reason, score in buy_signals:
                report.append(f"  {code} ({strategy})")
                report.append(f"    Reason: {reason}")
                report.append(f"    Score: {score:.4f}")
                report.append("")
        else:
            report.append("  None")

        report.append("\n[SELL SIGNALS]")
        if sell_signals:
            for code, strategy, reason, score in sell_signals:
                report.append(f"  {code} ({strategy})")
                report.append(f"    Reason: {reason}")
                report.append("")
        else:
            report.append("  None")

        report.append("\n" + "=" * 70)
        report.append(f"Summary: {len(buy_signals)} BUY | {len(sell_signals)} SELL")
        report.append("=" * 70)

        return "\n".join(report)

    def _get_latest_trade_date(self) -> Optional[str]:
        """Get latest available trade date from database"""
        self.db.connect()
        cursor = self.db.conn.cursor()
        cursor.execute("SELECT MAX(trade_date) FROM etf_daily")
        result = cursor.fetchone()
        self.db.close()

        return result[0] if result[0] else None

    def _get_asset_data(self, table: str, trade_date: Optional[str] = None, limit_days: int = 100) -> pd.DataFrame:
        """Get asset data from database"""
        self.db.connect()

        if trade_date:
            # Get specific date
            query = f"""
                SELECT trade_date, code, open, high, low, close, volume, amount
                FROM {table}
                WHERE trade_date <= ?
                ORDER BY trade_date DESC
                LIMIT {limit_days}
            """
            df = pd.read_sql_query(query, self.db.conn, params=(trade_date,))
        else:
            # Get all available data
            query = f"""
                SELECT trade_date, code, open, high, low, close, volume, amount
                FROM {table}
                ORDER BY trade_date DESC
                LIMIT {limit_days * 20}
            """
            df = pd.read_sql_query(query, self.db.conn)

        self.db.close()

        if not df.empty:
            df = df.sort_values('trade_date').reset_index(drop=True)

        return df
