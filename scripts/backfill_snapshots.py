"""
一次性回填脚本: 用 etf_daily 真实历史收盘价, 回填上周5个交易日的模拟盘净值快照,
并清理 paper_trading_log 中重复8倍的开仓记录。
运行: python scripts/backfill_snapshots.py
"""
import sqlite3
from pathlib import Path

DB = Path(__file__).parent.parent / "data" / "quant_system.db"
DAYS = ['2026-06-01', '2026-06-02', '2026-06-03', '2026-06-04', '2026-06-05']
INIT_CASH = 100000.0
BUY_AMT = 10000.0
COMMISSION_RATE = 0.0005
HOLDINGS = ['159915', '511880']


def main():
    conn = sqlite3.connect(str(DB))
    cur = conn.cursor()

    # 取每只ETF这5天的收盘价
    px = {}
    for code in HOLDINGS:
        rows = cur.execute(
            "SELECT trade_date, close FROM etf_daily WHERE code=? AND trade_date IN (?,?,?,?,?)",
            (code, *DAYS)
        ).fetchall()
        px[code] = dict(rows)

    # 以06-01收盘价开仓, 各买1万
    shares = {c: BUY_AMT / px[c][DAYS[0]] for c in HOLDINGS}
    commission = BUY_AMT * len(HOLDINGS) * COMMISSION_RATE
    cash = INIT_CASH - BUY_AMT * len(HOLDINGS) - commission

    # 1) 回填快照
    cur.execute("DELETE FROM paper_trading_snapshot")
    for d in DAYS:
        posval = sum(shares[c] * px[c][d] for c in HOLDINGS)
        total = cash + posval
        pnl = total - INIT_CASH
        cur.execute("""
            INSERT INTO paper_trading_snapshot
            (date, cash, positions_value, total_value, total_pnl, total_pnl_pct, num_positions)
            VALUES (?,?,?,?,?,?,?)
        """, (d, cash, posval, total, pnl, pnl / INIT_CASH, len(HOLDINGS)))

    # 2) 去重交易日志: 清空后按开仓日重新写入一条/只
    cur.execute("DELETE FROM paper_trading_log")
    for c in HOLDINGS:
        amt = shares[c] * px[c][DAYS[0]]
        cur.execute("""
            INSERT INTO paper_trading_log
            (date, code, signal, quantity, price, amount, commission, execution_status, notes)
            VALUES (?,?,?,?,?,?,?,?,?)
        """, (DAYS[0], c, 'BUY', shares[c], px[c][DAYS[0]], amt,
              amt * COMMISSION_RATE, 'EXECUTED', '回填开仓'))

    conn.commit()

    print(f"回填完成: {len(DAYS)} 天快照, {len(HOLDINGS)} 笔开仓")
    for r in cur.execute("SELECT date, total_value, total_pnl, total_pnl_pct FROM paper_trading_snapshot ORDER BY date"):
        print(f"  {r[0]}  总值={r[1]:.2f}  盈亏={r[2]:.2f}  收益率={r[3]*100:.2f}%")
    conn.close()


if __name__ == "__main__":
    main()
