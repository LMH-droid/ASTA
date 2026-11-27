import os
"""
重算指定日期的因子 (用修正后的最终收盘价)
"""
import sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.database.connection import get_raw_connection
from backend.factor.factor_engine import load_stock_data, compute_all_factors, _insert_factors
from datetime import date, timedelta
import time

def recompute(today):
    conn = get_raw_connection()
    cur = conn.cursor()
    cur.execute("SELECT DISTINCT stock_code FROM stock_daily WHERE trade_date=%s AND stock_code LIKE 'sh.6%%' AND stock_code NOT LIKE 'sh.688%%' AND adjust_flag='0'", (today,))
    codes = [r[0] for r in cur.fetchall()]
    start = today - timedelta(days=120)
    total = 0; t0 = time.time()
    for code in codes:
        try:
            df = load_stock_data(conn, code, start_date=start, end_date=today, min_rows=10, adj_priority=['0','3','2'])
            if len(df) < 5: continue
            factors = compute_all_factors(df)
            recent = factors[factors['trade_date'] == today]
            if not recent.empty:
                _insert_factors(conn, recent)
                total += 1
        except Exception:
            pass
    print(f'{today}: {total} 只因子, {time.time()-t0:.0f}s', flush=True)
    conn.close()

if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(); ap.add_argument('dates', nargs='+'); args = ap.parse_args()
    for d in args.dates:
        recompute(date.fromisoformat(d))
