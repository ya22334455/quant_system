#!/usr/bin/env python3
"""
Risk-aware backtest script
Includes stop-loss, take-profit, position limits, and circuit breaker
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
from src.backtest.engine_with_risk import RiskAwareBacktestEngine
from src.data.data_manager import DataManager


def main():
    """Run risk-aware backtest"""
    logger.info("=" * 70)
    logger.info("Risk-Aware Backtest System")
    logger.info("=" * 70)

    # Load config
    config_path = project_root / "config" / "config.yaml"
    manager = DataManager(str(config_path) if config_path.exists() else None)
    db_path = manager.config['database']['path']

    # Get date range
    import sqlite3
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute("SELECT MIN(trade_date), MAX(trade_date) FROM etf_daily")
    min_date, max_date = cursor.fetchone()
    conn.close()

    if not min_date or not max_date:
        logger.error("No data available")
        return

    backtest_start = max_date[:4] + "-01-01"
    backtest_end = max_date

    logger.info(f"Backtest range: {backtest_start} ~ {backtest_end}")

    # Run backtest
    engine = RiskAwareBacktestEngine(db_path, manager.config)

    try:
        results = engine.run_backtest(backtest_start, backtest_end)

        if not results:
            logger.warning("Backtest failed")
            return

        # Generate report
        report = engine.generate_report(results)
        print("\n" + report + "\n")

        # Save report
        report_path = project_root / "logs" / f"backtest_risk_{backtest_end}.txt"
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(report)
        logger.info(f"Report saved to {report_path}")

        # Save risk events
        risk_events = results.get('risk_events')
        if risk_events is not None and not risk_events.empty:
            events_path = project_root / "logs" / f"risk_events_{backtest_end}.csv"
            risk_events.to_csv(events_path, index=False)
            logger.info(f"Risk events saved to {events_path}")

        # Generate risk report by date
        for date in sorted(risk_events['date'].unique()):
            daily_report = engine.risk_manager.get_daily_report(date)
            if "No risk events" not in daily_report:
                logger.info(daily_report)

        # Save daily values
        daily_df = results.get('daily_values')
        if daily_df is not None and not daily_df.empty:
            daily_path = project_root / "logs" / f"daily_values_risk_{backtest_end}.csv"
            daily_df.to_csv(daily_path, index=False)
            logger.info(f"Daily values saved to {daily_path}")

    except Exception as e:
        logger.error(f"Backtest error: {str(e)}")
        import traceback
        traceback.print_exc()

    logger.info("=" * 70)
    logger.info("Backtest Complete")
    logger.info("=" * 70)


if __name__ == "__main__":
    main()
