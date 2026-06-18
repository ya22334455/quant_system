#!/usr/bin/env python3
"""
Factor calculation and storage script
Calculate and save factors to factor_daily table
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
from src.data.database import Database
from src.factors.technical import TechnicalFactors
from src.data.data_manager import DataManager


def calculate_and_save_factors():
    """Calculate factors for all ETFs and indices, save to factor_daily table"""
    logger.info("=" * 70)
    logger.info("Starting Factor Calculation")
    logger.info("=" * 70)

    config_path = project_root / "config" / "config.yaml"
    manager = DataManager(str(config_path) if config_path.exists() else None)
    db_path = manager.config['database']['path']
    db = Database(db_path)

    # Get latest trade date
    db.connect()
    cursor = db.conn.cursor()
    cursor.execute("SELECT MAX(trade_date) FROM etf_daily")
    latest_date = cursor.fetchone()[0]
    db.close()

    if not latest_date:
        logger.warning("No data in etf_daily table")
        return

    logger.info(f"Latest trade date: {latest_date}")

    # Calculate factors for ETFs
    logger.info("\n[1] Calculating ETF factors...")
    etf_factors_count = _calculate_and_save_table_factors(db_path, 'etf_daily', latest_date)

    # Calculate factors for Indices
    logger.info("\n[2] Calculating Index factors...")
    index_factors_count = _calculate_and_save_table_factors(db_path, 'index_daily', latest_date)

    logger.info("\n" + "=" * 70)
    logger.info(f"[COMPLETE] Factors calculated: {etf_factors_count} ETF + {index_factors_count} Index")
    logger.info("=" * 70)


def _calculate_and_save_table_factors(db_path: str, table: str, latest_date: str) -> int:
    """Calculate and save factors for a specific table"""
    db = Database(db_path)
    db.connect()

    # Get all unique codes
    cursor = db.conn.cursor()
    cursor.execute(f"SELECT DISTINCT code FROM {table} ORDER BY code")
    codes = [row[0] for row in cursor.fetchall()]
    logger.info(f"Found {len(codes)} {table} codes")

    saved_count = 0

    for code in codes:
        # Get historical data for this code
        query = f"""
            SELECT trade_date, open, high, low, close, volume, amount
            FROM {table}
            WHERE code = ?
            ORDER BY trade_date
        """
        df = pd.read_sql_query(query, db.conn, params=(code,))

        if df.empty:
            continue

        # Calculate factors
        factors_df = TechnicalFactors.calculate_factors(df)

        # Get latest row only
        latest_row = factors_df[factors_df['trade_date'] == latest_date]

        if latest_row.empty:
            continue

        latest_row = latest_row.iloc[0]

        # Extract factor values
        try:
            data = (
                latest_date,
                code,
                latest_row.get('ma5'),
                latest_row.get('ma10'),
                latest_row.get('ma20'),
                latest_row.get('ma60'),
                latest_row.get('return_5'),
                latest_row.get('return_10'),
                latest_row.get('return_20'),
                latest_row.get('vol_ma5'),
                latest_row.get('vol_ratio'),
                latest_row.get('amplitude'),
            )

            cursor.execute(
                '''INSERT OR REPLACE INTO factor_daily
                   (trade_date, code, ma5, ma10, ma20, ma60, return_5, return_10, return_20, vol_ma5, vol_ratio, amplitude)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                data
            )
            saved_count += 1

            if saved_count % 5 == 0:
                logger.info(f"  Saved {saved_count} factor records")

        except Exception as e:
            logger.warning(f"Error saving factors for {code}: {str(e)}")

    db.conn.commit()
    db.close()

    logger.info(f"[OK] Saved {saved_count} {table} factors")
    return saved_count


if __name__ == "__main__":
    calculate_and_save_factors()
