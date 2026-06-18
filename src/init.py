#!/usr/bin/env python3
"""
Main initialization script for the quant system
"""
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# Try to import loguru, fallback to print if unavailable
try:
    from loguru import logger
except ImportError:
    class Logger:
        def info(self, msg): print(f"[INFO] {msg}")
        def warning(self, msg): print(f"[WARN] {msg}")
        def error(self, msg): print(f"[ERR] {msg}")
    logger = Logger()

from src.data.data_manager import DataManager


def setup_logger():
    """Setup logging"""
    log_path = project_root / "logs"
    log_path.mkdir(exist_ok=True)

    try:
        from loguru import logger as _logger
        _logger.remove()
        _logger.add(
            sink=str(log_path / "init.log"),
            format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {message}",
            level="INFO"
        )
        _logger.add(
            sink=sys.stdout,
            format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {message}",
            level="INFO"
        )
    except ImportError:
        pass


def main():
    """Initialize the quant system"""
    setup_logger()

    logger.info("=" * 60)
    logger.info("Starting Quant System Initialization")
    logger.info("=" * 60)

    # Load config from file if exists, otherwise use defaults
    config_path = project_root / "config" / "config.yaml"
    manager = DataManager(str(config_path) if config_path.exists() else None)

    # Step 1: Initialize database
    logger.info("\n[1/4] Initializing database schema...")
    manager.init_database()
    logger.info("[OK] Database initialized successfully")

    # Step 2: Load trade calendar
    logger.info("\n[2/4] Loading trade calendar...")
    manager.load_trade_calendar()
    logger.info("[OK] Trade calendar loaded successfully")

    # Step 3: Load ETF data
    logger.info("\n[3/4] Loading ETF historical data...")
    logger.info("This may take a few minutes...")
    manager.load_etf_data(start_date="20220101")
    logger.info("[OK] ETF data loaded successfully")

    # Step 4: Load index data
    logger.info("\n[4/4] Loading index historical data...")
    manager.load_index_data(start_date="20220101")
    logger.info("[OK] Index data loaded successfully")

    logger.info("\n" + "=" * 60)
    logger.info("[COMPLETE] Quant System Initialization Complete!")
    logger.info("=" * 60)
    logger.info(f"Database location: {manager.config['database']['path']}")
    logger.info(f"Logs location: {project_root / 'logs'}")


if __name__ == "__main__":
    main()

