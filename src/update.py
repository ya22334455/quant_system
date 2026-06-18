#!/usr/bin/env python3
"""
Daily data update script
Run this every trading day after market close
"""
import sys
from pathlib import Path
from datetime import datetime

try:
    from loguru import logger
    HAS_LOGURU = True
except ImportError:
    class MockLogger:
        def info(self, msg): print(f"[INFO] {msg}")
        def warning(self, msg): print(f"[WARN] {msg}")
        def error(self, msg): print(f"[ERR] {msg}")
    logger = MockLogger()
    HAS_LOGURU = False

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.data.data_manager import DataManager


def setup_logger():
    """Setup logging"""
    log_path = project_root / "logs"
    log_path.mkdir(exist_ok=True)

    if not HAS_LOGURU:
        return

    logger.remove()
    logger.add(
        sink=str(log_path / "update.log"),
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {message}",
        level="INFO",
        rotation="daily"
    )
    logger.add(
        sink=sys.stdout,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {message}",
        level="INFO"
    )


def main():
    """Update market data"""
    setup_logger()

    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    logger.info(f"Data update started at {current_time}")

    config_path = project_root / "config" / "config.yaml"
    manager = DataManager(str(config_path))

    try:
        # Update ETF data
        logger.info("Updating ETF data...")
        manager.load_etf_data()
        logger.info("✓ ETF data updated successfully")

        # Update index data
        logger.info("Updating index data...")
        manager.load_index_data()
        logger.info("✓ Index data updated successfully")

        # Update trade calendar
        logger.info("Updating trade calendar...")
        manager.load_trade_calendar()
        logger.info("✓ Trade calendar updated successfully")

        logger.info("✓ All data updated successfully")

    except Exception as e:
        logger.error(f"Error during data update: {str(e)}")
        raise


if __name__ == "__main__":
    main()
