#!/usr/bin/env python3
"""
Daily Trading Execution Script
Generates plans, executes paper trading, tracks positions
"""
import sys
from pathlib import Path
from datetime import datetime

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

from src.data.data_manager import DataManager
from src.data.database import Database
from src.execution.trading_plan import TradingPlanGenerator
from src.execution.position_tracker import PositionTracker
from src.execution.paper_trading import PaperTradingSimulator


def main():
    """Execute daily trading workflow"""
    logger.info("=" * 70)
    logger.info("Daily Trading Execution System")
    logger.info("=" * 70)

    # Load configuration
    config_path = project_root / "config" / "config.yaml"
    manager = DataManager(str(config_path) if config_path.exists() else None)
    db_path = manager.config['database']['path']

    # Get latest trading date
    db = Database(db_path)
    db.connect()

    rows = db.execute("""
        SELECT MAX(trade_date) FROM signal_daily
    """)
    latest_date = rows[0][0] if rows else None
    db.close()

    if not latest_date:
        logger.error("No signals available")
        return

    logger.info(f"Trading date: {latest_date}")

    # Step 1: Generate trading plan
    logger.info("\n[Step 1: Generating Trading Plan]")
    plan_generator = TradingPlanGenerator(db_path, manager.config)
    plan = plan_generator.generate_daily_plan(latest_date)

    plan_summary = plan_generator.export_plan_summary(plan)
    print(plan_summary)

    # Save plan
    plans_dir = project_root / "logs" / "trading_plans"
    plans_dir.mkdir(exist_ok=True, parents=True)
    plan_file = plans_dir / f"trading_plan_{latest_date}.csv"
    plan_generator.export_plan_to_csv(plan, str(plan_file))

    # Step 2: Execute paper trading
    logger.info("\n[Step 2: Executing Paper Trading]")
    simulator = PaperTradingSimulator(db_path, manager.config.get('start_capital', 100000))

    # Get today's prices
    db = Database(db_path)
    db.connect()

    price_query = """
        SELECT code, close FROM etf_daily
        WHERE trade_date = ?
    """
    price_df = db.execute(price_query, (latest_date,))
    prices = dict(price_df) if price_df else {}

    db.close()

    execution_result = simulator.execute_plan(plan, prices)
    logger.info(f"Execution result: {execution_result}")

    # Step 3: Track positions
    logger.info("\n[Step 3: Tracking Positions]")
    tracker = PositionTracker(db_path)

    # Get position report
    position_report = tracker.generate_position_report(latest_date)
    print(position_report)

    # Get execution stats
    exec_stats = tracker.get_execution_stats()
    logger.info(f"Execution stats: {exec_stats}")

    # Compare theory vs actual
    theory_vs_actual = tracker.compare_theory_vs_actual(latest_date)
    logger.info(f"\n[Theory vs Actual P&L]")
    logger.info(f"  Theoretical P&L: {theory_vs_actual['theory_pnl']:>10,.2f} "
               f"({theory_vs_actual['theory_pnl_pct']:>6.2%})")
    logger.info(f"  Actual P&L:      {theory_vs_actual['actual_pnl']:>10,.2f} "
               f"({theory_vs_actual['actual_pnl_pct']:>6.2%})")
    logger.info(f"  Variance:        {theory_vs_actual['variance']:>10,.2f} "
               f"({theory_vs_actual['variance_pct']:>6.2%})")

    # Step 4: Paper trading report
    logger.info("\n[Step 4: Paper Trading Summary]")
    paper_report = simulator.generate_report()
    print(paper_report)

    # Save reports
    logs_dir = project_root / "logs"
    logs_dir.mkdir(exist_ok=True)

    report_file = logs_dir / f"trading_execution_{latest_date}.txt"
    with open(report_file, 'w', encoding='utf-8') as f:
        f.write(plan_summary)
        f.write("\n\n")
        f.write(position_report)
        f.write("\n\n")
        f.write(paper_report)

    logger.info(f"\nReport saved to {report_file}")

    logger.info("=" * 70)
    logger.info("Daily Trading Execution Complete")
    logger.info("=" * 70)


if __name__ == "__main__":
    main()
