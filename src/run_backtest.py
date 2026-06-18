#!/usr/bin/env python3
"""
Backtest execution script
Run strategy backtest and generate report
"""
import sys
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

try:
    from loguru import logger
except ImportError:
    class MockLogger:
        def info(self, msg): print(f"[INFO] {msg}")
        def warning(self, msg): print(f"[WARN] {msg}")
        def error(self, msg): print(f"[ERR] {msg}")
    logger = MockLogger()

import pandas as pd
from datetime import datetime, timedelta
from src.backtest.engine import BacktestEngine
from src.data.data_manager import DataManager


def main():
    """Run backtest"""
    logger.info("=" * 70)
    logger.info("Backtest System - ETF Rotation Strategy")
    logger.info("=" * 70)

    # Load config
    config_path = project_root / "config" / "config.yaml"
    manager = DataManager(str(config_path) if config_path.exists() else None)
    db_path = manager.config['database']['path']

    # Determine date range (last 1 year of available data)
    import sqlite3
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute("SELECT MIN(trade_date), MAX(trade_date) FROM etf_daily")
    min_date, max_date = cursor.fetchone()
    conn.close()

    if not min_date or not max_date:
        logger.error("No data available in database")
        return

    logger.info(f"Available data range: {min_date} ~ {max_date}")

    # Use last 1 year for backtest
    backtest_start = max_date[:4] + "-01-01"  # Start from beginning of year
    backtest_end = max_date

    logger.info(f"Backtest range: {backtest_start} ~ {backtest_end}")

    # Run backtest
    engine = BacktestEngine(db_path, manager.config)

    try:
        results = engine.run_backtest(backtest_start, backtest_end)

        if not results:
            logger.warning("Backtest failed - no results")
            return

        # Generate report
        report = engine.generate_report(results)
        print("\n" + report + "\n")

        # Save report
        report_path = project_root / "logs" / f"backtest_{backtest_end}.txt"
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(report)
        logger.info(f"Report saved to {report_path}")

        # Save trade details
        trades_df = results.get('trades')
        if trades_df is not None and not trades_df.empty:
            trades_path = project_root / "logs" / f"trades_{backtest_end}.csv"
            trades_df.to_csv(trades_path, index=False)
            logger.info(f"Trades saved to {trades_path}")

        # Save daily values
        daily_df = results.get('daily_values')
        if daily_df is not None and not daily_df.empty:
            daily_path = project_root / "logs" / f"daily_values_{backtest_end}.csv"
            daily_df.to_csv(daily_path, index=False)
            logger.info(f"Daily values saved to {daily_path}")

            # Generate simple chart data
            _generate_chart_data(daily_df, project_root, backtest_end)

    except Exception as e:
        logger.error(f"Backtest error: {str(e)}")
        import traceback
        traceback.print_exc()

    logger.info("=" * 70)
    logger.info("Backtest Complete")
    logger.info("=" * 70)


def _generate_chart_data(daily_df: pd.DataFrame, project_root: Path, date: str):
    """Generate simple chart data for visualization"""
    if daily_df.empty:
        return

    # Create a simple text-based chart
    chart_lines = []
    chart_lines.append("\nSimple Value Chart (last 30 days)")
    chart_lines.append("-" * 50)

    # Get last 30 days
    last_30 = daily_df.tail(30)

    if not last_30.empty:
        max_val = last_30['portfolio_value'].max()
        min_val = last_30['portfolio_value'].min()
        val_range = max_val - min_val

        for idx, row in last_30.iterrows():
            val = row['portfolio_value']
            pct = (val - min_val) / val_range if val_range > 0 else 0
            bar_len = int(pct * 40)
            bar = "#" * bar_len + "-" * (40 - bar_len)
            chart_lines.append(f"{row['date']} | {bar} | {val:,.0f}")

    chart_path = project_root / "logs" / f"chart_{date}.txt"
    with open(chart_path, 'w', encoding='utf-8') as f:
        f.write("\n".join(chart_lines))


if __name__ == "__main__":
    main()
