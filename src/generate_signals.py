#!/usr/bin/env python3
"""
Daily signal generation script
Run this after market close to generate trading signals
"""
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# Handle loguru import gracefully
try:
    from loguru import logger
except ImportError:
    class MockLogger:
        def info(self, msg): print(f"[INFO] {msg}")
        def warning(self, msg): print(f"[WARN] {msg}")
        def error(self, msg): print(f"[ERR] {msg}")
    logger = MockLogger()

from src.signal_generator import SignalGenerator
from src.data.data_manager import DataManager


def main():
    """Generate daily signals"""
    logger.info("=" * 70)
    logger.info("Starting Daily Signal Generation")
    logger.info("=" * 70)

    # Load config
    config_path = project_root / "config" / "config.yaml"
    manager = DataManager(str(config_path) if config_path.exists() else None)
    db_path = manager.config['database']['path']

    # Generate signals
    signal_gen = SignalGenerator(db_path, manager.config)

    try:
        # Generate signals
        signals = signal_gen.generate_daily_signals()

        if signals.empty:
            logger.warning("No signals generated")
        else:
            # Save signals to database
            latest_date = signal_gen._get_latest_trade_date()
            saved_count = signal_gen.save_signals(signals, latest_date)
            logger.info(f"[OK] Saved {saved_count} signals")

            # Generate report
            report = signal_gen.generate_signal_report(latest_date)
            print("\n" + report + "\n")

            # Save report to file
            report_path = project_root / "logs" / f"signals_{latest_date}.txt"
            with open(report_path, 'w', encoding='utf-8') as f:
                f.write(report)
            logger.info(f"Report saved to {report_path}")

    except Exception as e:
        logger.error(f"Error generating signals: {str(e)}")
        import traceback
        traceback.print_exc()

    logger.info("=" * 70)
    logger.info("[COMPLETE] Signal Generation Done")
    logger.info("=" * 70)


if __name__ == "__main__":
    main()
