#!/usr/bin/env python3
"""
Data quality validation script
"""
import sys
from pathlib import Path
import sqlite3

# Handle loguru import gracefully
try:
    from loguru import logger
except ImportError:
    class MockLogger:
        def info(self, msg): print(f"[INFO] {msg}")
        def warning(self, msg): print(f"[WARN] {msg}")
        def error(self, msg): print(f"[ERR] {msg}")
    logger = MockLogger()

import pandas as pd

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.data.data_manager import DataManager


def setup_logger():
    """Setup logging"""
    log_path = project_root / "logs"
    log_path.mkdir(exist_ok=True)

    try:
        logger.remove()
        logger.add(
            sink=str(log_path / "validate.log"),
            format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {message}",
            level="INFO"
        )
        logger.add(
            sink=sys.stdout,
            format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {message}",
            level="INFO"
        )
    except (AttributeError, TypeError):
        pass  # loguru not available, using mock logger


class DataValidator:
    """Validate data quality"""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path)

    def close(self):
        self.conn.close()

    def check_table_records(self, table: str):
        """Check record count in table"""
        query = f"SELECT COUNT(*) FROM {table}"
        cursor = self.conn.cursor()
        cursor.execute(query)
        count = cursor.fetchone()[0]
        logger.info(f"{table}: {count} records")
        return count

    def check_date_range(self, table: str):
        """Check date range in table"""
        query = f"SELECT MIN(trade_date), MAX(trade_date) FROM {table}"
        cursor = self.conn.cursor()
        cursor.execute(query)
        min_date, max_date = cursor.fetchone()
        logger.info(f"{table}: {min_date} to {max_date}")
        return min_date, max_date

    def check_etf_codes(self):
        """Check ETF codes in database"""
        query = "SELECT DISTINCT code FROM etf_daily ORDER BY code"
        df = pd.read_sql_query(query, self.conn)
        logger.info(f"ETF codes in database: {len(df)} unique")
        for code in df['code'].values:
            count = pd.read_sql_query(f"SELECT COUNT(*) as cnt FROM etf_daily WHERE code = '{code}'", self.conn)
            logger.info(f"  {code}: {count['cnt'][0]} records")

    def check_index_codes(self):
        """Check index codes in database"""
        query = "SELECT DISTINCT code FROM index_daily ORDER BY code"
        df = pd.read_sql_query(query, self.conn)
        logger.info(f"Index codes in database: {len(df)} unique")
        for code in df['code'].values:
            count = pd.read_sql_query(f"SELECT COUNT(*) as cnt FROM index_daily WHERE code = '{code}'", self.conn)
            logger.info(f"  {code}: {count['cnt'][0]} records")

    def check_data_integrity(self, table: str, code: str):
        """Check data integrity for a specific code"""
        query = f"""
            SELECT trade_date, open, high, low, close, volume, amount
            FROM {table}
            WHERE code = ?
            ORDER BY trade_date DESC
            LIMIT 5
        """
        cursor = self.conn.cursor()
        cursor.execute(query, (code,))
        rows = cursor.fetchall()

        if not rows:
            logger.warning(f"No data found for {code} in {table}")
            return

        logger.info(f"Latest 5 records for {code} in {table}:")
        for row in rows:
            date, open_p, high, low, close, vol, amount = row
            logger.info(f"  {date} | O:{open_p} H:{high} L:{low} C:{close} V:{vol} A:{amount}")

    def run_validation(self):
        """Run all validation checks"""
        logger.info("=" * 60)
        logger.info("Data Quality Validation Report")
        logger.info("=" * 60)

        logger.info("\n[1] Table Record Counts:")
        for table in ['etf_daily', 'index_daily', 'trade_calendar', 'stock_basic']:
            self.check_table_records(table)

        logger.info("\n[2] Date Ranges:")
        for table in ['etf_daily', 'index_daily', 'trade_calendar']:
            self.check_date_range(table)

        logger.info("\n[3] ETF Codes:")
        self.check_etf_codes()

        logger.info("\n[4] Index Codes:")
        self.check_index_codes()

        logger.info("\n[5] Data Integrity Sample:")
        self.check_data_integrity('etf_daily', '510300')
        self.check_data_integrity('index_daily', '000300')

        logger.info("\n" + "=" * 60)
        logger.info("[COMPLETE] Validation Complete")
        logger.info("=" * 60)


def main():
    setup_logger()
    config_path = project_root / "config" / "config.yaml"
    manager = DataManager(str(config_path))
    db_path = manager.config['database']['path']

    validator = DataValidator(db_path)
    validator.run_validation()
    validator.close()


if __name__ == "__main__":
    main()
