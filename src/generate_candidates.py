#!/usr/bin/env python3
"""
Generate daily candidate pool report
Shows recommended ETFs for tomorrow based on today's signals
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
import sqlite3
from datetime import datetime


def generate_candidate_report(db_path: str = 'data/quant_system.db'):
    """Generate daily candidate pool report"""

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Get latest trade date
    cursor.execute("SELECT MAX(trade_date) FROM signal_daily")
    latest_date = cursor.fetchone()[0]

    if not latest_date:
        logger.warning("No signals in database")
        return

    logger.info(f"Generating candidate report for {latest_date}")

    # Get buy signals
    cursor.execute("""
        SELECT sd.code, sd.strategy, sd.reason, sd.score, fd.ma20, fd.return_20, ed.close
        FROM signal_daily sd
        LEFT JOIN factor_daily fd ON sd.trade_date = fd.trade_date AND sd.code = fd.code
        LEFT JOIN etf_daily ed ON sd.trade_date = ed.trade_date AND sd.code = ed.code
        WHERE sd.trade_date = ? AND sd.signal = 'BUY'
        ORDER BY sd.score DESC
    """, (latest_date,))

    buy_signals = cursor.fetchall()

    # Get sell signals
    cursor.execute("""
        SELECT sd.code, sd.strategy, sd.reason, fd.ma20, fd.return_20, ed.close
        FROM signal_daily sd
        LEFT JOIN factor_daily fd ON sd.trade_date = fd.trade_date AND sd.code = fd.code
        LEFT JOIN etf_daily ed ON sd.trade_date = ed.trade_date AND sd.code = ed.code
        WHERE sd.trade_date = ? AND sd.signal = 'SELL'
        ORDER BY sd.code
    """, (latest_date,))

    sell_signals = cursor.fetchall()

    # Get market environment - get from both etf_daily and factor_daily
    cursor.execute("""
        SELECT ed.code, ed.close, fd.ma20, fd.return_20
        FROM etf_daily ed
        LEFT JOIN factor_daily fd ON ed.trade_date = fd.trade_date AND ed.code = fd.code
        WHERE ed.trade_date = ? AND ed.code IN ('000300', '000905', '399006')
        ORDER BY ed.code
    """, (latest_date,))

    market_env = cursor.fetchall()

    conn.close()

    # Generate report
    report = []
    report.append("=" * 80)
    report.append(f"Daily Trading Candidate Pool - {latest_date}")
    report.append(f"Generated at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    report.append("=" * 80)

    # Market environment
    report.append("\n[MARKET ENVIRONMENT]")
    if market_env:
        report.append("Index Status (Close vs MA20):")
        for code, close, ma20, ret20 in market_env:
            status = "STRONG" if close > ma20 else "WEAK" if ma20 > 0 else "N/A"
            ret_str = f"{ret20*100:.2f}%" if ret20 else "N/A"
            report.append(f"  {code}: {close:.2f} (MA20: {ma20:.2f}) [{status}] | 20d: {ret_str}")
    else:
        report.append("  No index data available")

    # Buy candidates
    report.append("\n[BUY CANDIDATES - RECOMMENDED HOLDINGS FOR TOMORROW]")
    if buy_signals:
        report.append(f"Count: {len(buy_signals)} ETF(s) to hold/buy")
        report.append("")
        for i, (code, strategy, reason, score, ma20, ret20, close) in enumerate(buy_signals, 1):
            report.append(f"{i}. {code}")
            report.append(f"   Strategy: {strategy}")
            report.append(f"   Reason: {reason}")
            report.append(f"   Score: {score:.4f}")
            if close:
                report.append(f"   Price: {close:.2f}")
            if ma20:
                report.append(f"   MA20: {ma20:.2f}")
            if ret20:
                report.append(f"   20d Return: {ret20*100:.2f}%")
            report.append("")
    else:
        report.append("  No buy signals - Consider cash/defensive positions")

    # Sell candidates
    report.append("\n[SELL CANDIDATES - POSITIONS TO REDUCE/EXIT]")
    if sell_signals:
        report.append(f"Count: {len(sell_signals)} ETF(s) to sell/reduce")
        report.append("")
        for code, strategy, reason, ma20, ret20, close in sell_signals:
            report.append(f"• {code}")
            report.append(f"  Reason: {reason}")
            if close:
                report.append(f"  Current Price: {close:.2f}")
            report.append("")
    else:
        report.append("  No active sell signals")

    # Summary
    report.append("\n" + "=" * 80)
    report.append(f"SUMMARY: {len(buy_signals)} BUY | {len(sell_signals)} SELL")
    report.append("=" * 80)

    report.append("\n[TRADING PLAN FOR NEXT TRADING DAY]")
    report.append(f"Date: {latest_date}")
    if buy_signals:
        report.append("\nBUY ORDERS:")
        for i, (code, _, _, _, _, _, _) in enumerate(buy_signals, 1):
            report.append(f"  {i}. Buy {code} at market open")
    if sell_signals:
        report.append("\nSELL ORDERS:")
        for code, _, _, _, _, _ in sell_signals:
            report.append(f"  • Sell {code} if position held")

    report.append("\n" + "=" * 80)

    report_text = "\n".join(report)
    return report_text


def main():
    """Main function"""
    logger.info("=" * 80)
    logger.info("Generating Daily Candidate Pool Report")
    logger.info("=" * 80)

    db_path = 'data/quant_system.db'
    report = generate_candidate_report(db_path)

    if report:
        print("\n" + report + "\n")

        # Save to file
        from pathlib import Path
        latest_date = report.split("- ")[1].split("\n")[0]
        report_path = Path("logs") / f"candidates_{latest_date}.txt"
        report_path.parent.mkdir(exist_ok=True)

        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(report)

        logger.info(f"Report saved to {report_path}")
    else:
        logger.warning("No report generated")


if __name__ == "__main__":
    main()
